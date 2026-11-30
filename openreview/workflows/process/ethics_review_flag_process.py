def process(client, edit, invitation):

    domain = client.get_group(edit.domain)
    venue_id = domain.id
    submission_name = domain.get_content_value('submission_name')
    ethics_reviewers_id = domain.get_content_value('ethics_reviewers_id')
    ethics_review_name = domain.get_content_value('ethics_review_name')
    meta_invitation_id = domain.get_content_value('meta_invitation_id')

    submission = client.get_note(edit.note.id)

    ## the workflow venues don't change the readers of the submission or its replies here, the submission
    ## and its notes are released to the ethics committee with their own invitations
    if submission.content['flagged_for_ethics_review']['value']:
        print('Flag paper #', submission.number)

        # create the ethics reviewers group of the submission
        client.post_group_edit(
            invitation=f'{ethics_reviewers_id}/-/{submission_name}_Group',
            content={
                'noteId': { 'value': submission.id },
                'noteNumber': { 'value': submission.number }
            },
            group=openreview.api.Group()
        )

        # create the ethics review invitation of the submission
        client.post_invitation_edit(
            invitations=f'{venue_id}/-/{ethics_review_name}',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            content={
                'noteId': { 'value': submission.id },
                'noteNumber': { 'value': submission.number }
            },
            invitation=openreview.api.Invitation()
        )
    else:
        print('Unflag paper #', submission.number)

        # expire the ethics review invitation of the submission, the ethics reviewers group is kept with its members
        ethics_invitation = openreview.tools.get_invitation(client, f'{venue_id}/{submission_name}{submission.number}/-/{ethics_review_name}')
        if ethics_invitation:
            client.post_invitation_edit(
                invitations=meta_invitation_id,
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                replacement=False,
                invitation=openreview.api.Invitation(
                    id=ethics_invitation.id,
                    expdate=openreview.tools.datetime_millis(datetime.datetime.now()),
                    signatures=[venue_id]
                )
            )
