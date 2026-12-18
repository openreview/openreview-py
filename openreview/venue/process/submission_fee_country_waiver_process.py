def process(client, invitation):

    domain = client.get_group(invitation.domain)
    venue_id = domain.id
    fee_invitation_id = domain.get_content_value('submission_fee_payment_id')
    support_group_id = invitation.signatures[0]

    if not fee_invitation_id:
        print('The submission fee step does not exist yet')
        return

    now = openreview.tools.datetime_millis(datetime.datetime.now())
    fee_step = openreview.tools.get_invitation(client, fee_invitation_id)
    if not fee_step:
        print('The submission fee step is not active yet or was deleted')
        return

    fee_cdate = fee_step.edit['invitation'].get('cdate') or fee_step.cdate

    if fee_cdate > now:
        print('The submission fee is not active yet', fee_cdate)
        return

    payments = client.get_all_payments(parent_invitations=fee_invitation_id)
    settled_note_ids = { payment.note for payment in payments if payment.status in ['paid', 'waived'] }

    fee_invitations = [fee_invitation for fee_invitation in client.get_all_invitations(invitation=fee_invitation_id, expired=True) if fee_invitation.get_content_value('country_waiver') and fee_invitation.edit['payment']['note'] not in settled_note_ids]
    if not fee_invitations:
        print('No submission fee to waive by country')
        return

    note_ids = { fee_invitation.edit['payment']['note'] for fee_invitation in fee_invitations }
    for pending_payment in [payment for payment in payments if payment.status == 'pending' and payment.note in note_ids]:
        print(f'Cancelling checkout {pending_payment.id}')
        try:
            client.cancel_payment(pending_payment.id)
        except openreview.OpenReviewException as error:
            print(f'The checkout {pending_payment.id} could not be cancelled: {error}')

    results = openreview.tools.concurrent_requests(lambda fee_invitation: client.post_payment_edit(
        invitation=fee_invitation.id,
        signature=support_group_id,
        payment=openreview.api.Payment(
            note=fee_invitation.edit['payment']['note'],
            amount=fee_invitation.get_content_value('amount'),
            currency=fee_invitation.get_content_value('currency'),
            status='waived',
            signature=support_group_id,
            content={
                'comment': { 'value': f'Every institution of every author is in a country with a fee of 0: {", ".join(fee_invitation.get_content_value("country_waiver"))}.' }
            }
        )
    ), fee_invitations, desc='submission_fee_country_waivers', max_workers=16, return_exceptions=True)

    failures = [(fee_invitation.id, result) for fee_invitation, result in zip(fee_invitations, results) if isinstance(result, Exception)]
    for fee_invitation_id, error in failures:
        print(f'The fee {fee_invitation_id} could not be waived yet: {error}')
    print(f'{len(fee_invitations) - len(failures)} submission fees waived by country')
