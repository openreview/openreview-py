def process(client, edit, invitation):

    domain = client.get_group(invitation.domain)
    meta_invitation_id = domain.content['meta_invitation_id']['value']
    committee_id = invitation.content['committee_id']['value']
    committee_invited_id = f'{committee_id}/Invited'
    committee_declined_id = f'{committee_id}/Declined'
    committee_invited_response_id = f'{committee_id}/-/Recruitment_Response'
    committee_invited_message_id = f'{committee_id}/Invited/-/Message'
    committee_invited_response_invitation = client.get_invitation(committee_invited_response_id)
    contact_email = domain.get_content_value('contact')
    
    recruitment_status = {
        'reminded': []
    }

    print("Sending reminders for invited reviewers")

    invited_edits = client.get_group_edits(group_id=committee_invited_id, invitation=meta_invitation_id, sort='tcdate:desc')
    request_invited_edit = next((e for e in invited_edits if (e.content or {}).get('recruitment_request_edit_id', {}).get('value') == edit.id), None)

    if not request_invited_edit:
        print("No Invited group edit is tagged with this recruitment request, no reminders sent")
        return

    invitees = request_invited_edit.group.members['add']

    invitee_names = []
    for invitee_detail in edit.content['invitee_details']['value'].strip().split('\n'):
        if invitee_detail:
            details = [i.strip() for i in invitee_detail.split(',') if i]
            email = details[0][1:] if details[0].startswith('(') else details[0]
            name = None
            if len(details) > 1:
                name = details[1][:-1] if details[1].endswith(')') else details[1]
            if '@' in email:
                email = email.lower()
            if not name and not email.startswith('~'):
                name = 'invitee'
            invitee_names.append((email, name))

    recruitment_message_subject = edit.content['invite_message_subject_template']['value']
    recruitment_message_content = edit.content['invite_message_body_template']['value']

    committee_invitee_profiles = openreview.tools.get_profiles(client, invitees, as_dict=True)
    invitee_email_profiles = openreview.tools.get_profiles(client, [email for email, name in invitee_names if '@' in email], as_dict=True)
    invitee_ids_by_username = { n.get('username'): p.id for p in committee_invitee_profiles.values() if p for n in p.content.get('names', []) }

    names_by_invitee_id = {}
    for email, name in invitee_names:
        email_profile = invitee_email_profiles.get(email)
        invitee_id = email_profile.id if email_profile else invitee_ids_by_username.get(email, email)
        names_by_invitee_id.setdefault(invitee_id, name)

    committee_profiles = { p.id: p for p in openreview.tools.get_profiles(client, client.get_group(committee_id).members) }
    committee_declined_profiles = { p.id: p for p in openreview.tools.get_profiles(client, client.get_group(committee_declined_id).members)}
    committee_invited_profiles = { p.id: p for p in openreview.tools.get_profiles(client, client.get_group(committee_invited_id).members)}

    def remind_reviewer(invitee):

        invitee_profile = committee_invitee_profiles.get(invitee)
        invitee_profile_id = invitee_profile.id if invitee_profile else invitee

        if not invitee_profile_id in committee_invited_profiles:
            return None

        if invitee_profile_id in committee_profiles or invitee_profile_id in committee_declined_profiles:
            return None
        
        if committee_invited_response_invitation.secret:
            hash_key = openreview.tools.get_user_hash_key(invitee, committee_invited_response_invitation.secret, invitation=committee_invited_response_id)
        else:
            ## Deprecated method to generate hash key for invitations without a secret. This should be removed once all recruitment invitations have a secret.
            hash_key = openreview.tools.get_user_hash_key(invitee, committee_invited_response_invitation.content['hash_seed']['value'])

        user_parse = openreview.tools.get_user_parse(invitee)

        url = f'https://openreview.net/invitation?id={committee_invited_response_id}&user={user_parse}&key={hash_key}'

        name = names_by_invitee_id.get(invitee_profile_id)

        personalized_message = recruitment_message_content.replace("{{fullname}}", name) if name else recruitment_message_content
        personalized_message = personalized_message.replace("{{invitation_url}}", url)
        personalized_message = personalized_message.replace("{{venue_email}}", contact_email)

        client.post_message(f'[Reminder]{recruitment_message_subject}', [invitee], personalized_message, invitation=committee_invited_message_id, replyTo=contact_email)

        return invitee
        
    reminded_reviewers = openreview.tools.concurrent_requests(remind_reviewer, invitees, desc='send_recruitment_reminder_invitations')
    recruitment_status['reminded'] = [r for r in reminded_reviewers if r is not None]

    print("Recruitment status:", recruitment_status)

      