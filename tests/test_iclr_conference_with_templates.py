import pytest
import datetime
import openreview
import os
import csv
import random
import re
from selenium.webdriver.common.by import By

class TestSimpleDualAnonymous():

    def test_setup(self, openreview_client, helpers):
        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'

        helpers.create_user('programchair@iclr.cc', 'ProgramChair', 'ICLROne')
        helpers.create_user('reviewer_one@iclr.cc', 'Reviewer', 'ICLROne')
        helpers.create_user('reviewer_two@iclr.cc', 'Reviewer', 'ICLRTwo')
        helpers.create_user('reviewer_three@iclr.cc', 'Reviewer', 'ICLRThree')
        helpers.create_user('areachair_one@iclr.cc', 'AC', 'ICLROne')
        helpers.create_user('areachair_two@iclr.cc', 'AC', 'ICLRTwo')
        helpers.create_user('senioractioneditor_one@iclr.cc', 'SAE', 'ICLROne', institution=['iclr.cc', 'smith.edu'])
        helpers.create_user('senioractioneditor_two@iclr.cc', 'SAE', 'ICLRTwo')
        helpers.create_user('rejected_author@iclr.cc', 'Rejected', 'Author')

        # Reject author profile
        openreview_client.moderate_profile('~Rejected_Author1', 'reject')

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        assert openreview_client.get_invitation('openreview.net/-/Edit')
        assert openreview_client.get_group('openreview.net/Support/Venue_Request')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/-/Conference_Review_Workflow')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Comment')

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=2)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_ICLROne1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'International Conference on Learning Representations' },
                    'abbreviated_venue_name': { 'value': 'ICLR 2026' },
                    'venue_website_url': { 'value': 'https://iclr.cc/Conferences/2026' },
                    'location': { 'value': 'Minnetonka, Minnesota' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_ICLROne1'] },
                    'contact_email': { 'value': 'iclr2026.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'full_submission_deadline': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3)) },
                    'area_chairs_support': { 'value': True },
                    'senior_area_chairs_support': { 'value': True },
                    'ethics_review_support': { 'value': True },
                    'expected_submissions': { 'value': 12000 },
                    'venue_organizer_agreement': {
                        'value': [
                            'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.',
                            'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.',
                            'When assembling our group of reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)',
                            'We acknowledge that, if our venue\'s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.',
                            'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.',
                            'We will treat the OpenReview staff with kindness and consideration.',
                            'We acknowledge that authors and reviewers will be required to share their preferred email.',
                            'We acknowledge that certain metadata for accepted papers, specifically the paper title, abstract and author list, will be publicly released on OpenReview.',
                            ]
                    }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=request['id'])

        # deploy the venue
        edit = openreview_client.post_note_edit(invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=[support_group_id],
            note=openreview.api.Note(
                id=request['note']['id'],
                content={
                    'venue_id': { 'value': 'ICLR.cc/2026/Conference' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference')

        assert 'preferred_emails_groups' in group.content and group.content['preferred_emails_groups']['value'] == [
            'ICLR.cc/2026/Conference/Reviewers',
            'ICLR.cc/2026/Conference/Authors',
            'ICLR.cc/2026/Conference/Area_Chairs',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]
        assert 'preferred_emails_id' in group.content and group.content['preferred_emails_id']['value'] == 'ICLR.cc/2026/Conference/-/Preferred_Emails'
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Preferred_Emails')
        assert invitation

        assert group.content['senior_area_chair_roles']['value'] == ['Senior_Area_Chairs']
        assert group.content['senior_area_chairs_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs'
        assert group.content['senior_area_chairs_assignment_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment'
        assert group.content['senior_area_chairs_affinity_score_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Affinity_Score'
        assert group.content['senior_area_chairs_name']['value'] == 'Senior_Area_Chairs'
        assert group.content['sac_paper_assignments']['value'] == False
        assert group.content['senior_area_chairs_conflict_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Conflict'
        assert group.content['ethics_chairs_id']['value'] == 'ICLR.cc/2026/Conference/Ethics_Chairs'
        assert group.content['ethics_chairs_name']['value'] == 'Ethics_Chairs'
        assert group.content['ethics_reviewers_id']['value'] == 'ICLR.cc/2026/Conference/Ethics_Reviewers'
        assert group.content['ethics_reviewer_roles']['value'] == ['Ethics_Reviewers']
        assert group.content['ethics_reviewers_name']['value'] == 'Ethics_Reviewers'
        assert group.content['anon_ethics_reviewer_name']['value'] == 'Ethics_Reviewer_'
        # the ethics reviewers' message and matching invitations are hidden from the workflow timeline, like the reviewers' ones
        assert 'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Message' in group.content['exclusion_workflow_invitations']['value']
        assert 'ICLR.cc/2026/Conference/Ethics_Chairs/-/Message' in group.content['exclusion_workflow_invitations']['value']
        assert '/ICLR.cc/2026/Conference/Ethics_Reviewers/-/(?!Submission_Group$|Bid|Conflict|Affinity_Score|Review_Count|Review_Assignment_Count|Review_Days_Late|Recruitment|Assignment|Registration).*/' in group.content['exclusion_workflow_invitations']['value']
        # the ethics review stage is configured before the venue setup
        assert group.content['ethics_review_name']['value'] == 'Ethics_Review'
        assert group.content['release_submissions_to_ethics_chairs']['value'] == True

        # flagging a submission creates its ethics reviewers group and ethics review invitation
        assert openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Ethics_Review_Flag')
        assert openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Submission_Group')
        invitation = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Ethics_Review')
        assert invitation and invitation.content['source']['value']['content'] == { 'flagged_for_ethics_review': True }

        # the ethics invitations can be configured from the workflow timeline
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Review').description
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Ethics_Reviewers/-/Submission_Group').description
        for invitation_id in [
            'ICLR.cc/2026/Conference/-/Ethics_Review/Form_Fields',
            'ICLR.cc/2026/Conference/-/Ethics_Review/Readers',
            'ICLR.cc/2026/Conference/-/Ethics_Review/Dates',
            'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Submission_Group/Deanonymizers',
            'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Submission_Group/Dates'
        ]:
            assert openreview.tools.get_invitation(openreview_client, invitation_id), f'{invitation_id} not found'
        # ethics review notifications are fixed, so there is no notifications edit
        assert not openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Ethics_Review/Notifications')

        # the ethics committee can be selected as readers of the ethics reviews and deanonymizers of the ethics reviewers
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Review/Readers')
        reader_options = [item['value'] for item in invitation.edit['content']['readers']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Ethics_Chairs' in reader_options
        assert 'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Ethics_Reviewers' in reader_options
        assert 'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Ethics_Reviewers/Submitted' in reader_options
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Ethics_Reviewers/-/Submission_Group/Deanonymizers')
        deanonymizer_options = [item['value'] for item in invitation.edit['content']['identity_visibility']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Ethics_Chairs' in deanonymizer_options
        assert 'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Ethics_Reviewers' in deanonymizer_options

        # the other readers edits don't offer the ethics committee
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review/Readers')
        reader_options = [item['value'] for item in invitation.edit['content']['readers']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Ethics_Chairs' not in reader_options

        # the review and meta review readers are computed per submission, so the ethics reviewers of flagged submissions can be added
        for stage_name in ['Official_Review', 'Meta_Review']:
            invitation = openreview.tools.get_invitation(openreview_client, f'ICLR.cc/2026/Conference/-/{stage_name}')
            assert 'noteReaders' in invitation.edit['content']
            assert 'review_readers' in invitation.content
            assert invitation.edit['invitation']['edit']['note']['readers'][0] == '${5/content/noteReaders/value}'

        # the ethics reviewers are matched to the flagged submissions, after the reviewers
        assert 'ethics_reviewers_custom_max_papers_id' not in group.content
        reviewers_affinity_score_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Affinity_Score')
        for invitation_name in ['Affinity_Score', 'Conflict']:
            invitation = openreview_client.get_invitation(f'ICLR.cc/2026/Conference/Ethics_Reviewers/-/{invitation_name}')
            assert invitation.cdate > reviewers_affinity_score_inv.cdate
            assert 'ICLR.cc/2026/Conference/Ethics_Chairs' in invitation.readers
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment_Configuration')
        assert invitation.edit['note']['content']['paper_invitation']['value']['param']['default'].endswith('&content.flagged_for_ethics_review=true')
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment')
        assert invitation.content['committee_role']['value'] == 'ethics_reviewers'
        assert invitation.content['review_name']['value'] == 'Ethics_Review'
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Reviewers_Assignment_Deployment')

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs')
        assert group.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs'
        ]
        assert group.domain == 'ICLR.cc/2026/Conference'

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Reviewers')
        assert group.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]
        assert group.domain == 'ICLR.cc/2026/Conference'
        # created through the Committee_Group template, which sets the ethics reviewer console
        assert group.content['committee_role']['value'] == 'ethics_reviewers'
        assert group.web and 'Ethics Reviewer Console' in group.web

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Reviewers/Invited')
        assert group.readers == [
            'ICLR.cc/2026/Conference'
        ]
        assert group.domain == 'ICLR.cc/2026/Conference'

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Reviewers/Declined')
        assert group.readers == [
            'ICLR.cc/2026/Conference'
        ]
        assert group.domain == 'ICLR.cc/2026/Conference'

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Chairs')
        assert group.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]
        # ethics chairs can sign as the group, ethics reviewers sign with their anonymous submission groups
        assert group.signatories == ['ICLR.cc/2026/Conference', 'ICLR.cc/2026/Conference/Ethics_Chairs']
        assert group.domain == 'ICLR.cc/2026/Conference'
        # created through the Committee_Group template, which sets the ethics chair console
        assert group.content['committee_role']['value'] == 'ethics_chairs'
        assert group.web and 'Ethics Chair Console' in group.web

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Chairs/Invited')
        assert group.readers == [
            'ICLR.cc/2026/Conference'
        ]
        assert group.domain == 'ICLR.cc/2026/Conference'

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Ethics_Chairs/Declined')
        assert group.readers == [
            'ICLR.cc/2026/Conference'
        ]
        assert group.domain == 'ICLR.cc/2026/Conference'

        # the ethics committees get the same message, members and recruitment invitations as the other committees
        for committee_id in ['ICLR.cc/2026/Conference/Ethics_Reviewers', 'ICLR.cc/2026/Conference/Ethics_Chairs']:
            for invitation_name in ['Message', 'Members', 'Recruitment_Request', 'Recruitment_Request_Reminder', 'Recruitment_Response']:
                assert openreview.tools.get_invitation(openreview_client, f'{committee_id}/-/{invitation_name}'), f'{committee_id}/-/{invitation_name} not found'

        # by default, only the venue, program chairs, and assigned senior area chairs can read the submission group
        submission_group_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Submission_Group')
        assert submission_group_inv and submission_group_inv.edit['group']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs'
        ]
        assert submission_group_inv.edit['group']['nonreaders'] == [
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Authors'
        ]

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Submission_Group/Deanonymizers',
            content={
                'identity_visibility': {
                    'value': [
                        'ICLR.cc/2026/Conference',
                        'ICLR.cc/2026/Conference/Program_Chairs',
                        'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Submission_Group-0-1', count=2)

        submission_group_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Submission_Group')
        assert submission_group_inv and submission_group_inv.edit['group']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs'
        ]

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/Invited')
        assert group.readers == ['ICLR.cc/2026/Conference']
        assert group.domain == 'ICLR.cc/2026/Conference'

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/Declined')
        assert group.readers == ['ICLR.cc/2026/Conference']
        assert group.domain == 'ICLR.cc/2026/Conference'

        assert openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Message')
        assert openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Members')

        # program chairs can edit the home page of each committee group
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Homepage')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Homepage')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Homepage')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Program_Chairs/-/Homepage')

        submission_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission')
        assert submission_invitation
        assert submission_invitation.duedate

        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Expertise_Selection')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Expertise_Selection')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Expertise_Selection')

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Reviewers')
        assert group.domain == 'ICLR.cc/2026/Conference'
        assert group.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Reviewers',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Area_Chairs'
        ]

        # by default, the venue, program chairs, assigned senior area chairs and assigned area chairs can see reviewer identities
        submission_group_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Reviewers/-/Submission_Group')
        assert submission_group_inv and submission_group_inv.edit['group']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Reviewers'
        ]
        assert submission_group_inv and submission_group_inv.edit['group']['deanonymizers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs'
        ]
        assert submission_group_inv.edit['group']['nonreaders'] == [
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Authors'
        ]

        group = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Area_Chairs')
        assert group.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Area_Chairs',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs'
        ]

        # by default, the venue, program chairs, assigned senior area chairs and assigned area chairs can see ac identities
        submission_group_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Area_Chairs/-/Submission_Group')
        assert submission_group_inv and submission_group_inv.edit['group']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs'
        ]
        assert submission_group_inv and submission_group_inv.edit['group']['deanonymizers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs'
        ]
        assert submission_group_inv.edit['group']['nonreaders'] == [
            'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Authors'
        ]

        domain_content = openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference').content
        assert domain_content['senior_area_chair_roles']['value'] == ['Senior_Area_Chairs']
        assert domain_content['senior_area_chairs_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs'
        assert domain_content['senior_area_chairs_assignment_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment'
        assert domain_content['senior_area_chairs_affinity_score_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Affinity_Score'
        assert domain_content['senior_area_chairs_name']['value'] == 'Senior_Area_Chairs'
        assert domain_content['sac_paper_assignments']['value'] == False
        assert domain_content['senior_area_chairs_conflict_id']['value'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Conflict'

        field_readers = [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission${{4/id}/number}/Authors'
        ]

        # the submission form hides the author identities, the pdf and the confirmation fields
        # from everyone but the venue and the paper authors
        submission_content = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission').edit['note']['content']
        assert submission_content['authors']['readers'] == field_readers
        assert submission_content['pdf']['readers'] == field_readers
        assert submission_content['email_sharing']['readers'] == field_readers
        assert submission_content['data_release']['readers'] == field_readers

        # the second deadline revision form is the only revision form that repeats those readers
        full_submission_content = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Full_Submission').edit['invitation']['edit']['note']['content']
        assert full_submission_content['authors']['readers'] == field_readers
        assert full_submission_content['pdf']['readers'] == field_readers
        assert full_submission_content['email_sharing']['readers'] == field_readers
        assert full_submission_content['data_release']['readers'] == field_readers

        # the PC revision form does not set field readers
        pc_revision_content = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/PC_Revision').edit['note']['content']
        assert 'readers' not in pc_revision_content['authors']
        assert 'readers' not in pc_revision_content['pdf']
        assert 'readers' not in pc_revision_content['email_sharing']
        assert 'readers' not in pc_revision_content['data_release']

        # neither does the camera-ready revision form
        camera_ready_content = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Camera_Ready_Revision').edit['invitation']['edit']['note']['content']
        assert 'readers' not in camera_ready_content['authors']
        assert 'readers' not in camera_ready_content['pdf']
        assert 'email_sharing' not in camera_ready_content
        assert 'data_release' not in camera_ready_content

        # add a reciprocal reviewing field to the submission form, the value must be a subset of the authors.
        # the authors, pdf and reciprocal_reviewing fields are visible only to the venue and the paper
        # authors starting from the first edit.
        form_fields_edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Submission/Form_Fields',
            content={
                'content': {
                    'value': {
                        'authors': { 'readers': field_readers },
                        'pdf': { 'readers': field_readers },
                        'reciprocal_reviewing': {
                            'order': 10,
                            'description': 'Enter the profile ids of the authors of this submission who will serve as reviewers.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'enum': ['${3/authors/value/*/username}'],
                                    'input': 'select'
                                }
                            },
                            'readers': field_readers
                        }
                    }
                },
                'license': {
                    'value': [
                        {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}
                    ]
                }
            }
        )

        submission_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission')
        assert 'reciprocal_reviewing' in submission_invitation.edit['note']['content']
        assert submission_invitation.edit['note']['content']['reciprocal_reviewing']['value']['param']['enum'] == ['${3/authors/value/*/username}']
        assert submission_invitation.edit['note']['content']['authors']['readers'] == field_readers
        assert submission_invitation.edit['note']['content']['pdf']['readers'] == field_readers
        assert submission_invitation.edit['note']['content']['reciprocal_reviewing']['readers'] == field_readers

        # the new field is copied to the PC revision form, but its readers are dropped
        helpers.await_queue_edit(openreview_client, edit_id=form_fields_edit['id'])

        pc_revision_content = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/PC_Revision').edit['note']['content']
        assert 'reciprocal_reviewing' in pc_revision_content
        assert 'readers' not in pc_revision_content['reciprocal_reviewing']
        assert 'readers' not in pc_revision_content['authors']
        assert 'readers' not in pc_revision_content['pdf']

        # create subinvitation to edit submission preprocess
        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(openreview_client, 'ICLR.cc/2026/Conference')
        edit_invitations_builder.set_edit_preprocess_one_level_invitation('ICLR.cc/2026/Conference/-/Submission')

        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission/Preprocess')

        # add preprocess to submission invitation
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Submission/Preprocess',
            content={
                'preprocess_script': {
                    'value': '''def process(client, edit, invitation):
    domain = client.get_group(invitation.domain)

    note = edit.note

    if note.ddate:
        return'''
                }
            }
        )

        submission_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission')
        assert submission_invitation.preprocess == '''def process(client, edit, invitation):
    domain = client.get_group(invitation.domain)

    note = edit.note

    if note.ddate:
        return'''

    def test_sac_recruitment(self, client, openreview_client, helpers, request_page, selenium):

        # the recruitment invitations are grouped under the 'recruitment' timeline stage
        for invitation_name in ['Recruitment_Request', 'Recruitment_Request_Reminder', 'Recruitment_Response']:
            invitation = openreview_client.get_invitation(f'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/{invitation_name}')
            assert invitation.get_content_value('workflow_stage_name') == 'recruitment - Senior_Area_Chairs'

        # use invitation to recruit reviewers
        edit = openreview_client.post_group_edit(
            invitation='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Recruitment_Request',
            content={
                'invitee_details': { 'value':  'senioractioneditor_one@iclr.cc, SAE ICLROne\nsenioractioneditor_two@iclr.cc, SAE ICLRTwo\nSAC@mail.com\nceleste_martinez1\ninvalid_emäil@iclr.cc' },
                'invite_message_subject_template': { 'value': '[ICLR 2026] Invitation to serve as Senior Area Chair' },
                'invite_message_body_template': { 'value': 'Dear {{fullname}},\n\nWe are pleased to invite you to serve as a Senior Area Chair for the ICLR 2026 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nICLR 2026 Program Chairs' },
            },
            group=openreview.api.Group()
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        invited_group = openreview_client.get_group('ICLR.cc/2026/Conference/Senior_Area_Chairs/Invited')
        assert set(invited_group.members) == {'~SAE_ICLROne1', '~SAE_ICLRTwo1', 'sac@mail.com'}
        assert openreview_client.get_group('ICLR.cc/2026/Conference/Senior_Area_Chairs/Declined').members == []
        assert openreview_client.get_group('ICLR.cc/2026/Conference/Senior_Area_Chairs').members == []

        edits = openreview_client.get_group_edits(group_id='ICLR.cc/2026/Conference/Senior_Area_Chairs/Invited', sort='tcdate:desc')

        messages = openreview_client.get_messages(to='programchair@iclr.cc', subject = 'Recruitment request status for ICLR 2026 Senior Area Chair Group')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''The recruitment request process for the Senior Area Chair Group has been completed.

Invited: 3
Already invited: 0
Already member: 0
Errors: 2

For more details, please check the following links:

- [recruitment request details](https://openreview.net/group/revisions?id=ICLR.cc/2026/Conference/Senior_Area_Chairs&editId={edit['id']})
- [invited list](https://openreview.net/group/revisions?id=ICLR.cc/2026/Conference/Senior_Area_Chairs/Invited&editId={edits[0].id})
- [all invited list](https://openreview.net/group/edit?id=ICLR.cc/2026/Conference/Senior_Area_Chairs/Invited)'''

    def test_submissions(self, client, openreview_client, helpers, test_client):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        domains = ['umass.edu', 'amazon.com', 'fb.com', 'cs.umass.edu', 'google.com', 'mit.edu', 'deepmind.com', 'co.ux', 'apple.com', 'nvidia.com']
        for domain in domains:
            helpers.create_user(f'eddie@{domain}', 'Eddie', f'{domain.split(".")[0].capitalize()}')

        for i in range(1,11):
            eddie_domain = domains[i % 10]
            domain_name = eddie_domain.split('.')[0].capitalize()
            note = openreview.api.Note(
                license = 'CC BY 4.0',
                content = {
                    'title': { 'value': 'Paper title ' + str(i) },
                    'abstract': { 'value': 'This is an abstract ' + str(i) },
                    'authors': {
                        'value': [
                            {
                                'fullname': 'SomeFirstName User',
                                'username': '~SomeFirstName_User1',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                            },
                            {
                                'fullname': f'Eddie {domain_name}',
                                'username': f'~Eddie_{domain_name}1',
                                'institutions': [{ 'domain': eddie_domain, 'country': 'US' }]
                            }
                        ]
                    },
                    'keywords': { 'value': ['machine learning', 'nlp'] },
                    'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' },
                    'reciprocal_reviewing': { 'value': ['~SomeFirstName_User1'] }
                }
            )
            if i == 1 or i == 10:
                note.content['authors']['value'].append({
                    'fullname': 'SAE ICLROne',
                    'username': '~SAE_ICLROne1',
                    'institutions': [{ 'domain': 'iclr.cc', 'country': 'US' }]
                })

            test_client.post_note_edit(invitation='ICLR.cc/2026/Conference/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=note)

        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/-/Submission', count=10)

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[-1].readers == ['ICLR.cc/2026/Conference', '~SomeFirstName_User1', '~Eddie_Umass1', '~SAE_ICLROne1']

        # the authors, pdf and reciprocal_reviewing fields are hidden starting from the first edit
        for submission in submissions:
            assert submission.content['authors']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']
            assert submission.content['pdf']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']
            assert submission.content['reciprocal_reviewing']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']

        # the reciprocal reviewing value must be one of the authors of the submission
        with pytest.raises(openreview.OpenReviewException, match=r'.*must be equal to one of the allowed values.*'):
            test_client.post_note_edit(invitation='ICLR.cc/2026/Conference/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                    license = 'CC BY 4.0',
                    content = {
                        'title': { 'value': 'Paper title with invalid reciprocal reviewer' },
                        'abstract': { 'value': 'This is an abstract' },
                        'authors': {
                            'value': [
                                {
                                    'fullname': 'SomeFirstName User',
                                    'username': '~SomeFirstName_User1',
                                    'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                                }
                            ]
                        },
                        'keywords': { 'value': ['machine learning', 'nlp'] },
                        'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                        'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                        'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' },
                        'reciprocal_reviewing': { 'value': ['~ProgramChair_ICLROne1'] }
                    }
                ))

    def test_post_submission(self, client, openreview_client, helpers, test_client):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # close submission abstract
        now = datetime.datetime.now()

        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Submission/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=1)) },
                'due_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=5)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/Reviewers/-/Submission_Message-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/Area_Chairs/-/Submission_Message-0-1', count=2)

        # Full_Submission's activation date is no longer synced automatically from the Submission
        # deadline, so the PC needs to move it into the past explicitly to materialize per-paper
        # Full_Submission invitations for the already-submitted papers.
        submission_inv = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Submission')
        full_submission_inv = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Full_Submission')
        assert full_submission_inv.get_content_value('workflow_stage_name') == 'submission'
        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': submission_inv.expdate },
                'due_date': { 'value': full_submission_inv.edit['invitation']['duedate'] },
                'expiration_date': { 'value': full_submission_inv.edit['invitation']['expdate'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Full_Submission-0-1', count=2)

        full_submission_inv = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Full_Submission')
        assert len(full_submission_inv) == 10

        # release submissions to the committee for bidding, the papers are not public yet
        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Submission_Change_Before_Bidding/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=1)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Submission_Change_Before_Bidding-0-1', count=2)

        submission_invitation = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Submission')
        assert submission_invitation.expdate < openreview.tools.datetime_millis(now)

        submissions = pc_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        submission = submissions[0]
        assert len(submissions) == 10
        assert submission.license == 'CC BY 4.0'
        assert submission.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Area_Chairs',
            'ICLR.cc/2026/Conference/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert not submissions[0].odate
        assert not submissions[0].pdate
        # the bibtex is not generated while the submissions are only visible to the committee
        assert '_bibtex' not in submission.content

        full_submission_inv = openreview_client.get_invitation(id='ICLR.cc/2026/Conference/-/Full_Submission')
        content = full_submission_inv.edit['invitation']['edit']['note']['content']

        # by default the authors field is locked so authors can only be re-ordered as well as institutions
        assert 'authors' in content and content['authors']['value'] == {
            "param": {
                "type": "author{}",
                "minItems": '${{3/id}/content/authors/value/length}',
                "maxItems": '${{3/id}/content/authors/value/length}',
                "properties": {
                    "fullname": {
                        "param": {
                            "type": "string",
                            "enum": ['${...{5/id}/content/authors/value/*/fullname}']
                        }
                    },
                    "username": {
                        "param": {
                            "type": "string",
                            "enum": ['${...{5/id}/content/authors/value/*/username}']
                        }
                    },
                    "institutions": {
                        "param": {
                            "type": "object{}",
                            "properties": {
                                'name': { 'param': { 'type': 'string', 'optional': True } },
                                'domain': { 'param': { 'type': 'string' } },
                                'country': { 'param': { 'type': 'string', 'optional': True } }
                            },
                            'optional': True
                        }
                    }
                }
            }
        }

        # pdfs remain hidden when authors post revisions during the second deadline
        assert content['pdf']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission${{4/id}/number}/Authors'
        ]

        # allow authors to edit license field
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Full_Submission/Form_Fields',
            content={
                'content': {
                    'value': content
                },
                'license': {
                    'value':  [
                        {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'},
                        {'value': 'CC BY-SA 4.0', 'description': 'CC BY-SA 4.0'},
                        {'value': 'CC0 1.0', 'description': 'CC0 1.0'}
                    ]
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Full_Submission-0-1', count=3)

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        revision_note = test_client.post_note_edit(
            invitation = f'ICLR.cc/2026/Conference/Submission{submission.number}/-/Full_Submission',
            signatures = [f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors'],
            note = openreview.api.Note(
                license = 'CC0 1.0',
                content = {
                    'title': { 'value': submission.content['title']['value'] + ' license revision' },
                    'abstract': { 'value': submission.content['abstract']['value'] },
                    'authors': { 'value': submission.content['authors']['value'] },
                    'keywords': {'value': submission.content['keywords']['value']},
                    'pdf': { 'value': submission.content['pdf']['value'] },
                    'email_sharing': { 'value': submission.content['email_sharing']['value'] },
                    'data_release': { 'value': submission.content['data_release']['value'] }
                }
            ))
        helpers.await_queue_edit(openreview_client, edit_id=revision_note['id'])

        assert revision_note['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']

        submission = pc_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')[0]
        assert submission.license == 'CC0 1.0'
        assert submission.readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Area_Chairs',
            'ICLR.cc/2026/Conference/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert 'readers' in submission.content['pdf'] and submission.content['pdf']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']
        assert 'readers' in submission.content['authors'] and submission.content['authors']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']
        assert 'authorids' not in submission.content

        # the reciprocal reviewing field is visible only to the venue and the authors
        assert 'readers' in submission.content['reciprocal_reviewing'] and submission.content['reciprocal_reviewing']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']

        # reviewers can see the submissions during bidding but not the hidden fields
        openreview_client.add_members_to_group('ICLR.cc/2026/Conference/Reviewers', ['~Reviewer_ICLROne1', '~Reviewer_ICLRTwo1', '~Reviewer_ICLRThree1'])

        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)
        reviewer_submission = reviewer_client.get_note(submission.id)
        assert 'authors' not in reviewer_submission.content
        assert 'pdf' not in reviewer_submission.content
        assert 'reciprocal_reviewing' not in reviewer_submission.content

        # authors can be re-ordered but not added or removed during the full submission stage
        submission2 = pc_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')[1]
        authors = submission2.content['authors']['value']

        full_submission_content = {
            'title': { 'value': submission2.content['title']['value'] },
            'abstract': { 'value': submission2.content['abstract']['value'] },
            'authors': { 'value': [authors[1], authors[0]] },
            'keywords': { 'value': submission2.content['keywords']['value'] },
            'pdf': { 'value': submission2.content['pdf']['value'] },
            'email_sharing': { 'value': submission2.content['email_sharing']['value'] },
            'data_release': { 'value': submission2.content['data_release']['value'] }
        }

        revision_edit = test_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission2/-/Full_Submission',
            signatures=['ICLR.cc/2026/Conference/Submission2/Authors'],
            note=openreview.api.Note(
                license='CC BY 4.0',
                content=full_submission_content
            ))
        helpers.await_queue_edit(openreview_client, edit_id=revision_edit['id'])

        submission2 = pc_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')[1]
        assert [author['username'] for author in submission2.content['authors']['value']] == ['~Eddie_Fb1', '~SomeFirstName_User1']

        # removing an author is not allowed
        with pytest.raises(openreview.OpenReviewException):
            test_client.post_note_edit(
                invitation='ICLR.cc/2026/Conference/Submission2/-/Full_Submission',
                signatures=['ICLR.cc/2026/Conference/Submission2/Authors'],
                note=openreview.api.Note(
                    license='CC BY 4.0',
                    content={ **full_submission_content, 'authors': { 'value': [authors[0]] } }
                ))

        # adding an author is not allowed
        with pytest.raises(openreview.OpenReviewException):
            test_client.post_note_edit(
                invitation='ICLR.cc/2026/Conference/Submission2/-/Full_Submission',
                signatures=['ICLR.cc/2026/Conference/Submission2/Authors'],
                note=openreview.api.Note(
                    license='CC BY 4.0',
                    content={ **full_submission_content, 'authors': { 'value': [authors[1], authors[0], {'fullname': 'SAE ICLRTwo', 'username': '~SAE_ICLRTwo1', 'institutions': [{ 'domain': 'iclr.cc', 'country': 'US' }]}] } }
                ))

    def test_SAC_bidding(self, client, openreview_client, helpers, test_client, request_page, selenium):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        bid_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Bid')
        assert bid_invitation
        assert bid_invitation.edit['label']['param']['enum'] == ['Very High', 'High', 'Neutral', 'Low', 'Very Low']
        assert bid_invitation.minReplies == 50
        assert bid_invitation.edit['head']['param']['options']['group'] == 'ICLR.cc/2026/Conference/Area_Chairs'
        assert bid_invitation.edit['tail']['param']['options']['group'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs'
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Bid/Dates')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Bid/Settings')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Affinity_Score')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Affinity_Score/Model')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Affinity_Score/Dates')
        assert not openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Conflict')
        inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment_Configuration')
        assert inv and inv.content['committee_name']['value'] == 'Senior_Area_Chairs'
        assert inv.edit['note']['content']['paper_invitation']['value']['param']['default'] == 'ICLR.cc/2026/Conference/Area_Chairs'
        assert inv.edit['note']['content']['match_group']['value']['param']['default'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs'

        # enable bidding for SACs
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))
        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Bid/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )

        openreview_client.add_members_to_group('ICLR.cc/2026/Conference/Senior_Area_Chairs', ['~SAE_ICLROne1', '~SAE_ICLRTwo1'])
        openreview_client.add_members_to_group('ICLR.cc/2026/Conference/Area_Chairs', ['~AC_ICLROne1', '~AC_ICLRTwo1'])

        sae_client = openreview.api.OpenReviewClient(username='senioractioneditor_one@iclr.cc', password=helpers.strong_password)

        # Check that reviewers bid console loads
        request_page(selenium, f'http://localhost:3030/invitation?id={bid_invitation.id}', sae_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        assert 'Senior Area Chair Bidding Console' in header.text

    def test_AC_conflicts(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict/Policy',
            content={
                'conflict_policy': { 'value': 'NeurIPS' },
                'conflict_n_years': { 'value': 3 }
            }
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ICLR.cc/2026/Conference/Area_Chairs/-/Conflict-0-1', count=2)

        # trigger conflicts date process
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ICLR.cc/2026/Conference/Area_Chairs/-/Conflict-0-1', count=3)

        # assert the SAC reminder was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict-0-1')
        assert any('Since your venue uses Senior Area Chairs, please remember to recompute Area Chairs conflicts once you deploy SAC-AC assignments' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ICLR.cc/2026/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        assert len(openreview_client.get_grouped_edges(
            invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict',
            groupby='id'
        )) == 4

    def test_sac_deployment(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment')
        assert inv and inv.content['committee_role']['value'] == 'senior_area_chairs'
        assert inv.edit['head']['param']['inGroup'] == 'ICLR.cc/2026/Conference/Area_Chairs'
        assert inv.edit['tail']['param']['options']['group'] == 'ICLR.cc/2026/Conference/Senior_Area_Chairs'
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment/Dates')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Proposed_Assignment')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Aggregate_Score')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Custom_Max_Papers')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Custom_User_Demands')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment_Configuration')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment/Dates')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment/Match')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment').get_content_value('workflow_stage_name') == 'assignment - Senior_Area_Chairs'

        #submit Assignment_Configuration
        config_note = openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment_Configuration',
            readers=['ICLR.cc/2026/Conference'],
            writers=['ICLR.cc/2026/Conference'],
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'sac-matching-1'},
                    'user_demand': { 'value': '1'},
                    'max_papers': { 'value': '5'},
                    'min_papers': { 'value': '1'},
                    'alternates': { 'value': '1'},
                    'paper_invitation': { 'value': 'ICLR.cc/2026/Conference/Area_Chairs' },
                    'match_group': { 'value': 'ICLR.cc/2026/Conference/Senior_Area_Chairs' },
                    'scores_specification': {
                        'value': {
                            'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Affinity_Score': {
                                'weight': 1,
                                'default': 0
                            },
                            'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Bid': {
                                'weight': 1,
                                'default': 0,
                                'translate_map': {
                                    'Very High': 1.0,
                                    'High': 0.5,
                                    'Neutral': 0.0,
                                    'Low': -0.5,
                                    'Very Low': -1.0
                                }
                            }
                        }
                    },
                    'aggregate_score_invitation': { 'value': 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment_Configuration')

        match_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment/Match')
        assert match_invitation.edit['content']['match_name']['value']['param']['enum'] == ['sac-matching-1']

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        # trigger deployment date process without selecting match name
        openreview_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment-0-1', count=2)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment-0-1')
        # each log's 'log' field is a list of the lines the process printed
        failure_logs = [text for text in ('\n'.join(log.get('log', [])) for log in logs) if 'Assignments were not deployed: no match name was selected.' in text]
        assert len(failure_logs) == 1
        assert 'Select a match name under "Match" to run this step.' in failure_logs[0]

        venue = openreview_client.get_group('ICLR.cc/2026/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        # try to deploy initialized configuration and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'The matching configuration with title "sac-matching-1" does not have status "Complete".'):
            pc_client.post_invitation_edit(
                invitations='ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment/Match',
                content = {
                    'match_name': { 'value': 'sac-matching-1' }
                }
            )

        # post proposed assignments to test deployment process
        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Proposed_Assignment',
            head = '~AC_ICLROne1',
            tail = '~SAE_ICLROne1',
            signatures = ['ICLR.cc/2026/Conference/Program_Chairs'],
            weight = 1,
            label = 'sac-matching-1'
        ))

        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Proposed_Assignment',
            head = '~AC_ICLRTwo1',
            tail = '~SAE_ICLRTwo1',
            signatures = ['ICLR.cc/2026/Conference/Program_Chairs'],
            weight = 1,
            label = 'sac-matching-1'
        ))

        assert len(openreview_client.get_grouped_edges(
            invitation='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Proposed_Assignment',
            groupby='id'
        )) == 2

        assert len(openreview_client.get_grouped_edges(
            invitation='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment',
            groupby='id'
        )) == 0

        #change status of configuration to complete
        openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/-/Edit',
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content = {
                    'status': {
                        'value': 'Complete'
                    }
                }
            )
        )

        # deploy assignments
        openreview_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment/Match',
            content = {
                'match_name': { 'value': 'sac-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'ICLR.cc/2026/Conference/-/Senior_Area_Chairs_Assignment_Deployment-0-1', count=3)

        grouped_edges = openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Assignment', groupby='id')
        assert len(grouped_edges) == 2

        # retrigger AC conflicts after SAC-AC deployment
        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        # trigger conflicts date process
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ICLR.cc/2026/Conference/Area_Chairs/-/Conflict-0-1', count=4)

        # assert the SAC reminder was skipped since SAC-AC assignments were already deployed
        logs = openreview_client.get_process_logs(id='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict-0-1')
        assert any('SAC-AC assignments have been deployed, skipping reminder' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ICLR.cc/2026/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        assert len(openreview_client.get_grouped_edges(
            invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Conflict',
            groupby='id'
        )) == 12

    def test_registration_stages(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # registration forms are not part of the deployed timeline, create them for reviewers and area chairs
        venue = openreview.venue.helpers.get_venue(pc_client, 'ICLR.cc/2026/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        venue.registration_stages = [
            openreview.stages.RegistrationStage(
                committee_id='ICLR.cc/2026/Conference/Reviewers',
                name='Registration',
                due_date=due_date,
                instructions='Please confirm your profile is up to date and complete the registration form.',
                title='ICLR 2026 Conference - Reviewer registration'
            ),
            openreview.stages.RegistrationStage(
                committee_id='ICLR.cc/2026/Conference/Area_Chairs',
                name='Registration',
                due_date=due_date,
                instructions='Please confirm your profile is up to date and complete the registration form.',
                title='ICLR 2026 Conference - Area Chair registration'
            )
        ]
        venue.create_registration_stages()

        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Registration_Form')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Registration')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Registration/Dates')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Registration/Form_Fields')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Registration_Form')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Registration')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Registration/Dates')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Registration/Form_Fields')

        # add a custom question to the reviewer registration form
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Reviewers/-/Registration/Form_Fields',
            content={
                'content': {
                    'value': {
                        'statement': {
                            'order': 3,
                            'description': 'Please write a short (1-2 sentence) statement about why you think peer review is important to the advancement of science.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'input': 'textarea',
                                    'maxLength': 200000
                                }
                            }
                        }
                    }
                }
            }
        )

        registration_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Registration')
        assert 'profile_confirmed' in registration_inv.edit['note']['content']
        assert 'expertise_confirmed' in registration_inv.edit['note']['content']
        assert 'statement' in registration_inv.edit['note']['content']

        # update the registration deadline
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Reviewers/-/Registration/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        registration_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Registration')
        assert registration_inv.duedate == new_duedate

        # a reviewer completes the registration form
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)
        reviewer_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Reviewers/-/Registration',
            signatures=['~Reviewer_ICLROne1'],
            note=openreview.api.Note(
                content={
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'statement': { 'value': 'Peer review is important to the advancement of science.' }
                }
            ))

        # an area chair completes the registration form
        ac_client = openreview.api.OpenReviewClient(username='areachair_one@iclr.cc', password=helpers.strong_password)
        ac_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Registration',
            signatures=['~AC_ICLROne1'],
            note=openreview.api.Note(
                content={
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' }
                }
            ))

        assert len(openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Reviewers/-/Registration')) == 1
        assert len(openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Registration')) == 1

        # the registration invitations are stamped so the workflow timeline shows them
        domain = openreview_client.get_group('ICLR.cc/2026/Conference')
        for invitation_id, expected_stage in {
            'ICLR.cc/2026/Conference/Reviewers/-/Registration': 'recruitment - Reviewers',
            'ICLR.cc/2026/Conference/Area_Chairs/-/Registration': 'recruitment - Area_Chairs',
        }.items():
            invitation = openreview_client.get_invitation(invitation_id)
            assert invitation.get_content_value('workflow_stage_name') == expected_stage

            # and they are not filtered out by the exclusion list
            for pattern in domain.content['exclusion_workflow_invitations']['value']:
                if pattern.startswith('/') and pattern.endswith('/'):
                    assert not re.search(pattern[1:-1], invitation_id), f'{invitation_id} is excluded from the timeline by {pattern}'
                else:
                    assert pattern != invitation_id

        # the domain group defines the order of the workflow stages in the timeline
        assert domain.content['workflow_stages']['value'] == [
            'recruitment',
            'recruitment - Senior_Area_Chairs',
            'recruitment - Area_Chairs',
            'recruitment - Reviewers',
            'submission',
            'bidding',
            'bidding - Senior_Area_Chairs',
            'bidding - Area_Chairs',
            'bidding - Reviewers',
            'assignment',
            'assignment - Senior_Area_Chairs',
            'assignment - Area_Chairs',
            'assignment - Reviewers',
            'reviewing',
            'discussion',
            'meta_review',
            'decision',
            'camera_ready',
            'public_release',
            'statistics',
            'statistics - Senior_Area_Chairs',
            'statistics - Area_Chairs',
            'statistics - Reviewers',
        ]

    def test_reviewers_conflicts(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Reviewers/-/Conflict/Policy',
            content={
                'conflict_policy': { 'value': 'NeurIPS' },
                'conflict_n_years': { 'value': 3 }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/Reviewers/-/Conflict-0-1', count=2)

        # trigger the conflicts date process
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Reviewers/-/Conflict/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/Reviewers/-/Conflict-0-1', count=3)

        # all the reviewers have an iclr.cc profile so they conflict with the papers authored by SAE ICLROne
        assert len(openreview_client.get_grouped_edges(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Conflict',
            groupby='id'
        )) == 6

    def test_bidding_stages(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # open bidding for reviewers and area chairs
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))

        for role in ['Reviewers', 'Area_Chairs']:
            pc_client.post_invitation_edit(
                invitations=f'ICLR.cc/2026/Conference/{role}/-/Bid/Dates',
                content={
                    'activation_date': { 'value': new_cdate },
                    'due_date': { 'value': new_duedate },
                    'expiration_date': { 'value': new_duedate }
                }
            )

        bid_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Bid')
        assert bid_invitation.duedate == new_duedate
        bid_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Area_Chairs/-/Bid')
        assert bid_invitation.duedate == new_duedate

        submissions = openreview_client.get_notes(content={'venueid': 'ICLR.cc/2026/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        # a reviewer and an area chair place their bids
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)
        reviewer_bid = reviewer_client.post_edge(openreview.api.Edge(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid',
            head=submissions[1].id,
            tail='~Reviewer_ICLROne1',
            label='Very High',
            signatures=['~Reviewer_ICLROne1']
        ))

        ## bids are visible to the venue, the committee assigned to the paper and the bidder, but never to the authors
        assert reviewer_bid.readers == [
            'ICLR.cc/2026/Conference',
            f'ICLR.cc/2026/Conference/Submission{submissions[1].number}/Senior_Area_Chairs',
            f'ICLR.cc/2026/Conference/Submission{submissions[1].number}/Area_Chairs',
            '~Reviewer_ICLROne1'
        ]
        assert reviewer_bid.nonreaders == [f'ICLR.cc/2026/Conference/Submission{submissions[1].number}/Authors']
        assert reviewer_bid.writers == ['ICLR.cc/2026/Conference', '~Reviewer_ICLROne1']

        ac_client = openreview.api.OpenReviewClient(username='areachair_one@iclr.cc', password=helpers.strong_password)
        ac_bid = ac_client.post_edge(openreview.api.Edge(
            invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Bid',
            head=submissions[1].id,
            tail='~AC_ICLROne1',
            label='Very High',
            signatures=['~AC_ICLROne1']
        ))

        assert ac_bid.readers == [
            'ICLR.cc/2026/Conference',
            f'ICLR.cc/2026/Conference/Submission{submissions[1].number}/Senior_Area_Chairs',
            '~AC_ICLROne1'
        ]
        assert ac_bid.nonreaders == [f'ICLR.cc/2026/Conference/Submission{submissions[1].number}/Authors']

        assert len(openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid', groupby='id')) == 1
        assert len(openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Bid', groupby='id')) == 1

        ## area chairs not assigned to the paper can not see the reviewer bids
        assert ac_client.get_edges_count(invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid') == 0

        ## a committee member can not bid on behalf of another member
        with pytest.raises(openreview.OpenReviewException):
            reviewer_client.post_edge(openreview.api.Edge(
                invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid',
                head=submissions[1].id,
                tail='~Reviewer_ICLRTwo1',
                label='Very High',
                signatures=['~Reviewer_ICLROne1']
            ))
        assert len(openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid', groupby='id')) == 1

        ## the venue can post bids on behalf of a committee member
        venue_bid = openreview_client.post_edge(openreview.api.Edge(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid',
            head=submissions[2].id,
            tail='~Reviewer_ICLRTwo1',
            label='High',
            signatures=['ICLR.cc/2026/Conference']
        ))
        assert venue_bid.readers[-1] == '~Reviewer_ICLRTwo1'
        assert len(openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Reviewers/-/Bid', groupby='id')) == 2

        ## a committee member can only select expertise for themselves
        expertise_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Expertise_Selection')
        expertise_label = expertise_invitation.edit['label']['param']['enum'][0]
        expertise_edge = reviewer_client.post_edge(openreview.api.Edge(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Expertise_Selection',
            head=submissions[0].id,
            tail='~Reviewer_ICLROne1',
            label=expertise_label,
            signatures=['~Reviewer_ICLROne1']
        ))
        assert expertise_edge.readers == ['ICLR.cc/2026/Conference', '~Reviewer_ICLROne1']
        assert expertise_edge.writers == ['ICLR.cc/2026/Conference', '~Reviewer_ICLROne1']

        with pytest.raises(openreview.OpenReviewException):
            reviewer_client.post_edge(openreview.api.Edge(
                invitation='ICLR.cc/2026/Conference/Reviewers/-/Expertise_Selection',
                head=submissions[0].id,
                tail='~Reviewer_ICLRTwo1',
                label=expertise_label,
                signatures=['~Reviewer_ICLROne1']
            ))
        assert openreview_client.get_edges_count(invitation='ICLR.cc/2026/Conference/Reviewers/-/Expertise_Selection') == 1

    def test_reviewer_author_publications_during_bidding(self, client, openreview_client, helpers, test_client):

        ## During bidding the submissions are visible to the reviewers but the authors field is hidden.
        ## The profile page loads the publications of a profile with GET /notes?content.authorids=<profile id>
        ## (and content.authors.username for the unified authors schema), so a reviewer must not be able
        ## to use that query to find out which ICLR submissions were written by a given author.

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        submissions = openreview_client.get_notes(content={'venueid': 'ICLR.cc/2026/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10
        submission_ids = { submission.id for submission in submissions }

        ## ~Eddie_Fb1 is a co-author of submission 2 only
        submission2 = submissions[1]
        assert '~Eddie_Fb1' in [author['username'] for author in submission2.content['authors']['value']]

        ## the reviewer can read the submission but not its authors
        reviewer_submission = reviewer_client.get_note(submission2.id)
        assert 'authors' not in reviewer_submission.content

        ## the program chairs can find the submission by author
        pc_notes = pc_client.get_notes(content={'authors.username': '~Eddie_Fb1'})
        assert [note.id for note in pc_notes] == [submission2.id]

        ## the author can find their own submissions
        author_notes = test_client.get_notes(content={'authors.username': '~SomeFirstName_User1'})
        assert submission_ids.issubset({ note.id for note in author_notes })

        ## the reviewer must not find any ICLR submission by author, using either query the profile page sends
        reviewer_notes = reviewer_client.get_notes(content={'authors.username': '~Eddie_Fb1'})
        assert not submission_ids.intersection({ note.id for note in reviewer_notes }), 'authors are hidden during bidding but the reviewer found the submission by author'

        pc_notes = pc_client.get_notes(content={'authorids': '~Eddie_Fb1'})
        assert [note.id for note in pc_notes] == [submission2.id]

        reviewer_notes = reviewer_client.get_notes(content={'authorids': '~Eddie_Fb1'})
        assert not submission_ids.intersection({ note.id for note in reviewer_notes }), 'authors are hidden during bidding but the reviewer found the submission by author'

        reviewer_notes = reviewer_client.get_notes(content={'authors.username': '~SomeFirstName_User1'})
        assert not submission_ids.intersection({ note.id for note in reviewer_notes }), 'authors are hidden during bidding but the reviewer found the submissions by author'

        reviewer_notes = reviewer_client.get_notes(content={'authorids': '~SomeFirstName_User1'})
        assert not submission_ids.intersection({ note.id for note in reviewer_notes }), 'authors are hidden during bidding but the reviewer found the submissions by author'

        ## the notes search by author goes through Elasticsearch and must not leak the hidden authors either
        pc_notes = pc_client.search_notes(term='~Eddie_Fb1', content='authors', group='all', source='all')
        assert [note.id for note in pc_notes] == [submission2.id]

        ## the name search is a full text match, so it also returns the papers of the other Eddies
        pc_notes = pc_client.search_notes(term='Eddie Fb', content='authors', group='all', source='all')
        assert submission2.id in [note.id for note in pc_notes]

        author_notes = test_client.search_notes(term='~SomeFirstName_User1', content='authors', group='all', source='all')
        assert submission_ids.issubset({ note.id for note in author_notes })

        for term in ['~Eddie_Fb1', 'Eddie Fb', '~SomeFirstName_User1', 'SomeFirstName User']:
            for content in ['authors', 'all']:
                reviewer_notes = reviewer_client.search_notes(term=term, content=content, group='all', source='all')
                assert not submission_ids.intersection({ note.id for note in reviewer_notes }), f'authors are hidden during bidding but the reviewer found the submissions searching "{term}" in {content}'

    def test_institution_edition(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # close submission deadline
        now = datetime.datetime.now()

        full_submission_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Full_Submission')

        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': full_submission_inv.edit['invitation']['cdate'] },
                'due_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=2)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=1.5)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Full_Submission-0-1', count=4)

        edit = pc_client.post_invitation_edit(
                invitations='ICLR.cc/2026/Conference/-/Withdrawal/Dates',
                content={
                    'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                    'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=31)) }
                }
            )

        # manually trigger post submission invitations
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Withdrawal-0-1', count=2)

        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Desk_Rejection/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=31)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Desk_Rejection-0-1', count=2)

        withdrawal_invitations = openreview_client.get_all_invitations(invitation='ICLR.cc/2026/Conference/-/Withdrawal')
        assert len(withdrawal_invitations) == 10

        desk_rejection_invitations = openreview_client.get_all_invitations(invitation='ICLR.cc/2026/Conference/-/Desk_Rejection')
        assert len(desk_rejection_invitations) == 10

        # both stages are grouped under the 'reviewing' timeline stage
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Withdrawal').get_content_value('workflow_stage_name') == 'reviewing'
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Desk_Rejection').get_content_value('workflow_stage_name') == 'reviewing'

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Area_Chairs',
            'ICLR.cc/2026/Conference/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['pdf']['readers'] == ['ICLR.cc/2026/Conference', 'ICLR.cc/2026/Conference/Submission1/Authors']
        assert submissions[0].content['authors']['value'] == [
            {
                'fullname': 'SomeFirstName User',
                'username': '~SomeFirstName_User1',
                'institutions': [{
                    'domain': 'mail.com',
                    'country': 'US'
                }]
            },
            {
                'fullname': 'Eddie Amazon',
                'username': '~Eddie_Amazon1',
                'institutions': [{
                    'domain': 'amazon.com',
                    'country': 'US'
                }]
            },
            {
                'fullname': 'SAE ICLROne',
                'username': '~SAE_ICLROne1',
                'institutions': [{
                    'domain': 'iclr.cc',
                    'country': 'US'
                }]
            }
        ]

        # create submission revision invitation that allows re-order and institution edition
        venue = openreview.venue.helpers.get_venue(pc_client, 'ICLR.cc/2026/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        venue.submission_revision_stage = openreview.stages.SubmissionRevisionStage(
            name='Institution_Revision',
            due_date=due_date,
            remove_fields=['title', 'keywords', 'TLDR', 'abstract', 'pdf', 'email_sharing', 'data_release'],
            allow_author_reorder=openreview.stages.AuthorReorder.ALLOW_INSTITUTION_EDIT
        )
        venue.create_submission_revision_stage()

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Institution_Revision-0-1', count=1)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Institution_Revision', )
        assert len(invitations) == 10

        inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Institution_Revision')
        assert all(field not in inv.edit['note']['content'] for field in ['title', 'authorids', 'abstract', 'TLDR', 'keywords', 'pdf', 'email_sharing', 'data_release'])
        assert 'authors' in inv.edit['note']['content'] and inv.edit['note']['content']['authors'] == {
            "value": {
                "param": {
                    "type": "author{}",
                    "minItems": '${{3/id}/content/authors/value/length}',
                    "maxItems": '${{3/id}/content/authors/value/length}',
                    "properties": {
                        "fullname": {
                            "param": {
                                "type": "string",
                                "enum": ['${...{5/id}/content/authors/value/*/fullname}']
                            }
                        },
                        "username": {
                            "param": {
                                "type": "string",
                                "enum": ['${...{5/id}/content/authors/value/*/username}']
                            }
                        },
                        "institutions": {
                            "param": {
                                "type": "object{}",
                                "properties": {
                                    'name': { 'param': { 'type': 'string', 'optional': True } },
                                    'domain': { 'param': { 'type': 'string' } },
                                    'country': { 'param': { 'type': 'string', 'optional': True } }
                                },
                                'optional': True
                            }
                        }
                    }
                }
            }
        }

        # allow author to edit institution
        author_client=openreview.api.OpenReviewClient(username='senioractioneditor_one@iclr.cc', password=helpers.strong_password)

        # do not allow authors to add author
        with pytest.raises(openreview.OpenReviewException, match=r'.*authors value must NOT have more than 3 unique items*'):
            revision_note = author_client.post_note_edit(
                invitation='ICLR.cc/2026/Conference/Submission1/-/Institution_Revision',
                signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
                note=openreview.api.Note(
                    content={
                        'authors': {
                            'value': [
                                {
                                    'fullname': 'SomeFirstName User',
                                    'username': '~SomeFirstName_User1',
                                    'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                                },
                                {
                                    'fullname': f'Eddie Amazon',
                                    'username': f'~Eddie_Amazon1',
                                    'institutions': [{ 'domain': 'amazon.com', 'country': 'US' }]
                                },
                                {
                                    'fullname': 'SAE ICLROne',
                                    'username': '~SAE_ICLROne1',
                                    'institutions': [{ 'domain': 'iclr.cc', 'country': 'US' }]
                                },
                                {
                                    'fullname': 'Eddie Google',
                                    'username': '~Eddie_Google1',
                                    'institutions': [{ 'domain': 'google.com', 'country': 'US' }]
                                }
                            ]
                        }
                    }
                )
            )

        # do not allow authors to remove author
        with pytest.raises(openreview.OpenReviewException, match=r'.*authors value must NOT have fewer than 3 unique items*'):
            revision_note = author_client.post_note_edit(
                invitation='ICLR.cc/2026/Conference/Submission1/-/Institution_Revision',
                signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
                note=openreview.api.Note(
                    content={
                        'authors': {
                            'value': [
                                {
                                    'fullname': 'SomeFirstName User',
                                    'username': '~SomeFirstName_User1',
                                    'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                                },
                                {
                                    'fullname': f'Eddie Amazon',
                                    'username': f'~Eddie_Amazon1',
                                    'institutions': [{ 'domain': 'amazon.com', 'country': 'US' }]
                                }
                            ]
                        }
                    }
                )
            )

        # do not allow authors to remove + add author (which keeps the total number of unique authors == 3)
        with pytest.raises(openreview.OpenReviewException, match=r'.*fullname must be equal to one of the allowed values: SomeFirstName User, Eddie Amazon, SAE ICLROne*'):
            revision_note = author_client.post_note_edit(
                invitation='ICLR.cc/2026/Conference/Submission1/-/Institution_Revision',
                signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
                note=openreview.api.Note(
                    content={
                        'authors': {
                            'value': [
                                {
                                    'fullname': 'SomeFirstName User',
                                    'username': '~SomeFirstName_User1',
                                    'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                                },
                                {
                                    'fullname': 'SAE ICLROne',
                                    'username': '~SAE_ICLROne1',
                                    'institutions': [{ 'domain': 'iclr.cc', 'country': 'US' }]
                                },
                                {
                                    'fullname': 'Eddie Google',
                                    'username': '~Eddie_Google1',
                                    'institutions': [{ 'domain': 'google.com', 'country': 'US' }]
                                }
                            ]
                        }
                    }
                )
            )

        revision_note = author_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission1/-/Institution_Revision',
            signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'authors': {
                        'value': [
                            {
                                'fullname': 'SomeFirstName User',
                                'username': '~SomeFirstName_User1',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                            },
                            {
                                'fullname': f'Eddie Amazon',
                                'username': f'~Eddie_Amazon1',
                                'institutions': [{ 'domain': 'amazon.com', 'country': 'US' }]
                            },
                            {
                                'fullname': 'SAE ICLROne',
                                'username': '~SAE_ICLROne1',
                                'institutions': [{ 'domain': 'iclr.cc', 'country': 'US' }, { 'domain': 'smith.edu', 'country': 'US' }]
                            }
                        ]
                    }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=revision_note['id'])

        submission = submissions[0]
        submission_authors = submission.content['authors']['value']
        submission_authors.append({
            'fullname': 'Eddie Umass',
            'username': '~Eddie_Umass1',
            'institutions': [{'domain': 'umass.edu', 'country': 'US'}]
        })

        # edit the submission authors as a PC, check authors can update the submission with the new author list
        pc_revision = pc_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/-/PC_Revision',
            signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
            note=openreview.api.Note(
                id = submission.id,
                license = 'CC BY 4.0',
                content = {
                    'title': {'value': submission.content['title']['value']},
                    'abstract': {'value': submission.content['abstract']['value']},
                    'authors': { 'value': submission.content['authors']['value'] },
                    'keywords': {'value': submission.content['keywords']['value']},
                    'pdf': {'value': submission.content['pdf']['value']},
                    'reciprocal_reviewing': {'value': submission.content['reciprocal_reviewing']['value']},
                    'email_sharing': {'value': submission.content['email_sharing']['value']},
                    'data_release': {'value': submission.content['data_release']['value']}
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=pc_revision['id'])

        revision_note = author_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission1/-/Institution_Revision',
            signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'authors': {
                        'value': [
                            {
                                'fullname': 'SomeFirstName User',
                                'username': '~SomeFirstName_User1',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                            },
                            {
                                'fullname': f'Eddie Amazon',
                                'username': f'~Eddie_Amazon1',
                                'institutions': [{ 'domain': 'amazon.com', 'country': 'US' }]
                            },
                            {
                                'fullname': 'SAE ICLROne',
                                'username': '~SAE_ICLROne1',
                                'institutions': [{ 'domain': 'smith.edu', 'country': 'US' }]
                            },
                            {
                                'fullname': 'Eddie Umass',
                                'username': '~Eddie_Umass1',
                                'institutions': [{'domain': 'umass.edu', 'country': 'US'}]
                            }
                        ]
                    }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=revision_note['id'])

        eddie_client = openreview.api.OpenReviewClient(username='eddie@amazon.com', password=helpers.strong_password)
        profile = eddie_client.get_profile('~Eddie_Amazon1')
        # add another name to the profile and set as preferred
        profile.content['names'].append({
            'first': 'Eddie',
            'middle': '',
            'last': 'New',
            'preferred': True
        })
        eddie_client.post_profile(profile)

        ## Request to remove the alternate name
        request_note = eddie_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Eddie_Amazon1'],
            note=openreview.api.Note(
                content={
                    'name': { 'value': 'Eddie Amazon' },
                    'usernames': { 'value': ['~Eddie_Amazon1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            ))

        helpers.await_queue_edit(openreview_client, request_note['id'])

        ## The name appears in a publication, so the request is sent for manual review
        messages = openreview_client.get_messages(to='eddie@amazon.com', subject='Profile name removal request has been received')
        assert len(messages) == 1

        ## Support accepts the request
        decision_note = openreview_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                id=request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            ))

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        note = openreview_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        ## The username (and display name) is replaced with the preferred name in the unified author object
        note = openreview_client.get_note(submission.id)
        assert note.content['authors']['value'][1]['username'] == '~Eddie_New1'
        assert note.content['authors']['value'][1]['fullname'] == 'Eddie New'

        # check authors can still edit institutions and author reorder
        revision_note = author_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission1/-/Institution_Revision',
            signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'authors': {
                        'value': [
                            {
                                'fullname': 'Eddie Umass',
                                'username': '~Eddie_Umass1',
                                'institutions': [{'domain': 'umass.edu', 'country': 'US'}]
                            },
                            {
                                'fullname': 'SAE ICLROne',
                                'username': '~SAE_ICLROne1',
                                'institutions': [{ 'domain': 'smith.edu', 'country': 'US' }, { 'domain': 'iclr.cc', 'country': 'US' }]
                            },
                            {
                                'fullname': f'Eddie New',
                                'username': f'~Eddie_New1',
                                'institutions': [{ 'domain': 'amazon.com', 'country': 'US' }]
                            },
                            {
                                'fullname': 'SomeFirstName User',
                                'username': '~SomeFirstName_User1',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
                            }
                        ]
                    }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=revision_note['id'])

        submission = openreview_client.get_note(submission.id)
        assert submission.content['authors']['value'] == [
            {
                'fullname': 'Eddie Umass',
                'username': '~Eddie_Umass1',
                'institutions': [{ 'domain': 'umass.edu', 'country': 'US' }]
            },
            {
                'fullname': 'SAE ICLROne',
                'username': '~SAE_ICLROne1',
                'institutions': [
                    { 'domain': 'smith.edu', 'country': 'US' },
                    { 'domain': 'iclr.cc', 'country': 'US' }
                ]
            },
            {
                'fullname': 'Eddie New',
                'username': '~Eddie_New1',
                'institutions': [{ 'domain': 'amazon.com', 'country': 'US' }]
            },
            {
                'fullname': 'SomeFirstName User',
                'username': '~SomeFirstName_User1',
                'institutions': [{ 'domain': 'mail.com', 'country': 'US' }]
            }
        ]

    def test_paper_committee_groups(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # create the per paper committee groups before deploying the assignments
        now = datetime.datetime.now()

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Reviewers/-/Submission_Group/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/Reviewers/-/Submission_Group-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Area_Chairs/-/Submission_Group/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/Area_Chairs/-/Submission_Group-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Submission_Group/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/Senior_Area_Chairs/-/Submission_Group-0-1', count=3)

        submission_groups = openreview_client.get_all_groups(prefix='ICLR.cc/2026/Conference/Submission')
        reviewer_groups = [group for group in submission_groups if group.id.endswith('/Reviewers')]
        assert len(reviewer_groups) == 10
        area_chair_groups = [group for group in submission_groups if group.id.endswith('/Area_Chairs')]
        assert len(area_chair_groups) == 10
        senior_area_chair_groups = [group for group in submission_groups if group.id.endswith('/Senior_Area_Chairs')]
        assert len(senior_area_chair_groups) == 10

    def test_ac_assignments(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        submissions = pc_client.get_notes(content={'venueid': 'ICLR.cc/2026/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        config_note = openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Assignment_Configuration',
            readers=['ICLR.cc/2026/Conference'],
            writers=['ICLR.cc/2026/Conference'],
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'ac-matching-1'},
                    'user_demand': { 'value': '1'},
                    'max_papers': { 'value': '10'},
                    'min_papers': { 'value': '0'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'ICLR.cc/2026/Conference/-/Submission&content.venueid=ICLR.cc/2026/Conference/Submission'},
                    'match_group': { 'value': 'ICLR.cc/2026/Conference/Area_Chairs'},
                    'scores_specification': {
                        'value': {
                            'ICLR.cc/2026/Conference/Area_Chairs/-/Bid': {
                                'weight': 1,
                                'default': 0,
                                'translate_map': {
                                    'Very High': 1.0,
                                    'High': 0.5,
                                    'Neutral': 0.0,
                                    'Low': -0.5,
                                    'Very Low': -1.0
                                }
                            }
                        }
                    },
                    'aggregate_score_invitation': { 'value': 'ICLR.cc/2026/Conference/Area_Chairs/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'ICLR.cc/2026/Conference/Area_Chairs/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Assignment_Configuration')

        # propose assignments avoiding the conflicted papers 1 and 10
        area_chairs = ['~AC_ICLROne1', '~AC_ICLRTwo1']
        for idx, submission in enumerate(submissions[1:9]):
            openreview_client.post_edge(openreview.api.Edge(
                invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Proposed_Assignment',
                head=submission.id,
                tail=area_chairs[idx % 2],
                signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                weight=1,
                label='ac-matching-1'
            ))

        # mark the configuration as complete and deploy the assignments
        openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/-/Edit',
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content={ 'status': { 'value': 'Complete' } }
            )
        )

        openreview_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Area_Chairs_Assignment_Deployment/Match',
            content={
                'match_name': { 'value': 'ac-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Area_Chairs_Assignment_Deployment-0-1', count=2)

        # activate the deployment
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        openreview_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Area_Chairs_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Area_Chairs_Assignment_Deployment-0-1', count=3)

        grouped_edges = openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Area_Chairs/-/Assignment', groupby='id')
        assert len(grouped_edges) == 8

        # the paper area chair and senior area chair groups are populated with the deployed assignments
        group = openreview_client.get_group('ICLR.cc/2026/Conference/Submission2/Area_Chairs')
        assert group.members == ['~AC_ICLROne1']
        group = openreview_client.get_group('ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs')
        assert group.members == ['~SAE_ICLROne1']

    def test_reviewer_assignments(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        submissions = pc_client.get_notes(content={'venueid': 'ICLR.cc/2026/Conference/Submission'}, sort='number:asc')

        config_note = openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Assignment_Configuration',
            readers=['ICLR.cc/2026/Conference'],
            writers=['ICLR.cc/2026/Conference'],
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'reviewer-matching-1'},
                    'user_demand': { 'value': '3'},
                    'max_papers': { 'value': '10'},
                    'min_papers': { 'value': '0'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'ICLR.cc/2026/Conference/-/Submission&content.venueid=ICLR.cc/2026/Conference/Submission'},
                    'match_group': { 'value': 'ICLR.cc/2026/Conference/Reviewers'},
                    'scores_specification': {
                        'value': {
                            'ICLR.cc/2026/Conference/Reviewers/-/Bid': {
                                'weight': 1,
                                'default': 0,
                                'translate_map': {
                                    'Very High': 1.0,
                                    'High': 0.5,
                                    'Neutral': 0.0,
                                    'Low': -0.5,
                                    'Very Low': -1.0
                                }
                            }
                        }
                    },
                    'aggregate_score_invitation': { 'value': 'ICLR.cc/2026/Conference/Reviewers/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'ICLR.cc/2026/Conference/Reviewers/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/Reviewers/-/Assignment_Configuration')

        # the quota set in the reviewers group takes precedence over the venue-wide quota
        openreview_client.post_group_edit(
            invitation='ICLR.cc/2026/Conference/-/Edit',
            signatures=['ICLR.cc/2026/Conference'],
            group=openreview.api.Group(
                id='ICLR.cc/2026/Conference',
                content={
                    'submission_assignment_max_reviewers': { 'value': 5 }
                }
            )
        )

        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Reviewers/-/Submission_Max_Reviewers')

        ## Submission_Max_Reviewers has no process function, the edit writes the
        ## group content directly
        pc_client.post_group_edit(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Submission_Max_Reviewers',
            content={ 'submission_assignment_max_reviewers': { 'value': 2 } }
        )

        reviewers_group = openreview_client.get_group('ICLR.cc/2026/Conference/Reviewers')
        assert reviewers_group.content['submission_assignment_max_reviewers']['value'] == 2

        # assign the three reviewers to Submission2 and spread them over the other non-conflicted papers
        reviewers = ['~Reviewer_ICLROne1', '~Reviewer_ICLRTwo1', '~Reviewer_ICLRThree1']
        for reviewer in reviewers[:2]:
            openreview_client.post_edge(openreview.api.Edge(
                invitation='ICLR.cc/2026/Conference/Reviewers/-/Proposed_Assignment',
                head=submissions[1].id,
                tail=reviewer,
                signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                weight=1,
                label='reviewer-matching-1'
            ))

        # the third proposed assignment exceeds the quota of the reviewers group
        with pytest.raises(openreview.OpenReviewException, match=r'You cannot assign more than 2 reviewers to this paper'):
            openreview_client.post_edge(openreview.api.Edge(
                invitation='ICLR.cc/2026/Conference/Reviewers/-/Proposed_Assignment',
                head=submissions[1].id,
                tail=reviewers[2],
                signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                weight=1,
                label='reviewer-matching-1'
            ))

        # raise the quota of the reviewers group to fit the three reviewers
        pc_client.post_group_edit(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Submission_Max_Reviewers',
            content={ 'submission_assignment_max_reviewers': { 'value': 3 } }
        )

        openreview_client.post_edge(openreview.api.Edge(
            invitation='ICLR.cc/2026/Conference/Reviewers/-/Proposed_Assignment',
            head=submissions[1].id,
            tail=reviewers[2],
            signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
            weight=1,
            label='reviewer-matching-1'
        ))

        for idx, submission in enumerate(submissions[2:9]):
            openreview_client.post_edge(openreview.api.Edge(
                invitation='ICLR.cc/2026/Conference/Reviewers/-/Proposed_Assignment',
                head=submission.id,
                tail=reviewers[idx % 3],
                signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                weight=1,
                label='reviewer-matching-1'
            ))

        # mark the configuration as complete and deploy the assignments
        openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/-/Edit',
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content={ 'status': { 'value': 'Complete' } }
            )
        )

        openreview_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Reviewers_Assignment_Deployment/Match',
            content={
                'match_name': { 'value': 'reviewer-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Reviewers_Assignment_Deployment-0-1', count=2)

        # activate the deployment
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        openreview_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Reviewers_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Reviewers_Assignment_Deployment-0-1', count=3)
        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing-0-1', count=4)

        grouped_edges = openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Reviewers/-/Assignment', groupby='id')
        assert len(grouped_edges) == 10

        # the paper reviewer groups are populated with the assigned reviewers
        group = openreview_client.get_group('ICLR.cc/2026/Conference/Submission2/Reviewers')
        assert set(group.members) == {'~Reviewer_ICLROne1', '~Reviewer_ICLRTwo1', '~Reviewer_ICLRThree1'}

    def test_review_stage(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # the paper groups keep the members deployed from the assignments
        assert set(openreview_client.get_group('ICLR.cc/2026/Conference/Submission2/Reviewers').members) == {'~Reviewer_ICLROne1', '~Reviewer_ICLRTwo1', '~Reviewer_ICLRThree1'}
        assert openreview_client.get_group('ICLR.cc/2026/Conference/Submission2/Area_Chairs').members == ['~AC_ICLROne1']

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Area_Chairs',
            'ICLR.cc/2026/Conference/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['pdf']['readers'] == ['ICLR.cc/2026/Conference', 'ICLR.cc/2026/Conference/Submission1/Authors']

        # trigger Submission_Change_Before_Reviewing invitation
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing/Readers',
            content={
                'readers': { 'value': ['everyone'] }
            }
        )

        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing-0-1', count=5)

        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )

        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing-0-1', count=6)

        submissions = pc_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        submission = submissions[0]
        assert len(submissions) == 10
        assert submission.readers == ['everyone']
        assert submission.odate
        assert not submission.pdate
        assert 'readers' not in submission.content['pdf']
        assert 'readers' in submission.content['authors'] and submission.content['authors']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']
        assert 'readers' in submission.content['reciprocal_reviewing'] and submission.content['reciprocal_reviewing']['readers'] == ['ICLR.cc/2026/Conference', f'ICLR.cc/2026/Conference/Submission{submission.number}/Authors']
        assert 'authorids' not in submission.content

        # the bibtex is generated once the submissions become public
        assert '_bibtex' in submission.content
        assert 'author={Anonymous}' in submission.content['_bibtex']['value']
        year = datetime.datetime.now().year
        valid_bibtex = '''@inproceedings{
anonymous'''+str(year)+'''paper,
title={Paper title 1 license revision},
author={Anonymous},
booktitle={Submitted to International Conference on Learning Representations},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + submission.forum + '''},
note={under review}
}'''
        assert submission.content['_bibtex']['value'] == valid_bibtex

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Review/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review-0-1', count=2)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Official_Review')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Official_Review')
        assert invitation and invitation.edit['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs', ## SACs are added by default as readers of reviews
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs', ## ACs are added by default as readers of reviews
            '${3/signatures}'
        ]

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review_Release')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review_Release/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review_Release/Readers')

        review_release_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Official_Review_Release')
        assert review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Reviewers',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # an assigned reviewer posts an official review
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)

        anon_groups = reviewer_client.get_groups(prefix='ICLR.cc/2026/Conference/Submission2/Reviewer_', signatory='~Reviewer_ICLROne1')
        anon_group_id = anon_groups[0].id

        review_edit = reviewer_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review',
            signatures=[anon_group_id],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'Good paper, accept'},
                    'review': { 'value': 'Excellent paper, accept'},
                    'rating': { 'value': 10},
                    'confidence': { 'value': 5},
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review')
        assert len(reviews) == 1
        assert reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            anon_group_id
        ]

    def test_ethics_review_flag(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # the program chairs flag submission 5 for ethics review
        submission = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', number=[5])[0]
        flag_edit = pc_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/-/Ethics_Review_Flag',
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                id=submission.id,
                content={
                    'flagged_for_ethics_review': { 'value': True },
                    'ethics_comments': { 'value': 'Please check the consent for the collected data.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=flag_edit['id'])

        assert openreview_client.get_group('ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers')
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Ethics_Review')
        assert not openreview.tools.get_group(openreview_client, 'ICLR.cc/2026/Conference/Submission4/Ethics_Reviewers')

        # the ethics reviewers and ethics chairs are added as readers of the flagged submission reviews only
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert invitation.edit['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            '${3/signatures}'
        ]

        # the assigned reviewer posts a review on the flagged submission
        assert '~Reviewer_ICLRThree1' in openreview_client.get_group('ICLR.cc/2026/Conference/Submission5/Reviewers').members
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_three@iclr.cc', password=helpers.strong_password)
        anon_group_id = reviewer_client.get_groups(prefix='ICLR.cc/2026/Conference/Submission5/Reviewer_', signatory='~Reviewer_ICLRThree1')[0].id
        review_edit = reviewer_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission5/-/Official_Review',
            signatures=[anon_group_id],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'The data collection needs an ethics review'},
                    'review': { 'value': 'Good paper, but the consent for the collected data is not clear.'},
                    'rating': { 'value': 10},
                    'confidence': { 'value': 5},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        flagged_review = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission5/-/Official_Review')[0]
        assert flagged_review.readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            anon_group_id
        ]

        # the review author is stored in the review readers template with the other readers, so the note readers
        # of the review invitation only use the readers computed for each submission
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review')
        assert invitation.content['review_readers']['value'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Area_Chairs',
            '${3/signatures}'
        ]
        assert invitation.edit['invitation']['edit']['note']['readers'] == ['${5/content/noteReaders/value}']

        # the review readers edit offers the readers with the submission number placeholder used by the review readers template,
        # and the review author like the venues without an ethics review
        readers_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review/Readers')
        reader_options = [item['value'] for item in readers_inv.edit['content']['readers']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Submission{number}/Reviewers/Submitted' in reader_options
        assert '${3/signatures}' in reader_options

        # the program chairs release the reviews to the reviewers who submitted their review, without selecting the review author
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Review/Readers',
            content={
                'readers': {
                    'value': [
                        'ICLR.cc/2026/Conference/Program_Chairs',
                        'ICLR.cc/2026/Conference/Submission{number}/Senior_Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission{number}/Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission{number}/Reviewers/Submitted'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review-0-1', count=3)

        # the selected readers are stored in the review readers template, the invitation still computes the readers per submission
        # and the note readers are not changed, so the review author is no longer a reader because it wasn't selected
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review')
        assert invitation.content['review_readers']['value'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Reviewers/Submitted'
        ]
        assert invitation.edit['invitation']['edit']['note']['readers'] == ['${5/content/noteReaders/value}']

        # the flagged submission keeps the ethics committee as readers of its reviews
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert invitation.edit['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers/Submitted',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]

        # the existing reviews get the new readers, the review authors can still read them as reviewers who submitted
        # their review, and the review of the flagged submission keeps the ethics committee
        reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review')
        assert reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Reviewers/Submitted'
        ]
        flagged_review = openreview_client.get_note(flagged_review.id)
        assert flagged_review.readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers/Submitted',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]

        # restore the default readers, selecting the review author adds it back without changing the note readers
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Review/Readers',
            content={
                'readers': {
                    'value': [
                        'ICLR.cc/2026/Conference/Program_Chairs',
                        'ICLR.cc/2026/Conference/Submission{number}/Senior_Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission{number}/Area_Chairs',
                        '${3/signatures}'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review-0-1', count=4)

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review')
        assert invitation.edit['invitation']['edit']['note']['readers'] == ['${5/content/noteReaders/value}']

        reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review')
        assert reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            reviews[0].signatures[0]
        ]
        flagged_review = openreview_client.get_note(flagged_review.id)
        assert flagged_review.readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            anon_group_id
        ]

    def test_ethics_reviewer_assignments(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        helpers.create_user('ethics_reviewer@iclr.cc', 'Ethics', 'ICLRReviewer')
        openreview_client.add_members_to_group('ICLR.cc/2026/Conference/Ethics_Reviewers', '~Ethics_ICLRReviewer1')

        submission = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', number=[5])[0]
        assert submission.content['flagged_for_ethics_review']['value'] == True
        # the official review posted on the flagged submission must not block the ethics reviewer assignments
        assert openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        submission_change_cdate = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing').cdate

        config_note = openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment_Configuration',
            readers=['ICLR.cc/2026/Conference'],
            writers=['ICLR.cc/2026/Conference'],
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'ethics-matching-1'},
                    'user_demand': { 'value': '1'},
                    'max_papers': { 'value': '5'},
                    'min_papers': { 'value': '0'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'ICLR.cc/2026/Conference/-/Submission&content.venueid=ICLR.cc/2026/Conference/Submission&content.flagged_for_ethics_review=true'},
                    'match_group': { 'value': 'ICLR.cc/2026/Conference/Ethics_Reviewers'},
                    'scores_specification': {
                        'value': {
                            'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Affinity_Score': {
                                'weight': 1,
                                'default': 0
                            }
                        }
                    },
                    'aggregate_score_invitation': { 'value': 'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'ICLR.cc/2026/Conference/Ethics_Reviewers/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment_Configuration')

        openreview_client.post_edge(openreview.api.Edge(
            invitation='ICLR.cc/2026/Conference/Ethics_Reviewers/-/Proposed_Assignment',
            head=submission.id,
            tail='~Ethics_ICLRReviewer1',
            signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
            weight=1,
            label='ethics-matching-1'
        ))

        # mark the configuration as complete and deploy the assignments
        openreview_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/-/Edit',
            signatures=['ICLR.cc/2026/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content={ 'status': { 'value': 'Complete' } }
            )
        )

        match_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Reviewers_Assignment_Deployment/Match')
        assert match_invitation.edit['content']['match_name']['value']['param']['enum'] == ['ethics-matching-1']

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Ethics_Reviewers_Assignment_Deployment/Match',
            content={
                'match_name': { 'value': 'ethics-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Ethics_Reviewers_Assignment_Deployment-0-1', count=2)

        # activate the deployment
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Ethics_Reviewers_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Ethics_Reviewers_Assignment_Deployment-0-1', count=3)

        config_note = openreview_client.get_note(config_note['note']['id'])
        assert config_note.content['status']['value'] == 'Deployed'

        # the ethics reviewer is assigned to the flagged submission and can sign its ethics review
        grouped_edges = openreview_client.get_grouped_edges(invitation='ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment', groupby='id')
        assert len(grouped_edges) == 1
        edges = openreview_client.get_edges(invitation='ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment', head=submission.id)
        assert [edge.tail for edge in edges] == ['~Ethics_ICLRReviewer1']
        assert openreview_client.get_group('ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers').members == ['~Ethics_ICLRReviewer1']
        assignment_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Ethics_Reviewers/-/Assignment')
        assert assignment_invitation.content['review_name']['value'] == 'Ethics_Review'
        assert assignment_invitation.content['committee_role']['value'] == 'ethics_reviewers'

        # flagging already gave the ethics reviewers access to the submission, so the deployment doesn't
        # run the submission change again, which would remove the ethics readers of the flagged submissions
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Submission_Change_Before_Reviewing').cdate == submission_change_cdate

    def test_comment_stage(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment/Form_Fields')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment/Writers_and_Readers')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment/Notifications')

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Comment/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Comment-0-1', count=2)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Official_Comment')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Official_Comment')
        assert invitation.invitees == [
            'ICLR.cc/2026/Conference',
            'openreview.net/Support',
            'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert invitation and invitation.edit['note']['readers']['param']['items'] == [
            {
                "value": "ICLR.cc/2026/Conference/Program_Chairs",
                "optional": False
            },
            {
                "value": "ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs",
                "optional": False
            },
            {
                "value": "ICLR.cc/2026/Conference/Submission1/Area_Chairs",
                "optional": True
            },
            {
                "value": "ICLR.cc/2026/Conference/Submission1/Reviewers",
                "optional": True
            },
            {
                "inGroup": "ICLR.cc/2026/Conference/Submission1/Reviewers",
                "optional": True
            },
            {
                "value": "ICLR.cc/2026/Conference/Submission1/Authors",
                "optional": True
            }
        ]
        assert invitation and invitation.edit['signatures']['param']['items'] == [
            {
                "value": "ICLR.cc/2026/Conference/Program_Chairs",
                "optional": True
            },
            {
                "value": "ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs",
                "optional": True
            },
            {
                "prefix": "ICLR.cc/2026/Conference/Submission1/Area_Chair_.*",
                "optional": True
            },
            {
                "prefix": "ICLR.cc/2026/Conference/Submission1/Reviewer_.*",
                "optional": True
            },
            {
                "value": "ICLR.cc/2026/Conference/Submission1/Authors",
                "optional": True
            }
        ]

        # PC posts an official comment visible to the paper's senior action editors and action editors
        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        comment_edit = pc_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission1/-/Official_Comment',
            signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                content={
                    'title': {'value': 'test comment title'},
                    'comment': {'value': 'test comment'}
                },
                readers=[
                    'ICLR.cc/2026/Conference/Program_Chairs',
                    'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs',
                    'ICLR.cc/2026/Conference/Submission1/Area_Chairs'
                ]
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        comments = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission1/-/Official_Comment')
        assert len(comments) == 1
        assert comments[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs'
        ]


    def test_official_comment_individual_readers(self, client, openreview_client, helpers, test_client):

        ## the comment invitation lets the poster pick an individual assigned reviewer as a reader,
        ## and every participant of the submission, the authors included, can post a comment
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission3/-/Official_Comment')
        assert 'ICLR.cc/2026/Conference/Submission3/Authors' in invitation.invitees
        assert { 'inGroup': 'ICLR.cc/2026/Conference/Submission3/Reviewers', 'optional': True } in invitation.edit['note']['readers']['param']['items']

        ## Submission3 has a single assigned reviewer and Submission4 a different one
        assert openreview_client.get_group('ICLR.cc/2026/Conference/Submission3/Reviewers').members == ['~Reviewer_ICLROne1']
        assert openreview_client.get_group('ICLR.cc/2026/Conference/Submission4/Reviewers').members == ['~Reviewer_ICLRTwo1']

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        author_client = openreview.api.OpenReviewClient(token=test_client.token)

        def post_comment(reader):
            return author_client.post_note_edit(
                invitation='ICLR.cc/2026/Conference/Submission3/-/Official_Comment',
                signatures=['ICLR.cc/2026/Conference/Submission3/Authors'],
                note=openreview.api.Note(
                    replyto=submissions[2].id,
                    content={
                        'title': { 'value': 'test comment title' },
                        'comment': { 'value': 'test comment' }
                    },
                    readers=[
                        'ICLR.cc/2026/Conference/Program_Chairs',
                        'ICLR.cc/2026/Conference/Submission3/Senior_Area_Chairs',
                        reader
                    ]
                )
            )

        ## the authors can not read the group the individual readers are validated against
        with pytest.raises(openreview.OpenReviewException, match=r'.*is not reader of ICLR.cc/2026/Conference/Submission3/Reviewers.*'):
            author_client.get_group('ICLR.cc/2026/Conference/Submission3/Reviewers')

        ## a reviewer that is not assigned to the submission can not be added as an individual reader
        with pytest.raises(openreview.OpenReviewException, match=r'.*readers can only contain the allowed values.*'):
            post_comment('~Reviewer_ICLRTwo1')

        ## the assigned reviewer is rejected too: the paper reviewers group is an anonymous group and
        ## keeps the anonymous ids as members, so a profile id never matches the inGroup validation and
        ## the response does not tell an assigned reviewer apart from an unassigned one
        with pytest.raises(openreview.OpenReviewException, match=r'.*readers can only contain the allowed values.*'):
            post_comment('~Reviewer_ICLROne1')

        ## the anonymous id of a reviewer assigned to another submission is rejected
        other_anon_group_id = openreview_client.get_groups(prefix='ICLR.cc/2026/Conference/Submission4/Reviewer_')[0].id
        with pytest.raises(openreview.OpenReviewException, match=r'.*readers can only contain the allowed values.*'):
            post_comment(other_anon_group_id)

        ## the anonymous id of the assigned reviewer is the only individual reader that is accepted
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)
        anon_group_id = reviewer_client.get_groups(prefix='ICLR.cc/2026/Conference/Submission3/Reviewer_', signatory='~Reviewer_ICLROne1')[0].id

        comment_edit = post_comment(anon_group_id)
        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        comment = openreview_client.get_note(comment_edit['note']['id'])
        assert comment.readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission3/Senior_Area_Chairs',
            anon_group_id
        ]

    def test_withdrawal_stage(self, client, openreview_client, helpers, test_client, request_page, selenium):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # make withdrawn submissions public and reveal the author identities
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Withdrawn_Submission/Readers',
            content={
                'readers': { 'value': ['everyone'] }
            }
        )

        reveal_edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Withdrawn_Submission/Reveal_Authors',
            content={
                'reveal_author_identities': { 'value': True }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=reveal_edit['id'])

        withdrawn_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Withdrawn_Submission')
        assert withdrawn_invitation.edit['note']['readers'] == ['everyone']
        assert withdrawn_invitation.edit['note']['content']['authors']['readers'] == { 'param': { 'const': { 'delete': True } } }

        withdraw_note = test_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Submission10/-/Withdrawal',
                                    signatures=['ICLR.cc/2026/Conference/Submission10/Authors'],
                                    note=openreview.api.Note(
                                        content={
                                            'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' },
                                        }
                                    ))

        helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/-/Withdrawn_Submission')

        # only the recent activity tab is shown in the homepage by default
        venue_group = openreview_client.get_group('ICLR.cc/2026/Conference')
        assert venue_group.content['show_active_submissions']['value'] == False
        assert venue_group.content['show_withdrawn_submissions']['value'] == False
        assert venue_group.content['show_desk_rejected_submissions']['value'] == False
        assert venue_group.content['show_recent_activity_tab']['value'] == True

        ## request the page as the PC, guest requests are cached by the API and would not reflect the changes below
        request_page(selenium, 'http://localhost:3030/group?id=ICLR.cc/2026/Conference', pc_client, by=By.LINK_TEXT, wait_for_element='Recent Activity')
        tabs = selenium.find_element(By.CLASS_NAME, 'nav-tabs').find_elements(By.TAG_NAME, 'li')
        assert [tab.text for tab in tabs] == ['Your Consoles', 'Recent Activity']

        # PCs show the submission tabs and hide the recent activity tab
        pc_client.post_group_edit(
            invitation='ICLR.cc/2026/Conference/-/Homepage_Tabs',
            signatures=['ICLR.cc/2026/Conference'],
            content={
                'show_active_submissions': { 'value': True },
                'show_withdrawn_submissions': { 'value': True },
                'show_desk_rejected_submissions': { 'value': True },
                'show_recent_activity_tab': { 'value': False }
            }
        )

        venue_group = openreview_client.get_group('ICLR.cc/2026/Conference')
        assert venue_group.content['show_active_submissions']['value'] == True
        assert venue_group.content['show_withdrawn_submissions']['value'] == True
        assert venue_group.content['show_desk_rejected_submissions']['value'] == True
        assert venue_group.content['show_recent_activity_tab']['value'] == False

        ## wait for the withdrawn submissions tab, it is only shown once its submissions are loaded
        request_page(selenium, 'http://localhost:3030/group?id=ICLR.cc/2026/Conference', pc_client, by=By.LINK_TEXT, wait_for_element='Withdrawn Submissions')
        tabs = selenium.find_element(By.CLASS_NAME, 'nav-tabs').find_elements(By.TAG_NAME, 'li')
        ## the desk rejected submissions tab is hidden because there are no desk rejected submissions yet
        assert [tab.text for tab in tabs] == ['Your Consoles', 'Active Submissions', 'Withdrawn Submissions']

        note = test_client.get_note(withdraw_note['note']['forum'])
        assert note
        assert 'ICLR.cc/2026/Conference/-/Withdrawn_Submission' in note.invitations
        assert note.content['venueid']['value'] == 'ICLR.cc/2026/Conference/Withdrawn_Submission'
        assert note.content['venue']['value'] == 'ICLR 2026 Conference Withdrawn Submission'
        assert note.readers == ['everyone']
        assert 'readers' not in note.content['authors']

        # the bibtex is deanonymized when the author identities are revealed
        year = datetime.datetime.now().year
        valid_bibtex = '''@misc{
user'''+str(year)+'''paper,
title={Paper title 10},
author={SomeFirstName User and Eddie Umass and SAE ICLROne},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + note.forum + '''}
}'''
        assert note.content['_bibtex']['value'] == valid_bibtex

        # reverse the withdrawal
        withdrawal_reversion_note = pc_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Submission10/-/Withdrawal_Reversion',
                                    signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                                    note=openreview.api.Note(
                                        content={
                                            'revert_withdrawal_confirmation': { 'value': 'We approve the reversion of withdrawn submission.' },
                                        }
                                    ))

        helpers.await_queue_edit(openreview_client, edit_id=withdrawal_reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/Submission10/-/Withdrawal_Reversion')

        note = test_client.get_note(withdraw_note['note']['forum'])
        assert note.content['venueid']['value'] == 'ICLR.cc/2026/Conference/Submission'
        assert note.content['venue']['value'] == 'ICLR 2026 Conference Submission'
        assert note.readers == ['everyone']
        # author identities are hidden again after the reversion
        assert 'readers' in note.content['authors'] and note.content['authors']['readers'] == ['ICLR.cc/2026/Conference', 'ICLR.cc/2026/Conference/Submission10/Authors']

        # the bibtex is anonymous again after the reversion
        valid_bibtex = '''@inproceedings{
anonymous'''+str(year)+'''paper,
title={Paper title 10},
author={Anonymous},
booktitle={Submitted to International Conference on Learning Representations},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + note.forum + '''},
note={under review}
}'''
        assert note.content['_bibtex']['value'] == valid_bibtex

    def test_desk_rejection_and_custom_stage(self, client, openreview_client, helpers, test_client):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # make desk-rejected submissions public and reveal the author identities
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Desk_Rejected_Submission/Readers',
            content={
                'readers': { 'value': ['everyone'] }
            }
        )

        reveal_edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Desk_Rejected_Submission/Reveal_Authors',
            content={
                'reveal_author_identities': { 'value': True }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=reveal_edit['id'])

        desk_rejected_invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Desk_Rejected_Submission')
        assert desk_rejected_invitation.edit['note']['readers'] == ['everyone']
        assert desk_rejected_invitation.edit['note']['content']['authors']['readers'] == { 'param': { 'const': { 'delete': True } } }

        # desk-reject a paper
        desk_reject_note = pc_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection',
                                    signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                                    note=openreview.api.Note(
                                        content={
                                            'desk_reject_comments': { 'value': 'Wrong format.' },
                                        }
                                    ))

        helpers.await_queue_edit(openreview_client, edit_id=desk_reject_note['id'])
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/-/Desk_Rejected_Submission')

        note = pc_client.get_note(desk_reject_note['note']['forum'])
        assert note
        assert 'ICLR.cc/2026/Conference/-/Desk_Rejected_Submission' in note.invitations
        assert note.content['venueid']['value'] == 'ICLR.cc/2026/Conference/Desk_Rejected_Submission'
        assert note.content['venue']['value'] == 'ICLR 2026 Conference Desk Rejected Submission'
        assert note.readers == ['everyone']
        assert 'readers' not in note.content['authors']

        # the bibtex is deanonymized when the author identities are revealed
        year = datetime.datetime.now().year
        valid_bibtex = '''@misc{
user'''+str(year)+'''paper,
title={Paper title 10},
author={SomeFirstName User and Eddie Umass and SAE ICLROne},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + note.forum + '''}
}'''
        assert note.content['_bibtex']['value'] == valid_bibtex

        # add a custom stage for desk-rejected submissions
        venue = openreview.venue.helpers.get_venue(pc_client, 'ICLR.cc/2026/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        venue.custom_stage = openreview.stages.CustomStage(name='Desk_Rejection_Challenge',
            reply_to=openreview.stages.CustomStage.ReplyTo.FORUM,
            source={ 'venueid': 'ICLR.cc/2026/Conference/Desk_Rejected_Submission' },
            due_date=due_date,
            exp_date=due_date + datetime.timedelta(days=1),
            invitees=[openreview.stages.CustomStage.Participants.AUTHORS],
            readers=[openreview.stages.CustomStage.Participants.PROGRAM_CHAIRS, openreview.stages.CustomStage.Participants.SIGNATURES],
            content={
                'desk_reject_challenge': {
                    'order': 1,
                    'description': 'Explain why you think the desk-rejection was not appropriate.',
                    'value': {
                        'param': {
                            'type': 'string',
                            'input': 'textarea',
                            'maxLength': 5000
                        }
                    }
                }
            },
            notify_readers=True,
            email_sacs=False,
            workflow_stage_name='reviewing')

        venue.create_custom_stage()

        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge-0-1', count=1)

        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge').get_content_value('workflow_stage_name') == 'reviewing'

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge')
        assert len(invitations) == 1
        assert invitations[0].id == 'ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Challenge'

        # the custom stage can be configured from the timeline with its edit invitations
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge/Form_Fields')

        # add a field to the challenge form
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge/Form_Fields',
            content={
                'content': {
                    'value': {
                        'supporting_evidence': {
                            'order': 2,
                            'description': 'Optionally add links or references supporting your challenge.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'input': 'textarea',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge-0-1', count=2)

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Challenge')
        assert 'desk_reject_challenge' in invitation.edit['note']['content']
        assert 'supporting_evidence' in invitation.edit['note']['content']

        # extend the challenge deadline
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=6)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Desk_Rejection_Challenge-0-1', count=3)

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Challenge')
        assert invitation.duedate == new_duedate

        edit = test_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Challenge',
                                    signatures=['ICLR.cc/2026/Conference/Submission10/Authors'],
                                    note=openreview.api.Note(
                                        content={
                                            'desk_reject_challenge': { 'value': 'We missed our checklist, please let us upload it during the rebuttal stage.' },
                                            'supporting_evidence': { 'value': 'https://iclr.cc/checklist' },
                                        }
                                    ))
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], count=1)

        # reverse the desk-rejection
        desk_rejection_reversion_note = pc_client.post_note_edit(invitation='ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Reversion',
                                    signatures=['ICLR.cc/2026/Conference/Program_Chairs'],
                                    note=openreview.api.Note(
                                        content={
                                            'revert_desk_rejection_confirmation': { 'value': 'We approve the reversion of desk-rejected submission.' },
                                        }
                                    ))

        helpers.await_queue_edit(openreview_client, edit_id=desk_rejection_reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Reversion')

        note = pc_client.get_note(desk_reject_note['note']['forum'])
        assert note.content['venueid']['value'] == 'ICLR.cc/2026/Conference/Submission'
        assert note.content['venue']['value'] == 'ICLR 2026 Conference Submission'
        assert note.readers == ['everyone']
        # author identities are hidden again after the reversion
        assert 'readers' in note.content['authors'] and note.content['authors']['readers'] == ['ICLR.cc/2026/Conference', 'ICLR.cc/2026/Conference/Submission10/Authors']

        # the bibtex is anonymous again after the reversion
        valid_bibtex = '''@inproceedings{
anonymous'''+str(year)+'''paper,
title={Paper title 10},
author={Anonymous},
booktitle={Submitted to International Conference on Learning Representations},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + note.forum + '''},
note={under review}
}'''
        assert note.content['_bibtex']['value'] == valid_bibtex

        # the custom stage invitation is expired after the reversion
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission10/-/Desk_Rejection_Challenge')
        assert invitation.ddate <= openreview.tools.datetime_millis(datetime.datetime.now())

    def test_review_release_stage(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # release the reviews to the default readers: the program chairs, the assigned committee and the authors
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Review_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review_Release-0-1', count=2)
        # two more runs than the review stage because test_ethics_review_flag changes the review readers twice
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review-0-1', count=5)

        reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review')
        assert len(reviews) == 1
        assert reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Reviewers',
            'ICLR.cc/2026/Conference/Submission2/Authors'
        ]

        # the released readers are stored in the review readers template, so the flagged submission keeps the ethics committee
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review')
        assert invitation.content['review_readers']['value'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Reviewers',
            'ICLR.cc/2026/Conference/Submission{number}/Authors'
        ]
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert invitation.edit['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers',
            'ICLR.cc/2026/Conference/Submission5/Authors',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]
        flagged_reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert len(flagged_reviews) == 1
        assert flagged_reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers',
            'ICLR.cc/2026/Conference/Submission5/Authors',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]

        # release the reviews to the reviewers who submitted their review and to the review author, the previous
        # release didn't select the review author, so this adds it back
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Review_Release/Readers',
            content = {
                'readers': {
                    'value': [
                        'ICLR.cc/2026/Conference/Program_Chairs',
                        'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Reviewers/Submitted',
                        '${3/signatures}'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review_Release-0-1', count=3)
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review-0-1', count=6)

        # the review author is stored in the review readers template with the other released readers
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review')
        assert invitation.content['review_readers']['value'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission{number}/Reviewers/Submitted',
            '${3/signatures}'
        ]
        assert invitation.edit['invitation']['edit']['note']['readers'] == ['${5/content/noteReaders/value}']

        reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review')
        assert len(reviews) == 1
        assert reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Reviewers/Submitted',
            reviews[0].signatures[0]
        ]

        # the flagged submission still adds the ethics committee, and the review author stays a reader
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert invitation.edit['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers/Submitted',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            '${3/signatures}'
        ]
        flagged_reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert len(flagged_reviews) == 1
        assert flagged_reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers/Submitted',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            flagged_reviews[0].signatures[0]
        ]

        # release the reviews to the public, the release is active so changing its readers applies the release again
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Review_Release/Readers',
            content = {
                'readers': {
                    'value': ['everyone']
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review_Release-0-1', count=4)
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Review-0-1', count=7)

        review_release_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Official_Review_Release')
        assert review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == ['everyone']

        reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Review')
        assert len(reviews) == 1
        assert reviews[0].readers == ['everyone']

        # the release stores the released readers in the review readers template, so the readers are still computed per submission
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review')
        assert invitation.content['review_readers']['value'] == ['everyone']
        assert invitation.edit['invitation']['edit']['note']['readers'] == ['${5/content/noteReaders/value}']
        # public reviews are not restricted, so the flagged submission doesn't add the ethics committee
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert invitation.edit['note']['readers'] == ['everyone']
        flagged_reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission5/-/Official_Review')
        assert flagged_reviews[0].readers == ['everyone']

    def test_ethics_review_release(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # the ethics reviews are not released by default, the release activates long after the ethics reviews are due
        release_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Review_Release')
        ethics_review_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Review')
        assert release_inv.cdate > ethics_review_inv.edit['invitation']['duedate'] + (60*60*1000*24*7*4)
        assert release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        # the release readers edit offers the ethics committee
        readers_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Ethics_Review_Release/Readers')
        reader_options = [item['value'] for item in readers_inv.edit['content']['readers']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Ethics_Chairs' in reader_options
        assert 'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Ethics_Reviewers' in reader_options
        # the other releases don't offer it
        readers_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Review_Release/Readers')
        reader_options = [item['value'] for item in readers_inv.edit['content']['readers']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Ethics_Chairs' not in reader_options

        # open the ethics review form
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Ethics_Review/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Ethics_Review-0-1', count=2)

        # only the flagged submission has an ethics review form
        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Ethics_Review')
        assert [invitation.id for invitation in invitations] == ['ICLR.cc/2026/Conference/Submission5/-/Ethics_Review']

        ethics_reviewer_client = openreview.api.OpenReviewClient(username='ethics_reviewer@iclr.cc', password=helpers.strong_password)
        anon_group_id = ethics_reviewer_client.get_groups(prefix='ICLR.cc/2026/Conference/Submission5/Ethics_Reviewer_', signatory='~Ethics_ICLRReviewer1')[0].id
        ethics_review_edit = ethics_reviewer_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission5/-/Ethics_Review',
            signatures=[anon_group_id],
            note=openreview.api.Note(
                content={
                    'recommendation': { 'value': '2: Serious ethical issues that need to be addressed in the final version' },
                    'ethics_review': { 'value': 'The paper needs to explain how the consent for the collected data was obtained.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=ethics_review_edit['id'])

        # by default the ethics review is only visible to the program chairs, the ethics chairs and its author
        ethics_review = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission5/-/Ethics_Review')[0]
        assert ethics_review.readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            anon_group_id
        ]
        assert ethics_review.nonreaders == ['ICLR.cc/2026/Conference/Submission5/Authors']

        # the program chairs release the ethics reviews to the ethics committee and the authors
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Ethics_Review_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Ethics_Review_Release-0-1', count=2)
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Ethics_Review-0-1', count=3)

        ethics_review = openreview_client.get_note(ethics_review.id)
        assert ethics_review.readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Ethics_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Ethics_Reviewers',
            'ICLR.cc/2026/Conference/Submission5/Authors'
        ]
        assert not ethics_review.nonreaders

    def test_public_comment_stage(self, client, openreview_client, helpers, test_client):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        # the reviews are public, allow the participants to make their comments public too.
        # "everyone" is not one of the reader options of the comment stage, add it to the
        # options of the Writers_and_Readers invitation. TODO: enable this automatically.
        writers_and_readers_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment/Writers_and_Readers')
        reader_options = writers_and_readers_inv.edit['content']['readers']['value']['param']['items']
        assert { 'value': 'everyone', 'optional': True } not in [option['value'] for option in reader_options]

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Edit',
            signatures=['ICLR.cc/2026/Conference'],
            invitation=openreview.api.Invitation(
                id='ICLR.cc/2026/Conference/-/Official_Comment/Writers_and_Readers',
                signatures=['ICLR.cc/2026/Conference'],
                edit={
                    'content': {
                        'readers': {
                            'value': {
                                'param': {
                                    'type': 'object[]',
                                    'input': 'select',
                                    'items': [{ 'value': { 'value': 'everyone', 'optional': True }, 'optional': True, 'description': 'Public' }] + reader_options
                                }
                            }
                        }
                    }
                }
            )
        )

        writers_and_readers_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Official_Comment/Writers_and_Readers')
        assert writers_and_readers_inv.edit['content']['readers']['value']['param']['items'][0]['value'] == { 'value': 'everyone', 'optional': True }

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Official_Comment/Writers_and_Readers',
            content={
                'writers': {
                    'value': [
                        'ICLR.cc/2026/Conference/Program_Chairs',
                        'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Area_Chairs',
                        'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Reviewers',
                        'ICLR.cc/2026/Conference/Submission${3/content/noteNumber/value}/Authors'
                    ]
                },
                'readers': {
                    'value': [
                        { 'value': 'everyone', 'optional': True },
                        { 'value': 'ICLR.cc/2026/Conference/Program_Chairs', 'optional': False },
                        { 'value': 'ICLR.cc/2026/Conference/Submission${8/content/noteNumber/value}/Senior_Area_Chairs', 'optional': False },
                        { 'value': 'ICLR.cc/2026/Conference/Submission${8/content/noteNumber/value}/Area_Chairs', 'optional': True },
                        { 'value': 'ICLR.cc/2026/Conference/Submission${8/content/noteNumber/value}/Reviewers', 'optional': True },
                        { 'value': 'ICLR.cc/2026/Conference/Submission${8/content/noteNumber/value}/Authors', 'optional': True }
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Official_Comment-0-1', count=3)

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission2/-/Official_Comment')
        assert invitation.edit['note']['readers']['param']['items'][0] == { 'value': 'everyone', 'optional': True }
        assert invitation.invitees == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Reviewers',
            'ICLR.cc/2026/Conference/Submission2/Authors'
        ]

        submission = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')[1]

        # the authors post a public comment
        comment_edit = test_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Comment',
            signatures=['ICLR.cc/2026/Conference/Submission2/Authors'],
            note=openreview.api.Note(
                replyto=submission.id,
                content={
                    'comment': { 'value': 'We thank the reviewers for their feedback.' }
                },
                readers=['everyone']
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        # the comment is visible to the public
        guest_client = openreview.api.OpenReviewClient()
        comments = guest_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Official_Comment')
        assert len(comments) == 1
        assert comments[0].readers == ['everyone']
        assert comments[0].signatures == ['ICLR.cc/2026/Conference/Submission2/Authors']
        assert comments[0].content['comment']['value'] == 'We thank the reviewers for their feedback.'

        # create the public comment invitation so anybody can comment on the submissions.
        # TODO: enable this automatically.
        venue = openreview.venue.helpers.get_venue(pc_client, 'ICLR.cc/2026/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        venue.comment_stage = openreview.stages.CommentStage(
            allow_public_comments=True,
            start_date=now,
            end_date=now + datetime.timedelta(days=5)
        )
        venue.invitation_builder.set_public_comment_invitation()

        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Public_Comment-0-1', count=1)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Public_Comment')
        assert len(invitations) == 10
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Public_Comment').get_content_value('workflow_stage_name') == 'discussion'

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission2/-/Public_Comment')
        assert invitation.invitees == ['everyone']
        # the venue participants use the official comment invitation instead
        assert invitation.noninvitees == [
            'ICLR.cc/2026/Conference/Submission2/Authors',
            'ICLR.cc/2026/Conference/Submission2/Reviewers',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Program_Chairs'
        ]
        assert invitation.edit['note']['readers'] == ['everyone']

        # the public comment dates can be edited from the timeline
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Public_Comment/Dates')

        new_expdate = openreview.tools.datetime_millis(now + datetime.timedelta(days=10))
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Public_Comment/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'expiration_date': { 'value': new_expdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Public_Comment-0-1', count=2)

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission2/-/Public_Comment')
        assert invitation.expdate == new_expdate

        # a user that is not part of the venue posts a public comment
        helpers.create_user('reader@mail.com', 'Public', 'Reader')
        public_reader_client = openreview.api.OpenReviewClient(username='reader@mail.com', password=helpers.strong_password)
        public_comment_edit = public_reader_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission2/-/Public_Comment',
            signatures=['~Public_Reader1'],
            note=openreview.api.Note(
                replyto=submission.id,
                content={
                    'comment': { 'value': 'Have the authors considered a larger benchmark?' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=public_comment_edit['id'])

        public_comments = guest_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Public_Comment')
        assert len(public_comments) == 1
        assert public_comments[0].readers == ['everyone']
        assert public_comments[0].signatures == ['~Public_Reader1']

    def test_author_reviews_notification(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Reviews_Notification')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Reviews_Notification/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Reviews_Notification/Fields_to_Include')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Reviews_Notification/Templates')

        # select the review fields to include in the email
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Reviews_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['review', 'rating', 'confidence'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Reviews_Notification-0-1', count=2)

        # trigger the notification process
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Reviews_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Reviews_Notification-0-1', count=3)

        # only Submission2 and Submission5 (flagged for ethics review) have a review, so only their authors are notified
        messages = openreview_client.get_messages(subject='[ICLR 2026] The reviews for your submission.*')
        assert messages
        assert all('Paper title 2' in message['content']['subject'] or 'Paper title 5' in message['content']['subject'] for message in messages)
        assert any('Paper title 5' in message['content']['subject'] for message in messages)
        recipients = [message['content']['to'] for message in messages]
        assert 'test@mail.com' in recipients

    def test_rebuttal_revision_stage(self, client, openreview_client, helpers, test_client):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        # allow authors to upload a new PDF as part of the rebuttal, keeping the revision history
        # visible to the readers of the submission so reviewers can compare versions
        venue = openreview.venue.helpers.get_venue(pc_client, 'ICLR.cc/2026/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        venue.submission_revision_stage = openreview.stages.SubmissionRevisionStage(
            name='Rebuttal_Revision',
            start_date=now,
            due_date=now + datetime.timedelta(days=3),
            remove_fields=['title', 'abstract', 'keywords', 'email_sharing', 'data_release', 'reciprocal_reviewing'],
            allow_author_reorder=openreview.stages.AuthorReorder.DISALLOW_EDIT,
            source={ 'venueid': 'ICLR.cc/2026/Conference/Submission' },
            revision_history_readers=['${{2/note/id}/readers}'],
            workflow_stage_name='discussion'
        )
        venue.create_submission_revision_stage()

        helpers.await_queue_edit(openreview_client, 'ICLR.cc/2026/Conference/-/Rebuttal_Revision-0-1', count=1)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Rebuttal_Revision')
        assert len(invitations) == 10
        assert openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Rebuttal_Revision').get_content_value('workflow_stage_name') == 'discussion'

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Rebuttal_Revision')
        assert 'pdf' in invitation.edit['note']['content']
        assert 'title' not in invitation.edit['note']['content']
        assert 'authors' not in invitation.edit['note']['content']
        # the revision history is visible to the readers of the submission, the papers are public
        assert invitation.edit['readers'] == ['everyone']

        # author uploads a new PDF
        revision_edit = test_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission1/-/Rebuttal_Revision',
            signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'pdf': { 'value': '/pdf/' + 'q' * 40 +'.pdf' }
                }
            ))
        helpers.await_queue_edit(openreview_client, edit_id=revision_edit['id'])

        submission = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')[0]
        assert submission.content['pdf']['value'] == '/pdf/' + 'q' * 40 +'.pdf'

        # a reviewer can see the revision to compare the different versions
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_one@iclr.cc', password=helpers.strong_password)
        revision_edits = reviewer_client.get_note_edits(note_id=submission.id, invitation='ICLR.cc/2026/Conference/Submission1/-/Rebuttal_Revision')
        assert len(revision_edits) == 1

    def test_rebuttal_stage(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Rebuttal')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Rebuttal/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Rebuttal/Form_Fields')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Rebuttal/Readers')

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Rebuttal/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Rebuttal-0-1', count=2)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Author_Rebuttal')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Author_Rebuttal')
        assert invitation.invitees == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]

        assert invitation and invitation.edit['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]

    def test_metareview_stage(self, client, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        metareview_inv = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review')
        assert metareview_inv
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review/Form_Fields')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review/Readers')
        content = metareview_inv.edit['invitation']['edit']['note']['content']
        assert all(field in content for field in ['metareview', 'recommendation', 'confidence'])

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision/Form_Fields')

        metareview_sac_revision_inv = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision')
        assert metareview_sac_revision_inv
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision/Dates')
        content = metareview_sac_revision_inv.edit['invitation']['edit']['note']['content']
        assert all(field in content for field in ['metareview', 'recommendation', 'confidence'])

        metareview_content = {
            "final_metareview": {
                "order": 1,
                "description": "Please provide an evaluation of the quality, clarity, originality and significance of this work, including a list of its pros and cons. Your comment or reply (max 5000 characters). Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq",
                "value": {
                    "param": {
                        "type": "string",
                        "maxLength": 5000,
                        "markdown": True,
                        "input": "textarea"
                    }
                }
            },
            "final_recommendation": {
                "order": 2,
                "value": {
                    "param": {
                        "type": "string",
                        "enum": [
                            "Accept (Oral)",
                            "Accept (Poster)",
                            "Reject"
                        ],
                        "input": "radio"
                    }
                }
            },
            "final_confidence": {
                "order": 3,
                "value": {
                    "param": {
                        "type": "integer",
                        "enum": [
                            {
                                "value": 5,
                                "description": "5: The area chair is absolutely certain"
                            },
                            {
                                "value": 4,
                                "description": "4: The area chair is confident but not absolutely certain"
                            },
                            {
                                "value": 3,
                                "description": "3: The area chair is somewhat confident"
                            },
                            {
                                "value": 2,
                                "description": "2: The area chair is not sure"
                            },
                            {
                                "value": 1,
                                "description": "1: The area chair's evaluation is an educated guess"
                            }
                        ],
                        "input": "radio"
                    }
                }
            },
            'metareview': {
                'delete': True
            },
            'recommendation': {
                'delete': True
            },
            'confidence': {
                'delete': True
            }
        }

        # edit the metareview form
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Meta_Review/Form_Fields',
            content = {
                'content': {
                    'value': metareview_content
                },
                'recommendation_field_name': {
                    'value': 'final_recommendation'
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Meta_Review-0-1', count=2)

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Meta_Review/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Meta_Review-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Meta_Review')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Meta_Review')
        assert invitation.invitees == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs'
        ]

        assert invitation and invitation.edit['readers'] == [
            'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs',
            'ICLR.cc/2026/Conference/Program_Chairs'
        ]
        assert all(field in invitation.edit['note']['content'] for field in ['final_metareview', 'final_recommendation', 'final_confidence'])
        assert not all (field in invitation.edit['note']['content'] for field in ['metareview', 'recommendation', 'confidence'])

        # assert meta review revision invitation is edited with metareview fields
        meta_review_revision_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision')
        content = meta_review_revision_inv.edit['invitation']['edit']['note']['content']
        assert all(field in content for field in ['final_metareview', 'final_recommendation', 'final_confidence'])
        assert not all (field in content for field in ['metareview', 'recommendation', 'confidence'])

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_Release')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_Release/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_Release/Readers')

        # allow PC to directly edit metareview revision invitation content
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision/Form_Fields',
            content = {
                'content': {
                    'value': {
                        "private_comment_to_PCs": {
                            "order": 10,
                            "value": {
                                "param": {
                                    "type": "string",
                                    "maxLength": 5000,
                                    "markdown": True,
                                    "input": "textarea"
                                }
                            },
                            "readers": [
                                "ICLR.cc/2026/Conference/Program_Chairs",
                                "ICLR.cc/2026/Conference/Submission${7/content/noteNumber/value}/Senior_Area_Chairs"
                            ]
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision-0-1', count=3)

        # assert metareview revision invitation has metareview fields plus the new private comment field
        meta_review_revision_inv = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision')
        content = meta_review_revision_inv.edit['invitation']['edit']['note']['content']
        assert all(field in content for field in ['final_metareview', 'final_recommendation', 'final_confidence', 'private_comment_to_PCs'])
        assert not all (field in content for field in ['metareview', 'recommendation', 'confidence'])

        meta_review_release_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Meta_Review_Release')
        assert meta_review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Reviewers',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # the assigned area chair posts a meta review using the custom form
        ac_client = openreview.api.OpenReviewClient(username='areachair_one@iclr.cc', password=helpers.strong_password)

        anon_groups = ac_client.get_groups(prefix='ICLR.cc/2026/Conference/Submission2/Area_Chair_', signatory='~AC_ICLROne1')
        anon_group_id = anon_groups[0].id

        meta_review_edit = ac_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission2/-/Meta_Review',
            signatures=[anon_group_id],
            note=openreview.api.Note(
                content={
                    'final_metareview': { 'value': 'This is a good paper, accept as poster.' },
                    'final_recommendation': { 'value': 'Accept (Poster)' },
                    'final_confidence': { 'value': 5 }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=meta_review_edit['id'])

        meta_reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Meta_Review')
        assert len(meta_reviews) == 1
        assert meta_reviews[0].content['final_recommendation']['value'] == 'Accept (Poster)'

    def test_metareview_release_stage(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        # release the meta reviews to the committee and the authors
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Meta_Review_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Meta_Review_Release-0-1', count=2)
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Meta_Review-0-1', count=4)

        meta_reviews = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Meta_Review')
        assert len(meta_reviews) == 1
        assert meta_reviews[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission2/Reviewers',
            'ICLR.cc/2026/Conference/Submission2/Authors'
        ]

        # the meta reviews of the submission flagged for ethics review are also released to the ethics chairs,
        # the ethics reviewers are not readers of the meta reviews
        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission5/-/Meta_Review')
        assert invitation.edit['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission5/Reviewers',
            'ICLR.cc/2026/Conference/Submission5/Authors',
            'ICLR.cc/2026/Conference/Ethics_Chairs'
        ]

    def test_metareview_sac_revision_stage(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision').get_content_value('workflow_stage_name') == 'meta_review'

        # create the per paper SAC revision invitations
        now = datetime.datetime.now()
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Meta_Review_SAC_Revision-0-1', count=4)

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission2/-/Meta_Review_SAC_Revision')
        assert all(field in invitation.edit['note']['content'] for field in ['final_metareview', 'final_recommendation', 'final_confidence', 'private_comment_to_PCs'])

        meta_review = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission2/-/Meta_Review')[0]

        # the senior area chair revises the meta review of their assigned area chair
        sac_client = openreview.api.OpenReviewClient(username='senioractioneditor_one@iclr.cc', password=helpers.strong_password)
        revision_edit = sac_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission2/-/Meta_Review_SAC_Revision',
            signatures=['ICLR.cc/2026/Conference/Submission2/Senior_Area_Chairs'],
            note=openreview.api.Note(
                id=meta_review.id,
                content={
                    'final_metareview': { 'value': 'Good paper, accept as poster. Verified by the SAC.' },
                    'final_recommendation': { 'value': 'Accept (Poster)' },
                    'final_confidence': { 'value': 4 },
                    'private_comment_to_PCs': { 'value': 'The meta review is consistent with the reviews.' }
                }
            )
        )

        meta_review = openreview_client.get_note(meta_review.id)
        assert meta_review.content['final_metareview']['value'] == 'Good paper, accept as poster. Verified by the SAC.'
        assert meta_review.content['final_confidence']['value'] == 4
        assert meta_review.content['private_comment_to_PCs']['value'] == 'The meta review is consistent with the reviews.'

    def test_decision_stage(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        invitation = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision')
        assert invitation
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision/Readers')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision/Decision_Options')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision_Upload')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision_Upload/Decision_CSV')

        # edit decision options
        edit = pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Decision/Decision_Options',
            content={
                'decision_options': { 'value': ['Accept (Oral)', 'Accept (Poster)', 'Reject'] },
                'accept_decision_options': { 'value': ['Accept (Oral)', 'Accept (Poster)'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Decision-0-1', count=2)

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Decision-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Decision')
        assert len(invitations) == 10

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Decision')

        assert invitation and invitation.edit['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs'
        ]

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/-/Decision/Readers')
        reader_values = [item['value'] for item in invitation.edit['content']['readers']['value']['param']['items']]
        assert 'ICLR.cc/2026/Conference/Senior_Area_Chairs' in reader_values
        assert 'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs' in reader_values

        # upload decisions using a CSV file
        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')

        decisions = ['Accept (Oral)', 'Accept (Poster)', 'Reject']
        comment = {
            'Accept (Oral)': 'Congratulations on your oral acceptance.',
            'Accept (Poster)': 'Congratulations on your poster acceptance.',
            'Reject': 'We regret to inform you...'
        }

        with open(os.path.join(os.path.dirname(__file__), 'data/ICLR_2026_decisions.csv'), 'w') as file_handle:
            writer = csv.writer(file_handle)
            writer.writerow([submissions[0].number, 'Accept (Oral)', comment['Accept (Oral)']])
            writer.writerow([submissions[1].number, 'Accept (Poster)', comment['Accept (Poster)']])
            writer.writerow([submissions[2].number, 'Reject', comment['Reject']])
            for submission in submissions[3:]:
                decision = random.choice(decisions)
                writer.writerow([submission.number, decision, comment[decision]])

        url = pc_client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/ICLR_2026_decisions.csv'),
                                        'ICLR.cc/2026/Conference/-/Decision_Upload/Decision_CSV', 'decision_CSV')

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Decision_Upload/Decision_CSV',
            content={
                'decision_CSV': { 'value': url }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Decision_Upload-0-1', count=2)

        # trigger decision upload process
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Decision_Upload/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Decision_Upload-0-1', count=3)

        helpers.await_queue_edit(openreview_client, invitation='ICLR.cc/2026/Conference/Submission1/-/Decision')

        decision_note = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission1/-/Decision')[0]
        assert decision_note and decision_note.content['decision']['value'] == 'Accept (Oral)'
        assert decision_note.readers == ['ICLR.cc/2026/Conference/Program_Chairs']
        assert decision_note.nonreaders == ['ICLR.cc/2026/Conference/Submission1/Authors']

    def test_decision_release_stage(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision_Release')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision_Release/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Decision_Release/Readers')

        decision_release_inv = openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/-/Decision_Release')
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Reviewers',
            'ICLR.cc/2026/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['nonreaders'] == []

        # release decisions to the paper committees and authors
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Decision_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Decision_Release-0-1', count=2)
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Decision-0-1', count=4)

        decisions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/Submission1/-/Decision')
        assert len(decisions) == 1
        assert decisions[0].readers == [
            'ICLR.cc/2026/Conference/Program_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Senior_Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Area_Chairs',
            'ICLR.cc/2026/Conference/Submission1/Reviewers',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert decisions[0].nonreaders == []

    def test_author_decision_notification(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification/Fields_to_Include')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification/Templates')

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification/Fields_to_Include')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification/Templates')

        # select the decision fields to include in the email
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Reject_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Reject_Decision_Notification-0-1', count=2)

        # trigger the notification process
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Accept_Oral_Decision_Notification-0-1', count=3)

        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Accept_Poster_Decision_Notification-0-1', count=3)

        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Author_Reject_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Author_Reject_Decision_Notification-0-1', count=3)

        # all the submissions have a decision, the authors of each submission are notified
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ICLR 2026] The decision for your submission.*')
        assert len(messages) == 10

    def test_camera_ready_revision_stage(self, client, openreview_client, helpers, test_client):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        camera_ready_inv = openreview_client.get_invitation(id='ICLR.cc/2026/Conference/-/Camera_Ready_Revision')
        content = camera_ready_inv.edit['invitation']['edit']['note']['content']

        # by default the authors field is locked so authors can only be re-ordered as well as institutions
        assert 'authors' in content and content['authors']['value'] == {
            "param": {
                "type": "author{}",
                "minItems": '${{3/id}/content/authors/value/length}',
                "maxItems": '${{3/id}/content/authors/value/length}',
                "properties": {
                    "fullname": {
                        "param": {
                            "type": "string",
                            "enum": ['${...{5/id}/content/authors/value/*/fullname}']
                        }
                    },
                    "username": {
                        "param": {
                            "type": "string",
                            "enum": ['${...{5/id}/content/authors/value/*/username}']
                        }
                    },
                    "institutions": {
                        "param": {
                            "type": "object{}",
                            "properties": {
                                'name': { 'param': { 'type': 'string', 'optional': True } },
                                'domain': { 'param': { 'type': 'string' } },
                                'country': { 'param': { 'type': 'string', 'optional': True } }
                            },
                            'optional': True
                        }
                    }
                }
            }
        }

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Camera_Ready_Revision/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Camera_Ready_Revision/Form_Fields')

        # create child invitations for accepted submissions only
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Camera_Ready_Revision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Camera_Ready_Revision-0-1', count=2)

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        accepted_numbers = []
        for submission in submissions:
            decision = openreview_client.get_notes(invitation=f'ICLR.cc/2026/Conference/Submission{submission.number}/-/Decision')[0]
            if 'Accept' in decision.content['decision']['value']:
                accepted_numbers.append(submission.number)

        invitations = openreview_client.get_invitations(invitation='ICLR.cc/2026/Conference/-/Camera_Ready_Revision')
        assert len(invitations) == len(accepted_numbers)
        assert openreview.tools.get_invitation(openreview_client, 'ICLR.cc/2026/Conference/Submission3/-/Camera_Ready_Revision') is None

        invitation = openreview_client.get_invitation('ICLR.cc/2026/Conference/Submission1/-/Camera_Ready_Revision')
        assert invitation.invitees == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]

        # author posts a camera-ready revision
        submission = submissions[0]
        revision_edit = test_client.post_note_edit(
            invitation='ICLR.cc/2026/Conference/Submission1/-/Camera_Ready_Revision',
            signatures=['ICLR.cc/2026/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': submission.content['title']['value'] },
                    'abstract': { 'value': submission.content['abstract']['value'] + ' camera ready' },
                    'authors': { 'value': submission.content['authors']['value'] },
                    'keywords': { 'value': submission.content['keywords']['value'] },
                    'pdf': { 'value': submission.content['pdf']['value'] },
                }
            ))
        helpers.await_queue_edit(openreview_client, edit_id=revision_edit['id'])

        submission = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')[0]
        assert submission.content['abstract']['value'].endswith('camera ready')

    def test_release_submissions(self, client, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@iclr.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == ['everyone']
        assert not submissions[0].pdate
        assert submissions[0].content['authors']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['venueid']['value'] == 'ICLR.cc/2026/Conference/Submission'

        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision/Dates')

        # accepted papers are released to the public by default along with author identities, pdfs are hidden
        inv = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision')
        assert inv.edit['note']['readers'] == ['everyone']
        assert inv.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }
        assert inv.edit['note']['content']['pdf']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission${{4/id}/number}/Authors'
        ]

        inv = pc_client.get_invitation('ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision')
        assert inv.edit['note']['readers'] == ['everyone']
        assert inv.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }
        assert inv.edit['note']['content']['pdf']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission${{4/id}/number}/Authors'
        ]

         # release pdfs of accepted papers to the public
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'pdf': {
                            'readers': {
                                'const': {
                                    'delete': True
                                }
                            }
                        }
                    }
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'pdf': {
                            'readers': {
                                'const': {
                                    'delete': True
                                }
                            }
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision-0-1', count=2)

        # release rejected submissions to the public but release pdfs
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision/Readers',
            content={
                'readers': {
                    'value': ['everyone']
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'pdf': {
                            'readers': {
                                'const': {
                                    'delete': True
                                }
                            }
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=3)

        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

         # trigger the submission release processes
        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'publication_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Accept_Oral_Submission_Change_After_Decision-0-1', count=3)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'publication_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Accept_Poster_Submission_Change_After_Decision-0-1', count=3)

        pc_client.post_invitation_edit(
            invitations='ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ICLR.cc/2026/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=4)

        submissions = openreview_client.get_notes(invitation='ICLR.cc/2026/Conference/-/Submission', sort='number:asc')

        # accepted oral submission: authors are revealed and the paper is published
        assert submissions[0].readers == ['everyone']
        assert submissions[0].pdate
        assert 'readers' not in submissions[0].content['authors']
        assert 'readers' not in submissions[0].content['pdf']
        assert submissions[0].content['venueid']['value'] == 'ICLR.cc/2026/Conference'
        assert submissions[0].content['venue']['value'] == 'ICLR 2026 Oral'
        year = datetime.datetime.now().year
        valid_bibtex = '''@inproceedings{
umass'''+str(year)+'''paper,
title={Paper title 1 license revision},
author={Eddie Umass and SAE ICLROne and Eddie New and SomeFirstName User},
booktitle={International Conference on Learning Representations},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + submissions[0].forum + '''}
}'''
        assert submissions[0].content['_bibtex']['value'] == valid_bibtex

        # accepted poster submission: authors are revealed and the paper is published
        assert submissions[1].readers == ['everyone']
        assert submissions[1].pdate
        assert 'readers' not in submissions[1].content['authors']
        assert 'readers' not in submissions[1].content['pdf']
        assert submissions[1].content['venueid']['value'] == 'ICLR.cc/2026/Conference'
        assert submissions[1].content['venue']['value'] == 'ICLR 2026 Poster'

        # rejected submission: authors stay anonymous but pdfs are release
        assert submissions[2].readers == ['everyone']
        assert submissions[2].odate
        assert not submissions[2].pdate
        assert submissions[2].content['authors']['readers'] == [
            'ICLR.cc/2026/Conference',
            'ICLR.cc/2026/Conference/Submission3/Authors'
        ]
        assert 'readers' not in submissions[2].content['pdf']
        assert submissions[2].content['venueid']['value'] == 'ICLR.cc/2026/Conference/Rejected_Submission'
        assert submissions[2].content['venue']['value'] == 'Submitted to ICLR 2026'
        valid_bibtex = '''@misc{
anonymous'''+str(year)+'''paper,
title={Paper title 3},
author={Anonymous},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''

        valid_bibtex = valid_bibtex + submissions[2].forum + '''}
}'''
        assert submissions[2].content['_bibtex']['value'] == valid_bibtex