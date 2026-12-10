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

    ## the source only matches the active submissions flagged for ethics review; the public ones are already visible to the ethics committee
    submissions = client.get_all_notes(invitation=submission_id, sort='number:asc', domain=venue_id)
    flagged_submissions = [submission for submission in submissions if openreview.tools.should_match_invitation_source(client, invitation, submission, domain=domain) and 'everyone' not in submission.readers]

    if not flagged_submissions:
        print('No submissions were released since there are no flagged submissions')
        return

    def release_submission(submission):
        ## the invitation adds the ethics committee to the readers the submission already has
        client.post_note_edit(
            invitation=invitation.id,
            signatures=[venue_id],
            note=openreview.api.Note(
                id=submission.id
            )
        )

    print(f'release {len(flagged_submissions)} flagged submissions to the ethics committee')
    openreview.tools.concurrent_requests(release_submission, flagged_submissions, desc='release_submission_to_ethics_committee', max_workers=32, retries=1)
    print(f'{len(flagged_submissions)} flagged submissions released successfully')
