def process(client, invitation):

    domain = client.get_group(invitation.domain)
    venue_id = domain.id
    submission_venue_id = domain.get_content_value('submission_venue_id')
    submission_name = domain.get_content_value('submission_name', 'Submission')

    # the invitation belongs to the committee that chats, e.g. <venue>/Reviewers/-/LLM_Interaction
    committee_id = invitation.id.split('/-/')[0]
    committee_name = committee_id.split('/')[-1]

    now = openreview.tools.datetime_millis(datetime.datetime.now())
    if invitation.cdate and invitation.cdate > now:
        print('invitation is not yet active', invitation.cdate)
        return

    submissions = client.get_all_notes(content={ 'venueid': submission_venue_id }, sort='number:asc', domain=venue_id)

    # the paper committee groups by id; they use anonids, so as listed here their members are the anonymous groups
    # of the committee members (only get_group replaces them with the profile ids and moves them to anon_members)
    committee_groups = { group.id: group for group in client.get_all_groups(invitation=f'{committee_id}/-/{submission_name}_Group', domain=venue_id) }

    # this process runs on the activation date and after each change of the invitation: it creates the missing chats
    # and posts the existing ones again, so the change reaches them, e.g. the expiration date of the chats
    existing_chats = { chat.id: chat for chat in client.get_all_invitations(invitation=invitation.id, expired=True, trash=True, domain=venue_id) }

    # a new chat gets its own copy of the model and the token limit, which can then be changed for that chat only, e.g.
    # to compare the answers of two models or to extend the limit of one committee member
    model = invitation.get_content_value('llm_model')
    token_limit = invitation.get_content_value('llm_token_limit')

    def post_chat_invitations(submission):
        paper_group_id = f'{venue_id}/{submission_name}{submission.number}'
        committee_group = committee_groups.get(f'{paper_group_id}/{committee_name}')
        # the members assigned now: the chats of the unassigned members are not posted again, so they stay closed
        anon_group_ids = [member for member in committee_group.members if member.startswith(f'{paper_group_id}/')] if committee_group else []

        created = 0
        reposted = 0
        for anon_group_id in anon_group_ids:
            existing_chat = existing_chats.get(f'{anon_group_id}/-/LLM_Interaction')
            # deleted when its member was unassigned; only assigning them again restores it, a deployment does not
            if existing_chat and existing_chat.ddate:
                continue
            client.post_invitation_edit(
                invitations=invitation.id,
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                content={
                    'noteId': { 'value': submission.id },
                    'noteNumber': { 'value': submission.number },
                    'anonGroupId': { 'value': anon_group_id },
                    # an existing chat keeps its own model and token limit; a chat created without them, before they were
                    # copied, gets the current ones of this invitation, which it then keeps
                    'llm_model': { 'value': existing_chat.get_content_value('llm_model', model) if existing_chat else model },
                    'llm_token_limit': { 'value': existing_chat.get_content_value('llm_token_limit', token_limit) if existing_chat else token_limit }
                }
            )
            if existing_chat:
                reposted += 1
            else:
                created += 1

        return (created, reposted)

    counts = openreview.tools.concurrent_requests(post_chat_invitations, submissions, desc='llm_chat_invitations', max_workers=16, retries=1)

    print(f'{sum(count[0] for count in counts)} chat invitations created, {sum(count[1] for count in counts)} posted again')
