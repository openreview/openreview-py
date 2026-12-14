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

    ## the releases of the replies, such as the reviews and meta reviews, of the stages the venue has
    reply_release_invitations = []
    for stage_name in [domain.get_content_value('review_name'), domain.get_content_value('meta_review_name')]:
        reply_release_invitation = openreview.tools.get_invitation(client, f'{venue_id}/-/{stage_name}_Ethics_Release') if stage_name else None
        if reply_release_invitation:
            reply_release_invitations.append(reply_release_invitation)

    def get_replies(reply_release_invitation):
        ## the replies of the submission, found with the reply invitation name the release stores
        reply_name = reply_release_invitation.get_content_value('reply_name')
        return client.get_all_notes(forum=submission.id, invitation=f'{venue_id}/{submission_name}{submission.number}/-/{reply_name}', domain=venue_id)

    ## the step that lets the ethics committee participate in the official comments of the flagged submissions
    comment_name = domain.get_content_value('comment_name')
    comment_participation_invitation = openreview.tools.get_invitation(client, f'{venue_id}/-/{comment_name}_Ethics_Participation') if comment_name else None
    paper_comment_invitation = openreview.tools.get_invitation(client, f'{venue_id}/{submission_name}{submission.number}/-/{comment_name}') if comment_participation_invitation else None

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

        # create the ethics review invitation of the submission; the ethics review edits are replacement edits, so
        # for a submission unflagged before, this edit also drops the meta invitation edit that deleted the invitation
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

        # same for the replies of the submission, such as its reviews, once their release is active, also when the
        # submission is public since its replies are not necessarily public; the replies posted afterwards are
        # released by the process of their invitation
        for reply_release_invitation in reply_release_invitations:
            if reply_release_invitation.is_active():
                for reply in get_replies(reply_release_invitation):
                    if 'everyone' not in reply.readers:
                        client.post_note_edit(
                            invitation=reply_release_invitation.id,
                            signatures=[venue_id],
                            content={
                                'noteNumber': { 'value': submission.number }
                            },
                            note=openreview.api.Note(
                                id=reply.id
                            )
                        )

        # the ethics committee participates in the comments of the submission once that step is active; a comment
        # invitation created or updated afterwards gets the ethics committee from the process of the official comment invitations
        if comment_participation_invitation and comment_participation_invitation.is_active() and paper_comment_invitation:
            openreview.tools.add_ethics_committee_to_paper_invitation(client, comment_participation_invitation, paper_comment_invitation, submission.number, domain)
    else:
        print('Unflag paper #', submission.number)

        # remove the ethics committee from the readers the submission and reply releases added
        def remove_released_readers(note):
            released_readers = [reader for reader in [ethics_chairs_id, paper_ethics_reviewers_id] if reader in note.readers]
            if released_readers:
                client.post_note_edit(
                    invitation=meta_invitation_id,
                    signatures=[venue_id],
                    note=openreview.api.Note(
                        id=note.id,
                        readers={ 'remove': released_readers }
                    )
                )

        remove_released_readers(submission)
        for reply_release_invitation in reply_release_invitations:
            for reply in get_replies(reply_release_invitation):
                remove_released_readers(reply)

        # repost the comment invitation of the submission with the official comment invitation; its edits are replacement
        # edits, so this drops the edits that added the ethics committee and the ethics committee can't participate anymore. The
        # comments already posted keep their readers
        if paper_comment_invitation and ethics_chairs_id in paper_comment_invitation.invitees:
            client.post_invitation_edit(
                invitations=f'{venue_id}/-/{comment_name}',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                content={
                    'noteId': { 'value': submission.id },
                    'noteNumber': { 'value': submission.number }
                },
                invitation=openreview.api.Invitation()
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