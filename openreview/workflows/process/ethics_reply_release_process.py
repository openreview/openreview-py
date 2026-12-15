def process(client, invitation):

    now = openreview.tools.datetime_millis(datetime.datetime.now())
    cdate = invitation.cdate

    if cdate > now:
        ## invitation is in the future, do not process
        print('invitation is not yet active', cdate)
        return

    domain = client.get_group(invitation.domain)
    venue_id = domain.id
    submission_id = domain.get_content_value('submission_id')
    submission_name = domain.get_content_value('submission_name')
    ## name of the reply invitation of each submission, e.g. Official_Review or Meta_Review
    reply_name = invitation.get_content_value('reply_name')

    ## the source only matches the active submissions flagged for ethics review; public submissions are included
    ## since their replies are not necessarily public. The edit isn't checked, it has the noteNumber content to post
    ## edits of existing replies, not to create an invitation per submission
    submissions = client.get_all_notes(invitation=submission_id, sort='number:asc', domain=venue_id)
    flagged_submissions = [submission for submission in submissions if openreview.tools.should_match_invitation_source(client, invitation, submission, domain=domain, check_edit=False)]

    if not flagged_submissions:
        print(f'No {reply_name} notes were released since there are no flagged submissions')
        return

    ## the replies of each flagged submission, except the public ones that are already visible to the ethics committee
    replies = []
    for submission in flagged_submissions:
        reply_invitation_id = f'{venue_id}/{submission_name}{submission.number}/-/{reply_name}'
        submission_replies = client.get_all_notes(forum=submission.id, invitation=reply_invitation_id, domain=venue_id)
        replies.extend([(submission.number, reply) for reply in submission_replies if 'everyone' not in reply.readers])

    if not replies:
        print(f'No {reply_name} notes were released since the flagged submissions have none')
        return

    def release_reply(number_and_reply):
        number, reply = number_and_reply
        ## the invitation adds the ethics committee to the readers the reply already has
        client.post_note_edit(
            invitation=invitation.id,
            signatures=[venue_id],
            content={
                'noteNumber': { 'value': number }
            },
            note=openreview.api.Note(
                id=reply.id
            )
        )

    print(f'release {len(replies)} {reply_name} notes of {len(flagged_submissions)} flagged submissions to the ethics committee')
    openreview.tools.concurrent_requests(release_reply, replies, desc='release_reply_to_ethics_committee', max_workers=32, retries=1)
    print(f'{len(replies)} {reply_name} notes released successfully')
