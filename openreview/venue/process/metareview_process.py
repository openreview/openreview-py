def process(client, edit, invitation):

    domain = client.get_group(edit.domain)
    venue_id = domain.id
    submission_name = domain.content['submission_name']['value']

    metareview = client.get_note(edit.note.id)
    submission = client.get_note(edit.note.forum)

    ## once the meta review release to the ethics committee is active, the meta reviews of a submission flagged for
    ## ethics review are released when they are posted; also when they are edited, since each edit sets the readers
    ## of the meta review invitation. The public ones are already visible to the committee
    if domain.get_content_value('ethics_review_name') and domain.get_content_value('meta_review_name') and not metareview.ddate and 'everyone' not in metareview.readers:
        metareview_release_invitation = openreview.tools.get_invitation(client, f'{venue_id}/-/{domain.get_content_value("meta_review_name")}_Ethics_Release')
        # the source is checked directly: should_match_invitation_source treats an invitation whose edit has
        # content as a forum invitation, and the release edit has the noteNumber content
        source = openreview.tools.get_invitation_source(metareview_release_invitation, domain) if metareview_release_invitation else {}
        is_flagged = submission.content['venueid']['value'] in source.get('venueid', []) and all(submission.content.get(key, {}).get('value') == value for key, value in source.get('content', {}).items())
        if metareview_release_invitation and metareview_release_invitation.is_active() and is_flagged:
            client.post_note_edit(
                invitation=metareview_release_invitation.id,
                signatures=[venue_id],
                content={
                    'noteNumber': { 'value': submission.number }
                },
                note=openreview.api.Note(
                    id=metareview.id
                )
            )

    #create children invitation if applicable
    openreview.tools.create_replyto_invitations(client, submission, metareview)
