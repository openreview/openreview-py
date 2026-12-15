def process(client, invitation):

    if invitation.cdate and invitation.cdate > openreview.tools.datetime_millis(datetime.datetime.now()):
        print('Invitation cdate is in the future, skipping processing.')
        return

    print('Compute stats for the reviewers review count invitation', invitation.id)
    domain = client.get_group(invitation.domain)
    reviewers_id = invitation.id.split('/-/')[0]
    review_name = domain.content.get('review_name', {}).get('value', 'Official_Review')
    review_invitation_id = f'{domain.id}/-/{review_name}'
    submission_name = domain.content.get('submission_name', {}).get('value', 'Submission')
    print('Get reviews')
    reviews = client.get_notes(parent_invitations=review_invitation_id, stream=True)

    print('Get review signatures')
    signatures_by_id = { g.id:g for g in client.get_all_groups(prefix=f'{domain.id}/{submission_name}', domain=domain.id) }

    len(signatures_by_id)

    print('Count reviews by reviewer')
    review_signatures = [r.signatures[0] for r in reviews]

    review_counts = {}
    for signature in review_signatures:
        signature_group = signatures_by_id.get(signature)
        if not signature_group:
            print(f'No group found for signature {signature}')
            continue
        if not signature_group.members:
            print(f'No members found for signature {signature}')
            continue
        reviewer_profile = signature_group.members[0]
        if reviewer_profile not in review_counts:
            review_counts[reviewer_profile] = 0
        review_counts[reviewer_profile] += 1

    print('Use profile ids as keys')
    reviewers = list(review_counts.keys())
    all_profiles = openreview.tools.get_profiles(client, reviewers, as_dict=True)
    final_review_counts = {}

    for reviewer, count in review_counts.items():
        profile = all_profiles.get(reviewer)
        if not profile:
            print(f'No profile found for reviewer {reviewer}')
        elif profile.id in final_review_counts:
            final_review_counts[profile.id] += count
        elif profile:
            final_review_counts[profile.id] = count
        else:
            print(f'Profile not found for {reviewer}')

    review_count_tags = []
    for reviewer, count in final_review_counts.items():
        review_count_tags.append(openreview.api.Tag(
            invitation=invitation.id,
            signature=domain.id,
            profile=reviewer,
            weight=count,
            readers=[domain.id, f'{reviewers_id}/Review_Count/Readers', reviewer],
            writers=[domain.id]
        ))

    print('Post profile tags', len(review_count_tags))
    client.delete_tags(invitation=invitation.id, wait_to_finish=True, soft_delete=False)
    openreview.tools.post_bulk_tags(client, review_count_tags)

    print('Review count tags posted successfully')
