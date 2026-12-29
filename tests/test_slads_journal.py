import openreview
import pytest
import time
import json
import datetime
import random
import os
import re
import types
from openreview.api import OpenReviewClient
from openreview.api import Note
from openreview.journal import Journal
from openreview.journal import JournalRequest
from urllib.parse import urlparse, parse_qs

class TestSLADSJournal():


    @pytest.fixture(scope="class")
    def journal(self, openreview_client, helpers):

        eic_client=OpenReviewClient(username='ruiyan@mail.com', password=helpers.strong_password)
        eic_client.impersonate('SLADS')

        requests = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'SLADS' })

        return JournalRequest.get_journal(eic_client, requests[0].id)

    def test_setup(self, openreview_client, request_page, selenium, helpers, journal_request):

        ## Editors in Chief
        helpers.create_user('ruiyan@mail.com', 'Ruiyan', 'Zhang')
        ce_client = helpers.create_user('ce@mailseven.com', 'Ce', 'Zhang')

        #post journal request form
        request_form = openreview_client.post_note_edit(invitation= 'openreview.net/Support/-/Journal_Request',
            signatures = ['openreview.net/Support'],
            note = Note(
                signatures = ['openreview.net/Support'],
                content = {
                    'official_venue_name': {'value': 'Statistical Learning and Data Science'},
                    'abbreviated_venue_name' : {'value': 'SLADS'},
                    'contact_info': {'value': 'slads@scichina.com'},
                    'support_role': {'value': '~Ruiyan_Zhang1' },
                    'editors': {'value': ['~Ruiyan_Zhang1', '~Ce_Zhang1'] },
                    'website': {'value': 'data.mlr.press' },
                    'settings': {
                        'value': {
                            "submission_public": True,
                            "author_anonymity": True,
                            "eic_submission_notification": True,
                            "AE_anonymity": True,
                            "reviewer_to_reviewer_anonymity": True,
                            "assignment_delay": 5,
                            "submission_name": "Submission",
                            "issn": "3051-3901",
                            "website_urls": {
                                "editorial_board": "http://slads.scichina.com/index.html",
                                "evaluation_criteria": "http://slads.scichina.com",
                                "reviewer_guide": "http://slads.scichina.com/referees_guideline.html",
                                "editorial_policies": "http://slads.scichina.com",
                                "faq": "http://slads.scichina.com"
                            },
                            "editors_email": "slads@scichina.com",
                            "skip_ac_recommendation": True,
                            "number_of_reviewers": 2,
                            "reviewers_max_papers": 6,
                            "ae_recommendation_period": 1,
                            "under_review_approval_period": 1,
                            "reviewer_assignment_period": 1,
                            "review_period": 6,
                            "discussion_period": 2,
                            "recommendation_period": 2,
                            "decision_period": 1,
                            "camera_ready_period": 4,
                            "camera_ready_verification_period": 1,
                            "archived_action_editors": True,
                            "expert_reviewers": False,
                            "submission_additional_fields": {
                                "submission_type": {
                                "order": 11,
                                "description": "Please select a category.",
                                "value": {
                                    "param": {
                                    "type": "string",
                                    "enum": [
                                        "Research Article",
                                        "Review",
                                        "Short Communication",
                                        "Perspective",
                                        "Special Issue on Frontiers in Statistical Learning: Data, Networks, and Knowledge Transfer"
                                    ],
                                    "input": "select"
                                    }
                                }
                                }
                            },
                            "eic_decision_notification": True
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
                    'venue_id': {'value': 'SLADS'}
                }
            ))

        helpers.await_queue_edit(openreview_client, deployment_edit['id'])

        under_review_invitation = openreview_client.get_invitation('SLADS/-/Under_Review')
        assert 'assigned_action_editor' not in under_review_invitation.edit['note']['content']
        ## a comment with the journal links is posted to the request form after deployment
        request_note = openreview_client.get_note(request_form['note']['id'])
        comment_invitation_id = f'openreview.net/Support/Journal_Request{request_note.number}/-/Comment'

        helpers.await_queue_edit(openreview_client, invitation=comment_invitation_id)

        comments = openreview_client.get_notes(invitation=comment_invitation_id, forum=request_note.id)
        assert len(comments) == 1
        assert comments[0].replyto == request_note.id
        assert comments[0].signatures == ['openreview.net/Support']
        assert comments[0].readers == ['SLADS', 'openreview.net/Support']
        assert comments[0].content['title']['value'] == 'Your journal is available in OpenReview'
        comment_text = comments[0].content['comment']['value']
        assert 'Thank you for choosing OpenReview to host your journal.' in comment_text
        assert f'We have set up the journal based on the information that you provided here: http://localhost:3030/forum?id={request_note.id}' in comment_text
        assert '- **Journal home page:** http://localhost:3030/group?id=SLADS\n' in comment_text
        assert '- **Journal Editors-in-Chief Console:** http://localhost:3030/group?id=SLADS/Editors_In_Chief\n' in comment_text
        assert f'- **Journal Request Form:** http://localhost:3030/forum?id={request_note.id}\n' in comment_text
        assert comment_text.endswith('The OpenReview Team')

        ## the EICs get an email about the comment, support does not
        comment_subject = 'Comment posted to your journal request: Statistical Learning and Data Science'

        for eic_email in ['ruiyan@mail.com', 'ce@mailseven.com']:
            messages = openreview_client.get_messages(to=eic_email, subject=comment_subject)
            assert len(messages) == 1
            assert 'Comment title: Your journal is available in OpenReview' in messages[0]['content']['text']
            assert f'To view the comment, click here: https://openreview.net/forum?id={request_note.id}&noteId={comments[0].id}' in messages[0]['content']['text']

        messages = openreview_client.get_messages(to='support@openreview.net', subject=comment_subject)
        assert len(messages) == 0

        ## Action Editors
        helpers.create_user('andrew@sladszero.com', 'Jiashun', 'Jin')

        openreview_client.add_members_to_group('SLADS/Action_Editors', '~Jiashun_Jin1')

        ## Reviewers
        helpers.create_user('david@sladsone.com', 'David', 'Box')
        helpers.create_user('javier@sladstwo.com', 'Javier', 'Bax')
        helpers.create_user('carlos@sladsthree.com', 'Carlos', 'Gex')
        helpers.create_user('ollie@sladsfive.com', 'Ollie', 'Fox')

        ## Authors
        helpers.create_user('melisa@sladsfour.com', 'Melisa', 'Amex')

        openreview_client.add_members_to_group('SLADS/Reviewers', ['~David_Box1', '~Carlos_Gex1', '~Javier_Bax1'])

        helpers.await_queue_edit(openreview_client, edit_id='SLADS/-/Preferred_Emails-0-0', count=1)

        openreview_client.post_invitation_edit(
            invitations='SLADS/-/Edit',
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id='SLADS/-/Preferred_Emails',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 2000,
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id='SLADS/-/Preferred_Emails-0-0', count=2)

        assert openreview_client.get_edges(invitation='SLADS/-/Preferred_Emails', head='~Jiashun_Jin1')[0].tail == 'andrew@sladszero.com'

        # edit invite email template in reviewers group
        openreview_client.post_group_edit(
            invitation='SLADS/-/Edit',
            signatures=['SLADS'],
            group=openreview.api.Group(
                id='SLADS/Reviewers',
                content = {
                    'invitation_assignment_email_template_script': {
                        'value': '''Hi {user_preferred_name},

We request your help with reviewing a SLADS submission:

Number: {submission_number}
Title: "{submission_title}"
Abstract: {submission_abstract}

{invitation_links}

Thanks,

{inviter_id}
{inviter_preferred_name}'''
                    }
                }
            )
        )

    def test_submission(self, journal, openreview_client, test_client, helpers):

        test_client = OpenReviewClient(username='test@mail.com', password=helpers.strong_password)

        ## Post the submission 1
        submission_note_1 = test_client.post_note_edit(invitation='SLADS/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Melisa Amex']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Melisa_Amex1']},
                    'pdf': {'value': helpers.upload_file(test_client, 'SLADS/-/Submission', 'pdf') },
                    'supplementary_material': { 'value': helpers.upload_file(test_client, 'SLADS/-/Submission', 'supplementary_material', 'zip')},
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'},
                    'submission_type': { 'value': 'Research Article' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])
        note_id_1=submission_note_1['note']['id']

        messages = openreview_client.get_messages(to = 'melisa@sladsfour.com', subject = '[SLADS] New submission to SLADS: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Melisa Amex,\n\nYour submission to SLADS has been received.\n\nSubmission Number: 1\n\nTitle: Paper title\n\nTo view the submission, click here: https://openreview.net/forum?id={note_id_1}\n\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''
        
        messages = openreview_client.get_messages(to = 'test@mail.com', subject = '[SLADS] New submission to SLADS: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,\n\nYour submission to SLADS has been received.\n\nSubmission Number: 1\n\nTitle: Paper title\n\nTo view the submission, click here: https://openreview.net/forum?id={note_id_1}\n\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''

        messages = openreview_client.get_messages(to = 'ce@mailseven.com', subject = '[SLADS] New submission to SLADS: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Ce Zhang,\n\nA new submission has been received for SLADS.\n\nTo view the submission, click here: https://openreview.net/forum?id={note_id_1}\n\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''


        Journal.update_affinity_scores(openreview.api.OpenReviewClient(username='openreview.net', password=helpers.strong_password), support_group_id='openreview.net/Support')

        messages = openreview_client.get_messages(to = 'test@mail.com', subject = '[SLADS] Suggest candidate Action Editor for your new SLADS submission')
        assert len(messages) == 0
        assert not openreview.tools.get_invitation(openreview_client, 'SLADS/Paper1/Action_Editors/-/Recommendation')

        author_group=openreview_client.get_group("SLADS/Paper1/Authors")
        assert author_group
        assert author_group.members == ['~SomeFirstName_User1', '~Melisa_Amex1']
        reviewers_group = openreview_client.get_group("SLADS/Paper1/Reviewers")
        assert reviewers_group
        ## reviewer_to_reviewer_anonymity is enabled, so reviewers must NOT be able to deanonymize each other
        assert reviewers_group.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']
        assert reviewers_group.deanonymizers == ['SLADS', 'SLADS/Paper1/Action_Editors']
        ae_group = openreview_client.get_group("SLADS/Paper1/Action_Editors")
        assert ae_group.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']

        note = openreview_client.get_note(note_id_1)
        assert note
        assert note.invitations == ['SLADS/-/Submission']
        assert note.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Authors']
        assert note.writers == ['SLADS', 'SLADS/Paper1/Authors']
        assert note.signatures == ['SLADS/Paper1/Authors']
        assert note.content['authorids']['value'] == ['~SomeFirstName_User1', '~Melisa_Amex1']
        assert note.content['venue']['value'] == 'Submitted to SLADS'
        assert note.content['venueid']['value'] == 'SLADS/Submitted'

    def test_review_approval(self, journal, openreview_client, helpers):

        ce_client = OpenReviewClient(username='ce@mailseven.com', password=helpers.strong_password)
        andrew_client = OpenReviewClient(username='andrew@sladszero.com', password=helpers.strong_password)
        note_id_1 = openreview_client.get_notes(invitation='SLADS/-/Submission')[0].id

        # Assign Action Editor
        paper_assignment_edge = ce_client.post_edge(openreview.Edge(invitation='SLADS/Action_Editors/-/Assignment',
            readers=['SLADS', 'SLADS/Editors_In_Chief', '~Jiashun_Jin1'],
            writers=['SLADS', 'SLADS/Editors_In_Chief'],
            signatures=['SLADS/Editors_In_Chief'],
            head=note_id_1,
            tail='~Jiashun_Jin1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        note = openreview_client.get_note(note_id_1)
        assert note.content['assigned_action_editor']['value'] == '~Jiashun_Jin1'
        assert note.content['assigned_action_editor']['readers'] == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']

        ae_group = ce_client.get_group('SLADS/Paper1/Action_Editors')
        assert ae_group.members == ['~Jiashun_Jin1']
        assert ae_group.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']

        messages = journal.client.get_messages(to = 'andrew@sladszero.com', subject = '[SLADS] Assignment to new SLADS submission 1: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Jiashun Jin,

With this email, we request that you manage the review process for a new SLADS submission "1: Paper title".

As a reminder, SLADS Action Editors (AEs) are **expected to accept all AE requests** to manage submissions that fall within your expertise and quota. Reasonable exceptions are 1) situations where exceptional personal circumstances (e.g. vacation, health problems) render you incapable of fully performing your AE duties or 2) you have a conflict of interest with one of the authors. If any such exception applies to you, contact us at slads@scichina.com.

Your first task is to make sure the submitted preprint is appropriate for SLADS and respects our submission guidelines. Clear cases of desk rejection include submissions that are not anonymized, submissions that do not use the unmodified SLADS stylefile and submissions that clearly overlap with work already published in proceedings (or currently under review for publication). If you suspect but are unsure about whether a submission might need to be desk rejected for any other reasons (e.g. lack of fit with the scope of SLADS or lack of technical depth), please email us.

Please follow this link to perform this task: https://openreview.net/forum?id={note_id_1}&invitationId=SLADS/Paper1/-/Review_Approval

If you think the submission can continue through SLADS's review process, click the button "Under Review". Otherwise, click on "Desk Reject". Once the submission has been confirmed, then the review process will begin, and your next step will be to assign 2 reviewers to the paper. You will get a follow up email when OpenReview is ready for you to assign these 2 reviewers.

We thank you for your essential contribution to SLADS!

The SLADS Editors-in-Chief


Please note that responding to this email will direct your reply to slads@scichina.com.
'''

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'SLADS/Paper1/Action_Editor_.*', signatory='~Jiashun_Jin1')
        assert len(andrew_paper1_anon_groups) == 1
        graham_paper1_anon_group = andrew_paper1_anon_groups[0]
        assert graham_paper1_anon_group.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers', graham_paper1_anon_group.id]

        ## Accept the submission 1
        under_review_note = andrew_client.post_note_edit(invitation= 'SLADS/Paper1/-/Review_Approval',
                                    signatures=[graham_paper1_anon_group.id],
                                    note=Note(content={
                                        'under_review': { 'value': 'Appropriate for Review' }
                                    }))

        helpers.await_queue_edit(openreview_client, edit_id=under_review_note['id'])

        note = andrew_client.get_note(note_id_1)
        assert note
        assert note.invitations == ['SLADS/-/Submission', 'SLADS/-/Edit', 'SLADS/-/Under_Review']
        assert note.readers == ['everyone']
        assert note.writers == ['SLADS', 'SLADS/Paper1/Authors']
        assert note.signatures == ['SLADS/Paper1/Authors']
        assert note.content['authorids']['value'] == ['~SomeFirstName_User1', '~Melisa_Amex1']
        assert note.content['venue']['value'] == 'Under review for SLADS'
        assert note.content['venueid']['value'] == 'SLADS/Under_Review'
        assert note.content['assigned_action_editor']['value'] == '~Jiashun_Jin1'
        assert note.content['assigned_action_editor']['readers'] == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']
        assert note.content['_bibtex']['value'] == '''@article{
anonymous''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''paper,
title={Paper title},
author={Anonymous},
journal={Submitted to Statistical Learning and Data Science},
year={''' + str(datetime.datetime.today().year) + '''},
url={https://openreview.net/forum?id=''' + note_id_1 + '''},
note={Under review}
}'''

        # after approval, AE is still anonymous to authors
        note = openreview_client.get_note(note_id_1)
        assert note.content['assigned_action_editor']['value'] == '~Jiashun_Jin1'
        assert note.content['assigned_action_editor']['readers'] == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']

        ae_group = ce_client.get_group('SLADS/Paper1/Action_Editors')
        assert ae_group.members == ['~Jiashun_Jin1']
        assert ae_group.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers']

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'SLADS/Paper1/Action_Editor_.*', signatory='~Jiashun_Jin1')
        assert len(andrew_paper1_anon_groups) == 1
        graham_paper1_anon_group = andrew_paper1_anon_groups[0]
        assert graham_paper1_anon_group.readers == ['SLADS', 'SLADS/Paper1/Action_Editors', 'SLADS/Paper1/Reviewers', graham_paper1_anon_group.id]

        edits = openreview_client.get_note_edits(note.id, invitation='SLADS/-/Under_Review')
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        invitations = openreview_client.get_invitations(prefix='SLADS/Paper', replyForum=note_id_1)
        assert "SLADS/Paper1/-/Revision"  in [i.id for i in invitations]
        assert "SLADS/Paper1/-/Withdrawal"  in [i.id for i in invitations]
        assert "SLADS/Paper1/-/Review" in [i.id for i in invitations]
        assert "SLADS/Paper1/-/Volunteer_to_Review" in [i.id for i in invitations]
        assert "SLADS/Paper1/-/Public_Comment" in [i.id for i in invitations]
        assert "SLADS/Paper1/-/Official_Comment" in [i.id for i in invitations]
        assert "SLADS/Paper1/-/Moderation" in [i.id for i in invitations]

        edits = openreview_client.get_note_edits(note.id)
        assert len(edits) == 3
        for edit in edits:
            assert edit.readers == ['everyone']

    def test_review(self, journal, openreview_client, helpers):

        ce_client = OpenReviewClient(username='ce@mailseven.com', password=helpers.strong_password)
        andrew_client = OpenReviewClient(username='andrew@sladszero.com', password=helpers.strong_password)
        note_one = openreview_client.get_notes(invitation='SLADS/-/Submission')[0]

        david_client = OpenReviewClient(username='david@sladsone.com', password=helpers.strong_password)
        carlos_client = OpenReviewClient(username='carlos@sladsthree.com', password=helpers.strong_password)

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'SLADS/Paper1/Action_Editor_.*', signatory='~Jiashun_Jin1')
        assert len(andrew_paper1_anon_groups) == 1
        andrew_paper1_anon_group = andrew_paper1_anon_groups[0]

        # add David Belanger again
        paper_assignment_edge  = andrew_client.post_edge(openreview.Edge(invitation='SLADS/Reviewers/-/Assignment',
            readers=["SLADS", "SLADS/Paper1/Action_Editors", '~David_Box1'],
            nonreaders=["SLADS/Paper1/Authors"],
            writers=["SLADS", "SLADS/Paper1/Action_Editors"],
            signatures=[andrew_paper1_anon_group.id],
            head=note_one.id,
            tail='~David_Box1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        ## Invite external reviewer with profile
        paper_assignment_edge = andrew_client.post_edge(openreview.api.Edge(invitation='SLADS/Reviewers/-/Invite_Assignment',
            signatures=[andrew_paper1_anon_group.id],
            head=note_one.id,
            tail='~Ollie_Fox1',
            weight=1,
            label='Invitation Sent'
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        invite_edges=openreview_client.get_edges(invitation='SLADS/Reviewers/-/Invite_Assignment', head=note_one.id, tail='~Ollie_Fox1')
        assert len(invite_edges) == 1
        assert invite_edges[0].label == 'Invitation Sent'

        messages = openreview_client.get_messages(to = 'ollie@sladsfive.com', subject = '[SLADS] Invitation to review paper titled "Paper title"')
        assert len(messages) == 1
        url_match = re.search(r'https://openreview\.net/invitation\?[^\s]+', messages[0]['content']['text'])

        if url_match:
            url = url_match.group(0)
            parsed_url = urlparse(url)
            params = parse_qs(parsed_url.query)
            key_value = params['key'][0]
        assert messages[0]['content']['text'] == f'''Hi Ollie Fox,\n\nWe request your help with reviewing a SLADS submission:\n\nNumber: {note_one.number}\nTitle: \"Paper title\"\nAbstract: Paper abstract\n\nPlease respond the invitation clicking the following link:\n\nhttps://openreview.net/invitation?id=SLADS/Reviewers/-/Assignment_Recruitment&user=~Ollie_Fox1&key={key_value}&submission_id={note_one.id}&inviter=~Jiashun_Jin1\n\nThanks,\n\nSLADS Paper{note_one.number} Action Editor {andrew_paper1_anon_group.id.split('_')[-1]}\nJiashun Jin\n\nPlease note that responding to this email will direct your reply to andrew@sladszero.com.\n'''

        messages = openreview_client.get_messages(to = 'andrew@sladszero.com', subject = '[SLADS] Invitation to review paper titled "Paper title"')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Jiashun Jin,\n\nThe following invitation email was sent to Ollie Fox:\n\nHi Ollie Fox,\n\nWe request your help with reviewing a SLADS submission:\n\nNumber: {note_one.number}\nTitle: \"Paper title\"\nAbstract: Paper abstract\n\nPlease respond the invitation clicking the following link:\n\nhttps://openreview.net/invitation?id=SLADS/Reviewers/-/Assignment_Recruitment&user=~Ollie_Fox1&key={key_value}&submission_id={note_one.id}&inviter=~Jiashun_Jin1\n\nThanks,\n\nSLADS Paper{note_one.number} Action Editor {andrew_paper1_anon_group.id.split('_')[-1]}\nJiashun Jin\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''

        ## Invite external reviewer without profile, who signs up before the reminder
        paper_assignment_edge = andrew_client.post_edge(openreview.api.Edge(invitation='SLADS/Reviewers/-/Invite_Assignment',
            signatures=[andrew_paper1_anon_group.id],
            head=note_one.id,
            tail='nora@sladssix.com',
            weight=1,
            label='Invitation Sent'
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        messages = openreview_client.get_messages(to = 'nora@sladssix.com', subject = '[SLADS] Invitation to review paper titled "Paper title"')
        assert len(messages) == 1
        nora_invitation_params = parse_qs(urlparse(re.search(r'https://openreview\.net/invitation\?[^\s]+', messages[0]['content']['text']).group(0)).query)
        assert nora_invitation_params['user'] == ['nora@sladssix.com']

        helpers.create_user('nora@sladssix.com', 'Nora', 'Quix')

        ## The API renames the edges of the confirmed email to the new profile id
        assert not openreview_client.get_edges(invitation='SLADS/Reviewers/-/Invite_Assignment', head=note_one.id, tail='nora@sladssix.com')
        invite_edges = openreview_client.get_edges(invitation='SLADS/Reviewers/-/Invite_Assignment', head=note_one.id, tail='~Nora_Quix1')
        assert len(invite_edges) == 1
        assert invite_edges[0].label == 'Invitation Sent'

        ## Run the daily reminder one week later as the journal, which can not read the emails of the invitee
        invite_assignment_invitation = openreview_client.get_invitation('SLADS/Reviewers/-/Invite_Assignment')

        class OneWeekLater(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.datetime.now(tz) + datetime.timedelta(weeks=1, hours=12)

        funcs = {
            'openreview': openreview,
            'datetime': types.SimpleNamespace(datetime=OneWeekLater, timedelta=datetime.timedelta)
        }
        exec(invite_assignment_invitation.date_processes[0]['script'], funcs)
        funcs['process'](journal.client, invite_assignment_invitation)

        messages = openreview_client.get_messages(to = 'ollie@sladsfive.com', subject = '[SLADS] Reminder: Invitation to review paper titled "Paper title"')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Ollie Fox,\n\nWe request your help with reviewing a SLADS submission:\n\nNumber: {note_one.number}\nTitle: \"Paper title\"\nAbstract: Paper abstract\n\nPlease respond the invitation clicking the following link:\n\nhttps://openreview.net/invitation?id=SLADS/Reviewers/-/Assignment_Recruitment&user=~Ollie_Fox1&key={key_value}&submission_id={note_one.id}&inviter={andrew_paper1_anon_group.id}\n\nThanks,\n\nSLADS Paper{note_one.number} Action Editor {andrew_paper1_anon_group.id.split('_')[-1]}\n\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''

        assert not openreview_client.get_messages(to = 'andrew@sladszero.com', subject = '[SLADS] Reminder: Invitation to review paper titled "Paper title"')
        assert len(openreview_client.get_messages(to = 'ollie@sladsfive.com', subject = '[SLADS] Invitation to review paper titled "Paper title"')) == 1

        messages = openreview_client.get_messages(to = 'nora@sladssix.com', subject = '[SLADS] Reminder: Invitation to review paper titled "Paper title"')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Hi Nora Quix,\n\n')
        nora_reminder_url = re.search(r'https://openreview\.net/invitation\?[^\s]+', messages[0]['content']['text']).group(0)
        nora_reminder_params = parse_qs(urlparse(nora_reminder_url).query)
        assert nora_reminder_params['user'] == ['~Nora_Quix1']
        assert nora_reminder_params['key'] == [openreview.tools.get_user_hash_key('~Nora_Quix1', journal.secret_key)]

        helpers.respond_invitation_fast(nora_reminder_url, accept=False)

        invite_edges = openreview_client.get_edges(invitation='SLADS/Reviewers/-/Invite_Assignment', head=note_one.id, tail='~Nora_Quix1')
        assert len(invite_edges) == 1
        assert invite_edges[0].label == 'Declined'

        ## Carlos Gardel
        paper_assignment_edge = andrew_client.post_edge(openreview.Edge(invitation='SLADS/Reviewers/-/Assignment',
            readers=["SLADS", "SLADS/Paper1/Action_Editors", '~Carlos_Gex1'],
            nonreaders=["SLADS/Paper1/Authors"],
            writers=["SLADS", "SLADS/Paper1/Action_Editors"],
            signatures=[andrew_paper1_anon_group.id],
            head=note_one.id,
            tail='~Carlos_Gex1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        david_anon_groups=david_client.get_groups(prefix='SLADS/Paper1/Reviewer_.*', signatory='~David_Box1')
        assert len(david_anon_groups) == 1

        ## Post a review edit
        david_review_note = david_client.post_note_edit(invitation='SLADS/Paper1/-/Review',
            signatures=[david_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'audience': { 'value': 'Yes' },
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=david_review_note['id'], process_index=0) ## process and post process
        helpers.await_queue_edit(openreview_client, edit_id=david_review_note['id'], process_index=1) ## process and post process

        carlos_anon_groups=carlos_client.get_groups(prefix='SLADS/Paper1/Reviewer_.*', signatory='~Carlos_Gex1')
        assert len(carlos_anon_groups) == 1

        ## Post a review edit
        carlos_review_note = carlos_client.post_note_edit(invitation='SLADS/Paper1/-/Review',
            signatures=[carlos_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'audience': { 'value': 'Yes' },
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=carlos_review_note['id'], process_index=0) ## process and post process
        helpers.await_queue_edit(openreview_client, edit_id=carlos_review_note['id'], process_index=1) ## process and post process


        messages = openreview_client.get_messages(to = 'test@mail.com', subject = '[SLADS] Reviewer responses and discussion for your SLADS submission')
        assert len(messages) == 1
        assert messages[0]['content']['text'] ==f'''Hi SomeFirstName User,\n\nNow that 2 reviews have been submitted for your submission  1: Paper title, all reviews have been made public. If you haven't already, please read the reviews and start engaging with the reviewers to attempt to address any concern they may have about your submission.\n\nYou will have 2 weeks to interact with the reviewers, including uploading any revisions. To maximize the period of interaction and discussion, please respond as soon as possible. Additionally, revising the submission PDF in light of reviewer feedback is possible and encouraged (consider making changes in a different color to help reviewers), in order to give reviewers maximum confidence that their concerns are addressed. The reviewers will be using this time period to hear from you and gather all the information they need. In about 2 weeks ({(datetime.datetime.now() + datetime.timedelta(weeks = 2)).strftime("%b %d")}), and no later than 4 weeks ({(datetime.datetime.now() + datetime.timedelta(weeks = 4)).strftime("%b %d")}), reviewers will submit their formal decision recommendation to the Action Editor in charge of your submission.\n\nVisit the following link to respond to the reviews: https://openreview.net/forum?id={note_one.id}\n\nFor more details and guidelines on the SLADS review process, visit data.mlr.press.\n\nThe SLADS Editors-in-Chief\n\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''
        assert messages[0]['content']['replyTo'] == 'slads@scichina.com'


        ce_client.post_invitation_edit(
            invitations='SLADS/-/Edit',
            signatures=['SLADS'],
            invitation=openreview.api.Invitation(id='SLADS/Paper1/-/Official_Recommendation',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 1000,
                signatures=['SLADS/Editors_In_Chief']
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id='SLADS/Paper1/-/Official_Recommendation-0-0')

        ## Check emails being sent to Reviewers and AE
        messages = journal.client.get_messages(to='test@mail.com', subject = '[SLADS] Discussion period ended for SLADS submission 1: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['replyTo'] == 'slads@scichina.com'
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,\n\nThe discussion period has ended and the reviewers will submit their recommendations, after which the AE will enter their final recommendation.\n\nThe SLADS Editors-in-Chief\n\n\nPlease note that responding to this email will direct your reply to slads@scichina.com.\n'''

    def test_preferred_emails_invitation(self, openreview_client, helpers):

        invitation = openreview.tools.get_invitation(openreview_client, 'SLADS/-/Preferred_Emails')
        assert invitation

        group = openreview_client.get_group('SLADS/Preferred_Emails_Readers')
        assert group
        assert group.members == ['SLADS', 'SLADS/Action_Editors']

         ## compute preferred emails
        openreview_client.post_invitation_edit(
            invitations='SLADS/-/Edit',
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id='SLADS/-/Preferred_Emails',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 2000,
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id='SLADS/-/Preferred_Emails-0-0', count=3)

        # 1 AE, 3 Reviewers and 2 authors
        assert openreview_client.get_edges_count(invitation='SLADS/-/Preferred_Emails') == 6
        edge = openreview_client.get_edges(invitation='SLADS/-/Preferred_Emails', head='~Melisa_Amex1')[0]
        assert edge.readers == ['SLADS/Preferred_Emails_Readers', '~Melisa_Amex1']
        edge = openreview_client.get_edges(invitation='SLADS/-/Preferred_Emails', head='~SomeFirstName_User1')[0]
        assert edge.readers == ['SLADS/Preferred_Emails_Readers', '~SomeFirstName_User1']

    def test_action_editor_availability_reminder(self, journal, openreview_client, helpers):

        availability_invitation = openreview_client.get_invitation('SLADS/Action_Editors/-/Assignment_Availability')
        assert availability_invitation.signatures == ['SLADS']

        andrew_client = OpenReviewClient(username='andrew@sladszero.com', password=helpers.strong_password)
        andrew_client.post_edge(openreview.api.Edge(invitation='SLADS/Action_Editors/-/Assignment_Availability',
            signatures=['~Jiashun_Jin1'],
            head='SLADS/Action_Editors',
            tail='~Jiashun_Jin1',
            label='Unavailable'
        ))

        assert openreview_client.get_edges(invitation='SLADS/-/Preferred_Emails', head='~Jiashun_Jin1')[0].tail == 'andrew@sladszero.com'

        def run_reminder(fixed_now):
            class FixedNow(datetime.datetime):
                @classmethod
                def now(cls, tz=None):
                    return fixed_now

            funcs = {
                'openreview': openreview,
                'datetime': types.SimpleNamespace(datetime=FixedNow, timedelta=datetime.timedelta)
            }
            exec(availability_invitation.date_processes[0]['script'], funcs)
            funcs['process'](journal.client, availability_invitation)

        reminder_period = datetime.timedelta(weeks=journal.unavailable_reminder_period)
        reminder_subject = '[SLADS] Consider updating your availability for SLADS'

        ## The journal finds the preferred email in the Preferred_Emails edges to check the previous reminders
        run_reminder(datetime.datetime.now() + reminder_period + datetime.timedelta(days=1))

        messages = openreview_client.get_messages(to='andrew@sladszero.com', subject=reminder_subject)
        assert len(messages) == 1

        edge = openreview_client.get_edges(invitation='SLADS/Action_Editors/-/Assignment_Availability', tail='~Jiashun_Jin1')[0]
        assert edge.label == 'Unavailable'

        ## Run again before the next reminder is due, the previous reminder is found and no new reminder is sent
        run_reminder(datetime.datetime.fromtimestamp((edge.tmdate + messages[0]['cdate']) / 2000) + reminder_period)

        assert len(openreview_client.get_messages(to='andrew@sladszero.com', subject=reminder_subject)) == 1

        ## After two reminder periods the journal changes the availability back to available
        run_reminder(datetime.datetime.now() + 2 * reminder_period + datetime.timedelta(days=1))

        edge = openreview_client.get_edges(invitation='SLADS/Action_Editors/-/Assignment_Availability', tail='~Jiashun_Jin1')[0]
        assert edge.label == 'Available'
        assert edge.signatures == ['SLADS']
        assert len(openreview_client.get_messages(to='andrew@sladszero.com', subject='[SLADS] Your status has been changed to "Available"')) == 1

    def test_decision(self, journal, openreview_client, helpers):

        david_client = OpenReviewClient(username='david@sladsone.com', password=helpers.strong_password)
        david_anon_groups=david_client.get_groups(prefix=f'SLADS/Paper1/Reviewer_.*', signatory='~David_Box1')
        carlos_client = OpenReviewClient(username='carlos@sladsthree.com', password=helpers.strong_password)
        carlos_anon_groups=carlos_client.get_groups(prefix=f'SLADS/Paper1/Reviewer_.*', signatory='~Carlos_Gex1')


        # post official recommendations and review ratings to enable decision stage
        official_recommendation_note = carlos_client.post_note_edit(invitation=f'SLADS/Paper1/-/Official_Recommendation',
            signatures=[carlos_anon_groups[0].id],
            note=Note(
                content={
                    'claims_and_evidence': { 'value': 'Yes' },
                    'audience': { 'value': 'No' },
                    'decision_recommendation': { 'value': 'Reject' },
                    'comment': { 'value': 'I recommend this paper to be rejected because...' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=official_recommendation_note['id'])

        official_recommendation_note = david_client.post_note_edit(invitation=f'SLADS/Paper1/-/Official_Recommendation',
            signatures=[david_anon_groups[0].id],
            note=Note(
                content={
                    'claims_and_evidence': { 'value': 'No' },
                    'audience': { 'value': 'No' },
                    'decision_recommendation': { 'value': 'Reject' },
                    'comment': { 'value': 'I recommend this paper to be rejected because...' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=official_recommendation_note['id'])

        reviews=openreview_client.get_notes(invitation='SLADS/Paper1/-/Review', sort='number:asc')

        andrew_client = OpenReviewClient(username='andrew@sladszero.com', password=helpers.strong_password)
        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'SLADS/Paper1/Action_Editor_.*', signatory='~Jiashun_Jin1')

        for review in reviews:
            signature=review.signatures[0]
            rating_note=andrew_client.post_note_edit(invitation=f'{signature}/-/Rating',
                signatures=[andrew_paper1_anon_groups[0].id],
                note=Note(
                    content={
                        'rating': { 'value': 'Exceeds expectations' }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=rating_note['id'])

        # post decision
        decision_note = andrew_client.post_note_edit(invitation=f'SLADS/Paper1/-/Decision',
            signatures=[andrew_paper1_anon_groups[0].id],
            note=Note(
                content={
                    'claims_and_evidence': { 'value': 'No' },
                    'audience': { 'value': 'No' },
                    'recommendation': { 'value': 'Reject' },
                    'comment': { 'value': 'This is not a good paper' },
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=decision_note['id'])

        messages = openreview_client.get_messages(to = 'andrew@sladszero.com', subject = '[SLADS] Decision posted on submission 1: Paper title')
        assert len(messages) == 1

        # decision email should be sent to EICs too
        messages = openreview_client.get_messages(to = 'ruiyan@mail.com', subject = '[SLADS] Decision posted on submission 1: Paper title')
        assert len(messages) == 1