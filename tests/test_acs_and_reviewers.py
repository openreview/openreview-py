import os
import re
import csv
import pytest
import random
import datetime
import re
import openreview
from openreview.api import Note
from selenium.webdriver.common.by import By
from openreview.api import OpenReviewClient

class TestSimpleDualAnonymous():

    def test_setup(self, openreview_client, helpers):
        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'

        helpers.create_user('programchair@efgh.cc', 'ProgramChair', 'EFGH')
        helpers.create_user('reviewer_one@efgh.cc', 'ReviewerOne', 'EFGH')
        helpers.create_user('reviewer_two@efgh.cc', 'ReviewerTwo', 'EFGH')
        helpers.create_user('reviewer_three@efgh.cc', 'ReviewerThree', 'EFGH')
        helpers.create_user('areachair_one@efgh.cc', 'ACOne', 'EFGH')
        helpers.create_user('areachair_two@efgh.cc', 'ACTwo', 'EFGH')
        helpers.create_user('areachair_three@efgh.cc', 'ACThree', 'EFGH')
        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        assert openreview_client.get_invitation('openreview.net/-/Edit')
        assert openreview_client.get_group('openreview.net/Support/Venue_Request')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/-/Conference_Review_Workflow')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Comment')

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=2)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_EFGH1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'The EFGH Conference' },
                    'abbreviated_venue_name': { 'value': 'EFGH 2025' },
                    'venue_website_url': { 'value': 'https://efgh.cc/Conferences/2025' },
                    'location': { 'value': 'Minnetonka, Minnesota' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_EFGH1'] },
                    'contact_email': { 'value': 'efgh2025.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'area_chairs_support': { 'value': True },
                    'area_chair_groups_names': { 'value': ['Action_Editors'] },
                    'expected_submissions': { 'value': 500 },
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

        request = openreview_client.get_note(request['note']['id'])
        assert request.domain == 'openreview.net/Support'
        assert openreview_client.get_invitation(f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment')
        assert openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Program_Chairs') is None

        # deploy the venue
        edit = openreview_client.post_note_edit(invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=[support_group_id],
            note=openreview.api.Note(
                id=request.id,
                content={
                    'venue_id': { 'value': 'EFGH.cc/2025/Conference' }
                }
            ))
        
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/-/Withdrawal-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/-/Desk_Rejection-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Submission_Group-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Submission_Group-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=1)

        #after deployment, check domain hasn't changed
        request_note = openreview_client.get_note(request.id)
        assert request_note.domain == 'openreview.net/Support'

        openreview_client.flush_members_cache('~ProgramChair_EFGH1')
        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference')
        assert group.members == ['openreview.net/Template', 'EFGH.cc/2025/Conference/Program_Chairs', 'EFGH.cc/2025/Conference/Automated_Administrator']
        assert 'request_form_id' in group.content and group.content['request_form_id']['value'] == request.id

        assert 'preferred_emails_groups' in group.content and group.content['preferred_emails_groups']['value'] == [
            'EFGH.cc/2025/Conference/Reviewers',
            'EFGH.cc/2025/Conference/Authors',
            'EFGH.cc/2025/Conference/Action_Editors'
        ]
        assert 'preferred_emails_id' in group.content and group.content['preferred_emails_id']['value'] == 'EFGH.cc/2025/Conference/-/Preferred_Emails'
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Preferred_Emails')
        assert invitation

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025')
        group = openreview.tools.get_group(openreview_client, 'EFGH.cc')

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Program_Chairs')
        assert group.members == ['~ProgramChair_EFGH1']
        assert group.domain == 'EFGH.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Automated_Administrator')
        assert not group.members
        assert group.domain == 'EFGH.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Reviewers')
        assert group.domain == 'EFGH.cc/2025/Conference'
        assert group.readers == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Reviewers',
            'EFGH.cc/2025/Conference/Action_Editors'
        ]

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/Invited')
        assert group.domain == 'EFGH.cc/2025/Conference'
        assert group.readers == ['EFGH.cc/2025/Conference']

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/Declined')
        assert group.domain == 'EFGH.cc/2025/Conference'
        assert group.readers == ['EFGH.cc/2025/Conference']

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Authors')
        assert group.domain == 'EFGH.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Authors/Accepted')
        assert group.domain == 'EFGH.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors')
        assert group.readers == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Action_Editors'
        ]
        assert group.domain == 'EFGH.cc/2025/Conference'
        assert 'enable_reviewers_reassignment' not in group.content

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/Invited')
        assert group.readers == ['EFGH.cc/2025/Conference']
        assert group.domain == 'EFGH.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/Declined')
        assert group.readers == ['EFGH.cc/2025/Conference']
        assert group.domain == 'EFGH.cc/2025/Conference'

        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Message')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Members')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Aggregate_Score')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Proposed_Assignment')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Custom_Max_Papers')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Custom_User_Demands')

        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Message')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Members')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Aggregate_Score')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Proposed_Assignment')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Custom_Max_Papers')
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Custom_User_Demands')

        domain_content = openreview.tools.get_group(openreview_client, 'EFGH.cc/2025/Conference').content
        assert domain_content['reviewers_id']['value'] == 'EFGH.cc/2025/Conference/Reviewers'
        assert domain_content['reviewers_name']['value'] == 'Reviewers'
        assert domain_content['reviewers_anon_name']['value'] == 'Reviewer_'
        assert domain_content['reviewers_submitted_name']['value'] == 'Submitted'
        assert domain_content['reviewers_recruitment_id']['value'] == 'EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response'

        assert domain_content['area_chairs_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors'
        assert domain_content['area_chairs_name']['value'] == 'Action_Editors'
        assert domain_content['area_chairs_anon_name']['value'] == 'Action_Editor_'
        assert domain_content.get('area_chairs_submitted_name') is None
        assert domain_content['area_chairs_recruitment_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Response'

        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Submission')
        invitation = openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding')
        assert invitation.edit['note']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Action_Editors',
            'EFGH.cc/2025/Conference/Reviewers',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Authors'
        ]
        assert openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding/Readers')
        invitation = openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing')
        assert invitation.edit['note']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Action_Editors',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Reviewers',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Authors'
        ]

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Submission_Group')
        assert invitation and invitation.edit['group']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Action_Editors',
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Reviewers'
        ]
        assert invitation and invitation.edit['group']['deanonymizers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Action_Editors'
        ]
        assert invitation and invitation.edit['group']['nonreaders'] == [
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Authors'
        ]
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Submission_Group/Dates')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Submission_Group/Deanonymizers')
        invitation =  openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Request')

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Submission_Group')
        assert invitation and invitation.edit['group']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Action_Editors'
        ]
        assert invitation and invitation.edit['group']['deanonymizers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Action_Editors'
        ]
        assert invitation and invitation.edit['group']['nonreaders'] == [
            'EFGH.cc/2025/Conference/Submission${3/content/noteNumber/value}/Authors'
        ]
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Submission_Group/Dates')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Submission_Group/Deanonymizers')
        invitation =  openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Request')

         # check domain object
        domain_content = openreview_client.get_group('EFGH.cc/2025/Conference').content
        assert domain_content['reviewers_id']['value'] == 'EFGH.cc/2025/Conference/Reviewers'
        assert domain_content['reviewers_name']['value'] == 'Reviewers'
        assert domain_content['reviewers_anon_name']['value'] == 'Reviewer_'
        assert domain_content['reviewers_submitted_name']['value'] == 'Submitted'
        assert domain_content['reviewers_recruitment_id']['value'] == 'EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response'

        assert domain_content['area_chairs_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors'
        assert domain_content['area_chairs_name']['value'] == 'Action_Editors'
        assert domain_content['area_chairs_anon_name']['value'] == 'Action_Editor_'
        assert 'area_chairs_submitted_name' not in domain_content
        assert domain_content['area_chairs_recruitment_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Response'

        # this venue did not opt in to ethics review, so nothing related to it is created
        for key in ['ethics_chairs_id', 'ethics_chairs_name', 'ethics_reviewers_id', 'ethics_reviewers_name', 'anon_ethics_reviewer_name', 'ethics_review_name', 'release_submissions_to_ethics_chairs']:
            assert key not in domain_content

        assert not openreview_client.get_all_groups(prefix='EFGH.cc/2025/Conference/Ethics_')

        for invitation_id in [
            'EFGH.cc/2025/Conference/-/Ethics_Review',
            'EFGH.cc/2025/Conference/-/Ethics_Review_Flag',
            'EFGH.cc/2025/Conference/-/Ethics_Review_Release',
            'EFGH.cc/2025/Conference/-/Submission_Ethics_Release',
            'EFGH.cc/2025/Conference/-/Official_Review_Ethics_Release',
            'EFGH.cc/2025/Conference/-/Meta_Review_Ethics_Release',
            'EFGH.cc/2025/Conference/-/Official_Comment_Ethics_Participation',
            'EFGH.cc/2025/Conference/-/Ethics_Reviewers_Assignment_Deployment',
            'EFGH.cc/2025/Conference/Ethics_Reviewers/-/Submission_Group',
            'EFGH.cc/2025/Conference/Ethics_Reviewers/-/Affinity_Score',
            'EFGH.cc/2025/Conference/Ethics_Reviewers/-/Conflict',
            'EFGH.cc/2025/Conference/Ethics_Reviewers/-/Assignment_Configuration',
            'EFGH.cc/2025/Conference/Ethics_Reviewers/-/Assignment'
        ]:
            assert not openreview.tools.get_invitation(openreview_client, invitation_id)

        # the review readers are set directly on the invitation, they are not computed per submission like on venues with ethics review
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Review')
        assert 'noteReaders' not in invitation.edit['content']
        assert 'review_readers' not in invitation.content
        assert invitation.edit['invitation']['edit']['note']['readers'][0] != '${5/content/noteReaders/value}'

    def test_recruit_area_chairs(self, openreview_client, selenium, request_page, helpers):

        # use invitation to recruit reviewers
        edit = openreview_client.post_group_edit(

                invitation='EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'areachair_one@efgh.cc, ActionEditor EFGHOne\nareachair_two@efgh.cc, ActionEditor EFGHTwo\nareachair_three@efgh.cc, ActionEditor EFGHThree' },
                    'invite_message_subject_template': { 'value': '[EFGH 2025] Invitation to serve as Action Editor' },
                    'invite_message_body_template': { 'value': 'Dear Action Editor {{fullname}},\n\nWe are pleased to invite you to serve as an Action Editor for the EFGH 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nEFGH 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        invited_group = openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors/Invited')
        assert set(invited_group.members) == {'~ACTwo_EFGH1', '~ACOne_EFGH1', '~ACThree_EFGH1'}
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors/Declined').members == []
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors').members == []

        edits = openreview_client.get_group_edits(group_id='EFGH.cc/2025/Conference/Action_Editors/Invited', sort='tcdate:desc')

        messages = openreview_client.get_messages(to='programchair@efgh.cc', subject = 'Recruitment request status for EFGH 2025 Action Editor Group')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''The recruitment request process for the Action Editor Group has been completed.

Invited: 3
Already invited: 0
Already member: 0
Errors: 0

For more details, please check the following links:

- [recruitment request details](https://openreview.net/group/revisions?id=EFGH.cc/2025/Conference/Action_Editors&editId={edit['id']})
- [invited list](https://openreview.net/group/revisions?id=EFGH.cc/2025/Conference/Action_Editors/Invited&editId={edits[0].id})
- [all invited list](https://openreview.net/group/edit?id=EFGH.cc/2025/Conference/Action_Editors/Invited)'''

        messages = openreview_client.get_messages(to='areachair_one@efgh.cc', subject = '[EFGH 2025] Invitation to serve as Action Editor')
        assert len(messages) == 1

        text = messages[0]['content']['text']

        ## Accept invitation
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        edits = openreview_client.get_note_edits(invitation='EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Response')
        assert len(edits) == 1
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        assert set(openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors/Invited').members) == {'~ACTwo_EFGH1', '~ACOne_EFGH1', '~ACThree_EFGH1'}
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors/Declined').members == []
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors').members == ['~ACOne_EFGH1']

        messages = openreview_client.get_messages(to='areachair_one@efgh.cc', subject = '[EFGH 2025] Action Editor Invitation accepted')
        assert len(messages) == 1

        ## Remind action editors to respond the invitation
        edit = openreview_client.post_group_edit(
                invitation='EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Request_Reminder',
                content={
                    'invite_reminder_message_subject_template': { 'value': '[EFGH 2025] Reminder: Invitation to serve as Action Editor' },
                    'invite_reminder_message_body_template': { 'value': 'Dear Action Editor {{fullname}},\n\nWe are pleased to invite you to serve as an Action Editor for the EFGH 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nEFGH 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        assert openreview_client.get_messages(to='areachair_two@efgh.cc', subject = '[EFGH 2025] Reminder: Invitation to serve as Action Editor')
        assert openreview_client.get_messages(to='areachair_three@efgh.cc', subject = '[EFGH 2025] Reminder: Invitation to serve as Action Editor')

    def test_recruit_reviewers(self, openreview_client, selenium, request_page, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        ## By default, the deployment does not allow overlap between reviewers and action editors
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response')
        assert invitation.content['no_overlap_committee_ids']['value'] == ['EFGH.cc/2025/Conference/Action_Editors']

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Response')
        assert invitation.content['no_overlap_committee_ids']['value'] == ['EFGH.cc/2025/Conference/Reviewers']

        # use invitation to recruit reviewers, including an accepted action editor
        edit = openreview_client.post_group_edit(
                invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer_one@efgh.cc, Reviewer EFGHOne\nareachair_one@efgh.cc, ActionEditor EFGHOne' },
                    'invite_message_subject_template': { 'value': '[EFGH 2025] Invitation to serve as Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a Reviewer for the EFGH 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nEFGH 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        invited_group = openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers/Invited')
        assert set(invited_group.members) == {'~ReviewerOne_EFGH1', '~ACOne_EFGH1'}

        ## Accepting the reviewer invitation is not allowed while being an action editor
        messages = openreview_client.get_messages(to='areachair_one@efgh.cc', subject = '[EFGH 2025] Invitation to serve as Reviewer')
        assert len(messages) == 1
        text = messages[0]['content']['text']
        ac_reviewer_invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]

        openreview_client.flush_members_cache('~ACOne_EFGH1')
        helpers.respond_invitation(selenium, request_page, ac_reviewer_invitation_url, accept=True, expected_error_message='Error: You have already accepted an invitation to serve as Action Editor for EFGH 2025. If you would like to change your decision and serve as Reviewer, please decline the invitation to be Action Editor and then accept the invitation to be Reviewer.')

        assert openreview_client.get_note_edits(invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response') == []
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers').members == []
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers/Declined').members == []

        ## Users that are not members of the overlap committees can accept the invitation
        messages = openreview_client.get_messages(to='reviewer_one@efgh.cc', subject = '[EFGH 2025] Invitation to serve as Reviewer')
        assert len(messages) == 1
        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response', count=1)
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers').members == ['~ReviewerOne_EFGH1']

        ## The action editor declines the action editor invitation and then accepts the reviewer invitation
        messages = openreview_client.get_messages(to='areachair_one@efgh.cc', subject = '[EFGH 2025] Invitation to serve as Action Editor')
        assert len(messages) == 1
        text = messages[0]['content']['text']
        ac_invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
        helpers.respond_invitation(selenium, request_page, ac_invitation_url, accept=False)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Response', count=2)
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors').members == []
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors/Declined').members == ['~ACOne_EFGH1']

        openreview_client.flush_members_cache('~ACOne_EFGH1')
        helpers.respond_invitation(selenium, request_page, ac_reviewer_invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response', count=2)
        assert set(openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers').members) == {'~ReviewerOne_EFGH1', '~ACOne_EFGH1'}

        ## Restore the state for the following tests: decline the reviewer invitation and accept the action editor invitation again
        openreview_client.flush_members_cache('~ACOne_EFGH1')
        helpers.respond_invitation(selenium, request_page, ac_reviewer_invitation_url, accept=False)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response', count=3)
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers').members == ['~ReviewerOne_EFGH1']

        openreview_client.flush_members_cache('~ACOne_EFGH1')
        helpers.respond_invitation(selenium, request_page, ac_invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Action_Editors/-/Recruitment_Response', count=3)
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors').members == ['~ACOne_EFGH1']
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors/Declined').members == []

        ## Program chairs can delete the overlap restriction to allow users to serve in multiple roles
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response/Overlap_Committees',
            content={
                'no_overlap_committee_ids': { 'value': { 'delete': True } }
            }
        )

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response')
        assert invitation.content.get('no_overlap_committee_ids', {}).get('value') is None

        ## The action editor can now accept the reviewer invitation while keeping the action editor role
        openreview_client.flush_members_cache('~ACOne_EFGH1')
        helpers.respond_invitation(selenium, request_page, ac_reviewer_invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response', count=4)
        assert set(openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers').members) == {'~ReviewerOne_EFGH1', '~ACOne_EFGH1'}
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors').members == ['~ACOne_EFGH1']

        ## Restore the state for the following tests: decline the reviewer invitation
        helpers.respond_invitation(selenium, request_page, ac_reviewer_invitation_url, accept=False)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Reviewers/-/Recruitment_Response', count=5)
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Reviewers').members == ['~ReviewerOne_EFGH1']
        assert openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors').members == ['~ACOne_EFGH1']

    def test_post_submissions(self, openreview_client, test_client, helpers):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        domains = ['cs.umass.edu', 'google.com', 'mit.edu', 'deepmind.com', 'co.ux', 'apple.com', 'nvidia.com']
        for domain in domains:
            helpers.create_user(f'leonardo@{domain}', 'Leonardo', f'{domain.split(".")[0].capitalize()}')

        for i in range(1,11):
            leonardo_domain = domains[i % 7]
            domain_name = leonardo_domain.split('.')[0].capitalize()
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
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US', 'name': 'mail.com' }]
                            },
                            {
                                'fullname': f'Leonardo {domain_name}',
                                'username': f'~Leonardo_{domain_name}1',
                                'institutions': [{ 'domain': leonardo_domain, 'country': 'US', 'name': leonardo_domain }]
                            }
                        ]
                    },
                    'keywords': { 'value': ['computer vision'] },
                    'pdf': {'value': helpers.upload_file(test_client, 'EFGH.cc/2025/Conference/-/Submission', 'pdf') },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' },
                }
            )

            if i == 5:
                note.content['authors']['value'].append({
                    'fullname': 'ReviewerOne EFGH',
                    'username': '~ReviewerOne_EFGH1',
                    'institutions': [{ 'domain': 'efgh.cc', 'country': 'US', 'name': 'efgh.cc' }]
                })

            if i == 7:
                note.content['authors']['value'].append({
                    'fullname': 'ACOne EFGH',
                    'username': '~ACOne_EFGH1',
                    'institutions': [{ 'domain': 'efgh.cc', 'country': 'US', 'name': 'efgh.cc' }]
                })

            test_client.post_note_edit(invitation='EFGH.cc/2025/Conference/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=note)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/-/Submission', count=10)

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == ['EFGH.cc/2025/Conference', '~SomeFirstName_User1', '~Leonardo_Google1']

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        # expire submission deadline
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now - datetime.timedelta(days=1))
        new_duedate = openreview.tools.datetime_millis(now - datetime.timedelta(minutes=31))

        edit = pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Submission/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        # hide fields from reviewers and ACs
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding/Restrict_Field_Visibility',
            content = {
                'content_readers': {
                    'value': {
                        'authors': {
                            'readers': [
                                'EFGH.cc/2025/Conference',
                                'EFGH.cc/2025/Conference/Submission${{4/id}/number}/Authors'
                            ]
                        },
                        'pdf': {
                            'readers': [
                                'EFGH.cc/2025/Conference',
                                'EFGH.cc/2025/Conference/Submission${{4/id}/number}/Authors'
                            ]
                        },
                        'data_release': {
                            'readers': [
                                'EFGH.cc/2025/Conference',
                                'EFGH.cc/2025/Conference/Submission${{4/id}/number}/Authors'
                            ]
                        },
                        'email_sharing': {
                            'readers': [
                                'EFGH.cc/2025/Conference',
                                'EFGH.cc/2025/Conference/Submission${{4/id}/number}/Authors'
                            ]
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=2)

        # release papers to assigned committees but forget to include PCs as readers
        with pytest.raises(openreview.OpenReviewException, match=r'If "everyone" is not selected as reader, the Program Chairs must be included as readers.'):
            pc_client.post_invitation_edit(
                invitations='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding/Readers',
                content= {
                    'readers': {
                        'value': [
                            'EFGH.cc/2025/Conference/Action_Editors',
                            'EFGH.cc/2025/Conference/Reviewers',
                            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Authors'
                        ]
                    }
                }
            )

        # manually update cdate of post submission invitations
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=3)

        edit = pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Withdrawal/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=31)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Withdrawal-0-1', count=2)

        edit = pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Desk_Rejection/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=31)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Desk_Rejection-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Reviewers/-/Submission_Group/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/Reviewers/-/Submission_Group-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Submission_Group/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/Action_Editors/-/Submission_Group-0-1', count=2)

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Action_Editors', 'EFGH.cc/2025/Conference/Reviewers', 'EFGH.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['authors']['readers'] == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Submission1/Authors']
        assert 'authorids' not in submissions[0].content
        assert submissions[0].content['email_sharing']['readers'] == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['data_release']['readers'] == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['pdf']['readers'] == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Submission1/Authors']
        assert not submissions[0].odate
        assert '_bibtex' not in submissions[0].content

        submission_groups = openreview_client.get_all_groups(prefix='EFGH.cc/2025/Conference/Submission')
        reviewer_groups = [group for group in submission_groups if group.id.endswith('/Reviewers')]
        assert len(reviewer_groups) == 10
        action_editor_groups = [group for group in submission_groups if group.id.endswith('/Action_Editors')]
        assert len(action_editor_groups) == 10

        withdrawal_invitations = openreview_client.get_all_invitations(invitation='EFGH.cc/2025/Conference/-/Withdrawal')
        assert len(withdrawal_invitations) == 10

        desk_rejection_invitations = openreview_client.get_all_invitations(invitation='EFGH.cc/2025/Conference/-/Desk_Rejection')
        assert len(desk_rejection_invitations) == 10

    def test_ac_bidding(self, openreview_client, selenium, request_page, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        bid_invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Bid')
        assert bid_invitation
        assert bid_invitation.edit['label']['param']['enum'] == ['Very High', 'High', 'Neutral', 'Low', 'Very Low']
        assert bid_invitation.minReplies == 50

        #open bidding
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Bid/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )

        # change bidding options
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Bid/Settings',
            content={
                'bid_count': { 'value': 20 },
                'labels': { 'value': ['Very High', 'High', 'Low', 'Conflict'] }
            }
        )

        bid_invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Bid')
        assert bid_invitation
        assert bid_invitation.duedate == new_duedate
        assert bid_invitation.expdate == new_duedate
        assert bid_invitation.edit['label']['param']['enum'] == ['Very High', 'High', 'Low', 'Conflict']
        assert bid_invitation.minReplies == 20

        ac_client = OpenReviewClient(username='areachair_one@efgh.cc', password=helpers.strong_password)

        submissions = ac_client.get_all_notes(content={'venueid': 'EFGH.cc/2025/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Bid')
        assert invitation.edit['tail']['param']['options']['group'] == 'EFGH.cc/2025/Conference/Action_Editors'

        # Check that ac bid console loads
        request_page(selenium, f'http://localhost:3030/invitation?id={invitation.id}', ac_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        assert 'Action Editor Bidding Console' in header.text

    def test_ac_setup_matching(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        openreview_client.add_members_to_group('EFGH.cc/2025/Conference/Action_Editors', ['areachair_two@efgh.cc', 'areachair_three@efgh.cc'])

        conflicts_invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Conflict')
        assert conflicts_invitation
        assert conflicts_invitation.readers == ['EFGH.cc/2025/Conference']
        domain_content = openreview_client.get_group('EFGH.cc/2025/Conference').content
        assert domain_content['area_chairs_conflict_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors/-/Conflict'
        assert domain_content['area_chairs_affinity_score_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score'
        assert domain_content['area_chairs_custom_max_papers_id']['value'] == 'EFGH.cc/2025/Conference/Action_Editors/-/Custom_Max_Papers'
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Conflict/Dates')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Conflict/Policy')
        assert 'area_chairs_conflict_policy' not in domain_content
        assert 'area_chairs_conflict_n_years' not in domain_content
        assert conflicts_invitation.edit['readers'] == ['EFGH.cc/2025/Conference', '${2/tail}']

        conflicts_invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Reviewers/-/Conflict')
        assert conflicts_invitation
        assert conflicts_invitation.readers == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Action_Editors']
        assert conflicts_invitation.edit['readers'] == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Submission${{2/head}/number}/Action_Editors', '${2/tail}']

        # select conflict policy
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Conflict/Policy',
            content={
                'conflict_policy': { 'value': 'Default' },
                'conflict_n_years': { 'value': 0 }
            }
        )
        helpers.await_queue_edit(openreview_client, invitation=f'EFGH.cc/2025/Conference/Action_Editors/-/Conflict/Policy')
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Conflict-0-1', count=2)

        domain_content = openreview_client.get_group('EFGH.cc/2025/Conference').content
        assert domain_content['area_chairs_conflict_policy']['value'] == 'Default'
        assert domain_content['area_chairs_conflict_n_years']['value'] == 0

        # trigger date process
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Conflict/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Conflict-0-1', count=3)

        conflicts = pc_client.get_edges_count(invitation='EFGH.cc/2025/Conference/Action_Editors/-/Conflict')
        assert conflicts == 14

        openreview_client.add_members_to_group('EFGH.cc/2025/Conference/Reviewers', ['reviewer_one@efgh.cc', 'reviewer_two@efgh.cc', 'reviewer_three@efgh.cc'])

        # select conflict policy
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Reviewers/-/Conflict/Policy',
            content={
                'conflict_policy': { 'value': 'Default' },
                'conflict_n_years': { 'value': 1 }
            }
        )
        helpers.await_queue_edit(openreview_client, invitation=f'EFGH.cc/2025/Conference/Reviewers/-/Conflict/Policy')
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Conflict-0-1', count=2)

        domain_content = openreview_client.get_group('EFGH.cc/2025/Conference').content
        assert domain_content['reviewers_conflict_policy']['value'] == 'Default'
        assert domain_content['reviewers_conflict_n_years']['value'] == 1

        # trigger date process for reviewer conflicts
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Reviewers/-/Conflict/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Reviewers/-/Conflict-0-1', count=3)

        conflicts = pc_client.get_edges_count(invitation='EFGH.cc/2025/Conference/Reviewers/-/Conflict')
        assert conflicts == 14

        submissions = openreview_client.get_all_notes(content={'venueid': 'EFGH.cc/2025/Conference/Submission'}, sort='number:asc')

        paper_conflicts = openreview_client.get_edges(invitation='EFGH.cc/2025/Conference/Reviewers/-/Conflict', head=submissions[0].id)
        assert 'EFGH.cc/2025/Conference/Submission1/Action_Editors' in paper_conflicts[0].readers
        assert paper_conflicts[0].readers == ['EFGH.cc/2025/Conference', 'EFGH.cc/2025/Conference/Submission1/Action_Editors',  paper_conflicts[0].tail]

        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score/Dates')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score/Model')

        # select manual upload of affinity scores; invitation should stay active
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score/Model',
            content={
                'affinity_score_model': { 'value': 'I will upload my own affinity scores' }
            }
        )
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score-0-1', count=2)

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score')
        assert invitation.content['affinity_score_model']['value'] == 'I will upload my own affinity scores'
        assert 'expertise_job_id' not in invitation.content

        # trigger date process for reviewer affinity scores
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score-0-1', count=3)

        # assert the missing-model failure was not logged since PCs selected manual upload of affinity scores
        logs = openreview_client.get_process_logs(id='EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score-0-1')
        assert not any('Affinity scores were not computed' in '\n'.join(log.get('log', [])) for log in logs)

    def test_area_chairs_deployment(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Bid')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Conflict')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Assignment')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Assignment/Dates')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Proposed_Assignment')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Aggregate_Score')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Custom_Max_Papers')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Custom_User_Demands')
        inv =  openreview_client.get_invitation('EFGH.cc/2025/Conference/Action_Editors/-/Assignment_Configuration')
        assert inv and inv.content['committee_name']['value'] == 'Action_Editors'
        assert 'FairIR' in inv.edit['note']['content']['solver']['value']['param']['enum']
        assert 'constraints_specification' in inv.edit['note']['content']
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment/Dates')
        assert openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment/Match')

        #submit Assignment_Configuration
        config_note = openreview_client.post_note_edit(
            invitation='EFGH.cc/2025/Conference/Action_Editors/-/Assignment_Configuration',
            readers=['EFGH.cc/2025/Conference'],
            writers=['EFGH.cc/2025/Conference'],
            signatures=['EFGH.cc/2025/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'ac-matching-1'},
                    'user_demand': { 'value': '1'},
                    'max_papers': { 'value': '10'},
                    'min_papers': { 'value': '5'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'EFGH.cc/2025/Conference/-/Submission&content.venueid=EFGH.cc/2025/Conference/Submission'},
                    'match_group': { 'value': 'EFGH.cc/2025/Conference/Action_Editors'},
                    'scores_specification': {
                        'value': {
                            'EFGH.cc/2025/Conference/Action_Editors/-/Affinity_Score': {
                                'weight': 1,
                                'default': 0
                            },
                            'EFGH.cc/2025/Conference/Action_Editors/-/Bid': {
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
                    'aggregate_score_invitation': { 'value': 'EFGH.cc/2025/Conference/Action_Editors/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'EFGH.cc/2025/Conference/Action_Editors/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'EFGH.cc/2025/Conference/Action_Editors/-/Assignment_Configuration')

        match_invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment/Match')
        assert match_invitation.edit['content']['match_name']['value']['param']['enum'] == ['ac-matching-1']

        # post proposed assignments to test deployment process
        submissions = pc_client.get_all_notes(content={'venueid': 'EFGH.cc/2025/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        ac = ['~ACOne_EFGH1', '~ACTwo_EFGH1', '~ACThree_EFGH1']
        for idx in range(10):
            openreview_client.post_edge(openreview.api.Edge(
                    invitation = 'EFGH.cc/2025/Conference/Action_Editors/-/Proposed_Assignment',
                    head =  submissions[idx].id,
                    tail = ac[idx % 3],
                    signatures = ['EFGH.cc/2025/Conference/Program_Chairs'],
                    weight = 1,
                    label = 'ac-matching-1'
                ))

        assert len(openreview_client.get_grouped_edges(
            invitation='EFGH.cc/2025/Conference/Action_Editors/-/Proposed_Assignment',
            groupby='id'
        )) == 10

        assert len(openreview_client.get_grouped_edges(
            invitation='EFGH.cc/2025/Conference/Action_Editors/-/Assignment',
            groupby='id'
        )) == 0

        #change status of configuration to complete
        openreview_client.post_note_edit(
            invitation='EFGH.cc/2025/Conference/-/Edit',
            signatures=['EFGH.cc/2025/Conference'],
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
            invitations='EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment/Match',
            content = {
                'match_name': { 'value': 'ac-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment-0-1', count=2)

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        openreview_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment/Dates',
            content = {
                'activation_date': { 'value': now },
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'EFGH.cc/2025/Conference/-/Action_Editors_Assignment_Deployment-0-1', count=3)

        grouped_edges = openreview_client.get_grouped_edges(invitation='EFGH.cc/2025/Conference/Action_Editors/-/Assignment', groupby='id')
        assert len(grouped_edges) == 10

        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing-0-1', count=2)

    def test_reviewers_reassignment(self, openreview_client, helpers, request_page, selenium):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        config_note = openreview_client.post_note_edit(
            invitation='EFGH.cc/2025/Conference/Reviewers/-/Assignment_Configuration',
            readers=['EFGH.cc/2025/Conference'],
            writers=['EFGH.cc/2025/Conference'],
            signatures=['EFGH.cc/2025/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'rev-matching-1'},
                    'user_demand': { 'value': '1'},
                    'max_papers': { 'value': '3'},
                    'min_papers': { 'value': '0'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'EFGH.cc/2025/Conference/-/Submission&content.venueid=EFGH.cc/2025/Conference/Submission'},
                    'match_group': { 'value': 'EFGH.cc/2025/Conference/Reviewers'},
                    'scores_specification': {
                        'value': {
                            'EFGH.cc/2025/Conference/Reviewers/-/Affinity_Score': {
                                'weight': 1,
                                'default': 0
                            },
                            'EFGH.cc/2025/Conference/Reviewers/-/Bid': {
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
                    'aggregate_score_invitation': { 'value': 'EFGH.cc/2025/Conference/Reviewers/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'EFGH.cc/2025/Conference/Reviewers/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'EFGH.cc/2025/Conference/Reviewers/-/Assignment_Configuration')

        match_invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Reviewers_Assignment_Deployment/Match')
        assert match_invitation.edit['content']['match_name']['value']['param']['enum'] == ['rev-matching-1']

        # post proposed assignments to test deployment process
        submissions = pc_client.get_all_notes(content={'venueid': 'EFGH.cc/2025/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        revs = ['~ReviewerOne_EFGH1', '~ReviewerTwo_EFGH1', '~ReviewerThree_EFGH1']
        for rev in revs:
            openreview_client.post_edge(openreview.api.Edge(
                    invitation = 'EFGH.cc/2025/Conference/Reviewers/-/Proposed_Assignment',
                    head =  submissions[0].id,
                    tail = rev,
                    signatures = ['EFGH.cc/2025/Conference/Program_Chairs'],
                    weight = 1,
                    label = 'rev-matching-1'
                ))

        assert len(openreview_client.get_grouped_edges(
            invitation='EFGH.cc/2025/Conference/Reviewers/-/Proposed_Assignment',
            groupby='id'
        )) == 3

        assert len(openreview_client.get_grouped_edges(
            invitation='EFGH.cc/2025/Conference/Reviewers/-/Assignment',
            groupby='id'
        )) == 0

        #change status of configuration to complete
        openreview_client.post_note_edit(
            invitation='EFGH.cc/2025/Conference/-/Edit',
            signatures=['EFGH.cc/2025/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content = {
                    'status': {
                        'value': 'Complete'
                    }
                }
            )
        )

        # check ACs can see link to proposed assignments
        pc_client.post_group_edit(
            invitation='EFGH.cc/2025/Conference/Action_Editors/-/Reviewer_Reassignment',
            content = {
                'enable_reviewers_reassignment': { 'value': True },
                'reviewers_proposed_assignment_title': { 'value': 'rev-matching-1' }
            }
        )

        ac_client = openreview.api.OpenReviewClient(username='areachair_one@efgh.cc', password=helpers.strong_password)
        request_page(selenium, "http://localhost:3030/group?id=EFGH.cc/2025/Conference/Action_Editors", ac_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        assert 'Reviewer Assignment Browser:' in header.text

        url = header.find_element(By.PARTIAL_LINK_TEXT, 'Reviewer Assignments')
        assert url
        assert url.get_attribute('href') == 'http://localhost:3030/edges/browse?start=EFGH.cc/2025/Conference/Action_Editors/-/Assignment,tail:~ACOne_EFGH1&traverse=EFGH.cc/2025/Conference/Reviewers/-/Proposed_Assignment,label:rev-matching-1&edit=EFGH.cc/2025/Conference/Reviewers/-/Proposed_Assignment,label:rev-matching-1;EFGH.cc/2025/Conference/Reviewers/-/Invite_Assignment&browse=EFGH.cc/2025/Conference/Reviewers/-/Aggregate_Score,label:rev-matching-1;EFGH.cc/2025/Conference/Reviewers/-/Affinity_Score;EFGH.cc/2025/Conference/Reviewers/-/Bid;EFGH.cc/2025/Conference/Reviewers/-/Custom_Max_Papers,head:ignore&hide=EFGH.cc/2025/Conference/Reviewers/-/Conflict&maxColumns=2&preferredEmailInvitationId=EFGH.cc/2025/Conference/-/Preferred_Emails&version=2&referrer=[Action%20Editors%20Console](/group?id=EFGH.cc/2025/Conference/Action_Editors)'

        # deploy assignments
        openreview_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Reviewers_Assignment_Deployment/Match',
            content = {
                'match_name': { 'value': 'rev-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'EFGH.cc/2025/Conference/-/Reviewers_Assignment_Deployment-0-1', count=2)

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        openreview_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Reviewers_Assignment_Deployment/Dates',
            content = {
                'activation_date': { 'value': now },
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'EFGH.cc/2025/Conference/-/Reviewers_Assignment_Deployment-0-1', count=3)

        # check deploying the assignments removes reviewers_proposed_assignment_title from the AC group content
        ac_group = openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors')
        assert 'reviewers_proposed_assignment_title' not in ac_group.content
        assert 'enable_reviewers_reassignment' in ac_group.content and ac_group.content['enable_reviewers_reassignment']['value'] == True

        grouped_edges = openreview_client.get_grouped_edges(invitation='EFGH.cc/2025/Conference/Reviewers/-/Assignment', groupby='id')
        assert len(grouped_edges) == 3

        # check Action Editors can edit deployed reviewers assignments
        ac_client = openreview.api.OpenReviewClient(username='areachair_one@efgh.cc', password=helpers.strong_password)

        request_page(selenium, "http://localhost:3030/group?id=EFGH.cc/2025/Conference/Action_Editors", ac_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        assert 'Reviewer Assignment Browser:' in header.text

        url = header.find_element(By.PARTIAL_LINK_TEXT, 'Reviewer Assignments')
        assert url
        assert url.get_attribute('href') == 'http://localhost:3030/edges/browse?start=EFGH.cc/2025/Conference/Action_Editors/-/Assignment,tail:~ACOne_EFGH1&traverse=EFGH.cc/2025/Conference/Reviewers/-/Assignment&edit=EFGH.cc/2025/Conference/Reviewers/-/Invite_Assignment&browse=EFGH.cc/2025/Conference/Reviewers/-/Affinity_Score;EFGH.cc/2025/Conference/Reviewers/-/Bid;EFGH.cc/2025/Conference/Reviewers/-/Custom_Max_Papers,head:ignore&hide=EFGH.cc/2025/Conference/Reviewers/-/Conflict&maxColumns=2&preferredEmailInvitationId=EFGH.cc/2025/Conference/-/Preferred_Emails&version=2&referrer=[Action%20Editors%20Console](/group?id=EFGH.cc/2025/Conference/Action_Editors)'

        # disable ACs from editing deployed reviewers assignments, check optional field is ignored
        pc_client.post_group_edit(
            invitation='EFGH.cc/2025/Conference/Action_Editors/-/Reviewer_Reassignment',
            content = {
                'enable_reviewers_reassignment': { 'value': False }
            }
        )

        ac_group = openreview_client.get_group('EFGH.cc/2025/Conference/Action_Editors')
        assert 'reviewers_proposed_assignment_title' not in ac_group.content
        assert 'enable_reviewers_reassignment' in ac_group.content and ac_group.content['enable_reviewers_reassignment']['value'] == False

    def test_review_stage(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        with pytest.raises(openreview.OpenReviewException, match=r'The "everyone" reader option cannot be included with other reader options.'):
            pc_client.post_invitation_edit(
                invitations='EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing/Readers',
                content={
                    'readers': { 'value': ['everyone', 'EFGH.cc/2025/Conference'] }
                }
            )

        # release papers to the public
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing/Readers',
            content={
                'readers': { 'value': ['everyone'] }
            }
        )
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing-0-1', count=3)

        now = datetime.datetime.now()
        # manually trigger Submission_Chage_Before_Reviewing
        openreview_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Edit',
            signatures=['EFGH.cc/2025/Conference'],
            invitation=openreview.api.Invitation(
                id='EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing',
                cdate=openreview.tools.datetime_millis(now),
                signatures=['EFGH.cc/2025/Conference']
            )
        )
        helpers.await_queue_edit(openreview_client, 'EFGH.cc/2025/Conference/-/Submission_Change_Before_Reviewing-0-1', count=4)

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == ['everyone']
        assert submissions[0].odate
        year = datetime.datetime.now().year
        valid_bibtex = '''@inproceedings{
anonymous'''+str(year)+'''paper,
title={Paper title 1},
author={Anonymous},
booktitle={Submitted to The EFGH Conference},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''     

        valid_bibtex = valid_bibtex +   submissions[0].forum + '''},
note={under review}
}'''
        assert submissions[0].content['_bibtex']['value'] == valid_bibtex  

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Official_Review/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Official_Review-0-1', count=2)

        invitations = openreview_client.get_invitations(invitation='EFGH.cc/2025/Conference/-/Official_Review')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('EFGH.cc/2025/Conference/Submission1/-/Official_Review')
        assert invitation and invitation.edit['note']['readers'] == [
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission1/Action_Editors', ## ACs are added by default as readers of reviews
            '${3/signatures}'
        ]

    def test_comment_stage(self, openreview_client, helpers, test_client):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Comment')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Comment/Dates')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Comment/Form_Fields')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Comment/Writers_and_Readers')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Comment/Notifications')

        # update Official_Comment invitations form
        pc_client.post_invitation_edit(
                    invitations='EFGH.cc/2025/Conference/-/Official_Comment/Form_Fields',
                    content={
                        'content': { 
                            'value': {
                                'discussion': {
                                    'order': 1,
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 6000,
                                            'markdown': True,
                                            'input': 'textarea'
                                        }
                                    }
                                },
                                'comment': { 'delete': True}
                            }
                         }
                    }
                )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Official_Comment-0-1', count=2)

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Official_Comment/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Official_Comment-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='EFGH.cc/2025/Conference/-/Official_Comment')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('EFGH.cc/2025/Conference/Submission1/-/Official_Comment')
        assert invitation.invitees == [
            'EFGH.cc/2025/Conference',
            'openreview.net/Support',
            'EFGH.cc/2025/Conference/Submission1/Action_Editors',
            'EFGH.cc/2025/Conference/Submission1/Reviewers',
            'EFGH.cc/2025/Conference/Submission1/Authors'
        ]
        assert invitation and invitation.edit['note']['readers']['param']['items'] == [
          {
            "value": "EFGH.cc/2025/Conference/Program_Chairs",
            "optional": False
          },
          {
            "value": "EFGH.cc/2025/Conference/Submission1/Action_Editors",
            "optional": True
          },
          {
            "value": "EFGH.cc/2025/Conference/Submission1/Reviewers",
            "optional": True
          },
          {
            "inGroup": "EFGH.cc/2025/Conference/Submission1/Reviewers",
            "optional": True
          },
          {
            "value": "EFGH.cc/2025/Conference/Submission1/Authors",
            "optional": True
          }
        ]

        assert 'comment' not in invitation.edit['note']['content']
        assert 'discussion' in invitation.edit['note']['content']

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', number=1)

        # post a comment to a submission as an author
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        official_comment_note = test_client.post_note_edit(
            invitation='EFGH.cc/2025/Conference/Submission1/-/Official_Comment',
            signatures=['EFGH.cc/2025/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                content={
                    'title': {'value': 'Title'},
                    'discussion': {'value': 'Author comment'}
                },
                readers=[
                    'EFGH.cc/2025/Conference/Program_Chairs',
                    'EFGH.cc/2025/Conference/Submission1/Action_Editors',
                    'EFGH.cc/2025/Conference/Submission1/Reviewers',
                    'EFGH.cc/2025/Conference/Submission1/Authors'
                ]
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=official_comment_note['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[EFGH 2025] Your comment was received on Paper Number: 1, Paper Title: "Paper title 1"')
        assert len(messages) == 1
        assert 'Comment:' not in messages[0]['content']['text']

    def test_review_release_stage(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Review_Release')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Review_Release/Dates')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Official_Review_Release/Readers')

        review_release_inv = openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Official_Review_Release')
        assert review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Action_Editors',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Reviewers',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # allow PCs to release reviews to the public
        with pytest.raises(openreview.OpenReviewException, match=r'The "everyone" reader option cannot be included with other reader options.'):
            pc_client.post_invitation_edit(
                invitations='EFGH.cc/2025/Conference/-/Official_Review_Release/Readers',
                content = {
                    'readers': {
                        'value':  [
                            'EFGH.cc/2025/Conference/Program_Chairs',
                            'everyone'
                        ]
                    }
                }
            )

        # check PCs can release reviews to the public
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Official_Review_Release/Readers',
            content = {
                'readers': {
                    'value':  ['everyone']
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Official_Review_Release-0-1', count=2)

        review_release_inv = openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Official_Review_Release')
        assert review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == ['everyone']

    def test_rebuttal_stage(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Rebuttal')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Rebuttal/Dates')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Rebuttal/Form_Fields')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Rebuttal/Readers')

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Rebuttal/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Rebuttal-0-1', count=2)

        invitations = openreview_client.get_invitations(invitation='EFGH.cc/2025/Conference/-/Author_Rebuttal')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('EFGH.cc/2025/Conference/Submission1/-/Author_Rebuttal')
        assert invitation.invitees == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission1/Authors'
        ]

        assert invitation and invitation.edit['readers'] == [
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission1/Action_Editors',
            'EFGH.cc/2025/Conference/Submission1/Reviewers',
            'EFGH.cc/2025/Conference/Submission1/Authors'
        ]

        with pytest.raises(openreview.OpenReviewException, match=r'The "everyone" reader option cannot be included with other reader options.'):
            pc_client.post_invitation_edit(
                invitations='EFGH.cc/2025/Conference/-/Author_Rebuttal/Readers',
                content={
                    'readers': { 'value': ['everyone', 'EFGH.cc/2025/Conference/Program_Chairs'] }
                }
            )

        # make rebuttals public
        pc_client.post_invitation_edit(
                invitations='EFGH.cc/2025/Conference/-/Author_Rebuttal/Readers',
                content={
                    'readers': { 'value': ['everyone'] }
                }
            )

        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Rebuttal-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='EFGH.cc/2025/Conference/-/Author_Rebuttal')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('EFGH.cc/2025/Conference/Submission1/-/Author_Rebuttal')
        assert invitation and invitation.edit['note']['readers'] == ['everyone']

    def test_metareview_stage(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Meta_Review')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Meta_Review/Dates')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Meta_Review/Form_Fields')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Meta_Review/Readers')

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Meta_Review/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Meta_Review-0-1', count=2)

        invitations = openreview_client.get_invitations(invitation='EFGH.cc/2025/Conference/-/Meta_Review')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('EFGH.cc/2025/Conference/Submission1/-/Meta_Review')
        assert invitation.invitees == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission1/Action_Editors'
        ]

        assert invitation and invitation.edit['readers'] == [
            'EFGH.cc/2025/Conference/Submission1/Action_Editors',
            'EFGH.cc/2025/Conference/Program_Chairs'
        ]

    def test_decision_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        invitation =  pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision')
        assert invitation
        assert invitation.content['decision_options']['value'] == ['Accept', 'Reject']
        assert invitation.content['accept_decision_options']['value'] == ['Accept']
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision/Dates')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision/Readers')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision/Decision_Options')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision_Upload')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision_Upload/Decision_CSV')

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Accept_Decision_Notification')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Accept_Decision_Notification/Dates')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Accept_Decision_Notification/Fields_to_Include')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Accept_Decision_Notification/Templates')
        assert invitation and not invitation.ddate

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Dates')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Readers')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Dates')
        assert invitation and not invitation.ddate
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Readers')
        assert invitation and not invitation.ddate

        # edit decision options
        edit = pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Decision/Decision_Options',
            content={
                'decision_options': { 'value': ['Accept (Oral)', 'Accept (Poster)', 'Reject'] },
                'accept_decision_options': { 'value': ['Accept (Oral)', 'Accept (Poster)'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision-0-1', count=2)

        deleted_invitations = openreview_client.get_invitations(prefix='EFGH.cc/2025/Conference/-/Author_Accept_Decision_Notification')

        for invitation in deleted_invitations:
            with pytest.raises(openreview.OpenReviewException, match=rf'The Invitation {invitation.id} was not found'):
                openreview_client.get_invitation(invitation.id)

        deleted_invitations = openreview_client.get_invitations(prefix='EFGH.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')

        for invitation in deleted_invitations:
            with pytest.raises(openreview.OpenReviewException, match=rf'The Invitation {invitation.id} was not found'):
                openreview_client.get_invitation(invitation.id)

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification')
        assert invitation and not invitation.ddate
        assert invitation.content['source']['value'] == {
            'venueid': [
                'EFGH.cc/2025/Conference/Submission',
                'EFGH.cc/2025/Conference',
                'EFGH.cc/2025/Conference/Rejected_Submission'
            ],
            'decision_options': ['Accept (Poster)']
        }

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Poster_Submission_Change_After_Decision')
        assert invitation and not invitation.ddate
        assert invitation.content['source']['value'] == {
            'venueid': [
                'EFGH.cc/2025/Conference/Submission',
                'EFGH.cc/2025/Conference',
                'EFGH.cc/2025/Conference/Rejected_Submission'
            ],
            'decision_options': ['Accept (Poster)']
        }

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification')
        assert invitation and not invitation.ddate
        assert invitation.content['source']['value'] == {
            'venueid': [
                'EFGH.cc/2025/Conference/Submission',
                'EFGH.cc/2025/Conference',
                'EFGH.cc/2025/Conference/Rejected_Submission'
            ],
            'decision_options': ['Accept (Oral)']
        }

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Oral_Submission_Change_After_Decision')
        assert invitation and not invitation.ddate
        assert invitation.content['source']['value'] == {
            'venueid': [
                'EFGH.cc/2025/Conference/Submission',
                'EFGH.cc/2025/Conference',
                'EFGH.cc/2025/Conference/Rejected_Submission'
            ],
            'decision_options': ['Accept (Oral)']
        }

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification')
        assert invitation and not invitation.ddate
        assert invitation.content['source']['value'] == {
            'venueid': [
                'EFGH.cc/2025/Conference/Submission',
                'EFGH.cc/2025/Conference',
                'EFGH.cc/2025/Conference/Rejected_Submission'
            ],
            'decision_options': ['Reject']
        }

        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert invitation and not invitation.ddate
        assert invitation.content['source']['value'] == {
            'venueid': [
                'EFGH.cc/2025/Conference/Submission',
                'EFGH.cc/2025/Conference',
                'EFGH.cc/2025/Conference/Rejected_Submission'
            ],
            'decision_options': ['Reject']
        }

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='EFGH.cc/2025/Conference/-/Decision')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('EFGH.cc/2025/Conference/Submission1/-/Decision')

        assert invitation and invitation.edit['readers'] == [
            'EFGH.cc/2025/Conference/Program_Chairs'
        ]

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')

        decisions = ['Accept (Oral)', 'Accept (Poster)', 'Reject']
        comment = {
            'Accept (Oral)': 'Congratulations on your oral acceptance.',
            'Accept (Poster)': 'Congratulations on your poster acceptance.',
            'Reject': 'We regret to inform you...'
        }

        with open(os.path.join(os.path.dirname(__file__), 'data/EFGH_decisions.csv'), 'w') as file_handle:
            writer = csv.writer(file_handle)
            writer.writerow([submissions[0].number, 'Accept (Oral)', comment['Accept (Oral)']])
            writer.writerow([submissions[1].number, 'Accept (Poster)', comment['Accept (Poster)']])
            writer.writerow([submissions[2].number, 'Reject', comment['Reject']])
            for submission in submissions[3:]:
                decision = random.choice(decisions)
                writer.writerow([submission.number, decision, comment[decision]])

        url = pc_client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/EFGH_decisions.csv'),
                                         'EFGH.cc/2025/Conference/-/Decision_Upload/Decision_CSV', 'decision_CSV')

        now = datetime.datetime.now()

        # upload decisions
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Decision_Upload/Decision_CSV',
            content={
                'decision_CSV': { 'value': url }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision_Upload-0-1', count=2)

        # trigger decision upload process
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Decision_Upload/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision_Upload-0-1', count=3)

        helpers.await_queue_edit(openreview_client, invitation='EFGH.cc/2025/Conference/Submission1/-/Decision')

        decision_note = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/Submission1/-/Decision')[0]
        assert decision_note and decision_note.content['decision']['value'] == 'Accept (Oral)'
        assert decision_note.readers == ['EFGH.cc/2025/Conference/Program_Chairs']

    def test_decision_release_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision_Release')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision_Release/Dates')
        assert pc_client.get_invitation('EFGH.cc/2025/Conference/-/Decision_Release/Readers')

        # assert reviews are visible only to PCs
        decision = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/Submission1/-/Decision', sort='number:asc')
        assert len(decision) == 1
        assert decision[0].readers == [
            'EFGH.cc/2025/Conference/Program_Chairs'
        ]
        assert decision[0].nonreaders == ['EFGH.cc/2025/Conference/Submission1/Authors']

        decision_release_inv = openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Decision_Release')
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Action_Editors',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Reviewers',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['nonreaders'] == []

        # change decision readers to ACs and authors
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Decision_Release/Readers',
            content = {
                'readers': {
                    'value':  [
                        'EFGH.cc/2025/Conference/Program_Chairs',
                        'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Action_Editors',
                        'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
                    ]
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision_Release-0-1', count=2)

        decision_release_inv = openreview.tools.get_invitation(openreview_client, 'EFGH.cc/2025/Conference/-/Decision_Release')
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Action_Editors',
            'EFGH.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['nonreaders'] == []

        # release decisions
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Decision_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision_Release-0-1', count=3)
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Decision-0-1', count=4)

        # assert decisions are visible to PCs, paper ACs and paper authors
        decisions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/Submission1/-/Decision', sort='number:asc')
        assert len(decisions) == 1
        assert decisions[0].readers == [
            'EFGH.cc/2025/Conference/Program_Chairs',
            'EFGH.cc/2025/Conference/Submission1/Action_Editors',
            'EFGH.cc/2025/Conference/Submission1/Authors'
        ]
        assert decisions[0].nonreaders == []

    def test_decision_notification_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        # change decision notification templates
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification/Templates',
            content={
                'email_subject': { 'value': '[EFGH 2025] The decision for your submission #{submission_number}, titled "{submission_title}" is now available' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nWe are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted for a poster presentation. Congratulations!\n\n{formatted_decision}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}\n\nBest,\nEFGH 2025 Program Chairs' },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification/Templates',
            content={
                'email_subject': { 'value': '[EFGH 2025] The decision for your submission #{submission_number}, titled "{submission_title}" is now available' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nWe are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted for an oral presentation. Congratulations!\n\n{formatted_decision}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}\n\nBest,\nEFGH 2025 Program Chairs' },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification/Templates',
            content={
                'email_subject': { 'value': '[EFGH 2025] The decision for your submission #{submission_number}, titled "{submission_title}" is now available' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nWe regret to inform you that, based on the evaluation of the reviewers, your submission has been rejected.\n\n{formatted_decision}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}\n\nBest,\nEFGH 2025 Program Chairs' },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification-0-1', count=3)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification-0-1', count=3)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification-0-1', count=3)

        now = datetime.datetime.now()

        # trigger notification date process
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Accept_Poster_Decision_Notification-0-1', count=4)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Accept_Oral_Decision_Notification-0-1', count=4)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Author_Reject_Decision_Notification-0-1', count=4)

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')

        messages = openreview_client.get_messages(to='test@mail.com', subject='[EFGH 2025] The decision for your submission #1, titled \"Paper title 1\" is now available')
        assert messages and len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,

We are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted for an oral presentation. Congratulations!

**decision**: Accept (Oral)
**comment**: Congratulations on your oral acceptance.

To view this paper, please go to https://openreview.net/forum?id={submissions[0].id}

Best,
EFGH 2025 Program Chairs

Please note that responding to this email will direct your reply to efgh2025.programchairs@gmail.com.
'''

        messages = openreview_client.get_messages(to='test@mail.com', subject='[EFGH 2025] The decision for your submission #2, titled \"Paper title 2\" is now available')
        assert messages and len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,

We are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted for a poster presentation. Congratulations!

**decision**: Accept (Poster)
**comment**: Congratulations on your poster acceptance.

To view this paper, please go to https://openreview.net/forum?id={submissions[1].id}

Best,
EFGH 2025 Program Chairs

Please note that responding to this email will direct your reply to efgh2025.programchairs@gmail.com.
'''
        
        messages = openreview_client.get_messages(to='test@mail.com', subject='[EFGH 2025] The decision for your submission #3, titled \"Paper title 3\" is now available')
        assert messages and len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,

We regret to inform you that, based on the evaluation of the reviewers, your submission has been rejected.

**decision**: Reject
**comment**: We regret to inform you...

To view this paper, please go to https://openreview.net/forum?id={submissions[2].id}

Best,
EFGH 2025 Program Chairs

Please note that responding to this email will direct your reply to efgh2025.programchairs@gmail.com.
'''

    def test_release_submissions(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)
        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == ['everyone']
        assert not submissions[0].pdate
        assert submissions[0].content['authors']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['venueid']['value'] == 'EFGH.cc/2025/Conference/Submission'
        assert submissions[0].content['venue']['value'] == 'EFGH 2025 Conference Submission'

        inv = pc_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Poster_Submission_Change_After_Decision')
        assert 'reveal_author_identities' not in inv.content
        # default readers before any customization: everyone for accepted papers
        assert inv.edit['note']['readers'] == [
            'everyone'
        ]

        inv = pc_client.get_invitation('EFGH.cc/2025/Conference/-/Accept_Oral_Submission_Change_After_Decision')
        assert 'reveal_author_identities' not in inv.content
        # default readers before any customization: everyone for accepted papers
        assert inv.edit['note']['readers'] == [
            'everyone'
        ]

        inv = pc_client.get_invitation('EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert 'reveal_author_identities' not in inv.content
        # default readers before any customization: PCs, assigned ACs, assigned reviewers and paper authors
        assert inv.edit['note']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Action_Editors',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Reviewers',
            'EFGH.cc/2025/Conference/Submission${{2/id}/number}/Authors'
        ]

        # hide rejected papers pdf
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'pdf': {
                            'readers': [
                                'EFGH.cc/2025/Conference',
                                'EFGH.cc/2025/Conference/Submission${{4/id}/number}/Authors'
                            ]
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=2)

        # release rejected papers to the public
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Readers',
            content={
                'readers': {
                    'value': ['everyone']
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=3)

        invitation = pc_client.get_invitation('EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        # author names are hidden by default for rejected papers
        assert 'readers' in invitation.edit['note']['content']['authors'] and invitation.edit['note']['content']['authors']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]

        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        # trigger submission release process
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Accept_Poster_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'publication_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Accept_Poster_Submission_Change_After_Decision-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Accept_Oral_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'publication_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Accept_Oral_Submission_Change_After_Decision-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=4)

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')

        assert submissions[0].readers == ['everyone']
        assert submissions[0].pdate
        assert 'readers' not in submissions[0].content['authors']
        assert 'readers' in submissions[0].content['pdf'] and submissions[0].content['pdf']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['venueid']['value'] == 'EFGH.cc/2025/Conference'
        assert submissions[0].content['venue']['value'] == 'EFGH 2025 Oral'
        year = datetime.datetime.now().year
        valid_bibtex = '''@inproceedings{
user'''+str(year)+'''paper,
title={Paper title 1},
author={SomeFirstName User and Leonardo Google},
booktitle={The EFGH Conference},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''     

        valid_bibtex = valid_bibtex +   submissions[0].forum + '''}
}'''
        assert submissions[0].content['_bibtex']['value'] == valid_bibtex  

        assert submissions[1].readers == ['everyone']
        assert submissions[1].pdate
        assert 'readers' not in submissions[1].content['authors']
        assert 'readers' in submissions[1].content['pdf'] and submissions[1].content['pdf']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission2/Authors'
        ]
        assert submissions[1].content['venueid']['value'] == 'EFGH.cc/2025/Conference'
        assert submissions[1].content['venue']['value'] == 'EFGH 2025 Poster'

        assert submissions[2].readers == ['everyone']
        assert submissions[2].odate
        assert not submissions[2].pdate
        assert submissions[2].content['authors']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission3/Authors'
        ]
        assert 'readers' in submissions[2].content['pdf'] and submissions[2].content['pdf']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission3/Authors'
        ]
        assert submissions[2].content['venueid']['value'] == 'EFGH.cc/2025/Conference/Rejected_Submission'
        assert submissions[2].content['venue']['value'] == 'Submitted to EFGH 2025'
        year = datetime.datetime.now().year
        valid_bibtex = '''@misc{
anonymous'''+str(year)+'''paper,
title={Paper title 3},
author={Anonymous},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''     

        valid_bibtex = valid_bibtex +   submissions[2].forum + '''}
}'''

        assert submissions[2].content['_bibtex']['value'] == valid_bibtex  

        endorsement_tags = openreview_client.get_tags(invitation='EFGH.cc/2025/Conference/-/Article_Endorsement')
        assert endorsement_tags
        tags = openreview_client.get_tags(invitation='EFGH.cc/2025/Conference/-/Article_Endorsement', forum=submissions[0].id)
        assert len(tags) == 1 and tags[0].label == 'Oral'
        tags = openreview_client.get_tags(invitation='EFGH.cc/2025/Conference/-/Article_Endorsement', forum=submissions[1].id)
        assert len(tags) == 1 and tags[0].label == 'Poster'
        endorsement_tags = openreview_client.get_tags(parent_invitations='openreview.net/-/Article_Endorsement', stream=True)
        assert endorsement_tags

    def test_rerun_submission_change_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@efgh.cc', password=helpers.strong_password)

        # the source venueid is now stored as a list
        invitation = openreview_client.get_invitation('EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding')
        assert invitation.content['source']['value']['venueid'] == ['EFGH.cc/2025/Conference/Submission']

        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')
        assert not [s for s in submissions if s.content['venueid']['value'] == 'EFGH.cc/2025/Conference/Submission']

        edits = openreview_client.get_note_edits(invitation='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding')

        # re-run the stage, no submission has the source venueid anymore
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=4)

        assert len(openreview_client.get_note_edits(invitation='EFGH.cc/2025/Conference/-/Submission_Change_Before_Bidding')) == len(edits)

        # accepted submissions keep their readers and their revealed author identities
        submissions = openreview_client.get_notes(invitation='EFGH.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[0].content['venueid']['value'] == 'EFGH.cc/2025/Conference'
        assert submissions[0].readers == ['everyone']
        assert 'readers' not in submissions[0].content['authors']

        # check last edit is still Submission_Change_After_Decision
        last_edit = openreview_client.get_note_edits(note_id=submissions[0].id, sort='tcdate:desc')[0]
        assert last_edit.invitation == 'EFGH.cc/2025/Conference/-/Accept_Oral_Submission_Change_After_Decision'

        # rejected submissions keep their readers and their hidden author identities
        assert submissions[2].content['venueid']['value'] == 'EFGH.cc/2025/Conference/Rejected_Submission'
        assert submissions[2].readers == ['everyone']
        assert submissions[2].content['authors']['readers'] == [
            'EFGH.cc/2025/Conference',
            'EFGH.cc/2025/Conference/Submission3/Authors'
        ]

        # check last edit is still Submission_Change_After_Decision
        last_edit = openreview_client.get_note_edits(note_id=submissions[2].id, sort='tcdate:desc')[0]
        assert last_edit.invitation == 'EFGH.cc/2025/Conference/-/Reject_Submission_Change_After_Decision'