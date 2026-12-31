import csv
from array import array
import datetime
import os
import openreview
from openreview.api import Edge
from openreview.api import Invitation
from tqdm import tqdm
import time
import random
import string
from .. import tools
from operator import concat
from functools import reduce

class Matching(object):

    def __init__(self, venue, match_group, alternate_matching_group=None, submission_content=None):
        self.venue = venue
        self.client = venue.client
        self.match_group = match_group
        self.alternate_matching_group = alternate_matching_group
        
        self.match_group_name = self.venue.get_committee_name(self.match_group.id)
        
        self.is_reviewer = self.match_group_name in self.venue.reviewer_roles
        self.is_area_chair = self.match_group_name in self.venue.area_chair_roles
        self.is_senior_area_chair = self.match_group_name in self.venue.senior_area_chair_roles
        self.is_ethics_reviewer = venue.get_ethics_reviewers_id() == match_group.id
        
        self.area_chairs_id = venue.get_area_chairs_id()
        self.senior_area_chairs_id = venue.get_senior_area_chairs_id()
        if self.is_reviewer:
            self.area_chairs_id = self.match_group.id.replace(self.venue.reviewers_name, self.venue.area_chairs_name)
            self.senior_area_chairs_id = self.match_group.id.replace(self.venue.reviewers_name, self.venue.senior_area_chairs_name)

        if self.is_area_chair:
            self.area_chairs_id = self.match_group.id
            self.senior_area_chairs_id = self.match_group.id.replace(self.venue.area_chairs_name, self.venue.senior_area_chairs_name)
        
        self.should_read_by_area_chair = self.is_reviewer and venue.use_area_chairs and (openreview.stages.IdentityReaders.AREA_CHAIRS_ASSIGNED in self.venue.reviewer_identity_readers or openreview.stages.IdentityReaders.AREA_CHAIRS in self.venue.reviewer_identity_readers)
        self.sac_profile_info = None #expects a policy, for example: openreview.tools.get_sac_profile_info
        self.sac_n_years = None
        ## a committee group restricted to a track only matches submissions of that track
        group_track = self.match_group.content.get('track', {}).get('value') if self.match_group.content else None
        self.submission_content = submission_content if submission_content else ({ 'track': group_track } if group_track else None)

    def _get_submission_content_query(self):
        if not self.submission_content:
            return ''
        query = ''
        for key, value in self.submission_content.items():
            query += f'&content.{key}={value}'
        return query
    
    def _match_submission_content(self, content):
        if not self.submission_content:
            return True
        for name, value in self.submission_content.items():

            paper_value = content.get(name)
            if isinstance(paper_value, dict):
                paper_value = paper_value.get('value')

            if paper_value != value:
                return False
        return True

    def _get_submissions(self, details=None):

        submissions = self.venue.get_submissions(sort='number:asc', details=details)
        filtered_submissions = [s for s in submissions if self._match_submission_content(s.content)]
        return filtered_submissions
    
    def _get_edge_invitation_id(self, edge_name):
        return self.venue.get_invitation_id(edge_name, prefix=self.match_group.id)

    def _get_edge_readers(self, invitation, tail, head=None, number=None):
        final_readers = []
        for reader in invitation.edit['readers']:
            if '$' not in reader:
                final_readers.append(reader)
            elif '${{2/head}/number}' in reader:
                final_readers.append(reader.replace('${{2/head}/number}', str(number)))
            elif '${2/tail}' in reader:
                final_readers.append(tail)
            elif '${2/head}' in reader:
                final_readers.append(head)
        return final_readers

    def _create_edge_invitation(self, edge_id, any_tail=False, default_label=None):

        if self.venue.is_template_related_workflow() and (edge_id.endswith('Affinity_Score') or edge_id.endswith('Conflict') or edge_id.endswith('/Assignment')):
            return self.client.get_invitation(edge_id)

        venue = self.venue
        venue_id = venue.venue_id
        
        is_assignment_invitation=edge_id.endswith('Assignment') or edge_id.endswith('Aggregate_Score')
        paper_number = '${{2/head}/number}'
        if edge_id in [venue.get_custom_max_papers_id(self.match_group.id), venue.get_constraint_label_id(self.match_group.id)]:
            paper_number = None

        assignment_or_proposed = edge_id.endswith('Assignment')

        edge_invitees = [venue_id, venue.support_user]
        edge_readers = [venue_id]
        invitation_readers = [venue_id]
        edge_writers = [venue_id]
        edge_signatures = [venue_id, venue.get_program_chairs_id()]
        edge_nonreaders = []

        if edge_id.endswith('Affinity_Score'):
            edge_nonreaders = [venue.get_authors_id(number=paper_number)]

        if self.is_reviewer:
            if venue.use_senior_area_chairs:
                edge_readers.append(venue.get_senior_area_chairs_id(number=paper_number))
                invitation_readers.append(self.senior_area_chairs_id)
            if venue.use_area_chairs:
                edge_readers.append(venue.get_area_chairs_id(number=paper_number))
                invitation_readers.append(self.area_chairs_id)

            if is_assignment_invitation:
                if venue.use_senior_area_chairs:
                    edge_invitees.append(self.senior_area_chairs_id)
                    edge_writers.append(venue.get_senior_area_chairs_id(number=paper_number))
                    edge_signatures.append(venue.get_senior_area_chairs_id(number='${{3/head}/number}'))
                if venue.use_area_chairs:
                    edge_invitees.append(self.area_chairs_id)
                    edge_writers.append(venue.get_area_chairs_id(number=paper_number))
                    edge_signatures.append(venue.get_area_chairs_id(number='${{3/head}/number}', anon=True))

                edge_nonreaders = [venue.get_authors_id(number=paper_number)]

        if self.is_area_chair:
            if venue.use_senior_area_chairs:
                edge_readers.append(venue.get_senior_area_chairs_id(number=paper_number))
                invitation_readers.append(self.senior_area_chairs_id)

            if is_assignment_invitation:
                invitation_readers.append(self.area_chairs_id)
                if self.venue.use_senior_area_chairs:
                    edge_invitees.append(self.senior_area_chairs_id)
                    edge_writers.append(venue.get_senior_area_chairs_id(number=paper_number))
                    edge_signatures.append(venue.get_senior_area_chairs_id(number='${{3/head}/number}'))

                edge_nonreaders = [venue.get_authors_id(number=paper_number)]

        if self.is_ethics_reviewer:
            if venue.use_ethics_chairs:
                edge_readers.append(venue.get_ethics_chairs_id())
                invitation_readers.append(venue.get_ethics_chairs_id())

            if is_assignment_invitation:
                if venue.use_ethics_chairs:
                    edge_invitees.append(venue.get_ethics_chairs_id())
                    edge_writers.append(venue.get_ethics_chairs_id())
                    edge_signatures.append(venue.get_ethics_chairs_id())

                edge_nonreaders = [venue.get_authors_id(number=paper_number)]

        #append tail to readers
        edge_readers.append('${2/tail}')

        edge_head = {
            'param': {
                'type': 'note',
                'withInvitation': venue.get_submission_id()
            }
        }

        edge_tail = {
            'param': {
                'type': 'profile',
                'options': {
                    'group': self.match_group.id
                }
            }
        }

        edge_weight = {
            'param': {
                'minimum': -1
            }
        }
        edge_label = {
            'param': {
                'regex': '.*',
                'optional': True,
                'deletable': True
            }
        }

        if assignment_or_proposed:
            edge_head = {
                'param': {
                    'type': 'note',
                    'withVenueid': venue.get_submission_venue_id()
                }
            }
            edge_nonreaders = [venue.get_authors_id(number=paper_number)]

        if self.submission_content:
            edge_head['param']['withContent'] = self.submission_content

        if venue.get_custom_max_papers_id(self.match_group.id) == edge_id:

            edge_head = {
                'param': {
                    'type': 'group',
                    'const': self.match_group.id
                }
            }

            edge_weight = {
                'param': {
                    'enum': list(range(0, 101)),
                }
            }
            edge_label = None

        if venue.get_custom_user_demands_id(self.match_group.id) == edge_id:
            edge_tail = {
                'param': {
                    'type': 'group',
                    'const': self.match_group.id
                }
            }

            edge_label = None            

        if venue.get_constraint_label_id(self.match_group.id) == edge_id:
            edge_head = {
                'param': {
                    'type': 'group',
                    'const': self.match_group.id
                }
            }

            edge_weight = {
                'param': {
                    'minimum': -1,
                    'optional': True
                }
            }
            edge_label = {
                "param": {
                    "regex": ".*",
                }                
            }            

        if self.alternate_matching_group:
            edge_head = {
                'param': {
                    'type': 'profile',
                    'inGroup': self.alternate_matching_group
                }
            }

            edge_readers.append('${2/head}')
            edge_nonreaders = []

        if any_tail:
            edge_tail = {
                'param': {
                    'type': 'profile',
                    'regex': '~.*|.+@.+'
                }
            }

        if default_label and edge_label:
            edge_label['param']['default'] = default_label

        invitation = Invitation(
            id = edge_id,
            invitees = edge_invitees,
            readers = invitation_readers,
            writers = [venue_id],
            signatures = [venue_id],
            responseArchiveDate = venue.get_edges_archive_date(),
            edge = {
                'id': {
                    'param': {
                        'withInvitation': edge_id,
                        'optional': True
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'readers':  edge_readers,
                'nonreaders': edge_nonreaders,
                'writers': edge_writers,
                'signatures': {
                    'param': { 
                        'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in edge_signatures], 
                        'default': [venue.get_program_chairs_id()]
                    }
                },
                'head': edge_head,
                'tail': edge_tail,
                'weight': edge_weight
            }
        )
        if edge_label:
            invitation.edge['label'] = edge_label

        invitation = self.venue.invitation_builder.save_invitation(invitation, replacement=True)
        return invitation

    def _build_conflicts(self, submissions, get_profile_info, compute_conflicts_n_years):
        if self.alternate_matching_group:
            return
        return self._build_note_conflicts(submissions, get_profile_info, compute_conflicts_n_years)

    def _build_note_conflicts(self, submissions, get_profile_info, compute_conflicts_n_years):
        invitation = self._create_edge_invitation(self.venue.get_conflict_score_id(self.match_group.id))
        invitation_id = invitation.id
        print(invitation_id)

        info_function = tools.info_function_builder(get_profile_info)
        info_by_id_or_email = tools.get_profiles_info(self.client, self.match_group.members + [authorid for submission in submissions for authorid in submission.authorids], get_profile_info, compute_conflicts_n_years)

        user_profiles_info = list({ info_by_id_or_email[member]['id']: info_by_id_or_email[member] for member in self.match_group.members if member in info_by_id_or_email }.values())
        print(f'Computing conflicts of {len(submissions)} submissions with {len(user_profiles_info)} committee members')

        ## for AC conflicts, check SAC conflicts too
        sac_user_info_by_id = {}
        if self.is_area_chair:
            sacs_by_ac =  { g['id']['head']: [v['tail'] for v in g['values']] for g in self.client.get_grouped_edges(invitation=self.venue.get_assignment_id(self.senior_area_chairs_id, deployed=True), groupby='head', select=None, domain=self.venue.venue_id) }
            if sacs_by_ac:
                print('Getting the conflict info of the senior area chairs')
                sac_user_profiles =openreview.tools.get_profiles(self.client, self.client.get_group(self.senior_area_chairs_id).members, with_publications=True, with_relations=True, publications_select=None if self.sac_profile_info else tools.CONFLICT_PUBLICATION_FIELDS)
                if self.sac_profile_info:
                    info_funcion = tools.info_function_builder(self.sac_profile_info)
                    sac_user_info_by_id = { p.id: info_funcion(p, self.sac_n_years, self.venue.get_submission_venue_id()) for p in sac_user_profiles }
                else:
                    sac_user_info_by_id = { p.id: info_function(p, compute_conflicts_n_years) for p in sac_user_profiles }

            pcs_by_sac = { g['id']['head']: g['values'][0]['tail'] for g in self.client.get_grouped_edges(invitation=self.venue.get_assignment_id(self.venue.get_program_chairs_id(), deployed=True), groupby='head', select=None, domain=self.venue.venue_id) }
            if pcs_by_sac:
                print('Getting the conflict info of the program chairs')
                pc_user_profiles =openreview.tools.get_profiles(self.client, self.client.get_group(self.venue.get_program_chairs_id()).members, with_publications=True, with_relations=True, publications_select=tools.CONFLICT_PUBLICATION_FIELDS)
                pc_user_info_by_id = { p.id: info_function(p, compute_conflicts_n_years) for p in pc_user_profiles }

        heads = array('I')
        tails = array('I')

        for submission_index, submission in enumerate(tools.progress_bar(submissions, total=len(submissions), desc='_build_conflicts')):
            # Get author profiles
            authorids = submission.authorids

            # Extract domains from each authorprofile
            author_ids = set()
            author_domains = set()
            author_relations = set()
            author_publications = set()
            for authorid in authorids:
                author_info = info_by_id_or_email.get(authorid)
                if author_info:
                    author_ids.add(author_info['id'])
                    author_domains.update(author_info['domains'])
                    author_relations.update(author_info['relations'])
                    author_publications.update(author_info['publications'])
                else:
                    print(f'Profile not found: {authorid}')

            # Compute conflicts for each user and all the paper authors
            for user_index, user_info in enumerate(user_profiles_info):
                conflicts = set()
                conflicts.update(author_ids.intersection(set([user_info['id']])))
                conflicts.update(author_domains.intersection(user_info['domains']))
                conflicts.update(author_relations.intersection([user_info['id']]))
                conflicts.update(author_ids.intersection(user_info['relations']))
                conflicts.update(author_publications.intersection(user_info['publications']))

                ## Transfer SAC conflicts
                if len(conflicts) == 0 and self.is_area_chair:
                    assigned_sacs = sacs_by_ac.get(user_info['id'], [])
                    for sac in assigned_sacs:
                        sac_info = sac_user_info_by_id.get(sac)
                        if sac_info:
                            conflicts.update(author_ids.intersection(set([sac_info['id']])))
                            conflicts.update(author_domains.intersection(sac_info['domains']))
                            conflicts.update(author_relations.intersection([sac_info['id']]))
                            conflicts.update(author_ids.intersection(sac_info['relations']))
                            conflicts.update(author_publications.intersection(sac_info['publications']))

                ## Transfer PC conflicts
                if len(conflicts) == 0 and self.is_area_chair and pcs_by_sac:
                    assigned_pcs = [pcs_by_sac.get(sac) for sac in assigned_sacs]
                    for pc in assigned_pcs:
                        pc_info = pc_user_info_by_id.get(pc)
                        if pc_info:
                            conflicts.update(author_ids.intersection(set([pc_info['id']])))                            
                            conflicts.update(author_domains.intersection(pc_info['domains']))
                            conflicts.update(author_relations.intersection([pc_info['id']]))
                            conflicts.update(author_ids.intersection(pc_info['relations']))
                            conflicts.update(author_publications.intersection(pc_info['publications']))

                if conflicts:
                    heads.append(submission_index)
                    tails.append(user_index)

        print(f'Found {len(heads)} conflicts, deleting the previous conflicts')
        ## Delete previous conflicts
        self.client.delete_edges(invitation_id)

        print(f'Posting {len(heads)} conflict edges')
        openreview.tools.post_bulk_edges_from_iterator(client=self.client, edges=self._iter_conflict_edges(invitation, submissions, user_profiles_info, heads, tails), total=len(heads))

        return invitation

    def _iter_conflict_edges(self, invitation, submissions, user_profiles_info, heads, tails):
        for submission_index, user_index in zip(heads, tails):
            submission = submissions[submission_index]
            user_id = user_profiles_info[user_index]['id']
            yield Edge(
                invitation=invitation.id,
                head=submission.id,
                tail=user_id,
                weight=-1,
                label='Conflict',
                readers=self._get_edge_readers(
                    invitation=invitation,
                    tail=user_id,
                    number=submission.number
                ),
                writers=[self.venue.id],
                signatures=[self.venue.id]
            )

    def _build_custom_max_papers(self, user_profiles):
        invitation=self._create_edge_invitation(self.venue.get_custom_max_papers_id(self.match_group.id))
        invitation_id = invitation.id
        current_custom_max_edges={ e['id']['tail']: Edge.from_json(e['values'][0]) for e in self.client.get_grouped_edges(invitation=invitation_id, groupby='tail', select=None, domain=self.venue.venue_id)}

        reduced_loads = {}
        reduced_load_notes = self.client.get_all_notes(invitation=self.venue.get_recruitment_id(self.match_group.id), sort='tcdate:asc', domain=self.venue.venue_id)
        for note in tqdm(reduced_load_notes, desc='getting reduced load notes'):
            if 'reduced_load' in note.content:
                reduced_loads[note.content.get('user', {}).get('value', note.signatures[0])] = note.content['reduced_load']['value']

        print ('Reduced loads received: ', len(reduced_loads))

        ## Responses to an email invitation are keyed by that email, the venue can not read the profile emails
        reduced_load_by_profile_id = {}
        reduced_load_by_email = { user.lower(): load for user, load in reduced_loads.items() if '@' in user }
        for email, profile in openreview.tools.get_profiles(self.client, list(reduced_load_by_email), as_dict=True).items():
            reduced_load_by_profile_id.setdefault(profile.id, reduced_load_by_email[email])

        edges = []
        for user_profile in tqdm(user_profiles):

            custom_load = reduced_load_by_profile_id.get(user_profile.id)
            ## user_profile.id is an email when the member has no profile
            ids = [user_profile.id] + [ n['username'] for n in user_profile.content['names'] if 'username' in n]
            for i in ids:
                if not custom_load and (i in reduced_loads):
                    custom_load = reduced_loads[i]

            if custom_load:
                current_edge = current_custom_max_edges.get(user_profile.id)
                review_capacity = int(custom_load)

                if current_edge:
                    ## Update edge if the new capacity is lower
                    if current_edge.weight > review_capacity:
                        print(f'Update edge for {user_profile.id}')
                        current_edge.weight=review_capacity
                        self.client.post_edge(current_edge)

                else:
                    edge = Edge(
                        head=self.match_group.id,
                        tail=user_profile.id,
                        invitation=invitation_id,
                        readers=self._get_edge_readers(
                            invitation=invitation, tail=user_profile.id
                        ),
                        writers=[self.venue.id],
                        signatures=[self.venue.id],
                        weight=review_capacity
                    )
                    edges.append(edge)


        openreview.tools.post_bulk_edges(client=self.client, edges=edges)

        return invitation

    def _build_scores_from_file(self, score_invitation_id, score_file, submissions):
        scores = self._read_score_file(score_file)
        if self.alternate_matching_group:
            return self._build_profile_scores(score_invitation_id, scores=scores)
        return self._build_note_scores(score_invitation_id, scores, submissions)

    def _read_score_file(self, score_file):
        with open(score_file) as file_handle:
            yield from csv.reader(file_handle)

    def _build_scores_from_stream(self, score_invitation_id, scores_stream, submissions):
        scores = [input_line.split(',') for input_line in scores_stream.decode().strip().split('\n')]
        if self.alternate_matching_group:
            return self._build_profile_scores(score_invitation_id, scores=scores)
        return self._build_note_scores(score_invitation_id, scores, submissions)

    def _load_scores(self, scores, submissions_per_id=None):
        head_indexes = {}
        tail_indexes = {}
        heads = array('I')
        tails = array('I')
        weights = array('d')
        deleted_papers = set()
        for row in scores:
            if not row:
                continue
            if submissions_per_id is not None and not submissions_per_id.get(row[0]):
                deleted_papers.add(row[0])
                continue
            weight = max(round(float(row[2]), 4), 0)
            heads.append(head_indexes.setdefault(row[0], len(head_indexes)))
            tails.append(tail_indexes.setdefault(row[1], len(tail_indexes)))
            weights.append(weight)
        return list(head_indexes), list(tail_indexes), heads, tails, weights, deleted_papers

    def _build_profile_scores(self, score_invitation_id, scores):

        head_ids, tail_ids, heads, tails, weights, _ = self._load_scores(scores)

        invitation = self._create_edge_invitation(score_invitation_id)

        self.client.delete_edges(invitation.id)

        openreview.tools.post_bulk_edges_from_iterator(client=self.client, edges=self._iter_profile_score_edges(invitation, head_ids, tail_ids, heads, tails, weights))

        return invitation

    def _iter_profile_score_edges(self, invitation, head_ids, tail_ids, heads, tails, weights):
        for head_index, tail_index, weight in zip(heads, tails, weights):
            head = head_ids[head_index]
            tail = tail_ids[tail_index]
            yield Edge(
                invitation=invitation.id,
                head=head,
                tail=tail,
                weight=weight,
                readers=self._get_edge_readers(
                    invitation=invitation,
                    tail=tail,
                    head=head,
                ),
                writers=[self.venue.id],
                signatures=[self.venue.id]
            )

    def _build_note_scores(self, score_invitation_id, scores, submissions):

        submissions_per_id = {note.id: note.number for note in submissions}

        head_ids, tail_ids, heads, tails, weights, deleted_papers = self._load_scores(scores, submissions_per_id)

        print('deleted papers', deleted_papers)

        invitation = self._create_edge_invitation(score_invitation_id)

        self.client.delete_edges(invitation.id)

        openreview.tools.post_bulk_edges_from_iterator(client=self.client, edges=self._iter_note_score_edges(invitation, submissions_per_id, head_ids, tail_ids, heads, tails, weights))

        return invitation

    def _iter_note_score_edges(self, invitation, submissions_per_id, head_ids, tail_ids, heads, tails, weights):
        for head_index, tail_index, weight in zip(heads, tails, weights):
            paper_note_id = head_ids[head_index]
            profile_id = tail_ids[tail_index]
            yield openreview.Edge(
                invitation=invitation.id,
                head=paper_note_id,
                tail=profile_id,
                weight=weight,
                readers=self._get_edge_readers(
                    invitation=invitation,
                    tail=profile_id,
                    number=submissions_per_id[paper_note_id]),
                writers=[self.venue.id],
                signatures=[self.venue.id]
            )

    def _compute_scores(self, score_invitation_id, submissions, model='specter2+scincl', percentile_selection=None):

        venue = self.venue
        client = self.client
        matching_status = {
            'no_profiles': [],
            'no_publications': []
        }

        try:
            job_id = client.request_expertise(
                name=venue.get_short_name(),
                group_id=self.match_group.id,
                venue_id=venue.get_submission_venue_id(),
                submission_content=self.submission_content,
                alternate_match_group=self.alternate_matching_group,
                expertise_selection_id=venue.get_expertise_selection_id(self.match_group.id),
                alternate_expertise_selection_id=venue.get_expertise_selection_id(self.alternate_matching_group),
                model=model,
                percentile_selection=percentile_selection
            )
            status = ''
            call_count = 0
            while 'Completed' not in status and 'Error' not in status:
                if call_count == 1440: ## one day to wait the completion or trigger a timeout
                    break
                time.sleep(60)
                status_response = client.get_expertise_status(job_id['jobId'])
                status = status_response.get('status')
                desc = status_response.get('description')
                call_count += 1
            if 'Completed' in status:
                result = client.get_expertise_results(job_id['jobId'], format='csv')

                # CSV columns: entityA, entityB, score; downstream builders expect [entityB, entityA, score]
                scores = ([row['entityB'], row['entityA'], row['score']] for row in result)

                metadata = client.get_expertise_metadata(job_id['jobId'])
                matching_status['no_profiles'] = metadata.get('no_profile', [])
                matching_status['no_publications'] = metadata.get('no_publications', [])

                if self.alternate_matching_group:
                    return self._build_profile_scores(score_invitation_id, scores=scores), matching_status

                return self._build_note_scores(score_invitation_id, scores, submissions), matching_status
            if 'Error' in status:
                raise openreview.OpenReviewException('There was an error computing scores, description: ' + desc)
            if call_count == 1440:
                raise openreview.OpenReviewException('Time out computing scores, description: ' + desc)
        except openreview.OpenReviewException as e:
            raise openreview.OpenReviewException('There was an error connecting with the expertise API: ' + str(e))

    def _upload_scores_from_job(self, job_id, score_invitation_id, submissions):
        client = self.client
        matching_status = {
            'no_profiles': [],
            'no_publications': []
        }

        result = client.get_expertise_results(job_id, wait_for_complete=True, format='csv')
        # CSV columns: entityA, entityB, score; downstream builders expect [entityB, entityA, score]
        scores = ([row['entityB'], row['entityA'], row['score']] for row in result)

        metadata = client.get_expertise_metadata(job_id)
        matching_status['no_profiles'] = metadata.get('no_profile', [])
        matching_status['no_publications'] = metadata.get('no_publications', [])

        if self.alternate_matching_group:
            return self._build_profile_scores(score_invitation_id, scores=scores), matching_status

        return self._build_note_scores(score_invitation_id, scores, submissions), matching_status

    def _build_config_invitation(self, scores_specification):
        venue = self.venue

        default_paper_invitation = self.alternate_matching_group if self.alternate_matching_group else (f'{venue.get_submission_id()}&content.venueid={venue.get_submission_venue_id()}' + self._get_submission_content_query())
        if self.match_group.id == venue.get_ethics_reviewers_id():
            default_paper_invitation = f'{venue.get_submission_id()}&content.venueid={venue.get_submission_venue_id()}' + self._get_submission_content_query() + '&content.flagged_for_ethics_review=true'

        config_inv = Invitation(
            id = '{}/-/{}'.format(self.match_group.id, 'Assignment_Configuration'),
            invitees = [venue.id, venue.support_user],
            signatures = [venue.id],
            readers = [venue.id],
            writers = [venue.id],
            content = {
                'committee_name': {
                    'value': self.match_group_name
                }
            },
            edit = {
                'signatures': [venue.id],
                'readers': [venue.id],
                'writers': [venue.id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': '{}/-/{}'.format(self.match_group.id, 'Assignment_Configuration'),
                            'optional': True
                        }
                    },
                    'ddate': {
                        # 'type': 'date',
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'signatures': [venue.id],
                    'readers': [venue.id],
                    'writers': [venue.id],
                    'content': {
                        'title': {
                            'order': 1,
                            'description': 'Title of the configuration.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '^[^,;:]{1,250}$',
                                    'mismatchError': 'must be 250 characters or less and not contain the following characters: ; : or ,'
                                }
                            }
                        },
                        'user_demand': {
                            'order': 2,
                            'description': 'Number of users that can review a paper',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '[0-9]+'
                                }
                            }
                        },
                        'max_papers': {
                            'order': 3,
                            'description': 'Max number of reviews a user has to do',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '[0-9]+'
                                }
                            }
                        },
                        'min_papers': {
                            'order': 4,
                            'description': 'Min number of reviews a user should do',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '[0-9]+'
                                }
                            }
                        },
                        'alternates': {
                            'order': 5,
                            'description': 'The number of alternate reviewers to save (per-paper)',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '[0-9]+'
                                }
                            }
                        },
                        'paper_invitation': {
                            'order': 6,
                            'description': 'Invitation to get the paper metadata or Group id to get the users to be matched',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': self.alternate_matching_group if self.alternate_matching_group else venue.get_submission_id() + '.*',
                                    'default': default_paper_invitation
                                }
                            }
                        },
                        'match_group': {
                            'order': 7,
                            'description': 'Group id containing users to be matched',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '{}/.*'.format(venue.id),
                                    'default': self.match_group.id,
                                }
                            }
                        },
                        'scores_specification': {
                            'order': 8,
                            'description': 'Manually entered JSON score specification',
                            'value': {
                                'param': {
                                    'type': 'json',
                                    'default': scores_specification,
                                    'optional': True
                                }
                            }
                        },
                        'aggregate_score_invitation': {
                            'order': 9,
                            'description': 'Invitation to store aggregated scores',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '{}/.*'.format(venue.id),
                                    'default': self._get_edge_invitation_id('Aggregate_Score'),
                                    'hidden': True
                                }
                            }
                        },
                        'conflicts_invitation': {
                            'order': 10,
                            'description': 'Invitation to store conflict scores',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '{}/.*'.format(venue.id),
                                    'default': venue.get_conflict_score_id(self.match_group.id),
                                }
                            }
                        },
                        'assignment_invitation': {
                            'order': 11,
                            'description': 'Invitation to store paper user assignments',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'const': venue.get_assignment_id(self.match_group.id),
                                    'hidden': True
                                }
                            }
                        },
                        'deployed_assignment_invitation': {
                            'order': 12,
                            'description': 'Invitation to store deployed paper user assignments',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'const': venue.get_assignment_id(self.match_group.id, deployed=True),
                                    'hidden': True
                                }
                            }
                        },
                        'invite_assignment_invitation': {
                            'order': 13,
                            'description': 'Invitation used to invite external or emergency reviewers',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'const': venue.get_assignment_id(self.match_group.id, invite=True),
                                    'hidden': True
                                }
                            }
                        },
                        'custom_user_demand_invitation': {
                            'order': 14,
                            'description': 'Invitation to store custom number of users required by papers',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '{}/.*/-/Custom_User_Demands$'.format(venue.id),
                                    'default': '{}/-/Custom_User_Demands'.format(self.match_group.id),
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'custom_max_papers_invitation': {
                            'order': 15,
                            'description': 'Invitation to store custom max number of papers that can be assigned to reviewers',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex':  '{}/.*/-/Custom_Max_Papers$'.format(venue.id),
                                    'default': venue.get_custom_max_papers_id(self.match_group.id),
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'config_invitation': {
                            'order': 16,
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'const':  self._get_edge_invitation_id('Assignment_Configuration'),
                                    'hidden': True
                                }
                            }
                        },
                        'solver': {
                            'order': 17,
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum': ['MinMax', 'FairFlow', 'Randomized', 'FairSequence', 'PerturbedMaximization'],
                                    'input': 'radio'
                                }
                            }
                        },
                        'status': {
                            'order': 18,
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum': [
                                        'Initialized',
                                        'Running',
                                        'Error',
                                        'No Solution',
                                        'Complete',
                                        'Deploying',
                                        'Deployed',
                                        'Deployment Error',
                                        'Undeploying',
                                        'Undeployment Error',
                                        'Queued',
                                        'Cancelled'
                                    ],
                                    'input': 'select',
                                    'default': 'Initialized'
                                }
                            }
                        },
                        'error_message': {
                            'order': 19,
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex':  '.*',
                                    'optional': True,
                                    'deletable': True,
                                    'hidden': True
                                }
                            }
                        },
                        'allow_zero_score_assignments': {
                            'order': 20,
                            'description': 'Select "No" only if you do not want to allow assignments with 0 scores. Note that if there are any users without publications, you need to select "Yes" in order to run a paper matching.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum':  ['Yes', 'No'],
                                    'input': 'radio',
                                    'optional': True,
                                    'deletable': True,
                                    'default': 'Yes'
                                }
                            }
                        },
                        'randomized_probability_limits': {
                            'order': 21,
                            'description': 'Enter the probability limits if the selected solver is Randomized',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex':  r'[-+]?[0-9]*\.?[0-9]*',
                                    'optional': True,
                                    'deletable': True,
                                    'default': '1'
                                }
                            }
                        },
                        'randomized_fraction_of_opt': {
                            'order': 22,
                            'description': 'result of randomized assignment',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex':  r'[-+]?[0-9]*\.?[0-9]*',
                                    'optional': True,
                                    'deletable': True,
                                    'default': '',
                                    'hidden': True
                                }
                            }
                        }, 
                        'perturbedmaximization_perturbation':  {
                            'order': 23,
                            'description': 'A single float representing the perturbation factor for the Perturbed Maximization Solver. The value should be between 0 and 1, increasing the value will trade assignment quality for randomization.',
                            'value': {
                                'param': {
                                    'type': 'float',
                                    'range': [0, 1],
                                    'optional': True,
                                    'deletable': True,
                                    'default': '1'
                                }
                            }
                        }, 
                        'perturbedmaximization_bad_match_thresholds':  {
                            'order': 24,
                            'description': 'A list of floats, representing the thresholds in affinity score for categorizing a paper-reviewer match, used by the Perturbed Maximization Solver.',
                            'value': {
                                'param': {
                                    'type': 'float[]',
                                    'optional': True,
                                    'deletable': True,
                                    'default': [0.1, 0.3, 0.5]
                                }
                            }
                        }
                    }
                }
            }
        )

        if venue.allow_gurobi_solver:
            config_inv.edit['note']['content']['solver']['value']['param']['enum'].append('FairIR')
            config_inv.edit['note']['content']["constraints_specification"] = {
                "order": 8,
                "description": "Manually entered JSON constraints specification",
                "value": {
                "param": {
                    "type": "json",
                    "optional": True
                }
                }
            }

        if venue.is_template_related_workflow():
            config_inv.process = venue.invitation_builder.get_process_content('../workflows/process/assignment_configuration_process.py')

        invitation = venue.invitation_builder.save_invitation(config_inv)

    def setup(self, compute_affinity_scores=False, compute_conflicts=False, compute_conflicts_n_years=None):

        venue = self.venue
        client = self.client

        matching_status = {
            'no_profiles': [],
            'no_publications': []
        }

        # The reviewers are all emails so convert to tilde ids
        self.match_group = openreview.tools.replace_members_with_ids(client, self.match_group)
        matching_status['no_profiles'] = [member for member in self.match_group.members if '~' not in member]
        if matching_status['no_profiles']:
            print(
                'WARNING: not all reviewers have been converted to profile IDs.',
                'Members without profiles will not have metadata created.')

        user_profiles = openreview.tools.get_profiles(client, self.match_group.members)

        submissions = self._get_submissions()

        if not venue.is_template_related_workflow():
            if not self.match_group.members:
                raise openreview.OpenReviewException(f'The match group is empty: {self.match_group.id}')
            if self.alternate_matching_group:
                other_matching_group = self.client.get_group(self.alternate_matching_group)
                other_matching_group = openreview.tools.replace_members_with_ids(client, other_matching_group)
                if not other_matching_group.members:
                    raise openreview.OpenReviewException(f'The alternate match group is empty: {self.alternate_matching_group}')
            elif not submissions:
                raise openreview.OpenReviewException('Submissions not found.')

        type_affinity_scores = type(compute_affinity_scores)

        if type_affinity_scores == dict:
            if compute_affinity_scores.get('model'):
                invitation, matching_status = self._compute_scores(
                    venue.get_affinity_score_id(self.match_group.id),
                    submissions,
                    compute_affinity_scores.get('model', 'specter2+scincl'),
                    compute_affinity_scores.get('percentile_selection', None)
                )
            if compute_affinity_scores.get('job_id'):
                invitation, matching_status = self._upload_scores_from_job(
                    compute_affinity_scores.get('job_id'),
                    venue.get_affinity_score_id(self.match_group.id),
                    submissions
                )

        if type_affinity_scores == str:
            if compute_affinity_scores in ['specter+mfr', 'specter2', 'scincl', 'specter2+scincl']:
                invitation, matching_status = self._compute_scores(
                    venue.get_affinity_score_id(self.match_group.id),
                    submissions,
                    compute_affinity_scores
                )
            else:
                self._build_scores_from_file(
                    venue.get_affinity_score_id(self.match_group.id),
                    compute_affinity_scores,
                    submissions
                )

        if type_affinity_scores == bytes:
            self._build_scores_from_stream(
                venue.get_affinity_score_id(self.match_group.id),
                compute_affinity_scores,
                submissions
            )

        if compute_affinity_scores == True:
            invitation, matching_status = self._compute_scores(
                venue.get_affinity_score_id(self.match_group.id),
                submissions
            )

        if compute_conflicts:
            func_to_get_profile = openreview.tools.get_neurips_profile_info if compute_conflicts == 'NeurIPS' else openreview.tools.get_comprehensive_profile_info if compute_conflicts == 'Comprehensive' else openreview.tools.get_profile_info
            self._build_conflicts(submissions, func_to_get_profile, compute_conflicts_n_years)

        if venue.automatic_reviewer_assignment:
            invitation = self._create_edge_invitation(venue.get_assignment_id(self.match_group.id))
            
            if not self.alternate_matching_group:
                with open(os.path.join(os.path.dirname(__file__), 'process/proposed_assignment_pre_process.js')) as f:
                    content = f.read()
                    invitation.content = { 
                        'committee_name': { 'value': self.match_group_name },
                        'committee_role': { 'value':  venue.get_standard_committee_role(committee_id=self.match_group.id) }
                    }
                    invitation.preprocess = content
                    venue.invitation_builder.save_invitation(invitation)

            self._create_edge_invitation(self._get_edge_invitation_id('Aggregate_Score'))
            score_spec = {}

            invitation = openreview.tools.get_invitation(self.client, venue.get_affinity_score_id(self.match_group.id))
            if invitation:
                score_spec[invitation.id] = {
                    'weight': 1,
                    'default': 0
                }

            invitation = openreview.tools.get_invitation(self.client, venue.get_bid_id(self.match_group.id))
            if invitation:
                if not venue.bid_stages:
                    venue.bid_stages = [openreview.stages.BidStage(committee_id=self.match_group.id)]
                score_spec[invitation.id] = venue.bid_stages[0].default_scores_spec

            invitation = openreview.tools.get_invitation(self.client, venue.get_recommendation_id(self.match_group.id))
            if invitation:
                score_spec[invitation.id] = {
                    'weight': 1,
                    'default': 0
                }

            if venue.allow_gurobi_solver:
                self._create_edge_invitation(self.venue.get_constraint_label_id(self.match_group.id))

            self._build_config_invitation(score_spec)
        else:
            venue.invitation_builder.set_assignment_invitation(self.match_group.id, self.submission_content)

        self._build_custom_max_papers(user_profiles)
        self._create_edge_invitation(self.venue.get_custom_user_demands_id(self.match_group.id))
        self.venue.update_conflict_policies(self.match_group.id, compute_conflicts, compute_conflicts_n_years)

        return matching_status

    def setup_invite_assignment(self, hash_seed, assignment_title=None, due_date=None, invitation_labels={}, invited_committee_name='External_Reviewers', email_template=None, proposed=False):
        venue = self.venue

        invite_label=invitation_labels.get('Invite', 'Invitation Sent')
        invited_label=invitation_labels.get('Invited', 'Invitation Sent')
        accepted_label=invitation_labels.get('Accepted', 'Accepted')
        declined_label=invitation_labels.get('Declined', 'Declined')

        recruitment_invitation_id=venue.get_invitation_id('Proposed_Assignment_Recruitment' if assignment_title else 'Assignment_Recruitment', prefix=self.match_group.id)
        invitation=self._create_edge_invitation(venue.get_assignment_id(self.match_group.id, invite=True), any_tail=True, default_label=invite_label)

        invitation_content = {
            'match_group': { 'value':  self.match_group.id },
            'assignment_invitation_id': { 'value': venue.get_assignment_id(self.match_group.id) if assignment_title else venue.get_assignment_id(self.match_group.id, deployed=True)},
            'conflict_invitation_id': { 'value': venue.get_conflict_score_id(self.match_group.id) },
            'assignment_label': { 'value': assignment_title } if assignment_title else { 'delete': True },
            'invite_label': { 'value': invite_label },
            'invited_label': { 'value': invited_label },
            'accepted_label': { 'value': accepted_label },
            'declined_label': { 'value': declined_label },
            'recruitment_invitation_id': { 'value': recruitment_invitation_id },
            'committee_invited_id': { 'value': venue.get_committee_id(name=invited_committee_name + '/Invited') },
            'committee_role': { 'value':  venue.get_standard_committee_role(committee_id=self.match_group.id) },
            'paper_reviewer_invited_id': { 'value': venue.get_committee_id(name=invited_committee_name + '/Invited', number='{number}') if assignment_title else ''},
            'hash_seed': { 'value': hash_seed, 'readers': [ venue.venue_id ]},
            'email_template': { 'value': email_template if email_template else ''},
            'is_reviewer': { 'value': True if (self.match_group.id.split('/')[-1] in venue.reviewer_roles) else False },
            'is_ethics_reviewer': { 'value': True if self.match_group.id == venue.get_ethics_reviewers_id() else False }
        }

        # set invite assignment invitation
        pre_process_content = venue.invitation_builder.get_process_content('process/invite_assignment_pre_process.js')
        post_process_content = venue.invitation_builder.get_process_content('process/invite_assignment_post_process.py')

        invitation.preprocess = pre_process_content
        invitation.process = post_process_content
        invitation.content = invitation_content
        invitation.edit['label'] = {
            'param': {
                'enum': [
                    invited_label,
                    accepted_label,
                    declined_label + '.*',
                    'Pending Sign Up',
                    'Conflict Detected',
                    'Already Assigned'
                ],
                'optional': True,
                'deletable': True,
                'default': invited_label
            }
        }
        invitation.minReplies = 1
        invitation.maxReplies = 1
        invitation.signatures = [venue.id]
        invite_assignment_invitation=venue.invitation_builder.save_invitation(invitation, replacement=True)

        # set assignment recruitment invitation
        invitation = venue.invitation_builder.set_paper_recruitment_invitation(recruitment_invitation_id,
            self.match_group.id,
            invited_committee_name,
            hash_seed,
            assignment_title,
            due_date,
            invited_label=invited_label,
            accepted_label=accepted_label,
            declined_label=declined_label,
            proposed=proposed
        )

        #To-Do
        ## Only for reviewers, allow ACs and SACs to review the proposed assignments
        if self.is_reviewer and not proposed:
            venue.group_builder.set_external_reviewer_recruitment_groups(name=invited_committee_name, create_paper_groups=True if assignment_title else False)
            if assignment_title:
                invitation=self.client.get_invitation(venue.get_assignment_id(self.match_group.id))
                invitation.duedate=tools.datetime_millis(due_date)
                invitation.expdate=tools.datetime_millis(due_date + datetime.timedelta(minutes= 30)) if due_date else None
                venue.invitation_builder.save_invitation(invitation, replacement=True)
            #     invitation = self.conference.webfield_builder.set_reviewer_proposed_assignment_page(self.conference, invitation, assignment_title, invite_assignment_invitation)

        return invite_assignment_invitation

    def _get_committee_review_name(self):
        # the review written by this committee: only these reviews block changing its assignments, so
        # the official reviews of a flagged submission don't stop ethics reviewers from being assigned to it
        venue = self.venue

        if self.is_ethics_reviewer:
            return venue.ethics_review_stage.name if venue.ethics_review_stage else 'Ethics_Review'
        if self.is_area_chair:
            return venue.meta_review_stage.child_invitations_name if venue.meta_review_stage else 'Meta_Review'
        return venue.review_stage.child_invitations_name if venue.review_stage else 'Official_Review'

    def deploy_assignments(self, assignment_title, overwrite):

        venue = self.venue
        client = self.client

        review_name = self._get_committee_review_name()

        deployed_invitation = client.get_invitation(venue.get_assignment_id(self.match_group.id, deployed=True))
        paper_committee_name = deployed_invitation.content.get('submission_committee_name', {}).get('value')
        if not paper_committee_name:
            if self.is_senior_area_chair:
                paper_committee_name = venue.senior_area_chairs_name
            else:
                ## pair the role being deployed with its per-submission group by position
                paper_committee_name = venue.get_submission_committee_name(venue.get_committee_name(self.match_group.id))

        papers = self._get_submissions(details='directReplies')
        sac_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=venue.get_assignment_id(self.senior_area_chairs_id, deployed=True), domain=venue.id,
            groupby='head', select=None)} if not venue.sac_paper_assignments else {}
        reviews = []
        proposed_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=venue.get_assignment_id(self.match_group.id), domain=venue.id,
            label=assignment_title, groupby='head', select=None)}
        assignment_invitation_id = venue.get_assignment_id(self.match_group.id, deployed=True)
        ## the per-submission group is owned by paper_committee_name, which is the shared
        ## group when several roles are deployed into one
        submission_group_invitation_id = venue.get_invitation_id(f'{venue.submission_stage.name}_Group', prefix=venue.get_committee_id(paper_committee_name))
        existing_paper_committee_ids = { g.id for g in client.get_all_groups(prefix=venue.get_paper_group_prefix(), domain=venue.id) if g.id.endswith(f'/{paper_committee_name}') }
        current_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=assignment_invitation_id, groupby='head', select=None, domain=venue.id)}

        print('Check if there are reviews posted')
        if not self.is_senior_area_chair:
            print('get review notes')
            reviews = [(openreview.api.Note.from_json(reply), s) for s in papers for reply in s.details['directReplies'] if venue.get_invitation_id(name=review_name, number=s.number) in reply['invitations']]
            print(len(reviews))

        if overwrite:
            if reviews:
                raise openreview.OpenReviewException('Can not overwrite assignments when there are reviews posted.')
            ## Remove the members from the groups based on the current assignments
            for paper in tqdm(papers, total=len(papers)):
                if paper.id in current_assignment_edges:
                    paper_committee_id = venue.get_committee_id(name=paper_committee_name, number=paper.number)
                    current_edges=current_assignment_edges[paper.id]
                    for current_edge in current_edges:
                        client.remove_members_from_group(paper_committee_id, current_edge['tail'])
                else:
                    print('assignment not found', paper.id)
            ## Delete current assignment edges with a ddate in case we need to do rollback
            client.delete_edges(invitation=assignment_invitation_id, soft_delete=True)

        def process_paper_assignments(paper):
            paper_assignment_edges = []
            if paper.id in proposed_assignment_edges:
                paper_committee_id = venue.get_committee_id(name=paper_committee_name, number=paper.number)
                proposed_edges=proposed_assignment_edges[paper.id]
                assigned_users = []
                for proposed_edge in proposed_edges:
                    assigned_user = proposed_edge['tail']
                    if self.is_area_chair and sac_assignment_edges:
                        sac_assignments = sac_assignment_edges.get(assigned_user, [])
                        for sac_assignment in sac_assignments:
                            assigned_sac = sac_assignment['tail']
                            sac_group_id = venue.get_senior_area_chairs_id(number=paper.number)
                            client.post_group_edit(
                                invitation = venue.get_meta_invitation_id(),
                                readers = [venue.venue_id],
                                writers = [venue.venue_id],
                                signatures = [venue.venue_id],
                                group = openreview.api.Group(
                                    id = sac_group_id,
                                    members = [assigned_sac]
                                )
                            )
                    paper_assignment_edges.append(Edge(
                        invitation=assignment_invitation_id,
                        head=paper.id,
                        tail=assigned_user,
                        readers=proposed_edge['readers'],
                        nonreaders=proposed_edge.get('nonreaders'),
                        writers=proposed_edge['writers'],
                        signatures=proposed_edge['signatures'],
                        weight=proposed_edge.get('weight')
                    ))
                    assigned_users.append(assigned_user)
                if paper_committee_id not in existing_paper_committee_ids:
                    client.post_group_edit(
                        invitation=submission_group_invitation_id,
                        content={
                            'noteId': { 'value': paper.id },
                            'noteNumber': { 'value': paper.number }
                        },
                        group=openreview.api.Group()
                    )
                client.add_members_to_group(paper_committee_id, assigned_users)
                return paper_assignment_edges
            else:
                print('assignment not found', paper.id)
                return []

        assignment_edges = reduce(concat,tools.concurrent_requests(process_paper_assignments, papers))

        print('Posting assignment edges', len(assignment_edges))
        openreview.tools.post_bulk_edges(client=client, edges=assignment_edges)

        # Remove reviewers_proposed_assignment_title if deploying reviewer assignments
        if self.is_reviewer:
            self.client.post_group_edit(
                invitation = venue.get_meta_invitation_id(),
                signatures = [venue.venue_id],
                group = openreview.api.Group(
                    id = venue.venue_id,
                    content = {
                        'reviewers_proposed_assignment_title': { 'value': { 'delete': True } }
                    }
                )
            )

            if venue.use_area_chairs:
                # clear the title from the area chair role paired with this reviewer role
                area_chairs_id = venue.get_area_chairs_id()
                if self.match_group_name in venue.reviewer_roles:
                    role_index = venue.reviewer_roles.index(self.match_group_name)
                    if role_index < len(venue.area_chair_roles):
                        area_chairs_id = venue.get_committee_id(venue.area_chair_roles[role_index])
                self.client.post_group_edit(
                    invitation = venue.get_meta_invitation_id(),
                    signatures = [venue.venue_id],
                    group = openreview.api.Group(
                        id = area_chairs_id,
                        content = {
                            'reviewers_proposed_assignment_title': { 'value': { 'delete': True } }
                        }
                    )
                )

    def undeploy_sac_assignments(self, assignment_title):

        client = self.client
        venue = self.venue

        print('undeploy_sac_assignments')
        proposed_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=venue.get_assignment_id(self.match_group.id),
            label=assignment_title, groupby='head', select=None, domain=venue.id)}
        assignment_invitation_id = venue.get_assignment_id(self.match_group.id, deployed=True)
        current_assignment_edges =  { g['id']['head']: { v['tail']: v['id'] for v in g['values'] } for g in client.get_grouped_edges(invitation=assignment_invitation_id,
            groupby='head', select=None, domain=venue.id)}

        for head, sac_assignments in proposed_assignment_edges.items():
            for sac_assignment in sac_assignments:
                assignment_edge_id = current_assignment_edges.get(head, {}).get(sac_assignment['tail'])
                if assignment_edge_id:
                    client.delete_edges(id=assignment_edge_id, invitation=assignment_invitation_id, soft_delete=True)

    
    def deploy_sac_assignments(self, assignment_title, overwrite):

        client = self.client
        venue = self.venue

        print('deploy_sac_assignments', assignment_title)

        proposed_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=venue.get_assignment_id(self.match_group.id),
            label=assignment_title, groupby='head', select=None, domain=venue.id)}
        assignment_edges = []
        assignment_invitation_id = venue.get_assignment_id(self.match_group.id, deployed=True)

        for head, sac_assignments in proposed_assignment_edges.items():
            for sac_assignment in sac_assignments:
                assignment_edges.append(Edge(
                    invitation=assignment_invitation_id,
                    head=head,
                    tail=sac_assignment['tail'],
                    readers=sac_assignment['readers'],
                    nonreaders=sac_assignment.get('nonreaders'),
                    writers=sac_assignment['writers'],
                    signatures=sac_assignment['signatures'],
                    weight=sac_assignment.get('weight')
                ))

        print('Posting assignments edges', len(assignment_edges))
        openreview.tools.post_bulk_edges(client=client, edges=assignment_edges)

    def undeploy_assignments(self, assignment_title):

        venue = self.venue
        client = self.client

        review_name = self._get_committee_review_name()

        deployed_invitation = client.get_invitation(venue.get_assignment_id(self.match_group.id, deployed=True))
        paper_committee_name = deployed_invitation.content.get('submission_committee_name', {}).get('value')
        if not paper_committee_name:
            if self.is_senior_area_chair:
                paper_committee_name = venue.senior_area_chairs_name
            else:
                ## pair the role being deployed with its per-submission group by position
                paper_committee_name = venue.get_submission_committee_name(venue.get_committee_name(self.match_group.id))

        papers = self._get_submissions(details='directReplies')
        sac_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=venue.get_assignment_id(self.senior_area_chairs_id, deployed=True),
            groupby='head', select=None, domain=venue.id)} if not venue.sac_paper_assignments else {}
        reviews = []
        assignment_invitation_id = venue.get_assignment_id(self.match_group.id, deployed=True)
        current_assignment_edges =  { g['id']['head']: { v['tail']: v['id'] for v in g['values'] } for g in client.get_grouped_edges(invitation=assignment_invitation_id,
            groupby='head', select=None, domain=venue.id)}
        proposed_assignment_edges =  { g['id']['head']: g['values'] for g in client.get_grouped_edges(invitation=venue.get_assignment_id(self.match_group.id),
            label=assignment_title, groupby='head', select=None, domain=venue.id)}

        print('Check if there are reviews posted')
        if not self.is_senior_area_chair:
            reviews = [(openreview.api.Note.from_json(reply), s) for s in papers for reply in s.details['directReplies'] if venue.get_invitation_id(name=review_name, number=s.number) in reply['invitations']]
            if reviews:
                raise openreview.OpenReviewException('Can not delete assignments when there are reviews posted.')

        def process_paper_assignments(paper):
            if paper.id in proposed_assignment_edges:
                paper_committee_id = venue.get_committee_id(name=paper_committee_name, number=paper.number)
                proposed_edges=proposed_assignment_edges[paper.id]
                assigned_users = []
                for proposed_edge in proposed_edges:
                    assigned_user = proposed_edge['tail']
                    if self.is_area_chair and sac_assignment_edges:
                        sac_assignments = sac_assignment_edges.get(assigned_user, [])
                        for sac_assignment in sac_assignments:
                            assigned_sac = sac_assignment['tail']
                            sac_group_id = venue.get_senior_area_chairs_id(number=paper.number)
                            client.remove_members_from_group(sac_group_id,[assigned_sac])
                    assigned_users.append(assigned_user)
                    assignment_edge_id = current_assignment_edges.get(paper.id, {}).get(assigned_user)
                    if assignment_edge_id:
                        client.delete_edges(id=assignment_edge_id, invitation=assignment_invitation_id, soft_delete=True)
                client.remove_members_from_group(paper_committee_id, assigned_users)
            else:
                print('assignment not found', paper.id)

        tools.concurrent_requests(process_paper_assignments, papers, desc='undeploy_assignments')
    
    def deploy(self, assignment_title, overwrite=False, enable_reviewer_reassignment=False):

        self.venue.invitation_builder.set_assignment_invitation(self.match_group.id, self.submission_content)
        recruitment_invitation_id=self.venue.get_invitation_id('Proposed_Assignment_Recruitment', prefix=self.match_group.id)
        self.venue.invitation_builder.expire_invitation(recruitment_invitation_id)
        self.venue.invitation_builder.expire_invitation(self.venue.get_assignment_id(self.match_group.id))

        ## Deploy assignments creating groups and assignment edges
        if self.is_senior_area_chair and not self.venue.sac_paper_assignments:
            self.deploy_sac_assignments(assignment_title, overwrite)
        else:
            self.deploy_assignments(assignment_title, overwrite)

        if self.is_reviewer and enable_reviewer_reassignment:
            hash_seed=openreview.tools.create_hash_seed()
            self.setup_invite_assignment(hash_seed=hash_seed, invited_committee_name=f'''Emergency_{self.match_group_name}''')

        #get the default max papers from the assignment configuration if possible
        current_matching_configuration = [x for x in self.client.get_all_notes(invitation=self.match_group.id+'/-/Assignment_Configuration', domain=self.venue.id) if x.content['title']['value']==assignment_title]
        if current_matching_configuration:
            default_max_papers = int(current_matching_configuration[0].content['max_papers']['value'])
            max_load_name = self.venue.get_custom_max_papers_id(self.match_group_name)
            #update the default max papers in the custom max papers invitation
            max_paper_invitation = self.client.get_invitation(id=f"{self.venue.id}/{max_load_name}")
            max_paper_invitation.edit['weight']['param']['default']= default_max_papers
            self.client.post_invitation_edit(
                invitations=self.venue.get_meta_invitation_id(),
                readers=[self.venue.id],
                writers=[self.venue.id],
                signatures=[self.venue.id],
                invitation=max_paper_invitation
                )

        else:
            print("There are no existing deployed assigment configurations. Default max papers has not been set.")


    def undeploy(self, assignment_title):

        ## Undeploy assignments
        if self.is_senior_area_chair and not self.venue.sac_paper_assignments:
            self.undeploy_sac_assignments(assignment_title)
        else:
            self.undeploy_assignments(assignment_title)
            self.venue.invitation_builder.expire_invitation(self.venue.get_assignment_id(self.match_group.id, deployed=True))      
            self.venue.invitation_builder.unexpire_invitation(self.venue.get_assignment_id(self.match_group.id))     
            self.venue.invitation_builder.unexpire_invitation(self.venue.get_invitation_id('Proposed_Assignment_Recruitment', prefix=self.match_group.id))
             
    def setup_matching_invitations(self, cdate=None):

        venue = self.venue
        venue_id = venue.id
        score_invitation_id = venue.get_affinity_score_id(self.match_group.id)
        paper_number = '${{2/head}/number}'
        # by default the scores and conflicts are computed a few days after the submission deadline,
        # committees that are matched later (like the ethics reviewers) can pass their own activation date
        matching_cdate = cdate if cdate else tools.datetime_millis(venue.submission_stage.due_date) + (60*60*1000*24*3)

        invitation_readers = [venue_id]
        edge_readers = [venue_id]
        edge_nonreaders = [venue.get_authors_id(number=paper_number)]
        edge_head = {
            'param': {
                'type': 'note',
                'withInvitation':  venue.get_submission_id()
            }
        }
        if self.submission_content:
            edge_head['param']['withContent'] = self.submission_content
        description = f'<span>This step runs automatically at its "activation date", and creates "edges" between the {venue.get_committee_name(self.match_group.id, pretty=True)} group and article submissions that represent expertise. Configure which expertise model will compute affinity scores. (We find that the model "specter2+scincl" has the best performance; refer to our <a href=https://github.com/openreview/openreview-expertise>expertise repository</a> for more information on the models.)</span>'
        content = {
            'committee_name': {
                'value': self.match_group_name
            }
        }

        if self.is_reviewer:
            if venue.use_senior_area_chairs:
                edge_readers.append(venue.get_senior_area_chairs_id(number=paper_number))
                invitation_readers.append(self.senior_area_chairs_id)
            if venue.use_area_chairs:
                edge_readers.append(venue.get_area_chairs_id(number=paper_number))
                invitation_readers.append(self.area_chairs_id)

        if self.is_area_chair:
            if venue.use_senior_area_chairs:
                edge_readers.append(venue.get_senior_area_chairs_id(number=paper_number))
                invitation_readers.append(self.senior_area_chairs_id)

        if self.is_ethics_reviewer and venue.use_ethics_chairs:
            edge_readers.append(venue.get_ethics_chairs_id())
            invitation_readers.append(venue.get_ethics_chairs_id())

        #append tail to readers
        edge_readers.append('${2/tail}')

        if self.is_senior_area_chair:
            edge_readers = [venue_id, '${2/tail}', '${2/head}']
            edge_nonreaders = []
            edge_head = {
                'param': {
                    'type': 'profile',
                    'inGroup': self.alternate_matching_group
                }
            }
            description = f'<span>This step runs automatically at its "activation date", and creates "edges" between the {venue.get_committee_name(self.match_group.id, pretty=True)} group and the {venue.get_committee_name(self.alternate_matching_group, pretty=True)} group that represent expertise. Configure which expertise model will compute affinity scores. (We find that the model "specter2+scincl" has the best performance; refer to our <a href=https://github.com/openreview/openreview-expertise>expertise repository</a> for more information on the models.)</span>'
            content['alternate_committee_id'] = {
                'value': self.alternate_matching_group
            }

        invitation = Invitation(
            id = score_invitation_id,
            invitees = [f'{venue_id}/Automated_Administrator'],
            readers = invitation_readers,
            writers = [venue_id],
            signatures = [venue_id],
            responseArchiveDate = venue.get_edges_archive_date(),
            description = description,
            cdate = matching_cdate,
            date_processes = [{
                'dates': ["#{4/cdate}", venue.invitation_builder.update_date_string],
                'script': venue.invitation_builder.get_process_content('../workflows/process/compute_affinity_scores_process.py'),
                'timeout': tools.MAX_PROCESS_TIMEOUT
            }],
            content = content,
            edge = {
                'id': {
                    'param': {
                        'withInvitation': score_invitation_id,
                        'optional': True
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'readers': edge_readers,
                'nonreaders': edge_nonreaders,
                'writers': [venue_id],
                'signatures': {
                    'param': {
                        'items': [
                            { 'value': venue_id, 'optional': True },
                            { 'value': venue.get_program_chairs_id(), 'optional': True }
                        ],
                        'default': [venue.get_program_chairs_id()]
                    }
                },
                'head': edge_head,
                'tail': {
                    'param': {
                        'type': 'profile',
                        'options': {
                            'group': self.match_group.id
                        }
                    }
                },
                'weight': {
                    'param': {
                        'minimum': -1
                    }
                },
                'label': {
                    'param': {
                        'regex': '.*',
                        'optional': True,
                        'deletable': True
                    }
                }
            }
        )

        invitation = self.venue.invitation_builder.save_invitation(invitation, replacement=True)

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
        edit_invitations_builder.set_edit_affinities_settings_invitation(score_invitation_id)
        edit_invitations_builder.set_edit_dates_one_level_invitation(score_invitation_id)

        if not self.is_senior_area_chair:

            conflict_invitation_id = venue.get_conflict_score_id(self.match_group.id)
            committee_role = venue.get_standard_committee_role(committee_id=self.match_group.id)

            invitation = Invitation(
                id = conflict_invitation_id,
                invitees = [f'{venue_id}/Automated_Administrator'],
                readers = invitation_readers,
                writers = [venue_id],
                signatures = [venue_id],
                responseArchiveDate = venue.get_edges_archive_date(),
                description = f'This step runs automatically at its "activation date", and creates "edges" between the {venue.get_committee_name(self.match_group.id, pretty=True)} group and article submissions to represent identified conflicts of interest. Configure the conflict of interest policy to be applied and specify the number of years of data to be retrieved from the OpenReview profile for conflict detection.',
                cdate = matching_cdate,
                date_processes = [{
                    'dates': ["#{4/cdate}", venue.invitation_builder.update_date_string],
                    'script': venue.invitation_builder.get_process_content('../workflows/process/compute_conflicts_process.py'),
                    'timeout': tools.MAX_PROCESS_TIMEOUT
                }],
                content = {
                    'committee_name': {
                        'value': self.match_group_name
                    },
                    'committee_role': {
                        'value': committee_role
                    }
                },
                edge = {
                    'id': {
                        'param': {
                            'withInvitation': conflict_invitation_id,
                            'optional': True
                        }
                    },
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'cdate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'readers': edge_readers,
                    'writers': [venue_id],
                    'signatures': {
                        'param': {
                            'items': [
                                { 'value': venue_id, 'optional': True },
                                { 'value': venue.get_program_chairs_id(), 'optional': True }
                            ],
                            'default': [venue.get_program_chairs_id()]
                        }
                    },
                    'head': edge_head,
                    'tail': {
                        'param': {
                            'type': 'profile',
                            'options': {
                                'group': self.match_group.id
                            }
                        }
                    },
                    'weight': {
                        'param': {
                            'minimum': -1
                        }
                    },
                    'label': {
                        'param': {
                            'regex': '.*',
                            'optional': True,
                            'deletable': True
                        }
                    }
                }
            )

            invitation = self.venue.invitation_builder.save_invitation(invitation, replacement=True)

            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
            edit_invitations_builder.set_edit_conflict_settings_invitation(conflict_invitation_id)
            edit_invitations_builder.set_edit_dates_one_level_invitation(conflict_invitation_id)