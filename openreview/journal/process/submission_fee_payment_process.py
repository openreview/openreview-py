def process_update(client, payment, invitation, existing_payment):

    is_new_payment = existing_payment is None
    was_open = existing_payment is not None and existing_payment.status in ['pending', 'expired']
    is_paid = payment.status == 'paid' and (is_new_payment or was_open)

    if not is_paid:
        return

    journal = openreview.journal.Journal()

    submission = client.get_note(payment.note)
    authors_group_id = journal.get_authors_id(number=submission.number)

    client.post_message(
        invitation=journal.get_meta_invitation_id(),
        signature=journal.venue_id,
        recipients=[authors_group_id],
        replyTo=journal.contact_info,
        sender=journal.get_message_sender(),
        subject=f'[{journal.short_name}] The submission fee has been paid for submission number {submission.number}',
        message=f'''Hi {{{{fullname}}}},

The submission fee of your submission to {journal.short_name} has been paid. No further payment is due for this submission.

Submission Number: {submission.number}

Title: {submission.content['title']['value']}

Amount: {payment.amount / 100:.2f} {payment.currency}

Paid by: {openreview.tools.pretty_id(payment.signature)}

Submission fees are non-refundable.

To view your submission, click here: https://openreview.net/forum?id={submission.id}'''
    )

    journal.request_submission_expertise(submission)
    if journal.should_enable_ai_review():
        journal.invitation_builder.set_note_ai_review_invitation(submission)