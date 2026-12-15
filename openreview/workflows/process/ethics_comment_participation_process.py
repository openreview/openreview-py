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
    ## name of the comment invitation of each submission, e.g. Official_Comment
    reply_name = invitation.get_content_value('reply_name')

    ## the source only matches the active submissions flagged for ethics review. The edit isn't checked, it has the
    ## noteNumber content to post edits of existing comment invitations, not to create an invitation per submission
    submissions = client.get_all_notes(invitation=submission_id, sort='number:asc', domain=venue_id)
    flagged_submissions = [submission for submission in submissions if openreview.tools.should_match_invitation_source(client, invitation, submission, domain=domain, check_edit=False)]

    if not flagged_submissions:
        print(f'The ethics committee was not added to any {reply_name} invitation since there are no flagged submissions')
        return

    ## the comment invitation of each flagged submission; a submission without one, e.g. before the comment stage
    ## starts, gets the ethics committee from the process of the official comment invitations when they create it
    paper_invitations = []
    for submission in flagged_submissions:
        paper_invitation = openreview.tools.get_invitation(client, f'{venue_id}/{submission_name}{submission.number}/-/{reply_name}')
        if paper_invitation:
            paper_invitations.append((submission.number, paper_invitation))

    if not paper_invitations:
        print(f'The ethics committee was not added to any {reply_name} invitation since the flagged submissions have none')
        return

    def add_ethics_committee(number_and_invitation):
        number, paper_invitation = number_and_invitation
        openreview.tools.add_ethics_committee_to_paper_invitation(client, invitation, paper_invitation, number, domain)

    print(f'add the ethics committee to {len(paper_invitations)} {reply_name} invitations of {len(flagged_submissions)} flagged submissions')
    openreview.tools.concurrent_requests(add_ethics_committee, paper_invitations, desc='add_ethics_committee_to_paper_invitation', max_workers=32, retries=1)
    print(f'ethics committee added to {len(paper_invitations)} {reply_name} invitations successfully')
