def process(client, invitation):

    domain = client.get_group(invitation.domain)
    venue_id = domain.id
    meta_invitation_id = domain.get_content_value('meta_invitation_id')
    submission_venue_id = domain.get_content_value('submission_venue_id')

    now = openreview.tools.datetime_millis(datetime.datetime.now())
    cdate = invitation.edit['invitation']['cdate'] if 'cdate' in invitation.edit['invitation'] else invitation.cdate

    if cdate > now and not client.get_invitations(invitation=invitation.id, limit=1):
        print('The submission fee is not active yet', cdate)
        return

    amount = invitation.get_content_value('amount')
    country_fees = invitation.get_content_value('country_fees') or {}
    submission_name = domain.get_content_value('submission_name')
    fee_name = invitation.id.split('/-/')[-1]
    fee_duedate = invitation.edit['invitation'].get('duedate')
    fee_expdate = invitation.edit['invitation'].get('expdate')

    submissions = client.get_all_notes(content={ 'venueid': submission_venue_id }, sort='number:asc', domain=venue_id)

    fees = []
    for submission in submissions:
        authors = [author for author in submission.content.get('authors', {}).get('value', []) if isinstance(author, dict)]
        countries = [institution.get('country') for author in authors for institution in author.get('institutions') or []]
        every_author_has_an_institution = bool(authors) and all(author.get('institutions') for author in authors)
        every_country_has_a_fee = all(country in country_fees for country in countries)

        submission_amount = amount
        if every_author_has_an_institution and every_country_has_a_fee:
            submission_amount = min(amount, max(country_fees[country] for country in countries))

        fees.append({
            'id': f'{venue_id}/{submission_name}{submission.number}/-/{fee_name}',
            'content': {
                'noteId': { 'value': submission.id },
                'noteNumber': { 'value': submission.number },
                'amount': { 'value': submission_amount or amount }
            },
            'country_waiver': list(dict.fromkeys(countries)) if submission_amount == 0 else None
        })

    current_fee_invitations = client.get_all_invitations(invitation=invitation.id, domain=venue_id)

    fee_invitation_results = openreview.tools.concurrent_requests(lambda fee: [client.post_invitation_edit(
        invitations=invitation.id,
        readers=[venue_id],
        writers=[venue_id],
        signatures=[venue_id],
        content=fee['content'],
        invitation=openreview.api.Invitation()
    )] + ([client.post_invitation_edit(
        invitations=meta_invitation_id,
        readers=[venue_id],
        writers=[venue_id],
        signatures=[venue_id],
        invitation=openreview.api.Invitation(
            id=fee['id'],
            signatures=[venue_id],
            duedate=now if fee_duedate and fee_duedate > now else None,
            expdate=now if not fee_expdate or fee_expdate > now else None,
            content={ 'country_waiver': { 'value': fee['country_waiver'] } }
        )
    )] if fee['country_waiver'] else []), fees, desc='submission_fee_invitation_process', max_workers=128, retries=1)
    fee_invitation_edits = [results[0] for results in fee_invitation_results]
    print(f'{len(fee_invitation_edits)} submission fee invitations created or updated')
    print(f'{len([fee for fee in fees if fee["country_waiver"]])} submission fee invitations closed until OpenReview support waives them by country')

    posted_fee_invitation_ids = { fee_invitation_edit['invitation']['id'] for fee_invitation_edit in fee_invitation_edits }
    fee_invitations_to_expire = [fee_invitation for fee_invitation in current_fee_invitations if fee_invitation.id not in posted_fee_invitation_ids and (not fee_invitation.expdate or fee_invitation.expdate > now)]
    openreview.tools.concurrent_requests(lambda fee_invitation: client.post_invitation_edit(
        invitations=meta_invitation_id,
        readers=[venue_id],
        writers=[venue_id],
        signatures=[venue_id],
        invitation=openreview.api.Invitation(
            id=fee_invitation.id,
            signatures=[venue_id],
            duedate=now if fee_invitation.duedate and fee_invitation.duedate > now else None,
            expdate=now
        )
    ), fee_invitations_to_expire, desc='expire_submission_fee_invitations', max_workers=128, retries=1)
    print(f'{len(fee_invitations_to_expire)} submission fee invitations of inactive submissions expired')
