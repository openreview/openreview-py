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
    review_name = invitation.get_content_value('review_name')

    ## the source only matches the active submissions flagged for ethics review; public submissions are included
    ## since their reviews are not necessarily public. The source is checked directly: should_match_invitation_source
    ## treats an invitation whose edit has content as a forum invitation, and this edit has the noteNumber content
    source = openreview.tools.get_invitation_source(invitation, domain)
    def is_flagged(submission):
        return submission.content['venueid']['value'] in source.get('venueid', []) and all(submission.content.get(key, {}).get('value') == value for key, value in source.get('content', {}).items())

    submissions = client.get_all_notes(invitation=submission_id, sort='number:asc', domain=venue_id)
    flagged_submissions = [submission for submission in submissions if is_flagged(submission)]

    if not flagged_submissions:
        print('No reviews were released since there are no flagged submissions')
        return

    ## the reviews of each flagged submission, except the public ones that are already visible to the ethics committee
    reviews = []
    for submission in flagged_submissions:
        review_invitation_id = f'{venue_id}/{submission_name}{submission.number}/-/{review_name}'
        submission_reviews = client.get_all_notes(forum=submission.id, invitation=review_invitation_id, domain=venue_id)
        reviews.extend([(submission.number, review) for review in submission_reviews if 'everyone' not in review.readers])

    if not reviews:
        print('No reviews were released since the flagged submissions have no reviews')
        return

    def release_review(number_and_review):
        number, review = number_and_review
        ## the invitation adds the ethics committee to the readers the review already has
        client.post_note_edit(
            invitation=invitation.id,
            signatures=[venue_id],
            content={
                'noteNumber': { 'value': number }
            },
            note=openreview.api.Note(
                id=review.id
            )
        )

    print(f'release {len(reviews)} reviews of {len(flagged_submissions)} flagged submissions to the ethics committee')
    openreview.tools.concurrent_requests(release_review, reviews, desc='release_review_to_ethics_committee', max_workers=32, retries=1)
    print(f'{len(reviews)} reviews released successfully')
