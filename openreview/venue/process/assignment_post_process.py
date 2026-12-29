def process_update(client, edge, invitation, existing_edge):

    domain = client.get_group(edge.domain)
    venue_id = domain.id
    meta_invitation_id = domain.content['meta_invitation_id']['value']
    short_phrase = domain.content['subtitle']['value']
    contact = domain.content['contact']['value']
    program_chairs_id = domain.content['program_chairs_id']['value']
    submission_name = domain.content['submission_name']['value']
    reviewers_name = invitation.content['reviewers_name']['value']
    reviewers_id = invitation.content['reviewers_id']['value']
    sync_sac_id = invitation.content.get('sync_sac_id',{}).get('value')
    sac_assignment_id = invitation.content.get('sac_assignment_id',{}).get('value')
    sender = domain.get_content_value('message_sender')
    pretty_name = openreview.tools.pretty_id(reviewers_name)
    pretty_name = pretty_name[:-1] if pretty_name.endswith('s') else pretty_name


    note=client.get_note(edge.head)
    group_id = f'{venue_id}/{submission_name}{note.number}/{reviewers_name}'
    group = openreview.tools.get_group(client, group_id)

    if group is None:
        print(f'Group {group_id} does not exist, create it via Submission_Group invitation with member {edge.tail}')
        submission_group_invitation_id = f'{reviewers_id}/-/{submission_name}_Group'
        client.post_group_edit(
            invitation=submission_group_invitation_id,
            content={
                'noteId': { 'value': note.id },
                'noteNumber': { 'value': note.number }
            },
            group=openreview.api.Group()
        )
        group = client.get_group(group_id)

    if edge.ddate and edge.tail in group.members:
        assignment_edges = client.get_edges(invitation=edge.invitation, head=edge.head, tail=edge.tail)
        if assignment_edges:
            return
        print(f'Remove member {edge.tail} from {group.id}')
        client.remove_members_from_group(group.id, edge.tail)

        ## The member keeps their anonymous group, so the invitations that take it, e.g. their AI chat, are deleted;
        ## assigning them again creates them again
        anon_group_id = group.anon_ids_by_member.get(edge.tail)
        if anon_group_id:
            openreview.tools.delete_committee_member_invitations(client, venue_id, reviewers_id, anon_group_id)

        if sync_sac_id and sync_sac_id.format(number=note.number) not in edge.signatures:
            print(f'Remove member from SAC group')
            assignments = client.get_edges(invitation=sac_assignment_id, head=edge.tail)
            if assignments:
                client.remove_members_from_group(sync_sac_id.format(number=note.number), assignments[0].tail)
            else:
                print('No SAC assignments found')

    if not edge.ddate and edge.tail not in group.members:
        print(f'Add member {edge.tail} to {group.id}')
        group = client.add_members_to_group(group.id, edge.tail)
        client.add_members_to_group(reviewers_id, edge.tail)

        if sync_sac_id:
            print('Add the SAC to the paper group')
            assignments = client.get_edges(invitation=sac_assignment_id, head=edge.tail)
            if assignments:
                client.add_members_to_group(sync_sac_id.format(number=note.number), assignments[0].tail)
            else:
                print('No SAC assignments found')

        signature=f'{openreview.tools.pretty_id(edge.signatures[0])}'

        if venue_id in edge.signatures or program_chairs_id in edge.signatures:
            signature=f'{openreview.tools.pretty_id(program_chairs_id)}'

        recipients=[edge.tail]
        subject=f'[{short_phrase}] You have been assigned as a {pretty_name} for paper number {note.number}'
        message=f'''This is to inform you that you have been assigned as a {pretty_name} for paper number {note.number} for {short_phrase}.

To review this new assignment, please login to OpenReview and go to https://openreview.net/forum?id={note.forum}.

To check all of your assigned papers, go to https://openreview.net/group?id={reviewers_id}.

Thank you,

{signature}'''

        client.post_message(subject, recipients, message, invitation=meta_invitation_id, signature=venue_id, parentGroup=group.id, replyTo=contact, sender=sender)

        ## The invitations of the new member that take its anonymous group, e.g. its AI chat, when they are active
        ## already; the members assigned before get them on the activation date, and a member assigned again gets
        ## theirs created again
        anon_group_id = group.anon_ids_by_member.get(edge.tail)
        if anon_group_id:
            openreview.tools.create_committee_member_invitations(client, note, reviewers_id, anon_group_id)
