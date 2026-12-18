import openreview
import pytest
import time
import json
import datetime
import random
import os
import re
from urllib.parse import urlparse, parse_qs
from openreview.api import OpenReviewClient
from openreview.api import Note
from openreview.journal import Journal
from openreview.journal import JournalRequest

class TestJMLRJournal():


    @pytest.fixture(scope="class")
    def journal(self, openreview_client, helpers):

        eic_client=OpenReviewClient(username='rajarshi@mail.com', password=helpers.strong_password)
        eic_client.impersonate('JMLR')

        requests = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'JMLR' })

        return JournalRequest.get_journal(eic_client, requests[0].id)

    def test_setup(self, openreview_client, request_page, selenium, helpers, journal_request):

        ## Editors in Chief
        helpers.create_user('rajarshi@mail.com', 'Rajarshi', 'Das')

        #post journal request form
        request_form = openreview_client.post_note_edit(invitation= 'openreview.net/Support/-/Journal_Request',
            signatures = ['openreview.net/Support'],
            note = Note(
                signatures = ['openreview.net/Support'],
                content = {
                    'official_venue_name': {'value': 'Journal of Machine Learning Research'},
                    'abbreviated_venue_name' : {'value': 'JMLR'},
                    'contact_info': {'value': 'editor@jmlr.org'},
                    'support_role': {'value': '~Rajarshi_Das1' },
                    'editors': {'value': ['editor@jmlr.org', '~Rajarshi_Das1'] },
                    'website': {'value': 'jmlr.org' },
                    'settings': {
                        'value': {
                            'submission_visibility': 'assigned_action_editor',
                            'author_anonymity': False,
                            'assignment_delay': 0,
                            'skip_official_recommendation': True,
                            'tracks': ['Regular', 'MLOSS']
                        }
                    }
                }
            ))

        helpers.await_queue_edit(openreview_client, request_form['id'])

        deployment_edit = openreview_client.post_note_edit(invitation='openreview.net/Support/-/Journal_Request_Deployment',
            signatures = ['openreview.net/Support'],
            note = Note(
                id = request_form['note']['id'],
                content = {
                    'venue_id': {'value': 'JMLR'}
                }
            ))

        helpers.await_queue_edit(openreview_client, deployment_edit['id'])

        ## The tracks setting only creates the action editor track invitations, the EICs add the track field
        assert 'track' not in openreview_client.get_invitation('JMLR/-/Submission').edit['note']['content']

        openreview_client.post_invitation_edit(
            invitations='JMLR/-/Submission/Form_Fields',
            signatures=['JMLR'],
            content={
                'content': {
                    'value': {
                        'track': {
                            'order': 6,
                            'description': 'Select the track of your submission.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum': ['Regular', 'MLOSS'],
                                    'default': 'Regular',
                                    'input': 'select'
                                }
                            }
                        }
                    }
                }
            }
        )

        ## Authors
        helpers.create_user('celeste@jmlrone.com', 'Celeste', 'Azul')

        #action editors
        helpers.create_user('xukun@jmlrone.com', 'Xukun', 'JMLR')
        helpers.create_user('melisa@jmlr.com', 'Melisa', 'JMLR')
        helpers.create_user('celeste@jmlr.com', 'Celeste', 'JMLR')

        # reviewers
        helpers.create_user('carlos@jmlrone.com', 'Carlos', 'JMLR')
        helpers.create_user('andrew@jmlr.com', 'Andrew', 'JMLR')
        helpers.create_user('hugo@jmlr.com', 'Hugo', 'JMLR')
        helpers.create_user('rachel@jmlr.com', 'Rachel', 'JMLR')

        openreview_client.add_members_to_group('JMLR/Action_Editors', ['~Xukun_JMLR1', '~Melisa_JMLR1', '~Celeste_JMLR1'])
        openreview_client.add_members_to_group('JMLR/Reviewers', ['~Carlos_JMLR1', '~Andrew_JMLR1', '~Hugo_JMLR1', '~Rachel_JMLR1'])

        helpers.await_queue_edit(openreview_client, edit_id='JMLR/-/Preferred_Emails-0-0', count=1)

        openreview_client.post_invitation_edit(
            invitations='JMLR/-/Edit',
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id='JMLR/-/Preferred_Emails',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 2000,
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id='JMLR/-/Preferred_Emails-0-0', count=2)

        assert openreview_client.get_edges(invitation='JMLR/-/Preferred_Emails', head='~Celeste_JMLR1')[0].tail == 'celeste@jmlr.com'

        invitation = openreview_client.get_invitation('JMLR/-/Submission')
        assert invitation.edit['note']['content']['track']['value']['param']['enum'] == ['Regular', 'MLOSS']
        assert invitation.edit['note']['content']['track']['value']['param']['default'] == 'Regular'
        assert invitation.edit['note']['content']['track']['value']['param']['input'] == 'select'
        assert 'optional' not in invitation.edit['note']['content']['track']['value']['param']

        invitation = openreview_client.get_invitation('JMLR/Action_Editors/-/Track')
        assert invitation.invitees == ['JMLR', 'JMLR/Editors_In_Chief']
        assert invitation.edit['label']['param']['enum'] == ['Regular', 'MLOSS']
        assert 'weight' not in invitation.edit
        assert openreview_client.get_invitation('JMLR/Action_Editors/-/Track_Score')

        assert "var ACTION_EDITORS_TRACK_ID = 'JMLR/Action_Editors/-/Track';" in openreview_client.get_group('JMLR/Editors_In_Chief').web

        invitation = openreview_client.get_invitation('JMLR/Action_Editors/-/Assignment_Configuration')
        assert invitation.edit['note']['content']['scores_specification']['value']['param']['default']['JMLR/Action_Editors/-/Track_Score'] == { 'weight': 10, 'default': 0 }

    def test_action_editor_tracks(self, journal, openreview_client, helpers):

        eic_client = OpenReviewClient(username='rajarshi@mail.com', password=helpers.strong_password)

        helpers.create_user('alexandre@jmlrmloss.com', 'Alexandre', 'MLOSS')
        openreview_client.add_members_to_group('JMLR/Action_Editors', ['~Alexandre_MLOSS1'])

        for action_editor in ['~Alexandre_MLOSS1', '~Xukun_JMLR1']:
            eic_client.post_edge(openreview.api.Edge(invitation='JMLR/Action_Editors/-/Track',
                readers=['JMLR', action_editor],
                writers=['JMLR'],
                signatures=['JMLR/Editors_In_Chief'],
                head='JMLR/Action_Editors',
                tail=action_editor,
                label='MLOSS'
            ))

        track_edges = openreview_client.get_all_edges(invitation='JMLR/Action_Editors/-/Track')
        assert { edge.tail: edge.label for edge in track_edges } == {
            '~Alexandre_MLOSS1': 'MLOSS',
            '~Xukun_JMLR1': 'MLOSS'
        }

        xukun_edge = eic_client.get_edges(invitation='JMLR/Action_Editors/-/Track', tail='~Xukun_JMLR1')[0]
        xukun_edge.label = 'Regular'
        eic_client.post_edge(xukun_edge)

        with pytest.raises(openreview.OpenReviewException, match=r'label must be equal to one of the allowed values: Regular, MLOSS'):
            xukun_edge.label = 'Software'
            eic_client.post_edge(xukun_edge)

        assert openreview_client.get_edges(invitation='JMLR/Action_Editors/-/Track', tail='~Xukun_JMLR1')[0].label == 'Regular'

        alexandre_client = OpenReviewClient(username='alexandre@jmlrmloss.com', password=helpers.strong_password)
        alexandre_edges = alexandre_client.get_edges(invitation='JMLR/Action_Editors/-/Track', tail='~Alexandre_MLOSS1')
        assert len(alexandre_edges) == 1
        assert alexandre_edges[0].label == 'MLOSS'
        assert alexandre_client.get_edges(invitation='JMLR/Action_Editors/-/Track', tail='~Xukun_JMLR1') == []

        with pytest.raises(openreview.OpenReviewException, match=r'is not an invitee of JMLR/Action_Editors/-/Track'):
            alexandre_edge = alexandre_edges[0]
            alexandre_edge.label = 'Regular'
            alexandre_edge.signatures = ['~Alexandre_MLOSS1']
            alexandre_client.post_edge(alexandre_edge)

        assert openreview_client.get_edges(invitation='JMLR/Action_Editors/-/Track', tail='~Alexandre_MLOSS1')[0].label == 'MLOSS'

    def test_submission(self, journal, openreview_client, test_client, helpers, selenium, request_page):

        venue_id = journal.venue_id
        test_client = OpenReviewClient(username='test@mail.com', password=helpers.strong_password)
        eic_client = OpenReviewClient(username='rajarshi@mail.com', password=helpers.strong_password)

        ## Post the submission 1
        submission_note_1 = test_client.post_note_edit(invitation='JMLR/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Celeste Azul']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Celeste_Azul1']},
                    'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                    'supplementary_material': { 'value': '/attachment/' + 's' * 40 +'.zip'},
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'},
                    'track': { 'value': 'Regular' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])
        note_id_1=submission_note_1['note']['id']

        Journal.update_affinity_scores(openreview.api.OpenReviewClient(username='openreview.net', password=helpers.strong_password), support_group_id='openreview.net/Support')

        track_scores = openreview_client.get_all_edges(invitation='JMLR/Action_Editors/-/Track_Score', head=note_id_1)
        assert sorted(edge.tail for edge in track_scores) == ['~Celeste_JMLR1', '~Melisa_JMLR1', '~Xukun_JMLR1']
        for edge in track_scores:
            assert edge.weight == 1
            assert edge.readers == ['JMLR', 'JMLR/Paper1/Authors', edge.tail]

        invitation = openreview_client.get_invitation('JMLR/Paper1/Action_Editors/-/Recommendation')
        assert 'browse=JMLR/Action_Editors/-/Affinity_Score;JMLR/Action_Editors/-/Track_Score;' in invitation.web
        assert 'Your submission is in the Regular track.' in invitation.web

        author_group=openreview_client.get_group("JMLR/Paper1/Authors")
        assert author_group
        assert author_group.members == ['~SomeFirstName_User1', '~Celeste_Azul1']
        assert openreview_client.get_group("JMLR/Paper1/Reviewers")
        assert openreview_client.get_group("JMLR/Paper1/Action_Editors")
        assert openreview_client.get_invitation('JMLR/Paper1/Action_Editors/-/Recommendation')

        note = openreview_client.get_note(note_id_1)
        assert note
        assert note.invitations == ['JMLR/-/Submission']
        assert note.readers == ['JMLR', 'JMLR/Paper1/Action_Editors', 'JMLR/Paper1/Authors']
        assert note.writers == ['JMLR', 'JMLR/Paper1/Authors']
        assert note.signatures == ['JMLR/Paper1/Authors']
        assert note.content['authorids']['value'] == ['~SomeFirstName_User1', '~Celeste_Azul1']
        assert 'readers' not in note.content['authorids']
        assert 'readers' not in note.content['authors']
        assert note.content['venue']['value'] == 'Submitted to JMLR'
        assert note.content['venueid']['value'] == 'JMLR/Submitted'

        journal.invitation_builder.expire_paper_invitations(note)
        journal.invitation_builder.expire_reviewer_responsibility_invitations()
        journal.invitation_builder.expire_assignment_availability_invitations()

        # Assign Action Editor
        editor_in_chief_group_id = 'JMLR/Editors_In_Chief'
        paper_assignment_edge = eic_client.post_edge(openreview.Edge(invitation='JMLR/Action_Editors/-/Assignment',
            readers=[venue_id, editor_in_chief_group_id, '~Celeste_JMLR1'],
            writers=[venue_id, editor_in_chief_group_id],
            signatures=[editor_in_chief_group_id],
            head=note_id_1,
            tail='~Celeste_JMLR1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        celeste_client = OpenReviewClient(username='celeste@jmlr.com', password=helpers.strong_password)

        celeste_paper1_anon_groups = celeste_client.get_groups(prefix=f'JMLR/Paper1/Action_Editor_.*', signatory='~Celeste_JMLR1')
        assert len(celeste_paper1_anon_groups) == 1
        celeste_paper1_anon_group = celeste_paper1_anon_groups[0]

        ## Accept the submission 1
        under_review_note = celeste_client.post_note_edit(invitation= 'JMLR/Paper1/-/Review_Approval',
                                    signatures=[celeste_paper1_anon_group.id],
                                    note=Note(content={
                                        'under_review': { 'value': 'Appropriate for Review' }
                                    }))

        helpers.await_queue_edit(openreview_client, edit_id=under_review_note['id'])

        note = celeste_client.get_note(note_id_1)
        assert note
        assert note.invitations == ['JMLR/-/Submission', 'JMLR/-/Edit', 'JMLR/-/Under_Review']

        edits = openreview_client.get_note_edits(note.id, invitation='JMLR/-/Under_Review')
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        note = openreview_client.get_note(note_id_1)
        assert note.readers == ['JMLR', 'JMLR/Paper1/Action_Editors', 'JMLR/Paper1/Reviewers', 'JMLR/Paper1/Authors']

        xukun_client = OpenReviewClient(username='xukun@jmlrone.com', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
            xukun_client.get_note(note_id_1)

        assert celeste_client.get_invitation('JMLR/Paper1/Reviewers/-/Assignment')

        # Assign reviewer 1
        paper_assignment_edge = celeste_client.post_edge(openreview.Edge(invitation='JMLR/Reviewers/-/Assignment',
            readers=[venue_id, f"{venue_id}/Paper1/Action_Editors", '~Rachel_JMLR1'],
            nonreaders=[f"{venue_id}/Paper1/Authors"],
            writers=[venue_id, f"{venue_id}/Paper1/Action_Editors"],
            signatures=[celeste_paper1_anon_group.id],
            head=note_id_1,
            tail='~Rachel_JMLR1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        # Assign reviewer 2
        paper_assignment_edge = celeste_client.post_edge(openreview.Edge(invitation='JMLR/Reviewers/-/Assignment',
            readers=[venue_id, f"{venue_id}/Paper1/Action_Editors", '~Andrew_JMLR1'],
            nonreaders=[f"{venue_id}/Paper1/Authors"],
            writers=[venue_id, f"{venue_id}/Paper1/Action_Editors"],
            signatures=[celeste_paper1_anon_group.id],
            head=note_id_1,
            tail='~Andrew_JMLR1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        # Assign reviewer 3
        paper_assignment_edge = celeste_client.post_edge(openreview.Edge(invitation='JMLR/Reviewers/-/Assignment',
            readers=[venue_id, f"{venue_id}/Paper1/Action_Editors", '~Hugo_JMLR1'],
            nonreaders=[f"{venue_id}/Paper1/Authors"],
            writers=[venue_id, f"{venue_id}/Paper1/Action_Editors"],
            signatures=[celeste_paper1_anon_group.id],
            head=note_id_1,
            tail='~Hugo_JMLR1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        # invite reviewers to paper
        paper_assignment_edge = celeste_client.post_edge(openreview.api.Edge(invitation='JMLR/Reviewers/-/Invite_Assignment',
            signatures=[celeste_paper1_anon_group.id],
            head=note_id_1,
            tail='outside_reviewer@gmail.com',
            weight=1,
            label='Invitation Sent'
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        # accept invitation
        messages = openreview_client.get_messages(to = 'outside_reviewer@gmail.com', subject = '[JMLR] Invitation to review paper titled "Paper title"')
        assert len(messages) == 1
        url_match = re.search(r'https://openreview\.net/invitation\?[^\s]+', messages[0]['content']['text'])

        if url_match:
            url = url_match.group(0)
            parsed_url = urlparse(url)
            params = parse_qs(parsed_url.query)
            key_value = params['key'][0]
        assert messages[0]['content']['text'] == f'''Hi outside_reviewer@gmail.com,

You were invited to review the paper number: {note.number}, title: "Paper title".

Abstract: Paper abstract

Please respond the invitation clicking the following link:

https://openreview.net/invitation?id=JMLR/Reviewers/-/Assignment_Recruitment&user=outside_reviewer@gmail.com&key={key_value}&submission_id={note_id_1}&inviter=~Celeste_JMLR1

Thanks,

JMLR Paper{note.number} Action Editor {celeste_paper1_anon_group.id.split('_')[-1]}
Celeste JMLR

Please note that responding to this email will direct your reply to celeste@jmlr.com.
'''

        invitation_url = re.search('https://.*\n', messages[0]['content']['text']).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='JMLR/Reviewers/-/Assignment_Recruitment', count=1)

        # edge is labeled as 'Pending Signup'
        invite_edges=openreview_client.get_edges(invitation='JMLR/Reviewers/-/Invite_Assignment', head=note_id_1, tail='outside_reviewer@gmail.com')
        assert len(invite_edges) == 1
        assert invite_edges[0].label == 'Pending Sign Up'

        helpers.create_user('outside_reviewer@gmail.com', 'Outside', 'Reviewer')

        # add user to reviewers group
        openreview_client.add_members_to_group('JMLR/Reviewers', ['~Outside_Reviewer1'])

        ## Run Job
        openreview.journal.Journal.check_new_profiles(openreview_client, support_group_id = 'openreview.net/Support')

        # error email is sent to the reviewer because they are already an official reviewer
        error_messages = openreview_client.get_messages(to = 'outside_reviewer@gmail.com', subject = f'[JMLR] Invitation to review paper number {note.number} cannot be accepted')
        assert len(error_messages) == 1
        assert error_messages[0]['content']['text'] == f'''Hi Outside Reviewer,

The invitation to review the paper number: {note.number}, title: "Paper title" cannot be accepted. Only external reviewers can be invited to review papers, and you have been added as an official reviewer for JMLR.

Please contact the person who invited you if you have any questions.

Thank you,
OpenReview Team

Please note that responding to this email will direct your reply to editor@jmlr.org.
'''

        # post reviews
        reviewer_one_client = OpenReviewClient(username='rachel@jmlr.com', password=helpers.strong_password)
        reviewer_one_anon_groups=reviewer_one_client.get_groups(prefix=f'{venue_id}/Paper1/Reviewer_.*', signatory='~Rachel_JMLR1')

        review_note = reviewer_one_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Review',
            signatures=[reviewer_one_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'audience': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=review_note['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=review_note['id'], process_index=1)

        reviewer_two_client = OpenReviewClient(username='hugo@jmlr.com', password=helpers.strong_password)
        reviewer_two_anon_groups=reviewer_two_client.get_groups(prefix=f'{venue_id}/Paper1/Reviewer_.*', signatory='~Hugo_JMLR1')

        review_note = reviewer_two_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Review',
            signatures=[reviewer_two_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'audience': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=review_note['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=review_note['id'], process_index=1)

        reviewer_three_client = OpenReviewClient(username='andrew@jmlr.com', password=helpers.strong_password)
        reviewer_three_anon_groups=reviewer_three_client.get_groups(prefix=f'{venue_id}/Paper1/Reviewer_.*', signatory='~Andrew_JMLR1')

        review_note = reviewer_three_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Review',
            signatures=[reviewer_three_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'audience': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=review_note['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=review_note['id'], process_index=1)

        reviews=openreview_client.get_notes(forum=note_id_1, invitation=f'{venue_id}/Paper1/-/Review', sort='number:desc')
        assert len(reviews) == 3
        assert reviews[0].readers == [f"{venue_id}/Editors_In_Chief", f"{venue_id}/Paper1/Action_Editors", f"{venue_id}/Paper1/Reviewers", f"{venue_id}/Paper1/Authors"]
        assert reviews[1].readers == [f"{venue_id}/Editors_In_Chief", f"{venue_id}/Paper1/Action_Editors", f"{venue_id}/Paper1/Reviewers", f"{venue_id}/Paper1/Authors"]
        assert reviews[2].readers == [f"{venue_id}/Editors_In_Chief", f"{venue_id}/Paper1/Action_Editors", f"{venue_id}/Paper1/Reviewers", f"{venue_id}/Paper1/Authors"]

        rachel_assignment_edge = celeste_client.get_edges(invitation='JMLR/Reviewers/-/Assignment', head=note_id_1, tail='~Rachel_JMLR1')[0]
        rachel_assignment_edge.ddate = openreview.tools.datetime_millis(datetime.datetime.now())
        with pytest.raises(openreview.OpenReviewException, match=r'Can not remove assignment, the user ~Rachel_JMLR1 already posted a review.'):
            celeste_client.post_edge(rachel_assignment_edge)

        with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
            xukun_client.get_note(reviews[0].id)

        official_comment_invitation = openreview_client.get_invitation(f'{venue_id}/Paper1/-/Official_Comment')
        assert official_comment_invitation.edit['note']['readers']['param']['items'] == [
            { 'value': f'{venue_id}/Editors_In_Chief', 'optional': True },
            { 'value': f'{venue_id}/Paper1/Action_Editors', 'optional': True },
            { 'value': f'{venue_id}/Paper1/Reviewers', 'optional': True },
            { 'inGroup': f'{venue_id}/Paper1/Reviewers', 'optional': True },
            { 'value': f'{venue_id}/Paper1/Authors', 'optional': True }
        ]

        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation JMLR/Paper1/-/Official_Recommendation was not found'):
            invitation = eic_client.get_invitation(f'{venue_id}/Paper1/-/Official_Recommendation')

        # check review rating invitation is active
        invitation = eic_client.get_invitation(f'{reviewer_one_anon_groups[0].id}/-/Rating')
        assert invitation
        invitation = eic_client.get_invitation(f'{reviewer_two_anon_groups[0].id}/-/Rating')
        assert invitation
        invitation = eic_client.get_invitation(f'{reviewer_three_anon_groups[0].id}/-/Rating')
        assert invitation

        messages = journal.client.get_messages(to = 'celeste@jmlr.com', subject = '[JMLR] Evaluate reviewers and submit decision for JMLR submission 1: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Celeste JMLR,

Thank you for overseeing the review process for JMLR submission "1: Paper title".

All reviewers have submitted their reviews for the submission. Therefore it is now time for you to determine a decision for the submission. Before doing so:

- Make sure you have sufficiently discussed with the authors (and possibly the reviewers) any concern you may have about the submission.
- Rate the quality of the reviews submitted by the reviewers. **You will not be able to submit your decision until these ratings have been submitted**. To rate a review, go on the submission's page and click on button "Rating" for each of the reviews.

We ask that you submit your decision **within 1 week** ({(datetime.datetime.now() + datetime.timedelta(weeks = 1)).strftime("%b %d")}). To do so, please follow this link: https://openreview.net/forum?id={note_id_1}&invitationId=JMLR/Paper1/-/Decision

The possible decisions are:
- **Accept as is**: once its camera ready version is submitted, the manuscript will be marked as accepted.
- **Accept with minor revision**: to use if you wish to request some specific revisions to the manuscript, to be specified explicitly in your decision comments. These revisions will be expected from the authors when they submit their camera ready version.
- **Reject**: the paper is rejected, but you may indicate whether you would be willing to consider a significantly revised version of the manuscript. Such a revised submission will need to be entered as a new submission, that will also provide a link to this rejected submission as well as a description of the changes made since.

Your decision may also include certification(s) recommendations for the submission (in case of an acceptance).

For more details and guidelines on performing your review, visit jmlr.org.

We thank you for your essential contribution to JMLR!

The JMLR Editors-in-Chief


Please note that responding to this email will direct your reply to editor@jmlr.org.
'''
        # assert Decision invitation is not active yet
        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation JMLR/Paper1/-/Decision was not found'):
            invitation = celeste_client.get_invitation(f'{venue_id}/Paper1/-/Decision')

        reviews=openreview_client.get_notes(forum=note_id_1, invitation=f'{venue_id}/Paper1/-/Review', sort= 'number:asc')
        for review in reviews:
            signature=review.signatures[0]

            rating_note=celeste_client.post_note_edit(invitation=f'{signature}/-/Rating',
                signatures=[celeste_paper1_anon_group.id],
                note=Note(
                    content={
                        'rating': { 'value': 'Exceeds expectations' }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=rating_note['id'])
            assert rating_note['note']['readers'] == [f'{venue_id}/Editors_In_Chief', f'{venue_id}/Paper1/Action_Editors']
            process_logs = openreview_client.get_process_logs(id = rating_note['id'])
            assert len(process_logs) == 1
            assert process_logs[0]['status'] == 'ok'

        last_rating_invitation = openreview_client.get_invitation(rating_note['invitation'])

        # check decision invitation is now active
        invitation = celeste_client.get_invitation(f'{venue_id}/Paper1/-/Decision')
        assert invitation.cdate == last_rating_invitation.cdate
        assert invitation.duedate == last_rating_invitation.duedate
        assert not invitation.expdate

        decision_note = celeste_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Decision',
                signatures=[celeste_paper1_anon_group.id],
                note=Note(
                    content={
                        'claims_and_evidence': { 'value': 'Yes' },
                        'audience': { 'value': 'Yes' },
                        'recommendation': { 'value': 'Accept as is' },
                        'comment': { 'value': 'Great paper!' },
                    }
                )
            )

        helpers.await_queue_edit(openreview_client, edit_id=decision_note['id'])

        decision_note = celeste_client.get_note(decision_note['note']['id'])
        assert decision_note.readers == [f'{venue_id}/Editors_In_Chief', f'{venue_id}/Paper1/Action_Editors']

        approval_note = eic_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Decision_Approval',
                            signatures=[f'{venue_id}/Editors_In_Chief'],
                            note=Note(
                                content= {
                                    'approval': { 'value': 'I approve the AE\'s decision.' },
                                    'comment_to_the_AE': { 'value': 'I agree with the AE' }
                                }
                            ))

        helpers.await_queue_edit(openreview_client, edit_id=approval_note['id'])

        decision_note = eic_client.get_note(decision_note.id)
        assert decision_note.readers == [f'{venue_id}/Editors_In_Chief', f'{venue_id}/Paper1/Action_Editors', f'{venue_id}/Paper1/Reviewers', f'{venue_id}/Paper1/Authors']
        assert decision_note.nonreaders == []

        with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
            xukun_client.get_note(decision_note.id)
        
        
    def test_action_editor_track_matching(self, journal, openreview_client, test_client, helpers):

        test_client = OpenReviewClient(username='test@mail.com', password=helpers.strong_password)

        submission_content = {
            'title': { 'value': 'Open source software title' },
            'abstract': { 'value': 'Open source software abstract' },
            'authors': { 'value': ['SomeFirstName User']},
            'authorids': { 'value': ['~SomeFirstName_User1']},
            'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
            'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
            'human_subjects_reporting': { 'value': 'Not applicable'}
        }

        with pytest.raises(openreview.OpenReviewException, match=r'track cannot be empty or missing'):
            test_client.post_note_edit(invitation='JMLR/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=Note(content=submission_content))

        submission_content['track'] = { 'value': 'MLOSS' }
        submission_note_2 = test_client.post_note_edit(invitation='JMLR/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=Note(content=submission_content))

        helpers.await_queue_edit(openreview_client, edit_id=submission_note_2['id'])
        note_id_2 = submission_note_2['note']['id']
        note_2 = openreview_client.get_note(note_id_2)
        assert note_2.content['track']['value'] == 'MLOSS'

        Journal.update_affinity_scores(openreview.api.OpenReviewClient(username='openreview.net', password=helpers.strong_password), support_group_id='openreview.net/Support')

        track_scores = openreview_client.get_all_edges(invitation='JMLR/Action_Editors/-/Track_Score', head=note_id_2)
        assert [edge.tail for edge in track_scores] == ['~Alexandre_MLOSS1']
        assert track_scores[0].readers == ['JMLR', f'JMLR/Paper{note_2.number}/Authors', '~Alexandre_MLOSS1']

        invitation = openreview_client.get_invitation(f'JMLR/Paper{note_2.number}/Action_Editors/-/Recommendation')
        assert 'Your submission is in the MLOSS track.' in invitation.web

        journal.setup_ae_matching('tracks')

        configuration_note = openreview_client.get_notes(invitation='JMLR/Action_Editors/-/Assignment_Configuration', content={ 'title': 'matching-tracks' })[0]
        assert configuration_note.content['scores_specification']['value']['JMLR/Action_Editors/-/Track_Score'] == { 'weight': 10, 'default': 0 }
        assert configuration_note.content['scores_specification']['value']['JMLR/Action_Editors/-/Affinity_Score'] == { 'weight': 1, 'default': 0 }

        withdraw_note = test_client.post_note_edit(invitation=f'JMLR/Paper{note_2.number}/-/Withdrawal',
            signatures=[f'JMLR/Paper{note_2.number}/Authors'],
            note=Note(
                content={
                    'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' },
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
        assert openreview_client.get_note(note_id_2).content['venueid']['value'] == 'JMLR/Withdrawn_Submission'

        journal.archive_assignments()

        assert openreview_client.get_all_edges(invitation='JMLR/Action_Editors/-/Track_Score', head=note_id_2) == []
        assert openreview_client.get_all_edges(invitation='JMLR/Action_Editors/-/Affinity_Score', head=note_id_2) == []

    def test_resubmission(self, journal, openreview_client, helpers):

        venue_id = journal.venue_id
        test_client = OpenReviewClient(username='test@mail.com', password=helpers.strong_password)
        eic_client = OpenReviewClient(username='rajarshi@mail.com', password=helpers.strong_password)
        xukun_client = OpenReviewClient(username='xukun@jmlrone.com', password=helpers.strong_password)
        editor_in_chief_group_id = 'JMLR/Editors_In_Chief'

        previous_submission =openreview_client.get_notes(invitation='JMLR/-/Submission', number=1)[0]
        previous_forum_notes = openreview_client.get_notes(forum=previous_submission.id)
        previous_reviews = [n for n in previous_forum_notes if n.invitations[0] == 'JMLR/Paper1/-/Review']
        previous_decision = [n for n in previous_forum_notes if n.invitations[0] == 'JMLR/Paper1/-/Decision'][0]
        previous_ratings = [n for n in previous_forum_notes if n.invitations[0].endswith('/-/Rating')]
        assert len(previous_reviews) == 3
        assert len(previous_ratings) == 3

        ## Resubmit Paper1, linking the previous submission
        resubmission_edit = test_client.post_note_edit(invitation='JMLR/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title resubmitted' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User']},
                    'authorids': { 'value': ['~SomeFirstName_User1']},
                    'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                    'previous_JMLR_submission_url': { 'value': f'https://openreview.net/forum?id={previous_submission.id}&noteId={previous_submission.id}' },
                    'changes_since_last_submission': { 'value': 'Addressed the reviewers comments' },
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'},
                    'track': { 'value': 'Regular' }
                }
            ))
        helpers.await_queue_edit(openreview_client, edit_id=resubmission_edit['id'])
        resubmission_id = resubmission_edit['note']['id']
        resubmission_number = openreview_client.get_note(resubmission_id).number

        ## The link must point to a JMLR submission that shares at least one author with the resubmission
        invalid_link_error = 'The previous JMLR submission URL must link to a JMLR submission that shares at least one author with this submission'

        def resubmission_content(previous_submission_id, author_name='SomeFirstName User', author_id='~SomeFirstName_User1'):
            return {
                'title': { 'value': 'Paper title resubmitted' },
                'abstract': { 'value': 'Paper abstract' },
                'authors': { 'value': [author_name] },
                'authorids': { 'value': [author_id] },
                'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                'previous_JMLR_submission_url': { 'value': f'https://openreview.net/forum?id={previous_submission_id}' },
                'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                'human_subjects_reporting': { 'value': 'Not applicable'},
                'track': { 'value': 'Regular' }
            }

        request_form = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'JMLR' })[0]
        for invalid_previous_submission_id in [
            previous_reviews[0].id, ## a reply, not a submission
            request_form.id, ## a note from another venue
            'nonexistentid' ## a note that does not exist
        ]:
            with pytest.raises(openreview.OpenReviewException, match=invalid_link_error):
                test_client.post_note_edit(invitation='JMLR/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=Note(content=resubmission_content(invalid_previous_submission_id)))

        ## A submission that belongs to other authors
        helpers.create_user('peter@jmlrthree.com', 'Peter', 'JMLR')
        peter_client = OpenReviewClient(username='peter@jmlrthree.com', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException, match=invalid_link_error):
            peter_client.post_note_edit(invitation='JMLR/-/Submission',
                signatures=['~Peter_JMLR1'],
                note=Note(content=resubmission_content(previous_submission.id, author_name='Peter JMLR', author_id='~Peter_JMLR1')))

        ## The link is also validated in the revisions, the authors are taken from the submission
        revision_content = resubmission_content(resubmission_id)
        del revision_content['authors']
        del revision_content['authorids']
        del revision_content['track']
        with pytest.raises(openreview.OpenReviewException, match=invalid_link_error):
            test_client.post_note_edit(invitation=f'JMLR/Paper{resubmission_number}/-/Revision',
                signatures=[f'JMLR/Paper{resubmission_number}/Authors'],
                note=Note(id=resubmission_id, content=revision_content))

        revision_content['previous_JMLR_submission_url'] = { 'value': f'https://openreview.net/forum?id={previous_submission.id}' }
        revision_edit = test_client.post_note_edit(invitation=f'JMLR/Paper{resubmission_number}/-/Revision',
            signatures=[f'JMLR/Paper{resubmission_number}/Authors'],
            note=Note(id=resubmission_id, content=revision_content))
        helpers.await_queue_edit(openreview_client, edit_id=revision_edit['id'])

        ## The AE assigned to the resubmission is not the AE of the previous submission
        with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
            xukun_client.get_note(previous_submission.id)

        paper_assignment_edge = eic_client.post_edge(openreview.Edge(invitation='JMLR/Action_Editors/-/Assignment',
            readers=[venue_id, editor_in_chief_group_id, '~Xukun_JMLR1'],
            writers=[venue_id, editor_in_chief_group_id],
            signatures=[editor_in_chief_group_id],
            head=resubmission_id,
            tail='~Xukun_JMLR1',
            weight=1
        ))
        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        assert openreview_client.get_group('JMLR/Paper1/Resubmission_Readers').members == [f'JMLR/Paper{resubmission_number}/Action_Editors']

        ## The new AE can read the previous submission, its reviews and its decision
        note = xukun_client.get_note(previous_submission.id)
        assert note.readers == ['JMLR', 'JMLR/Paper1/Action_Editors', 'JMLR/Paper1/Reviewers', 'JMLR/Paper1/Authors', 'JMLR/Paper1/Resubmission_Readers']
        for review in previous_reviews:
            assert xukun_client.get_note(review.id)
        assert xukun_client.get_note(previous_decision.id)

        ## but not the other replies, like the review ratings
        for rating in previous_ratings:
            with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
                xukun_client.get_note(rating.id)

        ## Unassign the AE of the resubmission, the AE is removed from the paper AE group
        current_assignment = eic_client.get_edges(invitation='JMLR/Action_Editors/-/Assignment', head=resubmission_id)[0]
        current_assignment.ddate = openreview.tools.datetime_millis(datetime.datetime.now())
        eic_client.post_edge(current_assignment)
        helpers.await_queue_edit(openreview_client, edit_id=current_assignment.id, count=2)

        assert openreview_client.get_group(f'JMLR/Paper{resubmission_number}/Action_Editors').members == []
        assert openreview_client.get_group('JMLR/Paper1/Resubmission_Readers').members == [f'JMLR/Paper{resubmission_number}/Action_Editors']

    def test_submission_visibility_setting(self):

        def build_journal(settings):
            return Journal(None, 'JMLR', '1234', 'editor@jmlr.org', 'Journal of Machine Learning Research', 'JMLR', settings=settings)

        assert build_journal({}).get_submission_visibility() == 'public'
        assert build_journal({ 'submission_public': True }).get_submission_visibility() == 'public'
        assert build_journal({ 'submission_public': False }).get_submission_visibility() == 'all_action_editors'

        journal = build_journal({ 'submission_public': True, 'submission_visibility': 'assigned_action_editor' })
        assert journal.get_submission_visibility() == 'assigned_action_editor'
        assert not journal.is_submission_public()
        assert journal.get_release_decision_readers(1) == ['JMLR/Editors_In_Chief', 'JMLR/Paper1/Action_Editors', 'JMLR/Paper1/Reviewers', 'JMLR/Paper1/Authors']

        journal = build_journal({ 'submission_public': True, 'submission_visibility': 'all_action_editors' })
        assert journal.get_submission_visibility() == 'all_action_editors'
        assert not journal.is_submission_public()
        assert journal.get_release_decision_readers(1) == ['JMLR/Editors_In_Chief', 'JMLR/Action_Editors', 'JMLR/Paper1/Reviewers', 'JMLR/Paper1/Authors']

        journal = build_journal({ 'submission_public': False, 'submission_visibility': 'public' })
        assert journal.get_submission_visibility() == 'public'
        assert journal.is_submission_public()
        assert journal.get_release_decision_readers(1) == ['everyone']

        for settings in [{ 'submission_visibility': 'assigned_action_editors' }, { 'submission_public': False, 'submission_visibility': 'private' }]:
            journal = build_journal(settings)
            with pytest.raises(openreview.OpenReviewException, match=f'Invalid submission_visibility setting: {settings["submission_visibility"]}'):
                journal.get_submission_visibility()
            with pytest.raises(openreview.OpenReviewException, match='Invalid submission_visibility setting'):
                journal.get_release_decision_readers(1)

