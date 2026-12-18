import openreview
import pytest
import time
import json
import datetime
import random
import os
import re
from openreview.api import OpenReviewClient
from openreview.api import Note
from openreview.journal import Journal
from openreview.journal import JournalRequest

class TestDMLRJournal():


    @pytest.fixture(scope="class")
    def journal(self, openreview_client, helpers):

        eic_client=OpenReviewClient(username='merve@mail.com', password=helpers.strong_password)
        eic_client.impersonate('DMLR')

        requests = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'DMLR' })

        return JournalRequest.get_journal(eic_client, requests[0].id)

    def test_setup(self, openreview_client, request_page, selenium, helpers, journal_request):

        ## Editors in Chief
        helpers.create_user('merve@mail.com', 'Merve', 'Gürel')
        ce_client = helpers.create_user('ce@mailseven.com', 'Ce', 'Zhang')

        #post journal request form
        request_form = openreview_client.post_note_edit(invitation= 'openreview.net/Support/-/Journal_Request',
            signatures = ['openreview.net/Support'],
            note = Note(
                signatures = ['openreview.net/Support'],
                content = {
                    'official_venue_name': {'value': 'Journal of Data-centric Machine Learning Research'},
                    'abbreviated_venue_name' : {'value': 'DMLR'},
                    'contact_info': {'value': 'dmlr@jmlr.org'},
                    'support_role': {'value': '~Merve_Gürel1' },
                    'editors': {'value': ['dmlr@jmlr.org', '~Ce_Zhang1'] },
                    'website': {'value': 'data.mlr.press' },
                    'settings': {
                        'value': {
                            "submission_public": False,
                            "author_anonymity": False,
                            "eic_submission_notification": True,
                            "assignment_delay": 5,
                            "submission_name": "Submission",
                            "certifications": [
                                "Featured Certification",
                                "Reproducibility Certification",
                                "Survey Certification"
                            ],
                            "eic_certifications": [
                                "Outstanding Certification"
                            ],
                            "issn": "XXXX-XXXX",
                            "website_urls": {
                                "evaluation_criteria": "https://data.mlr.press/acceptance-criteria",
                                "reviewer_guide": "https://data.mlr.press/reviewer-guidelines",
                                "editorial_policies": "https://data.mlr.press/editor-guidelines",
                                "faq": "https://data.mlr.press/"
                            },
                            "editors_email": "dmlr@jmlr.org",
                            "skip_reviewer_assignment_acknowledgement": True,
                            "skip_ac_recommendation": True,
                            "skip_camera_ready_revision": True,
                            "number_of_reviewers": 2,
                            "reviewers_max_papers": 6,
                            "ae_recommendation_period": 1,
                            "under_review_approval_period": 2,
                            "reviewer_assignment_period": 2,
                            "review_period": 4,
                            "discussion_period": 2,
                            "recommendation_period": 2,
                            "decision_period": 2,
                            "camera_ready_period": 2,
                            "camera_ready_verification_period": 1,
                            "archived_action_editors": True,
                            "expert_reviewers": True,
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
                    'venue_id': {'value': 'DMLR'}
                }
            ))

        helpers.await_queue_edit(openreview_client, deployment_edit['id'])

        for form_id in ['DMLR/-/Submission', 'DMLR/-/Revision']:
            openreview_client.post_invitation_edit(
                invitations=f'{form_id}/Form_Fields',
                signatures=['DMLR'],
                content={
                    'content': {
                        'value': {
                            "keywords": {
                            "value": {
                                "param": {
                                "type": "string",
                                "regex": "(^$)|[^;,\\n]+(,[^,\\n]+)*",
                                "optional": True,
                                "deletable": True
                                }
                            },
                            "description": "Comma separated list of keywords.",
                            "order": 6
                            }
                        }
                    }
                }
            )

        assert 'keywords' in openreview_client.get_invitation('DMLR/-/Submission').edit['note']['content']
        assert 'keywords' in openreview_client.get_invitation('DMLR/-/Revision').edit['invitation']['edit']['note']['content']
        assert openreview.tools.get_invitation(openreview_client, 'DMLR/-/Camera_Ready_Revision') is None
        assert openreview.tools.get_invitation(openreview_client, 'DMLR/-/Camera_Ready_Revision/Form_Fields') is None

        openreview_client.post_invitation_edit(
            invitations='DMLR/-/Review/Form_Fields',
            signatures=['DMLR'],
            content={
                'content': {
                    'value': {
                        "summary_of_contributions": {
                        "order": 1,
                        "description": "Brief description, in the reviewer's words, of the contributions and new knowledge presented by the submission. Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq.",
                        "value": {
                            "param": {
                            "maxLength": 200000,
                            "input": "textarea",
                            "type": "string",
                            "markdown": True
                            }
                        }
                        },
                        "strengths_and_weaknesses": {
                        "order": 2,
                        "description": "Describe the strengths of the submission, considering significance of the contribution, relation to prior work, relevance to the broader research community, quality of the research, clarity of paper, and ethical and social implications. Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq.",
                        "value": {
                            "param": {
                            "maxLength": 200000,
                            "input": "textarea",
                            "type": "string",
                            "markdown": True,
                            "fieldName": "Strengths"
                            }
                        }
                        },
                        "limitations": {
                        "order": 3,
                        "description": "List of weaknesses and limitations (if any) that you think require attention from the authors. Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq.",
                        "value": {
                            "param": {
                            "maxLength": 200000,
                            "input": "textarea",
                            "type": "string",
                            "markdown": True
                            }
                        }
                        },
                        "claims_and_evidence": {
                        "order": 4,
                        "description": "Are the claims made in the submission supported by accurate, convincing and clear evidence? (see DMLR's acceptance criteria at https://data.mlr.press/acceptance-criteria)",
                        "value": {
                            "param": {
                            "maxLength": 200000,
                            "input": "textarea",
                            "type": "string",
                            "markdown": True
                            }
                        }
                        },
                        "extended_submissions": {
                        "order": 5,
                        "description": "If the submission is extended version of a previously published work, comment whether it meets the eligibility criteria at https://data.mlr.press/acceptance-criteria.",
                        "value": {
                            "param": {
                            "maxLength": 200000,
                            "input": "textarea",
                            "type": "string",
                            "markdown": True
                            }
                        }
                        },
                        "datasets_and_benchmarks": {
                        "order": 7,
                        "description": "For datasets, is there sufficient detail on data collection and organization, availability and maintenance, and ethical and responsible use? Note that dataset submissions should include documentation and intended uses; a URL for reviewer access to the dataset; and a hosting, licensing and maintenance plan. For benchmarks, is there sufficient detail to support reproducibility?",
                        "value": {
                            "param": {
                            "maxLength": 200000,
                            "input": "textarea",
                            "type": "string",
                            "markdown": True
                            }
                        }
                        },
                        "recommendation": {
                        "order": 9,
                        "value": {
                            "param": {
                            "type": "string",
                            "enum": [
                                "4: Accept.",
                                "3: Leaning to Accept.",
                                "2: Leaning to Reject",
                                "1: Reject."
                            ],
                            "input": "radio"
                            }
                        }
                        },
                        "confidence": {
                        "order": 10,
                        "value": {
                            "param": {
                            "type": "string",
                            "enum": [
                                "3: You are very confident in your assessment.",
                                "2: You are fairly confident in your assessment.",
                                "1: You are willing to defend your assessment, but it is quite likely that you did not understand central parts of the submission or that you are unfamiliar with some pieces of related work."
                            ],
                            "input": "radio"
                            }
                        }
                        }
                    }
                }
            }
        )

        openreview_client.post_invitation_edit(
            invitations='DMLR/-/Official_Recommendation/Form_Fields',
            signatures=['DMLR'],
            content={
                'content': {
                    'value': {
                        "claims_and_evidence": { 'delete': True },
                        "audience": { 'delete': True },
                        "decision_recommendation": { 'delete': True },
                        "certification_recommendations": { 'delete': True },
                        "recommendation_confirmation": {
                            "order": 1,
                            "description": "Confirm you updated your review after rebuttal",
                            "value": {
                                "param": {
                                    "type": "string",
                                    "enum": ["Yes"],
                                    "input": "checkbox"
                                }
                            }
                        }
                    }
                }
            }
        )


        ## Action Editors
        helpers.create_user('andrew@dmlrzero.com', 'Andrew', 'Ng')

        openreview_client.add_members_to_group('DMLR/Action_Editors', '~Andrew_Ng1')

        ## Reviewers
        helpers.create_user('david@dmlrone.com', 'David', 'Bo')
        helpers.create_user('javier@dmlrtwo.com', 'Javier', 'Ba')
        helpers.create_user('carlos@dmlrthree.com', 'Carlos', 'Ge')

        ## Authors
        helpers.create_user('melisa@dmlrfour.com', 'Melisa', 'Ane')

        openreview_client.add_members_to_group('DMLR/Reviewers', ['~David_Bo1', '~Carlos_Ge1', '~Javier_Ba1'])

        ce_client.post_group_edit(
            invitation='DMLR/-/Edit',
            signatures=['DMLR/Editors_In_Chief'],
            group=openreview.api.Group(
                id='DMLR/Reviewers',
                content={
                    "official_recommendation_starts_email_template_script": {
                        'value': '''Hi {{{{fullname}}}},

Thank you for submitting your review and engaging with the authors of {short_name} submission "{submission_number}: {submission_title}".

You may now submit your official recommendation for the submission confirming you updated the review. Before doing so, make sure you have sufficiently discussed with the authors (and possibly the other reviewers and AE) any concerns you may have about the submission.

We ask that you submit your recommendation within {recommendation_period_length} weeks ({recommendation_duedate}). To do so, please follow this link: {invitation_url}

For more details and guidelines on performing your review, visit {website}.

We thank you for your essential contribution to {short_name}!

The {short_name} Editors-in-Chief
note: replies to this email will go to the AE, {assigned_action_editor}.
'''
                    }
                }
            )
        )

        journal_group = openreview_client.get_group('DMLR')
        assert 'journal_request_id' in journal_group.content and journal_group.content['journal_request_id']['value'] == request_form['note']['id']

    def test_submission(self, journal, openreview_client, test_client, helpers):

        test_client = OpenReviewClient(username='test@mail.com', password=helpers.strong_password)

        ## Post the submission 1
        submission_note_1 = test_client.post_note_edit(invitation='DMLR/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Melisa Ane']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Melisa_Ane1']},
                    'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                    'supplementary_material': { 'value': '/attachment/' + 's' * 40 +'.zip'},
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'}
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])
        note_id_1=submission_note_1['note']['id']

        messages = openreview_client.get_messages(to = 'melisa@dmlrfour.com', subject = '[DMLR] New submission to DMLR: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Melisa Ane,\n\nYour submission to DMLR has been received.\n\nSubmission Number: 1\n\nTitle: Paper title\n\nTo view the submission, click here: https://openreview.net/forum?id={note_id_1}\n\n\nPlease note that responding to this email will direct your reply to dmlr@jmlr.org.\n'''
        
        messages = openreview_client.get_messages(to = 'test@mail.com', subject = '[DMLR] New submission to DMLR: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,\n\nYour submission to DMLR has been received.\n\nSubmission Number: 1\n\nTitle: Paper title\n\nTo view the submission, click here: https://openreview.net/forum?id={note_id_1}\n\n\nPlease note that responding to this email will direct your reply to dmlr@jmlr.org.\n'''

        messages = openreview_client.get_messages(to = 'ce@mailseven.com', subject = '[DMLR] New submission to DMLR: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Ce Zhang,\n\nA new submission has been received for DMLR.\n\nTo view the submission, click here: https://openreview.net/forum?id={note_id_1}\n\n\nPlease note that responding to this email will direct your reply to dmlr@jmlr.org.\n'''


        Journal.update_affinity_scores(openreview.api.OpenReviewClient(username='openreview.net', password=helpers.strong_password), support_group_id='openreview.net/Support')

        messages = openreview_client.get_messages(to = 'test@mail.com', subject = '[DMLR] Suggest candidate Action Editor for your new DMLR submission')
        assert len(messages) == 0
        assert not openreview.tools.get_invitation(openreview_client, 'DMLR/Paper1/Action_Editors/-/Recommendation')

        author_group=openreview_client.get_group("DMLR/Paper1/Authors")
        assert author_group
        assert author_group.members == ['~SomeFirstName_User1', '~Melisa_Ane1']
        assert openreview_client.get_group("DMLR/Paper1/Reviewers")
        ae_group = openreview_client.get_group("DMLR/Paper1/Action_Editors")
        assert ae_group.readers == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Reviewers']

        note = openreview_client.get_note(note_id_1)
        assert note
        assert note.invitations == ['DMLR/-/Submission']
        assert note.readers == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Authors']
        assert note.writers == ['DMLR', 'DMLR/Paper1/Authors']
        assert note.signatures == ['DMLR/Paper1/Authors']
        assert note.content['authorids']['value'] == ['~SomeFirstName_User1', '~Melisa_Ane1']
        assert note.content['venue']['value'] == 'Submitted to DMLR'
        assert note.content['venueid']['value'] == 'DMLR/Submitted'


    def test_review_approval(self, journal, openreview_client, helpers):

        ce_client = OpenReviewClient(username='ce@mailseven.com', password=helpers.strong_password)
        andrew_client = OpenReviewClient(username='andrew@dmlrzero.com', password=helpers.strong_password)
        note_id_1 = openreview_client.get_notes(invitation='DMLR/-/Submission')[0].id

        # Assign Action Editor
        paper_assignment_edge = ce_client.post_edge(openreview.Edge(invitation='DMLR/Action_Editors/-/Assignment',
            readers=['DMLR', 'DMLR/Editors_In_Chief', '~Andrew_Ng1'],
            writers=['DMLR', 'DMLR/Editors_In_Chief'],
            signatures=['DMLR/Editors_In_Chief'],
            head=note_id_1,
            tail='~Andrew_Ng1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        ae_group = ce_client.get_group('DMLR/Paper1/Action_Editors')
        assert ae_group.members == ['~Andrew_Ng1']
        assert ae_group.readers == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Reviewers']

        note = openreview_client.get_note(note_id_1)
        assert 'assigned_action_editor' in note.content and note.content['assigned_action_editor']['value'] == '~Andrew_Ng1'
        assert 'readers' in note.content['assigned_action_editor'] and note.content['assigned_action_editor']['readers'] == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Reviewers']

        messages = journal.client.get_messages(to = 'andrew@dmlrzero.com', subject = '[DMLR] Assignment to new DMLR submission 1: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi Andrew Ng,

With this email, we request that you manage the review process for a new DMLR submission "1: Paper title".

As a reminder, DMLR Action Editors (AEs) are **expected to accept all AE requests** to manage submissions that fall within your expertise and quota. Reasonable exceptions are 1) situations where exceptional personal circumstances (e.g. vacation, health problems) render you incapable of fully performing your AE duties or 2) you have a conflict of interest with one of the authors. If any such exception applies to you, contact us at dmlr@jmlr.org.

Your first task is to make sure the submitted preprint is appropriate for DMLR and respects our submission guidelines. Clear cases of desk rejection include submissions that are not anonymized, submissions that do not use the unmodified DMLR stylefile and submissions that clearly overlap with work already published in proceedings (or currently under review for publication). If you suspect but are unsure about whether a submission might need to be desk rejected for any other reasons (e.g. lack of fit with the scope of DMLR or lack of technical depth), please email us.

Please follow this link to perform this task: https://openreview.net/forum?id={note_id_1}&invitationId=DMLR/Paper1/-/Review_Approval

If you think the submission can continue through DMLR's review process, click the button "Under Review". Otherwise, click on "Desk Reject". Once the submission has been confirmed, then the review process will begin, and your next step will be to assign 2 reviewers to the paper. You will get a follow up email when OpenReview is ready for you to assign these 2 reviewers.

We thank you for your essential contribution to DMLR!

The DMLR Editors-in-Chief


Please note that responding to this email will direct your reply to dmlr@jmlr.org.
'''

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'DMLR/Paper1/Action_Editor_.*', signatory='~Andrew_Ng1')
        assert len(andrew_paper1_anon_groups) == 1
        andrew_paper1_anon_group = andrew_paper1_anon_groups[0]        
        assert andrew_paper1_anon_group.readers == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Reviewers', andrew_paper1_anon_group.id]

        ## Accept the submission 1
        under_review_note = andrew_client.post_note_edit(invitation= 'DMLR/Paper1/-/Review_Approval',
                                    signatures=[andrew_paper1_anon_group.id],
                                    note=Note(content={
                                        'under_review': { 'value': 'Appropriate for Review' }
                                    }))

        helpers.await_queue_edit(openreview_client, edit_id=under_review_note['id'])

        note = andrew_client.get_note(note_id_1)
        assert note
        assert note.invitations == ['DMLR/-/Submission', 'DMLR/-/Edit', 'DMLR/-/Under_Review']
        assert note.readers == ['DMLR', 'DMLR/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']
        assert note.writers == ['DMLR', 'DMLR/Paper1/Authors']
        assert note.signatures == ['DMLR/Paper1/Authors']
        assert note.content['authorids']['value'] == ['~SomeFirstName_User1', '~Melisa_Ane1']
        assert note.content['venue']['value'] == 'Under review for DMLR'
        assert note.content['venueid']['value'] == 'DMLR/Under_Review'
        assert note.content['assigned_action_editor']['value'] == '~Andrew_Ng1'
        assert 'readers' not in note.content['assigned_action_editor']
        assert note.content['_bibtex']['value'] == '''@article{
anonymous''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''paper,
title={Paper title},
author={Anonymous},
journal={Submitted to Journal of Data-centric Machine Learning Research},
year={''' + str(datetime.datetime.today().year) + '''},
url={https://openreview.net/forum?id=''' + note_id_1 + '''},
note={Under review}
}'''

        ae_group = ce_client.get_group('DMLR/Paper1/Action_Editors')
        assert ae_group.members == ['~Andrew_Ng1']
        assert ae_group.readers == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'DMLR/Paper1/Action_Editor_.*', signatory='~Andrew_Ng1')
        assert len(andrew_paper1_anon_groups) == 1
        andrew_paper1_anon_group = andrew_paper1_anon_groups[0]        
        assert andrew_paper1_anon_group.readers == ['DMLR', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors', andrew_paper1_anon_group.id]

        edits = openreview_client.get_note_edits(note.id, invitation='DMLR/-/Under_Review')
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        invitations = openreview_client.get_invitations(prefix='DMLR/Paper', replyForum=note_id_1)
        assert "DMLR/Paper1/-/Revision"  in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Withdrawal"  in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Review" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Volunteer_to_Review" not in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Public_Comment" not in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Official_Comment" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Moderation" not in [i.id for i in invitations]

        edits = openreview_client.get_note_edits(note.id)
        assert len(edits) == 3
        for edit in edits:
            assert edit.readers == ['DMLR', 'DMLR/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']

    def test_review(self, journal, openreview_client, helpers):

        ce_client = OpenReviewClient(username='ce@mailseven.com', password=helpers.strong_password)
        andrew_client = OpenReviewClient(username='andrew@dmlrzero.com', password=helpers.strong_password)
        note_id_1 = openreview_client.get_notes(invitation='DMLR/-/Submission')[0].id

        david_client = OpenReviewClient(username='david@dmlrone.com', password=helpers.strong_password)
        carlos_client = OpenReviewClient(username='carlos@dmlrthree.com', password=helpers.strong_password)

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'DMLR/Paper1/Action_Editor_.*', signatory='~Andrew_Ng1')
        assert len(andrew_paper1_anon_groups) == 1
        andrew_paper1_anon_group = andrew_paper1_anon_groups[0]

        # add David Belanger again
        paper_assignment_edge = paper_assignment_edge = andrew_client.post_edge(openreview.Edge(invitation='DMLR/Reviewers/-/Assignment',
            readers=["DMLR", "DMLR/Paper1/Action_Editors", '~David_Bo1'],
            nonreaders=["DMLR/Paper1/Authors"],
            writers=["DMLR", "DMLR/Paper1/Action_Editors"],
            signatures=[andrew_paper1_anon_group.id],
            head=note_id_1,
            tail='~David_Bo1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        messages = journal.client.get_messages(to = 'david@dmlrone.com', subject = '[DMLR] Assignment to review new DMLR submission 1: Paper title')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi David Bo,

With this email, we request that you submit, within 4 weeks ({(datetime.datetime.now() + datetime.timedelta(weeks = 4)).strftime("%b %d")}) a review for your newly assigned DMLR submission "1: Paper title".

Please acknowledge on OpenReview that you have received this review assignment by following this link: https://openreview.net/forum?id={note_id_1}

As a reminder, reviewers are **expected to accept all assignments** for submissions that fall within their expertise and annual quota (6 papers). Acceptable exceptions are 1) if you have an active, unsubmitted review for another DMLR submission or 2) situations where exceptional personal circumstances (e.g. vacation, health problems) render you incapable of performing your reviewing duties. Based on the above, if you think you should not review this submission, contact your AE directly (you can do so by leaving a comment on OpenReview, with only the Action Editor as Reader).

To submit your review, please follow this link: https://openreview.net/forum?id={note_id_1}&invitationId=DMLR/Paper1/-/Review or check your tasks in the Reviewers Console: https://openreview.net/group?id=DMLR/Reviewers#reviewer-tasks

Once submitted, your review will become privately visible to the authors and AE. Then, as soon as 2 reviews have been submitted, all reviews will become visible to all the reviewers. For more details and guidelines on performing your review, visit data.mlr.press.

We thank you for your essential contribution to DMLR!

The DMLR Editors-in-Chief
note: replies to this email will go to the AE, Andrew Ng.


Please note that responding to this email will direct your reply to andrew@dmlrzero.com.
'''
        assert messages[0]['content']['replyTo'] == 'andrew@dmlrzero.com'

        assert openreview.tools.get_invitation(openreview_client, 'DMLR/Reviewers/-/~David_Bo1/Responsibility/Acknowledgement')
        assert not openreview.tools.get_invitation(openreview_client, 'DMLR/Paper1/Reviewers/-/~David_Bo1/Assignment/Acknowledgement')

        ## Carlos Gardel
        paper_assignment_edge = andrew_client.post_edge(openreview.Edge(invitation='DMLR/Reviewers/-/Assignment',
            readers=["DMLR", "DMLR/Paper1/Action_Editors", '~Carlos_Ge1'],
            nonreaders=["DMLR/Paper1/Authors"],
            writers=["DMLR", "DMLR/Paper1/Action_Editors"],
            signatures=[andrew_paper1_anon_group.id],
            head=note_id_1,
            tail='~Carlos_Ge1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        reviewerrs_group = ce_client.get_group('DMLR/Paper1/Reviewers')
        assert reviewerrs_group.members == ['~David_Bo1', '~Carlos_Ge1']

        david_anon_groups=david_client.get_groups(prefix='DMLR/Paper1/Reviewer_.*', signatory='~David_Bo1')
        assert len(david_anon_groups) == 1

        ## Post a review edit
        david_review_note = david_client.post_note_edit(invitation='DMLR/Paper1/-/Review',
            signatures=[david_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'limitations': { 'value': 'limitations' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'extended_submissions': { 'value': 'extended_submissions' },
                    'audience': { 'value': 'Yes' },
                    'datasets_and_benchmarks': { 'value': 'datasets_and_benchmarks' },
                    'recommendation': { 'value': '4: Accept.' },
                    'confidence': { 'value': '3: You are very confident in your assessment.' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=david_review_note['id'], process_index=0) ## process and post process
        helpers.await_queue_edit(openreview_client, edit_id=david_review_note['id'], process_index=1) ## process and post process

        carlos_anon_groups=carlos_client.get_groups(prefix='DMLR/Paper1/Reviewer_.*', signatory='~Carlos_Ge1')
        assert len(carlos_anon_groups) == 1

        ## Post a review edit
        carlos_review_note = carlos_client.post_note_edit(invitation='DMLR/Paper1/-/Review',
            signatures=[carlos_anon_groups[0].id],
            note=Note(
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'limitations': { 'value': 'limitations' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'extended_submissions': { 'value': 'extended_submissions' },
                    'audience': { 'value': 'Yes' },
                    'datasets_and_benchmarks': { 'value': 'datasets_and_benchmarks' },
                    'recommendation': { 'value': '4: Accept.' },
                    'confidence': { 'value': '3: You are very confident in your assessment.' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=carlos_review_note['id'], process_index=0) ## process and post process
        helpers.await_queue_edit(openreview_client, edit_id=carlos_review_note['id'], process_index=1) ## process and post process

        ## All the reviewes should be visible to all the reviewers now
        reviews=openreview_client.get_notes(forum=note_id_1, invitation='DMLR/Paper1/-/Review', sort= 'number:asc')
        assert len(reviews) == 2
        assert reviews[0].readers == ['DMLR/Editors_In_Chief', 'DMLR/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']
        assert reviews[0].signatures == [david_anon_groups[0].id]
        assert reviews[1].readers == ['DMLR/Editors_In_Chief', 'DMLR/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']
        assert reviews[1].signatures == [carlos_anon_groups[0].id]

        ## Post a review edit
        carlos_review_note = carlos_client.post_note_edit(invitation='DMLR/Paper1/-/Review',
            signatures=[carlos_anon_groups[0].id],
            note=Note(
                id=carlos_review_note['note']['id'],
                content={
                    'summary_of_contributions': { 'value': 'summary_of_contributions VERSION 2' },
                    'strengths_and_weaknesses': { 'value': 'strengths_and_weaknesses' },
                    'requested_changes': { 'value': 'requested_changes' },
                    'limitations': { 'value': 'limitations' },
                    'broader_impact_concerns': { 'value': 'broader_impact_concerns' },
                    'claims_and_evidence': { 'value': 'Yes' },
                    'extended_submissions': { 'value': 'extended_submissions' },
                    'audience': { 'value': 'Yes' },
                    'datasets_and_benchmarks': { 'value': 'datasets_and_benchmarks' },
                    'recommendation': { 'value': '4: Accept.' },
                    'confidence': { 'value': '3: You are very confident in your assessment.' }
                }
            )
        )

        review_note = carlos_client.get_note(carlos_review_note['note']['id'])
        assert review_note.content['summary_of_contributions']['value'] == 'summary_of_contributions VERSION 2'
        assert review_note.readers == ['DMLR/Editors_In_Chief', 'DMLR/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']

        invitations = openreview_client.get_invitations(replyForum=note_id_1, prefix='DMLR/Paper1')
        assert len(invitations) == 6
        assert "DMLR/Paper1/-/Official_Comment" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Review" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Revision" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Withdrawal" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Desk_Rejection" in [i.id for i in invitations]
        assert "DMLR/Paper1/-/Official_Recommendation" in [i.id for i in invitations]

        official_comment_invitation = openreview_client.get_invitation("DMLR/Paper1/-/Official_Comment")
        assert official_comment_invitation.edit['note']['readers']['param']['items'] == [
            {
                "value": "DMLR/Editors_In_Chief",
                "optional": True
            },
            {
                "value": "DMLR/Action_Editors",
                "optional": True
            },
            {
                "value": "DMLR/Paper1/Action_Editors",
                "optional": True
            },
            {
                "value": "DMLR/Paper1/Reviewers",
                "optional": True
            },
            {
                "inGroup": "DMLR/Paper1/Reviewers",
                "optional": True
            },
            {
                "value": "DMLR/Paper1/Authors",
                "optional": True
            }
        ]

        ## Make a comment before approving the submission to be under review
        comment_note = carlos_client.post_note_edit(invitation='DMLR/Paper1/-/Official_Comment',
            signatures=[carlos_anon_groups[0].id],
            note=Note(
                signatures=[carlos_anon_groups[0].id],
                readers=['DMLR/Editors_In_Chief', 'DMLR/Action_Editors', carlos_anon_groups[0].id],
                forum=note_id_1,
                replyto=note_id_1,
                content={
                    'comment': { 'value': 'My review was posted thanks for your patiente' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_note['id'])               

        messages = openreview_client.get_messages(to = 'andrew@dmlrzero.com', subject = '[DMLR] Official Comment posted on submission 1: Paper title')
        assert len(messages) == 1
        assert 'Hi Andrew Ng,\n\nAn official comment has been posted on a submission for which you are an Action Editor.\n\nSubmission: Paper title\nTitle: \nComment: My review was posted thanks for your patiente\n\nTo view the official comment, click here' in messages[0]['content']['text']


        assert openreview.tools.get_invitation(openreview_client, 'DMLR/Paper1/-/Official_Recommendation')

    def test_official_recommendation(self, journal, openreview_client, helpers):

        venue_id = 'DMLR'
        andrew_client = OpenReviewClient(username='andrew@dmlrzero.com', password=helpers.strong_password)
        ce_client = OpenReviewClient(username='ce@mailseven.com', password=helpers.strong_password)
        david_client = OpenReviewClient(username='david@dmlrone.com', password=helpers.strong_password)
        carlos_client = OpenReviewClient(username='carlos@dmlrthree.com', password=helpers.strong_password)
        note_id_1 = openreview_client.get_notes(invitation='DMLR/-/Submission')[0].id
        
        ce_client.post_invitation_edit(
            invitations='DMLR/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(id=f'{venue_id}/Paper1/-/Official_Recommendation',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 1000,
                signatures=['DMLR/Editors_In_Chief']
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/Paper1/-/Official_Recommendation-0-0')

        messages = openreview_client.get_messages(to = 'david@dmlrone.com', subject = '[DMLR] Submit official recommendation for DMLR submission 1: Paper title')
        assert len(messages) == 1
        assert 'You may now submit your official recommendation for the submission confirming you updated the review' in messages[0]['content']['text']

        messages = openreview_client.get_messages(to = 'test@mail.com', subject = '[DMLR] Discussion period ended for DMLR submission 1: Paper title')
        assert len(messages) == 1

        david_anon_groups=david_client.get_groups(prefix='DMLR/Paper1/Reviewer_.*', signatory='~David_Bo1')
        assert len(david_anon_groups) == 1

        ## Post a review recommendation
        official_recommendation_note = david_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Official_Recommendation',
            signatures=[david_anon_groups[0].id],
            note=Note(
                content={
                    'recommendation_confirmation': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=official_recommendation_note['id'])

        carlos_anon_groups=carlos_client.get_groups(prefix='DMLR/Paper1/Reviewer_.*', signatory='~Carlos_Ge1')
        assert len(carlos_anon_groups) == 1

        official_recommendation_note = carlos_client.post_note_edit(invitation=f'{venue_id}/Paper1/-/Official_Recommendation',
            signatures=[carlos_anon_groups[0].id],
            note=Note(
                content={
                    'recommendation_confirmation': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=official_recommendation_note['id']) 
    
    def test_decision(self, journal, openreview_client, helpers):

        ce_client = OpenReviewClient(username='ce@mailseven.com', password=helpers.strong_password)
        andrew_client = OpenReviewClient(username='andrew@dmlrzero.com', password=helpers.strong_password)
        note_id_1 = openreview_client.get_notes(invitation='DMLR/-/Submission')[0].id
        reviews=openreview_client.get_notes(forum=note_id_1, invitation='DMLR/Paper1/-/Review', sort= 'number:asc')

        andrew_paper1_anon_groups = andrew_client.get_groups(prefix=f'DMLR/Paper1/Action_Editor_.*', signatory='~Andrew_Ng1')
        assert len(andrew_paper1_anon_groups) == 1
        andrew_paper1_anon_group = andrew_paper1_anon_groups[0]

        for review in reviews:
            signature=review.signatures[0]
            rating_note=andrew_client.post_note_edit(invitation=f'{signature}/-/Rating',
                signatures=[andrew_paper1_anon_group.id],
                note=Note(
                    content={
                        'rating': { 'value': 'Exceeds expectations' }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=rating_note['id'])

            assert rating_note['note']['readers'] == ['DMLR/Editors_In_Chief', 'DMLR/Action_Editors']

        decision_note = andrew_client.post_note_edit(invitation='DMLR/Paper1/-/Decision',
            signatures=[andrew_paper1_anon_group.id],
            note=Note(
                content={
                    'claims_and_evidence': { 'value': 'Accept as is' },
                    'audience': { 'value': 'Accept as is' },
                    'recommendation': { 'value': 'Accept as is' },
                    'comment': { 'value': 'This is a nice paper!' },
                    'certifications': { 'value': ['Featured Certification', 'Reproducibility Certification'] }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=decision_note['id'])

        messages = openreview_client.get_messages(to = 'andrew@dmlrzero.com', subject = '[DMLR] Decision posted on submission 1: Paper title')
        assert len(messages) == 1

        # assert EICs do not get decision notification
        messages = openreview_client.get_messages(to = 'ce@mailseven.com', subject = '[DMLR] Decision posted on submission 1: Paper title')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to = 'dmlr@jmlr.org', subject = '[DMLR] Decision posted on submission 1: Paper title')
        assert len(messages) == 0

        decision_note = andrew_client.get_note(decision_note['note']['id'])
        assert decision_note.readers == ["DMLR/Editors_In_Chief", "DMLR/Paper1/Action_Editors"]

        ## EIC approves the decision
        approval_note = ce_client.post_note_edit(invitation='DMLR/Paper1/-/Decision_Approval',
                            signatures=['DMLR/Editors_In_Chief'],
                            note=Note(
                                content= {
                                    'approval': { 'value': 'I approve the AE\'s decision.' },
                                    'comment_to_the_AE': { 'value': 'I agree with the AE' }
                                }
                            ))

        helpers.await_queue_edit(openreview_client, edit_id=approval_note['id'])


        decision_note = ce_client.get_note(decision_note.id)
        assert decision_note.readers == ['DMLR/Editors_In_Chief', 'DMLR/Action_Editors', 'DMLR/Paper1/Reviewers', 'DMLR/Paper1/Authors']
        assert decision_note.nonreaders == []

        helpers.await_queue_edit(openreview_client, invitation='DMLR/-/Accepted')

        note = openreview_client.get_note(note_id_1)
        assert note
        assert note.forum == note_id_1
        assert note.replyto is None
        assert note.pdate
        assert note.invitations == ['DMLR/-/Submission', 'DMLR/-/Edit', 'DMLR/-/Under_Review', 'DMLR/-/Accepted']
        assert note.readers == ['everyone']
        assert note.writers == ['DMLR']
        assert note.signatures == ['DMLR/Paper1/Authors']
        assert note.content['authorids']['value'] == ['~SomeFirstName_User1', '~Melisa_Ane1']
        assert note.content['authors']['value'] == ['SomeFirstName User', 'Melisa Ane']
        # Check with cArlos
        assert note.content['authorids'].get('readers') is None
        assert note.content['authors'].get('readers') is None
        assert note.content['venue']['value'] == 'Accepted by DMLR'
        assert note.content['venueid']['value'] == 'DMLR'
        assert note.content['title']['value'] == 'Paper title'
        assert note.content['abstract']['value'] == 'Paper abstract'
        assert note.content['certifications']['value'] == ['Featured Certification', 'Reproducibility Certification']
        assert note.content['_bibtex']['value'] == '''@article{
user''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''paper,
title={Paper title},
author={SomeFirstName User and Melisa Ane},
journal={Journal of Data-centric Machine Learning Research},
issn={XXXX-XXXX},
year={''' + str(datetime.datetime.today().year) + '''},
url={https://openreview.net/forum?id=''' + note_id_1 + '''},
note={Featured Certification, Reproducibility Certification}
}'''

        reviews = openreview_client.get_notes(forum=note_id_1, invitation='DMLR/Paper1/-/Review', sort= 'number:asc')

        for review in reviews:
            assert review.readers == ['everyone']
            assert review.signatures == [review.signatures[0]]

        ## disable_comments_after_decision_approval is not set, so the comment invitation stays open after the decision is approved and the paper is accepted
        assert openreview_client.get_invitation('DMLR/Paper1/-/Official_Comment').expdate is None

        ## Reviewers can still comment
        carlos_client = OpenReviewClient(username='carlos@dmlrthree.com', password=helpers.strong_password)
        carlos_anon_group = carlos_client.get_groups(prefix='DMLR/Paper1/Reviewer_.*', signatory='~Carlos_Ge1')[0]
        comment_note = carlos_client.post_note_edit(invitation='DMLR/Paper1/-/Official_Comment',
            signatures=[carlos_anon_group.id],
            note=Note(
                signatures=[carlos_anon_group.id],
                readers=['DMLR/Editors_In_Chief', 'DMLR/Paper1/Action_Editors', carlos_anon_group.id],
                forum=note_id_1,
                replyto=note_id_1,
                content={
                    'comment': { 'value': 'Congratulations on the acceptance.' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_note['id'])

        ## Authors can still comment
        test_client = OpenReviewClient(username='test@mail.com', password=helpers.strong_password)
        comment_note = test_client.post_note_edit(invitation='DMLR/Paper1/-/Official_Comment',
            signatures=['DMLR/Paper1/Authors'],
            note=Note(
                signatures=['DMLR/Paper1/Authors'],
                readers=['DMLR/Editors_In_Chief', 'DMLR/Paper1/Action_Editors', 'DMLR/Paper1/Authors'],
                forum=note_id_1,
                replyto=note_id_1,
                content={
                    'comment': { 'value': 'Thank you to the reviewers and the action editor.' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_note['id'])

        journal.invitation_builder.expire_paper_invitations(note)
        journal.invitation_builder.expire_reviewer_responsibility_invitations()

    def test_journal_settings_issn(self, journal, openreview_client, helpers):

        ## the deployment copies the ISSN from the request settings to the venue group, where the EICs edit it with Journal_Settings
        assert openreview_client.get_group('DMLR').content['issn']['value'] == 'XXXX-XXXX'
        assert openreview_client.get_invitation('DMLR/-/Journal_Settings')
        assert '<li><a href="/group/edit?id=\' + VENUE_ID + \'">Journal Settings</a></li>' in openreview_client.get_group('DMLR/Editors_In_Chief').web

        merve_client = OpenReviewClient(username='merve@mail.com', password=helpers.strong_password)
        merve_client.post_group_edit(
            invitation='DMLR/-/Journal_Settings',
            content={
                'issn': { 'value': '2789-1234' }
            }
        )

        ## the fixture's Journal read the venue group before the edit and keeps it; a process function builds
        ## a new Journal each time it runs, so build one the same way to see the edit
        assert journal.get_issn() == 'XXXX-XXXX'
        journal = JournalRequest.get_journal(journal.client, journal.request_form_id)

        ## the ISSN is read from the venue group, the request settings still have the value used at deployment
        assert openreview_client.get_group('DMLR').content['issn']['value'] == '2789-1234'
        assert journal.settings['issn'] == 'XXXX-XXXX'
        assert journal.get_issn() == '2789-1234'

        ## the BibTeX of the accepted submission uses the edited ISSN
        note = openreview_client.get_notes(invitation='DMLR/-/Submission', number=1)[0]
        assert journal.get_bibtex(note, journal.accepted_venue_id, certifications=note.content['certifications']['value']) == '''@article{
user''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''paper,
title={Paper title},
author={SomeFirstName User and Melisa Ane},
journal={Journal of Data-centric Machine Learning Research},
issn={2789-1234},
year={''' + str(datetime.datetime.today().year) + '''},
url={https://openreview.net/forum?id=''' + note.id + '''},
note={Featured Certification, Reproducibility Certification}
}'''
        journal.invitation_builder.expire_assignment_availability_invitations()

    def test_journal_settings_periods(self, journal, openreview_client, helpers):

        ## the deployment copies the periods from the request settings to the venue group
        venue_group_content = openreview_client.get_group('DMLR').content
        assert venue_group_content['ae_recommendation_period']['value'] == 1
        assert venue_group_content['under_review_approval_period']['value'] == 2
        assert venue_group_content['reviewer_assignment_period']['value'] == 2
        assert venue_group_content['decision_period']['value'] == 2
        assert venue_group_content['camera_ready_period']['value'] == 2
        assert venue_group_content['camera_ready_verification_period']['value'] == 1

        ## an edit that only gives one setting changes that setting and keeps the others, the ISSN included
        merve_client = OpenReviewClient(username='merve@mail.com', password=helpers.strong_password)
        merve_client.post_group_edit(
            invitation='DMLR/-/Journal_Settings',
            content={
                'decision_period': { 'value': 3 }
            }
        )

        venue_group_content = openreview_client.get_group('DMLR').content
        assert venue_group_content['decision_period']['value'] == 3
        assert venue_group_content['ae_recommendation_period']['value'] == 1
        assert venue_group_content['under_review_approval_period']['value'] == 2
        assert venue_group_content['reviewer_assignment_period']['value'] == 2
        assert venue_group_content['camera_ready_period']['value'] == 2
        assert venue_group_content['camera_ready_verification_period']['value'] == 1
        assert venue_group_content['issn']['value'] == '2789-1234'

        ## a period has to be at least one week
        with pytest.raises(openreview.OpenReviewException):
            merve_client.post_group_edit(
                invitation='DMLR/-/Journal_Settings',
                content={
                    'camera_ready_period': { 'value': 0 }
                }
            )

        ## a Journal built the way process functions build it reads the edited period from the venue group,
        ## the request settings still have the value used at deployment
        journal = JournalRequest.get_journal(journal.client, journal.request_form_id)
        assert journal.settings['decision_period'] == 2
        assert journal.get_decision_period_length() == 3
        assert journal.get_camera_ready_period_length() == 2

    def test_journal_settings_expertise_model(self, journal, openreview_client, helpers):

        ## the journal doesn't set expertise_model, so the deployment copies the default to the venue group
        assert openreview_client.get_group('DMLR').content['expertise_model']['value'] == 'specter2+scincl'

        merve_client = OpenReviewClient(username='merve@mail.com', password=helpers.strong_password)
        merve_client.post_group_edit(
            invitation='DMLR/-/Journal_Settings',
            content={
                'expertise_model': { 'value': 'specter2' }
            }
        )

        ## the edit keeps the periods edited before
        venue_group_content = openreview_client.get_group('DMLR').content
        assert venue_group_content['expertise_model']['value'] == 'specter2'
        assert venue_group_content['decision_period']['value'] == 3

        ## only the models the expertise API supports can be selected
        with pytest.raises(openreview.OpenReviewException):
            merve_client.post_group_edit(
                invitation='DMLR/-/Journal_Settings',
                content={
                    'expertise_model': { 'value': 'unknown_model' }
                }
            )

        ## a Journal built the way process functions build it requests expertise with the edited model,
        ## the request settings still give the default used at deployment
        journal = JournalRequest.get_journal(journal.client, journal.request_form_id)
        assert journal.settings.get('expertise_model', 'specter2+scincl') == 'specter2+scincl'
        assert journal.get_expertise_model() == 'specter2'

    def test_journal_settings_eic_notifications(self, journal, openreview_client, helpers):

        ## the journal turns on the submission notification and leaves the decision notification off by default
        venue_group_content = openreview_client.get_group('DMLR').content
        assert venue_group_content['eic_submission_notification']['value'] == True
        assert venue_group_content['eic_decision_notification']['value'] == False

        ## one edit can change several settings
        merve_client = OpenReviewClient(username='merve@mail.com', password=helpers.strong_password)
        merve_client.post_group_edit(
            invitation='DMLR/-/Journal_Settings',
            content={
                'eic_submission_notification': { 'value': False },
                'eic_decision_notification': { 'value': True }
            }
        )

        ## False is stored as a value, the ? only leaves out settings the edit doesn't give
        venue_group_content = openreview_client.get_group('DMLR').content
        assert venue_group_content['eic_submission_notification']['value'] == False
        assert venue_group_content['eic_decision_notification']['value'] == True
        assert venue_group_content['expertise_model']['value'] == 'specter2'

        ## a Journal built the way process functions build it reads the edited notifications
        journal = JournalRequest.get_journal(journal.client, journal.request_form_id)
        assert journal.settings['eic_submission_notification'] == True
        assert journal.should_eic_submission_notification() == False
        assert journal.should_notify_eics_for_decisions() == True

    def test_submission_license(self, journal, openreview_client, helpers):

        ## the journal doesn't set submission_license, so every submission gets the default license
        assert openreview_client.get_invitation('DMLR/-/Submission').edit['note']['license'] == 'CC BY-SA 4.0'

        merve_client = OpenReviewClient(username='merve@mail.com', password=helpers.strong_password)

        ## the selected licenses are the options the authors choose from when they submit
        merve_client.post_invitation_edit(
            invitations='DMLR/-/Submission/License',
            signatures=['DMLR'],
            content={
                'license': {
                    'value': [
                        {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'},
                        {'value': 'CC BY-NC 4.0', 'description': 'CC BY-NC 4.0'}
                    ]
                }
            }
        )

        assert openreview_client.get_invitation('DMLR/-/Submission').edit['note']['license'] == {
            'param': {
                'enum': [
                    {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'},
                    {'value': 'CC BY-NC 4.0', 'description': 'CC BY-NC 4.0'}
                ]
            }
        }

        ## editing the form fields keeps the license
        merve_client.post_invitation_edit(
            invitations='DMLR/-/Submission/Form_Fields',
            signatures=['DMLR'],
            content={
                'content': {
                    'value': {
                        'keywords': {
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '(^$)|[^;,\\n]+(,[^,\\n]+)*',
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'description': 'Comma separated list of keywords.',
                            'order': 6
                        }
                    }
                }
            }
        )

        assert openreview_client.get_invitation('DMLR/-/Submission').edit['note']['license']['param']['enum'] == [
            {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'},
            {'value': 'CC BY-NC 4.0', 'description': 'CC BY-NC 4.0'}
        ]

        ## a single license is still a choice, with one option
        merve_client.post_invitation_edit(
            invitations='DMLR/-/Submission/License',
            signatures=['DMLR'],
            content={
                'license': {
                    'value': [
                        {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}
                    ]
                }
            }
        )

        assert openreview_client.get_invitation('DMLR/-/Submission').edit['note']['license'] == {
            'param': {
                'enum': [
                    {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}
                ]
            }
        }
