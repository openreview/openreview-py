def process(client, edit, invitation):

    domain = client.get_group(edit.domain)
    venue_id = domain.id
    submission_name = domain.get_content_value('submission_name')
    ethics_reviewers_id = domain.get_content_value('ethics_reviewers_id')
    ethics_review_name = domain.get_content_value('ethics_review_name')
    meta_invitation_id = domain.get_content_value('meta_invitation_id')
    ethics_chairs_id = domain.get_content_value('ethics_chairs_id')

    submission = client.get_note(edit.note.id)
    paper_ethics_reviewers_id = f'{venue_id}/{submission_name}{submission.number}/{domain.get_content_value("ethics_reviewers_name")}'

    ## the submission and its notes are released to the ethics committee with their own invitations,
    ## this process only uses them; it doesn't change the readers of the submission or its replies directly
    submission_release_invitation = openreview.tools.get_invitation(client, f'{venue_id}/-/{submission_name}_Ethics_Release')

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

        # once the submission release is active, the submissions flagged afterwards are released when they are flagged;
        # the public submissions are already visible to the ethics committee
        if submission_release_invitation and submission_release_invitation.is_active() and 'everyone' not in submission.readers:
            client.post_note_edit(
                invitation=submission_release_invitation.id,
                signatures=[venue_id],
                note=openreview.api.Note(
                    id=submission.id
                )
            )
    else:
        print('Unflag paper #', submission.number)

        # remove the ethics committee from the readers the submission release added
        released_readers = [reader for reader in [ethics_chairs_id, paper_ethics_reviewers_id] if reader in submission.readers]
        if released_readers:
            client.post_note_edit(
                invitation=meta_invitation_id,
                signatures=[venue_id],
                note=openreview.api.Note(
                    id=submission.id,
                    readers={ 'remove': released_readers }
                )
            )

        # delete the ethics review invitation of the submission, the ethics reviewers group is kept with its members
        ethics_invitation = openreview.tools.get_invitation(client, f'{venue_id}/{submission_name}{submission.number}/-/{ethics_review_name}')
        if ethics_invitation:
            client.post_invitation_edit(
                invitations=meta_invitation_id,
                signatures=[venue_id],
                invitation=openreview.api.Invitation(
                    id=ethics_invitation.id,
                    ddate=openreview.tools.datetime_millis(datetime.datetime.now())
                )
            )