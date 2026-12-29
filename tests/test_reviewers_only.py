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

class TestReviewersOnly():

    def test_setup(self, openreview_client, helpers):
        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'

        helpers.create_user('programchair@abcd.cc', 'ProgramChair', 'ABCD')
        helpers.create_user('programchair_two@abcd.cc', 'ProgramChairTwo', 'ABCD')
        helpers.create_user('reviewer_one@abcd.cc', 'ReviewerOne', 'ABCD')
        helpers.create_user('reviewer_two@abcd.cc', 'ReviewerTwo', 'ABCD')
        helpers.create_user('reviewer_three@abcd.cc', 'ReviewerThree', 'ABCD')
        pc_client=openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        assert openreview_client.get_invitation('openreview.net/-/Edit')
        assert openreview_client.get_group('openreview.net/Support/Venue_Request')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/-/Conference_Review_Workflow')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Comment')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment')
        assert openreview_client.get_invitation('openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status')

        assert openreview_client.get_invitation('openreview.net/Template/-/Committee_Invited_Group')
        assert openreview_client.get_invitation('openreview.net/Template/-/Committee_Recruitment_Request')
        assert openreview_client.get_invitation('openreview.net/Template/-/Committee_Recruitment_Response')
        assert openreview_client.get_invitation('openreview.net/Template/-/Committee_Recruitment_Request_Reminder')
        assert openreview_client.get_invitation('openreview.net/Template/-/Committee_Declined_Group')
        assert openreview_client.get_invitation('openreview.net/Template/-/Group_Message')
        assert openreview_client.get_invitation('openreview.net/Template/-/Group_Homepage')
        assert openreview_client.get_invitation('openreview.net/Template/-/Venue_Message')
        assert openreview_client.get_invitation('openreview.net/-/Article_Endorsement')
        assert openreview_client.get_invitation('openreview.net/-/Reviewers_Review_Count')
        assert openreview_client.get_invitation('openreview.net/-/Reviewers_Review_Assignment_Count')
        assert openreview_client.get_invitation('openreview.net/-/Reviewers_Review_Days_Late_Sum')
        assert openreview_client.get_invitation('openreview.net/-/Reviewer_Role')
        assert openreview_client.get_invitation('openreview.net/-/Meta_Reviewer_Role')
        assert openreview_client.get_invitation('openreview.net/-/Senior_Meta_Reviewer_Role')
        assert openreview_client.get_invitation('openreview.net/-/Ethics_Reviewer_Role')

        template_group = openreview.tools.get_group(openreview_client, 'openreview.net/Template')
        assert not template_group.members

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=2)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_ABCD1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'The ABCD Conference' },
                    'abbreviated_venue_name': { 'value': 'ABCD 2025' },
                    'venue_website_url': { 'value': 'https://abcd.cc/Conferences/2025' },
                    'location': { 'value': 'Amherst, Massachusetts' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_ABCD1'] },
                    'contact_email': { 'value': 'abcd2025.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'reviewer_groups_names': { 'value': ['Program_Committee'] },
                    'colocated': { 'value': 'Independent' },
                    'previous_venue': { 'value': 'ABCD.cc/2024/Conference' },
                    'expected_submissions': { 'value': 1000 },
                    'how_did_you_hear_about_us': { 'value': 'We have used OpenReview for our previous conferences.' },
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

        messages = openreview_client.get_messages(to='programchair@abcd.cc', subject='Your request for OpenReview service has been received.')
        assert len(messages) == 1

        messages = openreview_client.get_messages(subject='A request for service has been submitted by ABCD 2025')
        assert len(messages) == 0        

        request = openreview_client.get_note(request['note']['id'])
        comment_invitation = openreview_client.get_invitation(f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment')
        assert comment_invitation
        # only the support group and the program chairs listed in the request form can see and post comments on it
        assert comment_invitation.readers == ['openreview.net/Support', '~ProgramChair_ABCD1']
        assert comment_invitation.invitees == ['openreview.net/Support', '~ProgramChair_ABCD1']
        assert openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Program_Chairs') is None
        assert request.domain == 'openreview.net/Support'

        # post comment as PC before deployment
        comment_edit = pc_client.post_note_edit(
            invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment',
            signatures=['~ProgramChair_ABCD1'],
            note=openreview.api.Note(
                replyto=request.id,
                content={
                    'title': { 'value': 'Comment from Program Chair' },
                    'comment': { 'value': 'Please deploy venue ASAP' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        # post an internal status
        status_edit = openreview_client.post_note_edit(
            invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Internal_Status',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                id=request.id,
                content={
                    'status': { 'value': 'Do not deploy yet, awaiting PC clarification.' }
                }
            )
        )

        request_form = openreview_client.get_note(request.id)
        assert 'status' in request_form.content and request_form.content['status']['value'] == 'Do not deploy yet, awaiting PC clarification.'
        assert request_form.content['status']['readers'] == ['openreview.net/Support']

        comment = openreview_client.get_note(comment_edit['note']['id'])
        assert comment.readers == ['openreview.net/Support', '~ProgramChair_ABCD1']

        messages = openreview_client.get_messages(subject='Comment posted to a request for service: The ABCD Conference')
        assert len(messages) == 1
        assert messages[0]['content']['to'] == 'support@openreview.net'

        messages = openreview_client.get_messages(subject='Comment posted to your request for service: The ABCD Conference')
        assert len(messages) == 1
        assert messages[0]['content']['to'] == 'programchair@abcd.cc'
        #post comment as support
        comment_edit = openreview_client.post_note_edit(
            invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                replyto=comment.id,
                content={
                    'title': { 'value': 'Message from Support' },
                    'comment': { 'value': 'Sorry for the delay.' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        messages = openreview_client.get_messages(subject='Comment posted to a request for service: The ABCD Conference')
        assert len(messages) == 1  # no new message should be sent to support
        assert messages[0]['content']['to'] == 'support@openreview.net'

        messages = openreview_client.get_messages(subject='Comment posted to your request for service: The ABCD Conference')
        assert len(messages) == 2
        assert messages[0]['content']['to'] == 'programchair@abcd.cc'
        assert messages[1]['content']['to'] == 'programchair@abcd.cc'

        # deploy the venue
        edit = openreview_client.post_note_edit(invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=[support_group_id],
            note=openreview.api.Note(
                id=request.id,
                content={
                    'venue_id': { 'value': 'ABCD.cc/2025/Conference' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment', count=3)

        messages = openreview_client.get_messages(subject='Your venue, ABCD 2025, is available in OpenReview')
        assert len(messages) == 1
        assert messages[0]['content']['to'] == 'programchair@abcd.cc'

        # after deployment the PC group replaces the request form readers as readers and invitees of the comment invitation
        comment_invitation = openreview_client.get_invitation(f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment')
        assert comment_invitation.readers == ['ABCD.cc/2025/Conference/Program_Chairs', 'openreview.net/Support']
        assert comment_invitation.invitees == ['ABCD.cc/2025/Conference/Program_Chairs', 'openreview.net/Support']

        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Withdrawal-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Desk_Rejection-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=1)

        # delete status after it's not needed anymore
        status_edit = openreview_client.post_note_edit(
            invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Internal_Status',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                id=request.id,
                content={
                    'status': { 'value': { 'delete': True } }
                }
            )
        )

        request_form = openreview_client.get_note(request.id)
        assert not request_form.content.get('status', {}).get('value')

        venue_group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference')
        assert venue_group and venue_group.content['reviewers_recruitment_id']['value'] == 'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response'

        assert 'status_invitation_id' not in venue_group.content

        # add status_invitation_id manually to mimic a venue deployed before it was removed, re-deployment should keep it
        openreview_client.post_group_edit(
            invitation='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
            group=openreview.api.Group(
                id='ABCD.cc/2025/Conference',
                content={
                    'status_invitation_id': { 'value': 'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status' }
                }
            )
        )

        venue_group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference')
        assert venue_group.content['status_invitation_id']['value'] == 'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status'
        group_content = venue_group.content

        # workflow invitations declare which timeline stage they belong to so the UI can
        # group them; the venue group stores the order of the stages.
        assert venue_group.content['workflow_stages']['value'] == [
            'recruitment',
            'recruitment - Program_Committee',
            'submission',
            'bidding',
            'bidding - Program_Committee',
            'assignment',
            'assignment - Program_Committee',
            'reviewing',
            'discussion',
            'meta_review',
            'decision',
            'camera_ready',
            'public_release',
            'statistics',
            'statistics - Program_Committee',
        ]

        expected_workflow_stage = {
            'ABCD.cc/2025/Conference/-/Submission': 'submission',
            'ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding': 'bidding',
            'ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing': 'reviewing',
            'ABCD.cc/2025/Conference/Program_Committee/-/Bid': 'bidding - Program_Committee',
            'ABCD.cc/2025/Conference/Program_Committee/-/Conflict': 'assignment - Program_Committee',
            'ABCD.cc/2025/Conference/-/Official_Review': 'reviewing',
            'ABCD.cc/2025/Conference/-/Official_Comment': 'discussion',
            'ABCD.cc/2025/Conference/-/Decision': 'decision',
            'ABCD.cc/2025/Conference/-/Decision_Upload': 'decision',
            'ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision': 'public_release',
            'ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision': 'decision',
            'ABCD.cc/2025/Conference/-/Withdrawal': 'reviewing',
            'ABCD.cc/2025/Conference/-/Desk_Rejection': 'reviewing',
            'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request': 'recruitment - Program_Committee',
            'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response': 'recruitment - Program_Committee',
        }
        for invitation_id, stage in expected_workflow_stage.items():
            invitation = openreview_client.get_invitation(invitation_id)
            assert invitation.content['workflow_stage_name']['value'] == stage, \
                f'{invitation_id} expected stage {stage}, got {invitation.content.get("workflow_stage_name")}'

        # re-deploy to mimic deployment error and re-deployment
        # deploy the venue
        edit = openreview_client.post_note_edit(invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=[support_group_id],
            note=openreview.api.Note(
                id=request.id,
                content={
                    'venue_id': { 'value': 'ABCD.cc/2025/Conference' },
                    'redeployment': { 'value': True }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        venue_group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference')
        assert venue_group and venue_group.content['reviewers_recruitment_id']['value'] == 'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response'

        #after deployment, check domain hasn't changed
        request_note = openreview_client.get_note(request.id)
        assert request_note.domain == 'openreview.net/Support'
        assert group_content == venue_group.content
        assert venue_group.content['status_invitation_id']['value'] == 'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status'

        openreview_client.flush_members_cache('~ProgramChair_ABCD1')
        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference')
        # assert group.domain == 'ABCD.cc/2025/Conference'
        assert group.members == ['openreview.net/Template', 'ABCD.cc/2025/Conference/Program_Chairs', 'ABCD.cc/2025/Conference/Automated_Administrator']
        assert 'request_form_id' in group.content and group.content['request_form_id']['value'] == request.id

        assert 'full_submission_invitation_id' not in group.content

        assert 'preferred_emails_groups' in group.content and group.content['preferred_emails_groups']['value'] == [
            'ABCD.cc/2025/Conference/Program_Committee',
            'ABCD.cc/2025/Conference/Authors'
        ]
        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Preferred_Emails')
        assert invitation
                                 
        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025')
        # assert group.domain == 'ABCD.cc/2025'
        group = openreview.tools.get_group(openreview_client, 'ABCD.cc')
        # assert group.domain == 'ABCD.cc'

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Program_Chairs')
        assert group.members == ['~ProgramChair_ABCD1']
        assert group.domain == 'ABCD.cc/2025/Conference'
        assert 'reviewers_invite_assignment_id' in group.web

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Automated_Administrator')
        assert not group.members
        assert group.domain == 'ABCD.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee')
        assert group.domain == 'ABCD.cc/2025/Conference'
        assert group.readers == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Program_Committee']

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/Invited')
        assert group.domain == 'ABCD.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/Declined')
        assert group.domain == 'ABCD.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Area_Chairs')
        assert not group

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Authors')
        assert group.domain == 'ABCD.cc/2025/Conference'

        group = openreview.tools.get_group(openreview_client, 'ABCD.cc/2025/Conference/Authors/Accepted')
        assert group.domain == 'ABCD.cc/2025/Conference'

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Edit')
        assert 'group_edit_script' in invitation.content
        assert 'invitation_edit_script' in invitation.content

        submission_inv = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission')
        assert submission_inv and submission_inv.cdate == openreview.tools.datetime_millis(now)
        assert submission_inv.duedate == openreview.tools.datetime_millis(due_date)
        assert submission_inv.expdate == submission_inv.duedate + (30*60*1000)
        assert all('readers' in submission_inv.edit['note']['content'][field] for field in ['authors', 'pdf', 'email_sharing', 'data_release'])
        submission_deadline_inv = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission/Dates')
        assert submission_deadline_inv and submission_inv.id in submission_deadline_inv.edit['invitation']['id']
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission/Form_Fields')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission/Notifications')

        post_submission_inv = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding')
        assert post_submission_inv and post_submission_inv.cdate == submission_inv.expdate
        assert post_submission_inv.edit['note']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Program_Committee',
            'ABCD.cc/2025/Conference/Submission${{2/id}/number}/Authors'
        ]
        assert post_submission_inv.content['source']['value']['venueid'] == ['ABCD.cc/2025/Conference/Submission']
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding/Restrict_Field_Visibility')
        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing')
        assert invitation and invitation.content['source']['value']['venueid'] == ['ABCD.cc/2025/Conference/Submission']
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing/Restrict_Field_Visibility')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review_Release')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review_Release/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review_Release/Readers')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Decision')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Withdrawal')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Withdrawal/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Withdrawn_Submission')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Withdrawn_Submission/Readers')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Withdraw_Expiration')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Withdrawal_Reversion')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Desk_Rejection')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Desk_Rejected_Submission')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Desk_Rejected_Submission/Readers')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Desk_Reject_Expiration')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Desk_Rejection_Reversion')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid/Settings')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Venue_Information')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Homepage_Tabs')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reviews_Notification')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification')

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group')
        assert invitation and invitation.edit['group']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${3/content/noteNumber/value}/Program_Committee'
        ]
        assert invitation and invitation.edit['group']['deanonymizers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Program_Chairs'
        ]
        assert invitation and invitation.edit['group']['nonreaders'] == [
            'ABCD.cc/2025/Conference/Submission${3/content/noteNumber/value}/Authors'
        ]
        assert invitation.cdate == submission_inv.expdate
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group/Deanonymizers')
        invitation =  openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request')

        assert 3000 == invitation.post_processes[0]['delay']
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/Invited/-/Message')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Message')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Authors/-/Message')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Authors/Accepted/-/Message')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Message')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Members')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Homepage')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Chairs/-/Members')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Aggregate_Score')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Proposed_Assignment')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Custom_Max_Papers')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Custom_User_Demands')

        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Program_Committee')

        # check domain object
        domain_content = openreview_client.get_group('ABCD.cc/2025/Conference').content
        assert domain_content['reviewers_id']['value'] == 'ABCD.cc/2025/Conference/Program_Committee'
        assert domain_content['reviewers_name']['value'] == 'Program_Committee'
        assert domain_content['reviewers_anon_name']['value'] == 'Program_Committee_'
        assert domain_content['reviewers_submitted_name']['value'] == 'Submitted'
        assert domain_content['reviewers_recruitment_id']['value'] == 'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response'

        request_form = pc_client.get_note(request.id)
        assert request_form
        assert any(field not in request_form.content for field in ['venue_start_date', 'program_chair_emails', 'contact_email', 'submission_start_date', 'submission_deadline'])
        assert 'program_chair_console' in request_form.content and request_form.content['program_chair_console']['value'] == 'https://openreview.net/group?id=ABCD.cc/2025/Conference/Program_Chairs'
        assert 'workflow_timeline' in request_form.content and request_form.content['workflow_timeline']['value'] == 'https://openreview.net/group/edit?id=ABCD.cc/2025/Conference'
        assert request_form.readers == ['ABCD.cc/2025/Conference', 'openreview.net/Support']

        comments = openreview_client.get_notes(invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment')
        for comment in comments:
            assert comment.readers == ['ABCD.cc/2025/Conference/Program_Chairs', 'openreview.net/Support']

        # post comment as PC after deployment
        comment_edit = pc_client.post_note_edit(
            invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow{request.number}/-/Comment',
            signatures=['~ProgramChair_ABCD1'],
            note=openreview.api.Note(
                replyto=request_form.id,
                content={
                    'title': { 'value': 'Comment from Program Chair' },
                    'comment': { 'value': 'Thanks for deploying!' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        comment_id = comment_edit['note']['id']
        venue_id = request_form.content['venue_id']['value']

        messages = openreview_client.get_messages(subject='[ABCD.cc/2025/Conference] Comment posted to a request for service: The ABCD Conference')
        assert len(messages) == 1
        assert messages[0]['content']['to'] == 'support@openreview.net'
        assert messages[0]['content']['text'] == f'''A comment was posted to a service request.

Comment title: Comment from Program Chair

Comment: Thanks for deploying!

To view the comment, click here: https://openreview.net/forum?id={request_form.id}&noteId={comment_id}

Workflow timeline: https://openreview.net/group/edit?id={venue_id}'''

        # extend submission deadline
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now - datetime.timedelta(days=3))
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        # extend Submission duedate with Submission/Deadline invitation
        edit = pc_client.post_invitation_edit(
            invitations=submission_deadline_inv.id,
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Withdrawal-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Desk_Rejection-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Message-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=2)

        # assert submission deadline and expdate get updated, as well as post submission cdate
        submission_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission')
        assert submission_inv and submission_inv.cdate == new_cdate
        assert submission_inv.duedate == new_duedate
        assert submission_inv.expdate == new_duedate + 1800000
        post_submission_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding')
        assert post_submission_inv and post_submission_inv.cdate == submission_inv.expdate

        withdrawal_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Withdrawal')
        assert withdrawal_inv and withdrawal_inv.cdate == submission_inv.expdate
        assert withdrawal_inv.edit['invitation']['cdate'] == submission_inv.expdate

        desk_rejection_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Desk_Rejection')
        assert desk_rejection_inv and desk_rejection_inv.cdate == submission_inv.expdate
        assert desk_rejection_inv.edit['invitation']['cdate'] == submission_inv.expdate

        submission_group_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group')
        assert submission_group_inv and submission_group_inv.cdate == submission_inv.expdate

        submission_message_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Message')
        assert submission_message_inv and submission_message_inv.cdate == submission_inv.expdate
        assert submission_message_inv.edit['invitation']['cdate'] == submission_inv.expdate

        content_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission/Form_Fields')
        assert content_inv
        assert 'subject_area' not in submission_inv.edit['note']['content']
        assert 'keywords' in submission_inv.edit['note']['content']
        assert submission_inv.edit['note']['license']['param']['enum'] == [{'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}]

        pc_revision_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/PC_Revision')
        assert pc_revision_inv.edit['note']['license']['param']['enum'] == [{'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}]

        ## edit Submission content with Submission/Form_Fields invitation
        pc_client.post_invitation_edit(
            invitations=content_inv.id,
            content = {
                'content': {
                    'value': {
                        'subject_area': {
                            'order': 10,
                            'description': 'Select one subject area.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum': [
                                        '3D from multi-view and sensors',
                                        '3D from single images',
                                        'Adversarial attack and defense',
                                        'Autonomous driving',
                                        'Biometrics',
                                        'Computational imaging',
                                        'Computer vision for social good',
                                        'Computer vision theory',
                                        'Datasets and evaluation'
                                    ],
                                    'input': 'select'
                                }
                            },
                        },
                        'keywords': {
                            'delete': True
                        },
                        'sensitive_notes': {
                            'order': 11,
                            'description': 'Sensitive notes for the committee, not for public release.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'input': 'textarea',
                                    'optional': True
                                }
                            }
                        }
                    }
                },
                'license': {
                    'value':  [
                        {'value': 'CC BY-NC-ND 4.0', 'description': 'CC BY-NC-ND 4.0'},
                        {'value': 'CC BY-NC-SA 4.0', 'description': 'CC BY-NC-SA 4.0'}
                    ]
                }
            }
        )

        helpers.await_queue_edit(openreview_client, invitation=f'ABCD.cc/2025/Conference/-/Submission/Form_Fields')

        submission_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission')
        assert submission_inv and 'subject_area' in submission_inv.edit['note']['content']
        assert 'readers' not in submission_inv.edit['note']['content']['subject_area']
        assert 'sensitive_notes' in submission_inv.edit['note']['content']
        assert 'readers' not in submission_inv.edit['note']['content']['sensitive_notes']
        assert 'keywords' not in submission_inv.edit['note']['content']
        content_keys = submission_inv.edit['note']['content'].keys()
        assert all(field in content_keys for field in ['title', 'authors', 'TLDR', 'abstract', 'pdf'])
        assert 'authorids' not in content_keys
        assert submission_inv.edit['note']['content']['authors']['value']['param']['type'] == 'author{}'
        assert submission_inv.edit['note']['license']['param']['enum'] == [
            {
                'value': 'CC BY-NC-ND 4.0',
                'description': 'CC BY-NC-ND 4.0'
            },
            {
                'value': 'CC BY-NC-SA 4.0',
                'description': 'CC BY-NC-SA 4.0'
            }
        ]

        pc_revision_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/PC_Revision')
        assert pc_revision_inv.edit['note']['license']['param']['enum'] == [
            {
                'value': 'CC BY-NC-ND 4.0',
                'description': 'CC BY-NC-ND 4.0'
            },
            {
                'value': 'CC BY-NC-SA 4.0',
                'description': 'CC BY-NC-SA 4.0'
            }
        ]

        # assert camera-ready revision invitation is not updated (the PCs should update the content manually)
        revision_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Camera_Ready_Revision')
        invitation_content = revision_inv.edit['invitation']['edit']['note']['content']
        assert revision_inv and 'subject_area' not in invitation_content
        assert 'keywords' in invitation_content
        content_keys = invitation_content.keys()
        assert all(field in content_keys for field in ['title', 'authors', 'TLDR', 'abstract', 'pdf'])
        assert 'authorids' not in content_keys
        # readers not added to camera-ready invitation by default
        assert 'readers' not in invitation_content['authors']

        notifications_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission/Notifications')
        assert notifications_inv
        assert 'email_authors' not in submission_inv.content
        assert 'email_program_chairs' not in submission_inv.content
        assert 'users_to_notify' in submission_inv.content and submission_inv.content['users_to_notify']['value'] == ['submission_authors']

        ## edit email template and notification settings with Submission/Notifications invitation
        pc_client.post_invitation_edit(
            invitations=notifications_inv.id,
            content = {
                'users_to_notify': {
                    'value': ['submission_authors', 'program_chairs']
                },
                'submission_email_template': {
                    'value': f'''Your submission to ABCD 2025 has been {{{{action}}}}.

Submission Number: {{{{note_number}}}}

Title: {{{{note_title}}}} {{{{note_abstract}}}}

To view your submission, click here: https://openreview.net/forum?id={{{{note_forum}}}}

If you have any questions, please contact the Program Chairs at abcd2025.programchairs@gmail.com'''
                }
            }
        )

        submission_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission')
        assert 'users_to_notify' in submission_inv.content and submission_inv.content['users_to_notify']['value'] == ['submission_authors', 'program_chairs']

    def test_custom_stage_workflow_timeline(self, openreview_client, helpers):

        # Reconstruct the deployed venue to add custom stages. These are used to test how the
        # timeline groups invitations by `workflow_stage_name`: one custom stage defines a
        # brand new stage and another reuses an existing default stage.
        venue = openreview.venue.Venue(openreview_client, 'ABCD.cc/2025/Conference', support_user='openreview.net/Support')
        venue.request_form_invitation = 'openreview.net/Support/Venue_Request/-/Conference_Review_Workflow'
        venue.reviewer_roles = ['Program_Committee']
        venue.reviewers_name = 'Program_Committee'
        venue.use_area_chairs = False
        venue.use_senior_area_chairs = False
        venue.submission_stage = openreview.stages.SubmissionStage(double_blind=True, unified_authors=True)

        now = datetime.datetime.now()
        custom_stage_content = {
            'comment': {
                'order': 1,
                'value': {
                    'param': {
                        'type': 'string',
                        'maxLength': 5000,
                        'input': 'textarea'
                    }
                }
            }
        }

        # Custom stage that defines a brand new timeline stage ('ethics_review')
        venue.custom_stage = openreview.stages.CustomStage(
            name='Ethics_Review',
            reply_to=openreview.stages.CustomStage.ReplyTo.FORUM,
            source=openreview.stages.CustomStage.Source.ALL_SUBMISSIONS,
            start_date=now,
            due_date=now + datetime.timedelta(days=5),
            invitees=[openreview.stages.CustomStage.Participants.REVIEWERS_ASSIGNED],
            readers=[openreview.stages.CustomStage.Participants.PROGRAM_CHAIRS, openreview.stages.CustomStage.Participants.REVIEWERS_ASSIGNED],
            content=custom_stage_content,
            workflow_stage_name='ethics_review',
            workflow_stage_insert_after='reviewing'
        )
        venue.create_custom_stage()

        ethics_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Ethics_Review')
        assert ethics_invitation.content['workflow_stage_name']['value'] == 'ethics_review'

        # the new stage is inserted into the timeline order right after 'reviewing'
        domain = openreview_client.get_group('ABCD.cc/2025/Conference')
        assert domain.content['workflow_stages']['value'] == [
            'recruitment',
            'recruitment - Program_Committee',
            'submission',
            'bidding',
            'bidding - Program_Committee',
            'assignment',
            'assignment - Program_Committee',
            'reviewing',
            'ethics_review',
            'discussion',
            'meta_review',
            'decision',
            'camera_ready',
            'public_release',
            'statistics',
            'statistics - Program_Committee',
        ]

        # Custom stage that reuses an existing timeline stage ('reviewing')
        venue.custom_stage = openreview.stages.CustomStage(
            name='Reviewer_Checklist',
            reply_to=openreview.stages.CustomStage.ReplyTo.FORUM,
            source=openreview.stages.CustomStage.Source.ALL_SUBMISSIONS,
            start_date=now,
            due_date=now + datetime.timedelta(days=5),
            invitees=[openreview.stages.CustomStage.Participants.REVIEWERS_ASSIGNED],
            readers=[openreview.stages.CustomStage.Participants.PROGRAM_CHAIRS, openreview.stages.CustomStage.Participants.REVIEWERS_ASSIGNED],
            content=custom_stage_content,
            workflow_stage_name='reviewing'
        )
        venue.create_custom_stage()

        checklist_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Reviewer_Checklist')
        assert checklist_invitation.content['workflow_stage_name']['value'] == 'reviewing'

        # reusing an existing stage does not change the timeline order
        domain = openreview_client.get_group('ABCD.cc/2025/Conference')
        assert domain.content['workflow_stages']['value'] == [
            'recruitment',
            'recruitment - Program_Committee',
            'submission',
            'bidding',
            'bidding - Program_Committee',
            'assignment',
            'assignment - Program_Committee',
            'reviewing',
            'ethics_review',
            'discussion',
            'meta_review',
            'decision',
            'camera_ready',
            'public_release',
            'statistics',
            'statistics - Program_Committee',
        ]

    def test_deployment_with_same_venue_id(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=2)

        new_request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_ABCD1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'The ABCD Conference Challenge' },
                    'abbreviated_venue_name': { 'value': 'ABCD 2025 Challenge' },
                    'venue_website_url': { 'value': 'https://abcd.cc/Conferences/2025' },
                    'location': { 'value': 'Amherst, Massachusetts' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_ABCD1'] },
                    'contact_email': { 'value': 'abcd2025.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'colocated': { 'value': 'Independent' },
                    'previous_venue': { 'value': 'ABCD.cc/2024/Conference' },
                    'expected_submissions': { 'value': 50 },
                    'how_did_you_hear_about_us': { 'value': 'We have used OpenReview for our previous conferences.' },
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

        helpers.await_queue_edit(openreview_client, edit_id=new_request['id'])

        # try deploying with already used venue id
        with pytest.raises(openreview.OpenReviewException, match=r'The venue id ABCD.cc/2025/Conference has already been used for request'):
            edit = openreview_client.post_note_edit(invitation=f'openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
                signatures=['openreview.net/Support'],
                note=openreview.api.Note(
                    id=new_request['note']['id'],
                    content={
                        'venue_id': { 'value': 'ABCD.cc/2025/Conference' }
                    }
                )
            )

    def test_add_and_remove_program_chairs(self, openreview_client, helpers):

        # add a program chair
        pc_client=openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        edit = pc_client.post_group_edit(
            invitation='ABCD.cc/2025/Conference/Program_Chairs/-/Members',
            signatures=['ABCD.cc/2025/Conference'],
            group=openreview.api.Group(
                members={
                    'append': ['new_pc@abcd.cc']
                }
            ),
        )

        pc_group = pc_client.get_group('ABCD.cc/2025/Conference/Program_Chairs')
        assert len(pc_group.members) == 2

        # remove a program chair
        edit = pc_client.post_group_edit(
            invitation='ABCD.cc/2025/Conference/Program_Chairs/-/Members',
            signatures=['ABCD.cc/2025/Conference'],
            group=openreview.api.Group(
                members={
                    'remove': ['new_pc@abcd.cc', '~ProgramChair_ABCD1']
                }
            ),
        )

        pc_group = openreview_client.get_group('ABCD.cc/2025/Conference/Program_Chairs')
        assert len(pc_group.members) == 0

        edit = openreview_client.post_group_edit(
            invitation='ABCD.cc/2025/Conference/Program_Chairs/-/Members',
            signatures=['ABCD.cc/2025/Conference'],
            group=openreview.api.Group(
                members={
                    'append': ['~ProgramChair_ABCD1']
                }
            ),
        )        

    def test_recruit_reviewers(self, openreview_client, helpers, selenium, request_page):

        # use invitation to recruit reviewers
        edit = openreview_client.post_group_edit(

                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer_one@abcd.cc, Reviewer ABCDOne\nreviewer_two@abcd.cc, Reviewer ABCDTwo\nREVIEWER@mail.com\nmelisa_bok1\ninvalid_emäil@abcd.cc\nreviewer_guest_signature@mail.com\n~Melisa_Bok\n~1\n~Reviewer Name1\n~Reviewer_Name0\n~Unknown_Reviewer1' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to serve as expert Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        invited_group = openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited')
        assert set(invited_group.members) == {'~ReviewerTwo_ABCD1', '~ReviewerOne_ABCD1', 'reviewer@mail.com', 'reviewer_guest_signature@mail.com'}
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Declined').members == []
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee').members == []

        for invitee in ['reviewer_one@abcd.cc', 'reviewer_two@abcd.cc', 'reviewer@mail.com', 'reviewer_guest_signature@mail.com']:
            invitation_messages = openreview_client.get_messages(to=invitee, subject='[ABCD 2025] Invitation to serve as expert Reviewer')
            reminder_messages = openreview_client.get_messages(to=invitee, subject='[Reminder][ABCD 2025] Invitation to serve as expert Reviewer')
            assert len(reminder_messages) == 1
            assert reminder_messages[0]['content']['text'] == invitation_messages[0]['content']['text']

        assert openreview_client.get_messages(to='reviewer_one@abcd.cc', subject='[Reminder][ABCD 2025] Invitation to serve as expert Reviewer')[0]['content']['text'].startswith('Dear Reviewer Reviewer ABCDOne,')
        assert openreview_client.get_messages(to='reviewer@mail.com', subject='[Reminder][ABCD 2025] Invitation to serve as expert Reviewer')[0]['content']['text'].startswith('Dear Reviewer invitee,')

        edits = openreview_client.get_group_edits(group_id='ABCD.cc/2025/Conference/Program_Committee/Invited', sort='tcdate:desc')

        messages = openreview_client.get_messages(to='programchair@abcd.cc', subject = 'Recruitment request status for ABCD 2025 Program Committee Group')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''The recruitment request process for the Program Committee Group has been completed.

Invited: 4
Already invited: 0
Already member: 0
Errors: 3

For more details, please check the following links:

- [recruitment request details](https://openreview.net/group/revisions?id=ABCD.cc/2025/Conference/Program_Committee&editId={edit['id']})
- [invited list](https://openreview.net/group/revisions?id=ABCD.cc/2025/Conference/Program_Committee/Invited&editId={edits[0].id})
- [all invited list](https://openreview.net/group/edit?id=ABCD.cc/2025/Conference/Program_Committee/Invited)'''

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(forum=venue.content['request_form_id']['value'], sort='tcdate:desc')
        assert len(notes) == 7 # there are two comments after deployment
        assert notes[0].content['title']['value'] == 'Recruitment request status for ABCD 2025 Program Committee Group'
        assert notes[0].content['recruitment_request_status']['value']['errors'] == {
            'invalid_emails': ['invalid_emäil@abcd.cc'],
            'invalid_profile_ids': ['melisa_bok1', '~Melisa_Bok', '~1', '~Reviewer Name1', '~Reviewer_Name0'],
            'profile_not_found': ['~Unknown_Reviewer1']
        }

        ## Accept invitation as guest user
        guest_messages = openreview_client.get_messages(to='reviewer_guest_signature@mail.com', subject = '[ABCD 2025] Invitation to serve as expert Reviewer')
        assert len(guest_messages) == 1
        guest_text = guest_messages[0]['content']['text']
        guest_invitation_url = re.search('https://.*\n', guest_text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        guest_key = guest_invitation_url.split('&key=')[1]

        guest_client = OpenReviewClient(baseurl=openreview_client.baseurl)
        edit = guest_client.post_note_edit_as_guest(token=guest_key, edit={
            'signatures': ['reviewer_guest_signature@mail.com'],
            'invitation': 'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response',
            'note': {
                'content': {
                    'response': { 'value': 'Yes'}
                }
            }
        })
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject = '[ABCD 2025] Invitation to serve as expert Reviewer')
        assert len(messages) == 1

        text = messages[0]['content']['text']

        ## Accept invitation
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        edits = openreview_client.get_note_edits(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response', sort='tcdate:desc')
        assert len(edits) == 2
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)
        assert edits[0].note.content['response']['value'] == 'Yes'
        assert edits[0].note.signatures == ['~ReviewerOne_ABCD1']
        
        assert set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members) == {'~ReviewerTwo_ABCD1', '~ReviewerOne_ABCD1', 'reviewer@mail.com', 'reviewer_guest_signature@mail.com'}
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Declined').members == []
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee').members == ['reviewer_guest_signature@mail.com', '~ReviewerOne_ABCD1']

        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject = '[ABCD 2025] Program Committee Invitation accepted')
        assert len(messages) == 1        

        ## Accept invitation with invalid key
        invalid_accept_url = 'http://localhost:3030/invitation?id=ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response&user=reviewer_one@abcd.cc&key=1234'
        helpers.respond_invitation(selenium, request_page, invalid_accept_url, accept=True, expected_error_message='Error: Token error: Invalid token format')
    
        ## Accept invitation with non invited email
        openreview_client.remove_members_from_group('ABCD.cc/2025/Conference/Program_Committee/Invited', ['~ReviewerOne_ABCD1'])
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True, expected_error_message='Error: ReviewerOne ABCD is not an invitee of ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response')
        
        ## Decline invitation
        openreview_client.add_members_to_group('ABCD.cc/2025/Conference/Program_Committee/Invited', ['~ReviewerOne_ABCD1'])
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=False)

        edits = openreview_client.get_note_edits(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response', sort='tcdate:desc')
        assert len(edits) == 3
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)
        
        assert set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members) == {'~ReviewerOne_ABCD1', '~ReviewerTwo_ABCD1', 'reviewer@mail.com', 'reviewer_guest_signature@mail.com'}
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Declined').members == ['~ReviewerOne_ABCD1']
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee').members == ['reviewer_guest_signature@mail.com']

        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject = '[ABCD 2025] Program Committee Invitation declined')
        assert len(messages) == 1         

        ## Accept invitation again
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        edits = openreview_client.get_note_edits(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response', sort='tcdate:desc')
        assert len(edits) == 4
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)
        
        assert set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members) == {'~ReviewerOne_ABCD1', '~ReviewerTwo_ABCD1', 'reviewer@mail.com', 'reviewer_guest_signature@mail.com'}
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Declined').members == []
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee').members == ['reviewer_guest_signature@mail.com', '~ReviewerOne_ABCD1']

        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject = '[ABCD 2025] Program Committee Invitation accepted')
        assert len(messages) == 2

        ## Test validation: attempt to send recruitment without {{invitation_url}} token
        with pytest.raises(openreview.OpenReviewException, match='Invite Message Body Template must contain {{invitation_url}} token'):
            openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer_three@abcd.cc, Reviewer ABCDThree' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to serve as expert Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation.\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )

        ## Test validation: attempt to send recruitment reminder without {{invitation_url}} token
        with pytest.raises(openreview.OpenReviewException, match='Invite Reminder Message Body Template must contain {{invitation_url}} token'):
            openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request_Reminder',
                content={
                    'invite_reminder_message_subject_template': { 'value': '[ABCD 2025] Reminder: Invitation to serve as expert Reviewer' },
                    'invite_reminder_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation.\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )

        ## Test validation: attempt to edit recruitment request emails without {{invitation_url}} token
        with pytest.raises(openreview.OpenReviewException, match='Invite Message Body Template must contain {{invitation_url}} token'):
            openreview_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request/Request_Emails',
                content={
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to serve as expert Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation.\n\nBest regards,\nABCD 2025 Program Chairs' },
                }
            )

        ## Remind reviewers to respond the invitation
        edit = openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request_Reminder',
                content={
                    'invite_reminder_message_subject_template': { 'value': '[ABCD 2025] Reminder: Invitation to serve as expert Reviewer' },
                    'invite_reminder_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
    
        messages = openreview_client.get_messages(subject = '[ABCD 2025] Reminder: Invitation to serve as expert Reviewer')
        assert len(messages) == 2

        assert openreview_client.get_messages(to='reviewer@mail.com', subject = '[ABCD 2025] Reminder: Invitation to serve as expert Reviewer')
        assert openreview_client.get_messages(to='reviewer_two@abcd.cc', subject = '[ABCD 2025] Reminder: Invitation to serve as expert Reviewer')

        ## Invite more reviewers and wait for the auto reminder
        edit = openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer@yahoo.com\nprogramchair@abcd.cc' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to serve as senior Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        invited_group = openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited')
        assert set(invited_group.members) == {'~ReviewerOne_ABCD1', '~ProgramChair_ABCD1', '~ReviewerTwo_ABCD1', 'reviewer@mail.com', 'reviewer_guest_signature@mail.com', 'reviewer@yahoo.com'}        

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1) # wait for the reminder to be sent
        messages = openreview_client.get_messages(subject = '[ABCD 2025] Reminder: Invitation to serve as expert Reviewer')
        assert len(messages) == 2
        invitation_messages = openreview_client.get_messages(to='reviewer@yahoo.com', subject='[ABCD 2025] Invitation to serve as senior Reviewer')
        reminder_messages = openreview_client.get_messages(to='reviewer@yahoo.com', subject='[Reminder][ABCD 2025] Invitation to serve as senior Reviewer')
        assert len(reminder_messages) == 1
        assert reminder_messages[0]['content']['text'] == invitation_messages[0]['content']['text']

        ## Invite a blocked profile
        helpers.create_user('blockeduser@profile.org', 'Blocked', 'User', alternates=[], institution='google.com')
        openreview_client.moderate_profile('~Blocked_User1', 'block')

        edit = openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer_two@abcd.cc\n~Blocked_User1' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to serve as Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        assert '~Blocked_User1' not in openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members

        # The auto reminder completes without error
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        assert not openreview_client.get_messages(to='reviewer_two@abcd.cc', subject='[Reminder][ABCD 2025] Invitation to serve as Reviewer')
        assert not openreview_client.get_messages(to='blockeduser@profile.org', subject='[Reminder][ABCD 2025] Invitation to serve as Reviewer')

        # invite only users who are already invited or members
        edit = openreview_client.post_group_edit(

                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer_one@abcd.cc\nreviewer_two@abcd.cc,\nreviewer@mail.com\nreviewer_guest_signature@mail.com' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to serve as Reviewer' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        for invitee in ['reviewer_two@abcd.cc', 'reviewer@mail.com']:
            reminders = [m for m in openreview_client.get_messages(to=invitee) if m['content']['subject'].startswith('[Reminder]')]
            assert len(reminders) == 1

        messages = openreview_client.get_messages(to='programchair@abcd.cc', subject = 'Recruitment request status for ABCD 2025 Program Committee Group')
        assert len(messages) == 4
        assert messages[-1]['content']['text'] == f'''The recruitment request process for the Program Committee Group has been completed.

Invited: 0
Already invited: 2
Already member: 2
Errors: 0

For more details, please check the following links:

- [recruitment request details](https://openreview.net/group/revisions?id=ABCD.cc/2025/Conference/Program_Committee&editId={edit['id']})

- [all invited list](https://openreview.net/group/edit?id=ABCD.cc/2025/Conference/Program_Committee/Invited)'''


        reviewer_guest_client = helpers.create_user('reviewer_guest_signature@mail.com', 'Reviewer', 'Guest')
        openreview_client.flush_members_cache('reviewer_guest_signature@mail.com')
                
        helpers.respond_invitation(selenium, request_page, guest_invitation_url, accept=False, client=reviewer_guest_client)

        edits = openreview_client.get_note_edits(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response', sort='tcdate:desc')
        assert len(edits) == 5
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        assert edits[0].signatures == ['~Reviewer_Guest1']
        assert edits[0].note.content['response']['value'] == 'No'      
        
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee').members == ['~ReviewerOne_ABCD1']
        assert set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members) == {'~ReviewerOne_ABCD1', '~ProgramChair_ABCD1', '~ReviewerTwo_ABCD1', 'reviewer@mail.com', '~Reviewer_Guest1', 'reviewer@yahoo.com'} 
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Declined').members == ['~Reviewer_Guest1']        

        edit = guest_client.post_note_edit_as_guest(token=guest_key, edit={
            'signatures': ['reviewer_guest_signature@mail.com'],
            'invitation': 'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response',
            'note': {
                'content': {
                    'response': { 'value': 'No'}
                }
            }
        })
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee').members == ['~ReviewerOne_ABCD1']
        assert set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members) == {'~ReviewerOne_ABCD1', '~ProgramChair_ABCD1', '~ReviewerTwo_ABCD1', 'reviewer@mail.com', '~Reviewer_Guest1', 'reviewer@yahoo.com'}
        assert openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Declined').members == ['~Reviewer_Guest1']

        reviewer_one_client = openreview.api.OpenReviewClient(username='reviewer_one@abcd.cc', password=helpers.strong_password)
        profile = reviewer_one_client.get_profile('~ReviewerOne_ABCD1')
        profile.content['names'].append({
            'fullname': 'ReviewerOne Alternate',
            'preferred': False
        })
        reviewer_one_client.post_profile(profile)

        edit = openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  'reviewer_three@abcd.cc, Reviewer ABCDThree\n~ReviewerThree_ABCD1\n~ReviewerOne_Alternate1' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to join the Program Committee' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        assert set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members) == {'~ReviewerOne_ABCD1', '~ProgramChair_ABCD1', '~ReviewerTwo_ABCD1', 'reviewer@mail.com', '~Reviewer_Guest1', 'reviewer@yahoo.com', '~ReviewerThree_ABCD1'}
        invitation_messages = openreview_client.get_messages(to='reviewer_three@abcd.cc', subject='[ABCD 2025] Invitation to join the Program Committee')
        reminder_messages = openreview_client.get_messages(to='reviewer_three@abcd.cc', subject='[Reminder][ABCD 2025] Invitation to join the Program Committee')
        assert len(invitation_messages) == 1
        assert len(reminder_messages) == 1
        assert reminder_messages[0]['content']['text'] == invitation_messages[0]['content']['text']
        assert reminder_messages[0]['content']['text'].startswith('Dear Reviewer Reviewer ABCDThree,')
        assert not openreview_client.get_messages(to='reviewer_one@abcd.cc', subject='[ABCD 2025] Invitation to join the Program Committee')

        edits = openreview_client.get_group_edits(group_id='ABCD.cc/2025/Conference/Program_Committee/Invited', sort='tcdate:desc')

        messages = openreview_client.get_messages(to='programchair@abcd.cc', subject = 'Recruitment request status for ABCD 2025 Program Committee Group')
        assert len(messages) == 5
        assert messages[-1]['content']['text'] == f'''The recruitment request process for the Program Committee Group has been completed.

Invited: 1
Already invited: 1
Already member: 1
Errors: 0

For more details, please check the following links:

- [recruitment request details](https://openreview.net/group/revisions?id=ABCD.cc/2025/Conference/Program_Committee&editId={edit['id']})
- [invited list](https://openreview.net/group/revisions?id=ABCD.cc/2025/Conference/Program_Committee/Invited&editId={edits[0].id})
- [all invited list](https://openreview.net/group/edit?id=ABCD.cc/2025/Conference/Program_Committee/Invited)'''

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(forum=venue.content['request_form_id']['value'], sort='tcdate:desc')
        assert notes[0].content['title']['value'] == 'Recruitment request status for ABCD 2025 Program Committee Group'
        status = notes[0].content['recruitment_request_status']['value']
        assert status['invited'] == 1
        assert status['already_invited'] == { 'ABCD.cc/2025/Conference/Program_Committee/Invited': ['~ReviewerThree_ABCD1'] }
        assert status['already_member'] == { 'ABCD.cc/2025/Conference/Program_Committee': ['~ReviewerOne_Alternate1'] }

        recruitment_request_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request')
        openreview_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Edit',
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                post_processes=[{ **recruitment_request_invitation.post_processes[0], 'delay': 30000 }]
            )
        )

        recruitment_request_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request')
        assert recruitment_request_invitation.post_processes[0]['delay'] == 30000
        assert recruitment_request_invitation.signatures == ['ABCD.cc/2025/Conference']

        helpers.create_user('reviewer_five@abcd.cc', 'ReviewerFive', 'ABCD')

        edit = openreview_client.post_group_edit(
                invitation='ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Request',
                content={
                    'invitee_details': { 'value':  '~ReviewerFive_ABCD1\nreviewer_six@abcd.cc, Reviewer ABCDSix' },
                    'invite_message_subject_template': { 'value': '[ABCD 2025] Invitation to review for ABCD 2025' },
                    'invite_message_body_template': { 'value': 'Dear Reviewer {{fullname}},\n\nWe are pleased to invite you to serve as a reviewer for the ABCD 2025 Conference.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nABCD 2025 Program Chairs' },
                },
                group=openreview.api.Group()
            )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        assert {'~ReviewerFive_ABCD1', 'reviewer_six@abcd.cc'} <= set(openreview_client.get_group('ABCD.cc/2025/Conference/Program_Committee/Invited').members)
        assert len(openreview_client.get_messages(to='reviewer_five@abcd.cc', subject='[ABCD 2025] Invitation to review for ABCD 2025')) == 1

        openreview_client.moderate_profile('~ReviewerFive_ABCD1', 'block')

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        assert not openreview_client.get_messages(to='reviewer_five@abcd.cc', subject='[Reminder][ABCD 2025] Invitation to review for ABCD 2025')
        invitation_messages = openreview_client.get_messages(to='reviewer_six@abcd.cc', subject='[ABCD 2025] Invitation to review for ABCD 2025')
        reminder_messages = openreview_client.get_messages(to='reviewer_six@abcd.cc', subject='[Reminder][ABCD 2025] Invitation to review for ABCD 2025')
        assert len(reminder_messages) == 1
        assert reminder_messages[0]['content']['text'] == invitation_messages[0]['content']['text']
        assert reminder_messages[0]['content']['text'].startswith('Dear Reviewer Reviewer ABCDSix,')

    def test_post_submissions(self, openreview_client, test_client, helpers):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        domains = ['umass.edu', 'amazon.com', 'fb.com', 'cs.umass.edu', 'google.com', 'mit.edu', 'deepmind.com', 'co.ux', 'apple.com', 'nvidia.com']
        for domain in domains:
            helpers.create_user(f'andrea@{domain}', 'Andrea', f'{domain.split(".")[0].capitalize()}')

        for i in range(1,11):

            andrea_domain = domains[i % 10]
            domain_name = andrea_domain.split('.')[0].capitalize()
            note = openreview.api.Note(
                license = 'CC BY-NC-SA 4.0',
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
                                'fullname': f'Andrea {domain_name}',
                                'username': f'~Andrea_{domain_name}1',
                                'institutions': [{ 'domain': andrea_domain, 'country': 'US', 'name': andrea_domain }]
                            }
                        ]
                    },
                    'subject_area': { 'value': '3D from multi-view and sensors' },
                    'pdf': {'value': helpers.upload_file(test_client, 'ABCD.cc/2025/Conference/-/Submission', 'pdf') },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' },
                    'sensitive_notes': { 'value': 'Confidential committee note for paper ' + str(i) },
                    'TLDR': { 'value': 'This is a TLDR for paper ' + str(i) }
                }
            )

            if i == 5:
                note.content['authors']['value'].append({
                    'fullname': 'ReviewerOne ABCD',
                    'username': '~ReviewerOne_ABCD1',
                    'institutions': [{ 'domain': 'abcd.cc', 'country': 'US', 'name': 'abcd.cc' }]
                })

            test_client.post_note_edit(invitation='ABCD.cc/2025/Conference/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=note)

        helpers.await_queue_edit(openreview_client, invitation='ABCD.cc/2025/Conference/-/Submission', count=10)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[-1].readers == ['ABCD.cc/2025/Conference', '~SomeFirstName_User1', '~Andrea_Umass1']
        # authors, pdf, email_sharing and data_release have readers added by default
        assert all('readers' in submissions[-1].content[field] for field in ['pdf', 'authors', 'email_sharing', 'data_release'])
        assert not any('readers' in submissions[-1].content[field] for field in ['title', 'abstract', 'TLDR', 'venue', 'venueid', 'subject_area', 'sensitive_notes'])
        assert submissions[-1].content['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission10/Authors',
        ]
        assert submissions[0].content['sensitive_notes']['value'] == 'Confidential committee note for paper 1'

        messages = openreview_client.get_messages(to='test@mail.com', subject='ABCD 2025 has received your submission titled Paper title .*')
        assert messages and len(messages) == 10
        messages = openreview_client.get_messages(to='test@mail.com', subject='ABCD 2025 has received your submission titled Paper title 1')
        assert messages[0]['content']['text'] == f'Your submission to ABCD 2025 has been posted.\n\nSubmission Number: 1\n\nTitle: Paper title 1 \n\nAbstract: This is an abstract 1\n\nTo view your submission, click here: https://openreview.net/forum?id={submissions[0].id}\n\nIf you have any questions, please contact the Program Chairs at abcd2025.programchairs@gmail.com\n\nPlease note that responding to this email will direct your reply to abcd2025.programchairs@gmail.com.\n'

        messages = openreview_client.get_messages(to='programchair@abcd.cc', subject='ABCD 2025 has received a new submission titled Paper title .*')
        assert messages and len(messages) == 10

        submission_field_readers_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding/Restrict_Field_Visibility')
        assert submission_field_readers_inv

        pc_client=openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        # expire submission deadline
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now - datetime.timedelta(days=1))
        new_duedate = openreview.tools.datetime_millis(now - datetime.timedelta(minutes=31))

        edit = pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Submission/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Message-0-1', count=3)     

        # assert submission deadline and expdate get updated
        submission_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission')
        assert submission_inv and submission_inv.cdate == new_cdate
        assert submission_inv.duedate == new_duedate
        assert submission_inv.expdate == new_duedate + 1800000

        # process does not update other invitations because their current cdate > new expdate
        post_submission_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding')
        assert post_submission_inv and post_submission_inv.cdate > submission_inv.expdate

        withdrawal_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Withdrawal')
        assert withdrawal_inv and withdrawal_inv.cdate > submission_inv.expdate

        desk_rejection_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Desk_Rejection')
        assert desk_rejection_inv and desk_rejection_inv.cdate > submission_inv.expdate

        submission_group_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group')
        assert submission_group_inv and submission_group_inv.cdate > submission_inv.expdate

        submission_message_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Submission_Message')
        assert submission_message_inv and submission_message_inv.cdate == submission_inv.expdate
        assert submission_message_inv.edit['invitation']['cdate'] == submission_inv.expdate

        # manually update cdate of post submission invitations
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Submission_Change_Before_Bidding-0-1', count=3)

        edit = pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Withdrawal/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=31)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Withdrawal-0-1', count=3)

        edit = pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Desk_Rejection/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=31)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Desk_Rejection-0-1', count=3)

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/Program_Committee/-/Submission_Group-0-1', count=3)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Program_Committee', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['authors']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert 'authorids' not in submissions[0].content
        assert 'readers' in submissions[0].content['pdf']
        assert submissions[0].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'
        assert submissions[0].content['venue']['value'] == 'ABCD 2025 Conference Submission'

        submission_groups = openreview_client.get_all_groups(prefix='ABCD.cc/2025/Conference/Submission')
        reviewer_groups = [group for group in submission_groups if group.id.endswith('/Program_Committee')]
        assert len(reviewer_groups) == 10

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        # data release is hidden since submission time
        assert submissions[0].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']

        withdrawal_invitations = openreview_client.get_all_invitations(invitation='ABCD.cc/2025/Conference/-/Withdrawal')
        assert len(withdrawal_invitations) == 10

        desk_rejection_invitations = openreview_client.get_all_invitations(invitation='ABCD.cc/2025/Conference/-/Desk_Rejection')
        assert len(desk_rejection_invitations) == 10

        submission_message_invitations = openreview_client.get_all_invitations(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Submission_Message')
        assert len(submission_message_invitations) == 10

        ## test message all authors
        pc_client.post_message(
            invitation='ABCD.cc/2025/Conference/-/Message',
            recipients=['ABCD.cc/2025/Conference/Authors'], 
            subject='Test message to all authors', 
            message='Test message to all authors')
        
        messages = openreview_client.get_messages(subject='Test message to all authors')
        assert len(messages) == 12

        pc_client.post_message(
            invitation='ABCD.cc/2025/Conference/Authors/-/Message',
            recipients=['ABCD.cc/2025/Conference/Submission1/Authors'], 
            subject='Test message to submission 1 authors', 
            message='Test message to submission 1 authors')
        
        messages = openreview_client.get_messages(subject='Test message to submission 1 authors')
        assert len(messages) == 2        

    def test_edit_submission_updates_author_group(self, openreview_client, test_client, helpers):
        '''Test that editing an existing edit to add a new author updates the author group'''
        
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        
        # Get the first submission
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        submission = submissions[0]
        
        # Check initial author group members
        author_group = openreview_client.get_group(f'ABCD.cc/2025/Conference/Submission{submission.number}/Authors')
        initial_members = set(author_group.members)
        assert '~SomeFirstName_User1' in initial_members
        assert '~Andrea_Amazon1' in initial_members
        
        # Create a new user to add as co-author
        helpers.create_user('newauthor@example.com', 'NewAuthor', 'Example')
        
        # Get the existing edit for this submission with the Submission invitation
        edits = openreview_client.get_note_edits(note_id=submission.id, invitation='ABCD.cc/2025/Conference/-/Submission', sort='tcdate:desc')
        assert len(edits) > 0
        existing_edit = edits[0]
        
        # Modify the edit to add the new author
        existing_edit.note.content['authors']['value'] = list(submission.content['authors']['value']) + [
            {
                'fullname': 'NewAuthor Example',
                'username': '~NewAuthor_Example1',
                'institutions': [{ 'domain': 'example.com', 'country': 'US', 'name': 'example.com' }]
            }
        ]
        
        # Set readers and writers to None so the API populates them automatically with the new author
        existing_edit.readers = None
        existing_edit.writers = None
        existing_edit.note.readers = None
        existing_edit.note.writers = None
        
        # Post the modified edit using openreview_client (super user) since the invitation is expired
        updated_edit = openreview_client.post_edit(existing_edit)
        
        # Wait for the edit to be processed
        helpers.await_queue_edit(openreview_client, edit_id=updated_edit['id'], count=2)
        
        # Verify the author group has been updated with the new author
        author_group = openreview_client.get_group(f'ABCD.cc/2025/Conference/Submission{submission.number}/Authors')
        updated_members = set(author_group.members)
        
        # The new author should be in the group
        assert '~NewAuthor_Example1' in updated_members
        assert '~SomeFirstName_User1' in updated_members
        assert '~Andrea_Amazon1' in updated_members
        assert len(updated_members) == 3

    def test_reviewer_bidding(self, openreview_client, helpers, request_page, selenium):

        pc_client=openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        bid_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid')
        assert bid_invitation
        assert bid_invitation.edit['label']['param']['enum'] == ['Very High', 'High', 'Neutral', 'Low', 'Very Low']
        assert bid_invitation.minReplies == 50

        #open bidding
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=5))

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Bid/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )

        # change bidding options
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Bid/Settings',
            content={
                'bid_count': { 'value': 25 },
                'labels': { 'value': ['High', 'Low', 'Conflict'] }
            }
        )

        bid_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid')
        assert bid_invitation
        assert bid_invitation.duedate == new_duedate
        assert bid_invitation.expdate == new_duedate
        assert bid_invitation.edit['label']['param']['enum'] == ['High', 'Low', 'Conflict']
        assert bid_invitation.minReplies == 25

        # openreview_client.add_members_to_group('ABCD.cc/2025/Conference/Program_Committee', ['reviewer_one@abcd.cc'])

        reviewer_client = OpenReviewClient(username='reviewer_one@abcd.cc', password=helpers.strong_password)

        submissions = reviewer_client.get_all_notes(content={'venueid': 'ABCD.cc/2025/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid')
        assert invitation.edit['tail']['param']['options']['group'] == 'ABCD.cc/2025/Conference/Program_Committee'

        # Check that reviewers bid console loads
        request_page(selenium, f'http://localhost:3030/invitation?id={invitation.id}', reviewer_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        assert 'Program Committee Bidding Console' in header.text

    def test_reviewers_setup_matching(self, openreview_client, helpers):

        openreview_client.add_members_to_group('ABCD.cc/2025/Conference/Program_Committee', ['reviewer_two@abcd.cc', 'reviewer_three@abcd.cc', 'reviewer_noprofile@iccv.cc'])

        conflicts_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Conflict')
        assert conflicts_invitation
        assert 'conflict_policy' not in conflicts_invitation.content
        assert 'conflict_n_years' not in conflicts_invitation.content
        domain_content = openreview_client.get_group('ABCD.cc/2025/Conference').content
        assert 'reviewers_conflict_policy' not in domain_content
        assert 'reviewers_conflict_n_years' not in domain_content
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Conflict/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Conflict/Policy')

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        # trigger conflicts date process with no score model
        openreview_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
            invitation=openreview.api.Invitation(
                id='ABCD.cc/2025/Conference/Program_Committee/-/Conflict',
                cdate=now
            )
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ABCD.cc/2025/Conference/Program_Committee/-/Conflict-0-1', count=3)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ABCD.cc/2025/Conference/Program_Committee/-/Conflict-0-1')
        assert any('Conflicts were not computed: no conflict policy was selected.' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        # add conflict policy (this will already run since cdate is now in the past)
        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Conflict/Policy',
            content={
                'conflict_policy': { 'value': 'NeurIPS' },
                'conflict_n_years': { 'value': 3 }
            }
        )
        helpers.await_queue_edit(openreview_client, invitation=f'ABCD.cc/2025/Conference/Program_Committee/-/Conflict/Policy')
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/Program_Committee/-/Conflict-0-1', count=4)

        conflicts_inv = pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Conflict')
        assert conflicts_inv
        assert conflicts_inv.content['conflict_policy']['value'] == 'NeurIPS'
        assert conflicts_inv.content['conflict_n_years']['value'] == 3
        domain_content = openreview_client.get_group('ABCD.cc/2025/Conference').content
        assert domain_content['reviewers_conflict_policy']['value'] == 'NeurIPS'
        assert domain_content['reviewers_conflict_n_years']['value'] == 3

        conflicts = pc_client.get_edges_count(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Conflict')
        assert conflicts == 12

        scores_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score')
        assert scores_invitation
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score/Model')

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        # trigger affinity scores date process with no score model
        openreview_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
            invitation=openreview.api.Invitation(
                id='ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score',
                cdate=now
            )
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score-0-1', count=3)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score-0-1')
        assert any('Affinity scores were not computed: no affinity score model was selected.' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

    def test_reviewers_deployment(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Bid')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Conflict')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Assignment')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Assignment/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Proposed_Assignment')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Aggregate_Score')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Custom_Max_Papers')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Custom_User_Demands')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Assignment_Configuration')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment/Dates')
        assert openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment/Match')

        #submit Assignment_Configuration
        config_note = openreview_client.post_note_edit(
            invitation='ABCD.cc/2025/Conference/Program_Committee/-/Assignment_Configuration',
            readers=['ABCD.cc/2025/Conference'],
            writers=['ABCD.cc/2025/Conference'],
            signatures=['ABCD.cc/2025/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'rev-matching-1'},
                    'user_demand': { 'value': '2'},
                    'max_papers': { 'value': '10'},
                    'min_papers': { 'value': '5'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'ABCD.cc/2025/Conference/-/Submission&content.venueid=ABCD.cc/2025/Conference/Submission'},
                    'match_group': { 'value': 'ABCD.cc/2025/Conference/Program_Committee'},
                    'scores_specification': {
                        'value': {
                            'ABCD.cc/2025/Conference/Program_Committee/-/Affinity_Score': {
                                'weight': 1,
                                'default': 0
                            },
                            'ABCD.cc/2025/Conference/Program_Committee/-/Bid': {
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
                    'aggregate_score_invitation': { 'value': 'ABCD.cc/2025/Conference/Program_Committee/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'ABCD.cc/2025/Conference/Program_Committee/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'ABCD.cc/2025/Conference/Program_Committee/-/Assignment_Configuration')

        match_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment/Match')
        assert match_invitation.edit['content']['match_name']['value']['param']['enum'] == ['rev-matching-1']

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        # trigger deployment date process without selecting match name
        openreview_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )

        helpers.await_queue_edit(openreview_client,  edit_id=f'ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment-0-1', count=3)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment-0-1')
        assert any('Assignments were not deployed: no match name was selected.' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        # no failure emails were sent to the PCs for the conflicts, affinity scores or deployment failures
        messages = openreview_client.get_messages(to='programchair@abcd.cc', subject = 'Comment posted to your request for service: The ABCD Conference')
        assert len(messages) == 3

        # deploy with missing match name error email is not sent to support
        messages = openreview_client.get_messages(to='support@openreview.net', subject = 'Comment posted to a request for service: The ABCD Conference')
        assert len(messages) == 1

        # try to deploy initialized configuration and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'The matching configuration with title "rev-matching-1" does not have status "Complete".'):
            pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment/Match',
                content = {
                    'match_name': { 'value': 'rev-matching-1' }
                }
            )

        # post proposed assignments to test deployment process
        submissions = pc_client.get_all_notes(content={'venueid': 'ABCD.cc/2025/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        for reviewer in ['~ReviewerOne_ABCD1', '~ReviewerTwo_ABCD1']:
            openreview_client.post_edge(openreview.api.Edge(
                    invitation = 'ABCD.cc/2025/Conference/Program_Committee/-/Proposed_Assignment',
                    head = submissions[0].id,
                    tail = reviewer,
                    signatures = ['ABCD.cc/2025/Conference/Program_Chairs'],
                    weight = 1,
                    label = 'rev-matching-1'
                ))

        for reviewer in ['~ReviewerTwo_ABCD1', '~ReviewerThree_ABCD1']:
            openreview_client.post_edge(openreview.api.Edge(
                    invitation = 'ABCD.cc/2025/Conference/Program_Committee/-/Proposed_Assignment',
                    head = submissions[1].id,
                    tail = reviewer,
                    signatures = ['ABCD.cc/2025/Conference/Program_Chairs'],
                    weight = 1,
                    label = 'rev-matching-1'
                ))

        for reviewer in ['~ReviewerOne_ABCD1', '~ReviewerThree_ABCD1']:
            openreview_client.post_edge(openreview.api.Edge(
                    invitation = 'ABCD.cc/2025/Conference/Program_Committee/-/Proposed_Assignment',
                    head = submissions[2].id,
                    tail = reviewer,
                    signatures = ['ABCD.cc/2025/Conference/Program_Chairs'],
                    weight = 1,
                    label = 'rev-matching-1'
                ))

        assert len(openreview_client.get_grouped_edges(
            invitation='ABCD.cc/2025/Conference/Program_Committee/-/Proposed_Assignment',
            groupby='id'
        )) == 6

        assert len(openreview_client.get_grouped_edges(
            invitation='ABCD.cc/2025/Conference/Program_Committee/-/Assignment',
            groupby='id'
        )) == 0

        #change status of configuration to complete
        openreview_client.post_note_edit(
            invitation='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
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
            invitations='ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment/Match',
            content = {
                'match_name': { 'value': 'rev-matching-1' }
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'ABCD.cc/2025/Conference/-/Program_Committee_Assignment_Deployment-0-1', count=4)
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing-0-1', count=2)

        grouped_edges = openreview_client.get_grouped_edges(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Assignment', groupby='id')
        assert len(grouped_edges) == 6

        for edges in grouped_edges:
            for edge in edges['values']:
                regex = 'ABCD.cc/2025/Conference/Submission.*[0-9]/Authors'
                assert re.match(regex, edge['nonreaders'][0])

        reviewers_one_group = openreview_client.get_group('ABCD.cc/2025/Conference/Submission1/Program_Committee')
        assert '~ReviewerOne_ABCD1' in reviewers_one_group.members
        assert '~ReviewerTwo_ABCD1' in reviewers_one_group.members

        config_note = openreview_client.get_note(config_note['note']['id'])
        assert config_note.content['status']['value'] == 'Deployed'

        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject = '[ABCD 2025] Invitation to serve as expert Reviewer')
        assert len(messages) == 1

        invitation_url = re.search('https://.*\n', messages[0]['content']['text']).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
        guest_key = invitation_url.split('&key=')[1]

        ## Try to decline an invitation
        guest_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001')
        with pytest.raises(openreview.OpenReviewException, match=r'You have already been assigned to a paper. Please contact the paper area chair or program chairs to be unassigned.'):
            edit = guest_client.post_note_edit_as_guest(token=guest_key, edit={
                'signatures': ['reviewer_one@abcd.cc'],
                'invitation': 'ABCD.cc/2025/Conference/Program_Committee/-/Recruitment_Response',
                'note': {
                    'content': {
                        'response': { 'value': 'No'}
                    }
                }
            })
            helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

    def test_review_stage(self, openreview_client, helpers):

        # manually mark a submission as rejected, make sure it is ignored by Submission_Change_Before_Reviewing
        submission = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', number=10)[0]
        openreview_client.post_note_edit(
            invitation='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
            note=openreview.api.Note(
                id=submission.id,
                content={
                    'venueid': { 'value': 'ABCD.cc/2025/Conference/Rejected_Submission' },
                    'venue': { 'value': 'Submitted to ABCD 2025' }
                }
            )
        )
        
        now = datetime.datetime.now()
        # manually trigger Submission_Chage_Before_Reviewing
        openreview_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
            invitation=openreview.api.Invitation(
                id='ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing',
                cdate=openreview.tools.datetime_millis(now),
                signatures=['ABCD.cc/2025/Conference']
            )
        )
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing-0-1', count=3)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Program_Committee', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['authors']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert 'authorids' not in submissions[0].content
        assert not 'readers' in submissions[0].content['pdf']
        assert submissions[0].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']

        # submission #10 still has previous readers
        assert submissions[-1].readers == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Program_Committee', 'ABCD.cc/2025/Conference/Submission10/Authors']
        assert submissions[-1].content['pdf']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission10/Authors']

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review/Form_Fields')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review/Notifications')

        review_content = {
            'review': {
                'order': 1,
                'description': 'Please provide an evaluation of the quality, clarity, originality and significance of this work, including a list of its pros and cons (max 200000 characters). Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq',
                'value': {
                    'param': {
                        'type': 'string',
                        'maxLength': 200000,
                        'markdown': True,
                        'input': 'textarea'
                    }
                }
            },
            'review_rating': {
                'order': 2,
                'value': {
                'param': {
                    'type': 'integer',
                    'enum': [
                        {'value': 1, 'description': '1: strong reject'},
                        {'value': 2, 'description': '2: reject, not good enough'},
                        {'value': 3, 'description': '3: exactly at acceptance threshold'},
                        {'value': 4, 'description': '4: accept, good paper'},
                        {'value': 5, 'description': '5: strong accept, should be highlighted at the conference'}
                    ],
                    'input': 'radio'
                }
                },
                'description': 'Please provide an \'overall score\' for this submission.'
            },
            'review_confidence': {
                'order': 3,
                'value': {
                    'param': {
                        'type': 'integer',
                        'enum': [
                            { 'value': 5, 'description': '5: The reviewer is absolutely certain that the evaluation is correct and very familiar with the relevant literature' },
                            { 'value': 4, 'description': '4: The reviewer is confident but not absolutely certain that the evaluation is correct' },
                            { 'value': 3, 'description': '3: The reviewer is fairly confident that the evaluation is correct' },
                            { 'value': 2, 'description': '2: The reviewer is willing to defend the evaluation, but it is quite likely that the reviewer did not understand central parts of the paper' },
                            { 'value': 1, 'description': '1: The reviewer\'s evaluation is an educated guess' }
                        ],
                        'input': 'radio'
                    }
                }
            },
            'first_time_reviewer': {
                'description': 'Is this your first time reviewing for ABCD?',
                'order': 4,
                'value': {
                    'param': {
                        'type': 'string',
                        'enum': [
                            'Yes',
                            'No'
                        ],
                        'input': 'checkbox'
                    }
                },
                'readers': [
                    'ABCD.cc/2025/Conference/Program_Chairs',
                    '${5/signatures}'
                ]
            },
            'title': {
                'delete': True
            },
            'rating': {
                'delete': True
            },
            'confidence': {
                'delete': True
            }
        }

        # edit review stage fields
        with pytest.raises(openreview.OpenReviewException, match=r'"rating" does not exist in the review form fields'):
            pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Official_Review/Form_Fields',
                content = {
                    'content': {
                        'value': review_content
                    },
                    'rating_field_name': {
                        'value': 'rating'
                    },
                    'confidence_field_name': {
                        'value': 'review_confidence'
                    }
                }
            )

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review/Form_Fields',
            content = {
                'content': {
                    'value': review_content
                },
                'rating_field_name': {
                    'value': 'review_rating'
                },
                'confidence_field_name': {
                    'value': 'review_confidence'
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review-0-1', count=2)
        helpers.await_queue_edit(openreview_client, invitation=f'ABCD.cc/2025/Conference/-/Official_Review/Form_Fields')

        review_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review')
        assert 'title' not in review_inv.edit['invitation']['edit']['note']['content']
        assert 'rating' not in review_inv.edit['invitation']['edit']['note']['content']
        assert 'confidence' not in review_inv.edit['invitation']['edit']['note']['content']
        assert 'review' in review_inv.edit['invitation']['edit']['note']['content']
        assert 'review_rating' in review_inv.edit['invitation']['edit']['note']['content'] and review_inv.edit['invitation']['edit']['note']['content']['review_rating']['value']['param']['enum'][0] == {'value': 1, 'description': '1: strong reject'}
        assert 'review_confidence' in review_inv.edit['invitation']['edit']['note']['content']
        assert 'first_time_reviewer' in review_inv.edit['invitation']['edit']['note']['content']
        assert review_inv.content['users_to_notify']['value'] == ['program_chairs', 'submission_reviewers']

        group = openreview_client.get_group('ABCD.cc/2025/Conference')
        assert 'review_rating' in group.content and group.content['review_rating']['value'] == 'review_rating'
        assert 'review_confidence' in group.content and group.content['review_confidence']['value'] == 'review_confidence'

        review_email = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Fields_to_Include')
        assert review_email.edit['content']['fields']['value']['param']['enum'] == ['review', 'review_rating', 'review_confidence', 'first_time_reviewer']

        ## edit Official Review readers to include Reviewers/Submitted
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review/Readers',
            content = {
                'readers': {
                    'value':  [
                        'ABCD.cc/2025/Conference/Program_Chairs',
                        'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee/Submitted'
                    ]
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review-0-1', count=3)

        review_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review')
        assert review_inv.edit['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee/Submitted'
        ]

        # do not send emails to PCs for new reviews
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review/Notifications',
            content = {
                'users_to_notify': {
                    'value': [
                        'submission_reviewers'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review-0-1', count=4)

        review_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review')
        assert review_inv.content['users_to_notify']['value'] == ['submission_reviewers']

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review-0-1', count=5)

        invitations = openreview_client.get_invitations(invitation='ABCD.cc/2025/Conference/-/Official_Review')
        assert len(invitations) == 10

        invitation  = openreview_client.get_invitation('ABCD.cc/2025/Conference/Submission1/-/Official_Review')
        assert invitation and invitation.edit['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission1/Program_Committee/Submitted'
        ]

        reviewer_client=openreview.api.OpenReviewClient(username='reviewer_one@abcd.cc', password=helpers.strong_password)

        anon_groups = reviewer_client.get_groups(prefix='ABCD.cc/2025/Conference/Submission1/Program_Committee_', signatory='~ReviewerOne_ABCD1')
        anon_group_id = anon_groups[0].id

        review_edit = reviewer_client.post_note_edit(
            invitation='ABCD.cc/2025/Conference/Submission1/-/Official_Review',
            signatures=[anon_group_id],
            note=openreview.api.Note(
                content={
                    'review': { 'value': 'This is a good paper' },
                    'review_rating': { 'value': 5 },
                    'review_confidence': { 'value': 3 },
                    'first_time_reviewer': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject='[ABCD 2025] Your official review has been received on your assigned Paper number: 1, Paper title: "Paper title 1"')
        assert len(messages) == 1

        reviews = openreview_client.get_notes(parent_invitations='ABCD.cc/2025/Conference/-/Official_Review')
        assert len(reviews) == 1

        #post another review
        reviewer_client=openreview.api.OpenReviewClient(username='reviewer_two@abcd.cc', password=helpers.strong_password)

        anon_groups = reviewer_client.get_groups(prefix='ABCD.cc/2025/Conference/Submission1/Program_Committee_', signatory='~ReviewerTwo_ABCD1')
        anon_group_id = anon_groups[0].id

        review_edit = reviewer_client.post_note_edit(
            invitation='ABCD.cc/2025/Conference/Submission1/-/Official_Review',
            signatures=[anon_group_id],
            note=openreview.api.Note(
                content={
                    'review': { 'value': 'This is a poor paper' },
                    'review_rating': { 'value': 1 },
                    'review_confidence': { 'value': 1 },
                    'first_time_reviewer': { 'value': 'No' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        messages = openreview_client.get_messages(to='reviewer_two@abcd.cc', subject='[ABCD 2025] Your official review has been received on your assigned Paper number: 1, Paper title: "Paper title 1"')
        assert len(messages) == 1
        messages = openreview_client.get_messages(to='reviewer_one@abcd.cc', subject='[ABCD 2025] Official Review posted to your assigned Paper number: 1, Paper title: "Paper title 1"')

    def test_comment_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Comment')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Comment/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Comment/Form_Fields')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Comment/Writers_and_Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Comment/Notifications')

        # edit comment stage fields
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Comment/Form_Fields',
            content = {
                'content': {
                    'value': {
                        'confidential_comment_to_PC': {
                            'order': 3,
                            'description': '(Optionally) Leave a private comment to the organizers of the venue. Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 200000,
                                    'markdown': True,
                                    'input': 'textarea',
                                    'optional': True
                                }
                            },
                            'readers': ['ABCD.cc/2025/Conference/Program_Chairs', '${5/signatures}']
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Comment-0-1', count=2)

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Comment/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Comment-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='ABCD.cc/2025/Conference/-/Official_Comment')
        # these get created only for all papers since we added source now
        assert len(invitations) == 10
        inv = openreview_client.get_invitation('ABCD.cc/2025/Conference/Submission1/-/Official_Comment')

        assert inv
        assert 'confidential_comment_to_PC' in inv.edit['note']['content'] and 'readers' in inv.edit['note']['content']['confidential_comment_to_PC']

        ## edit Confidential_Comment participants and readers, remove authors as participants
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Comment/Writers_and_Readers',
            content = {
                'writers': {
                    'value':  [
                        'ABCD.cc/2025/Conference/Program_Chairs',
                        'ABCD.cc/2025/Conference/Submission${3/content/noteNumber/value}/Program_Committee'
                    ]
                },
                'readers': {
                    'value':  [
                        {'value': 'ABCD.cc/2025/Conference/Program_Chairs', 'optional': False},
                        {'value': 'ABCD.cc/2025/Conference/Submission${8/content/noteNumber/value}/Program_Committee', 'optional': True},
                        {'value': 'ABCD.cc/2025/Conference/Submission${8/content/noteNumber/value}/Authors', 'optional': True},
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Comment-0-1', count=4)

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/Submission1/-/Official_Comment')

        assert invitation.invitees == ['ABCD.cc/2025/Conference/Program_Chairs', 'ABCD.cc/2025/Conference/Submission1/Program_Committee']
        assert invitation.edit['note']['readers']['param']['items'] == [
          {
            'value': 'ABCD.cc/2025/Conference/Program_Chairs',
            'optional': False
          },
          {
            'value': 'ABCD.cc/2025/Conference/Submission1/Program_Committee',
            'optional': True
          },
          {
            'value': 'ABCD.cc/2025/Conference/Submission1/Authors',
            'optional': True
          }
        ]

    def test_review_release_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review_Release')
        assert not invitation.expdate
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review_Release/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Official_Review_Release/Readers')

        # assert reviews are visible only to PCs and reviewers submitted
        reviews = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Official_Review', sort='number:asc')
        assert len(reviews) == 2
        assert reviews[0].readers == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission1/Program_Committee/Submitted'
        ]
        assert reviews[0].nonreaders == ['ABCD.cc/2025/Conference/Submission1/Authors']

        review_release_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review_Release')
        assert review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # edit review readers
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review_Release/Readers',
            content = {
                'readers': {
                    'value':  [
                        'ABCD.cc/2025/Conference/Program_Chairs',
                        'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee/Submitted',
                        'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
                    ]
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review_Release-0-1', count=2)

        review_release_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review_Release')
        assert review_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee/Submitted',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # release reviews
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review_Release-0-1', count=3)
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review-0-1', count=6)

        review_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review')
        assert review_inv.edit['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee/Submitted',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        assert review_inv.edit['invitation']['edit']['note']['nonreaders'] == []

        # assert reviews are visible to PCs, assigned reviewers submitted and paper authors
        reviews = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Official_Review', sort='number:asc')
        assert len(reviews) == 2
        assert reviews[0].readers == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission1/Program_Committee/Submitted',
            'ABCD.cc/2025/Conference/Submission1/Authors'
        ]
        assert reviews[0].nonreaders == []
        reviewer_client=openreview.api.OpenReviewClient(username='reviewer_one@abcd.cc', password=helpers.strong_password)

        anon_groups = reviewer_client.get_groups(prefix='ABCD.cc/2025/Conference/Submission1/Program_Committee_', signatory='~ReviewerOne_ABCD1')
        anon_group_id = anon_groups[0].id

        assert reviews[0].content['first_time_reviewer']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            anon_group_id
        ]

        # Release a review field to the note readers by deleting its field-level readers through
        # the content schema, using the escaped delete literal { const: { delete: True } }. The
        # invitation stores it verbatim and the field readers are removed from the existing review
        # notes (regression: the propagation used to store the dict keys, e.g. ['const']).
        review_content = review_inv.edit['invitation']['edit']['note']['content']
        review_content['first_time_reviewer']['readers'] = { 'const': { 'delete': True } }
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Official_Review/Form_Fields',
            content={
                'content': { 'value': review_content },
                'rating_field_name': { 'value': 'review_rating' },
                'confidence_field_name': { 'value': 'review_confidence' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Official_Review-0-1', count=7)
        helpers.await_queue_edit(openreview_client, invitation='ABCD.cc/2025/Conference/-/Official_Review/Form_Fields')

        review_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Official_Review')
        assert review_inv.edit['invitation']['edit']['note']['content']['first_time_reviewer']['readers'] == { 'const': { 'delete': True } }

        reviews = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Official_Review', sort='number:asc')
        assert 'readers' not in reviews[0].content['first_time_reviewer']

    def test_email_reviews(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reviews_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content
        assert 'accept_message' not in invitation.content
        assert 'reject_message' not in invitation.content
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Fields_to_Include')
        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Templates')
        assert 'email_subject' in invitation.edit['content'] and 'email_content' in invitation.edit['content']
        assert 'accept_email_content' not in invitation.edit['content'] and 'reject_email_content' not in invitation.edit['content']

        # trigger notification date process with no fields to include
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reviews_Notification-0-1', count=2)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ABCD.cc/2025/Conference/-/Author_Reviews_Notification-0-1')
        assert any('Review emails were not sent: no review fields were selected.' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['review', 'review_rating', 'review_confidence'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reviews_Notification-0-1', count=3)

        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The reviews for your submission #1, titled \"Paper title 1\" are now available')
        assert messages and len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,

This is to inform you that the reviews for your submission #1, "Paper title 1", to ABCD 2025 are now available.

**review**: This is a good paper
**review_rating**: 5
**review_confidence**: 3

**review**: This is a poor paper
**review_rating**: 1
**review_confidence**: 1


To view this paper, please go to https://openreview.net/forum?id={submissions[0].id}

Please note that responding to this email will direct your reply to abcd2025.programchairs@gmail.com.
'''
        assert messages[0]['content']['replyTo'] == 'abcd2025.programchairs@gmail.com'

    def test_retrigger_reviews_notification_with_same_subject(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        # paper #1 already received a reviews notification earlier
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The reviews for your submission #1, titled \"Paper title 1\" are now available')
        assert messages and len(messages) == 1

        # retrigger the reviews notification
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reviews_Notification-0-1', count=4)

        # emails should not be sent again since the subject matches the subject of the email sent earlier
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The reviews for your submission #1, titled \"Paper title 1\" are now available')
        assert messages and len(messages) == 1

        # only messages sent with this invitation are returned when filtering by invitation
        messages = openreview_client.get_all_messages(invitation='ABCD.cc/2025/Conference/-/Author_Reviews_Notification')
        subjects = [message['content']['subject'] for message in messages]
        assert '[ABCD 2025] The reviews for your submission #1, titled \"Paper title 1\" are now available' in subjects
        assert all(subject.startswith('[ABCD 2025] The reviews for your submission #') for subject in subjects)

    def test_retrigger_reviews_notification_new_subject(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        # change the reviews email subject
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reviews_Notification/Templates',
            content={
                'email_subject': { 'value': '[ABCD 2025] Updated reviews for your submission #{submission_number}, titled "{submission_title}"' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nThis is to inform you that the reviews for your submission #{submission_number}, "{submission_title}", to ABCD 2025 have been updated.\n\n{formatted_reviews}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}' },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reviews_Notification-0-1', count=5)

        # the email now gets sent since the subject no longer matches a previously sent email
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] Updated reviews for your submission #1, titled \"Paper title 1\"')
        assert messages and len(messages) == 1
        assert 'have been updated' in messages[0]['content']['text']
        assert '**review**: This is a good paper' in messages[0]['content']['text']

        # the email sent earlier with the previous subject is not sent again
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The reviews for your submission #1, titled \"Paper title 1\" are now available')
        assert messages and len(messages) == 1

    def test_rebuttal_stage(self, openreview_client, test_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Rebuttal')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Rebuttal/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Rebuttal/Form_Fields')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Rebuttal/Readers')
        # assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Rebuttal/Notifications')

        # edit rebuttal stage fields
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Rebuttal/Form_Fields',
            content = {
                'content': {
                    'value': {
                        'rebuttal': {
                            'order': 1,
                            'description': 'Rebuttals can include Markdown formatting and LaTeX forumulas, for more information see https://openreview.net/faq, max length: 6000',
                            'value': {
                            'param': {
                                'type': 'string',
                                'maxLength': 6000,
                                'markdown': True,
                                'input': 'textarea'
                            }
                            }
                        },
                        'pdf': {
                            'order': 2,
                            'description': 'Optional: Upload a PDF file that ends with .pdf (should be one page and contain only Figures and Tables)',
                            'value': {
                            'param': {
                                'type': 'file',
                                'maxSize': 50,
                                'extensions': [
                                'pdf'
                                ],
                                'optional': True
                            }
                            }
                        }
                    }
                }
            }
        )

        rebuttal_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Author_Rebuttal')
        assert 'rebuttal' in rebuttal_inv.edit['invitation']['edit']['note']['content']
        assert 'pdf' in rebuttal_inv.edit['invitation']['edit']['note']['content']

        ## edit readers to include only authors
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Rebuttal/Readers',
            content = {
                'readers': {
                    'value':  [
                        'ABCD.cc/2025/Conference/Program_Chairs',
                        'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
                    ]
                }
            }
        )

        review_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Author_Rebuttal')
        assert review_inv.edit['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # create child invitations
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Rebuttal/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Rebuttal-0-1', count=3)

        invitations = openreview_client.get_invitations(invitation='ABCD.cc/2025/Conference/-/Author_Rebuttal')
        assert len(invitations) == 9

        invitation  = openreview_client.get_invitation('ABCD.cc/2025/Conference/Submission1/-/Author_Rebuttal')
        assert invitation and invitation.edit['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission1/Authors'
        ]

        author_client = openreview.api.OpenReviewClient(token=test_client.token)

        rebuttal_edit = author_client.post_note_edit(
            invitation='ABCD.cc/2025/Conference/Submission1/-/Author_Rebuttal',
            signatures=['ABCD.cc/2025/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'rebuttal': { 'value': 'This is an author rebuttal' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=rebuttal_edit['id'])

    def test_rebuttal_custom_stage(self, openreview_client, helpers):

        # Rebuild the venue from its domain group, as PCs and support do for workflow venues. get_venue
        # does not reconstruct the review, meta-review or rebuttal stage objects, so a custom stage that
        # replies to rebuttals must name the rebuttal invitation instead of relying on venue stage state.
        venue = openreview.venue.helpers.get_venue(openreview_client, 'ABCD.cc/2025/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        venue.custom_stage = openreview.stages.CustomStage(
            name='Rebuttal_Acknowledgement',
            reply_to='Author_Rebuttal',
            source=openreview.stages.CustomStage.Source.ALL_SUBMISSIONS,
            start_date=now,
            due_date=now + datetime.timedelta(days=3),
            invitees=[openreview.stages.CustomStage.Participants.REVIEWERS_SUBMITTED],
            readers=[openreview.stages.CustomStage.Participants.PROGRAM_CHAIRS, openreview.stages.CustomStage.Participants.REVIEWERS_SUBMITTED, openreview.stages.CustomStage.Participants.AUTHORS],
            content={
                'acknowledgement': {
                    'order': 1,
                    'description': 'I acknowledge I read the rebuttal.',
                    'value': {
                        'param': {
                            'type': 'boolean',
                            'enum': [{ 'value': True, 'description': 'Yes, I acknowledge I read the rebuttal.' }],
                            'input': 'checkbox'
                        }
                    }
                }
            }
        )
        venue.create_custom_stage()

        # The super invitation sources its child invitations from the Author_Rebuttal replies
        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Rebuttal_Acknowledgement')
        assert invitation.content['source']['value']['reply_to'] == 'Author_Rebuttal'

        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Rebuttal_Acknowledgement-0-1', count=1)

        # One child invitation per posted rebuttal: test_rebuttal_stage posted a single rebuttal on Submission1
        rebuttals = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Author_Rebuttal')
        assert len(rebuttals) == 1

        invitations = openreview_client.get_invitations(invitation='ABCD.cc/2025/Conference/-/Rebuttal_Acknowledgement')
        assert len(invitations) == 1

        child_invitation = openreview_client.get_invitation(f'ABCD.cc/2025/Conference/Submission1/Author_Rebuttal{rebuttals[0].number}/-/Rebuttal_Acknowledgement')
        assert child_invitation.edit['note']['replyto'] == rebuttals[0].id
        assert child_invitation.edit['note']['forum'] == rebuttals[0].forum

    def test_decision_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        invitation =  pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision')
        assert invitation
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision/Decision_Options')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Upload')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Upload/Decision_CSV')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Article_Endorsement')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Article_Endorsement').get_content_value('workflow_stage_name') == 'public_release'
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Count')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum')

        # the statistics invitations are grouped under the 'statistics' timeline stage
        for statistics_invitation_name in ['Review_Count', 'Review_Assignment_Count', 'Review_Days_Late_Sum']:
            statistics_invitation = pc_client.get_invitation(f'ABCD.cc/2025/Conference/Program_Committee/-/{statistics_invitation_name}')
            assert statistics_invitation.get_content_value('workflow_stage_name') == 'statistics - Program_Committee'

        assert 'accept_decision_options' in invitation.content and invitation.content['accept_decision_options']['value'] == ['Accept']

        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Decision-0-1', count=2)

        with pytest.raises(openreview.OpenReviewException, match=r'can only contain letters, numbers, spaces, underscores and parentheses'):
            edit = pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Decision/Decision_Options',
                content={
                    'decision_options': { 'value': ['Accept: Poster', 'Revision Needed', 'Reject'] },
                    'accept_decision_options': { 'value': ['Accept: Poster'] }
                }
            )

        # edit decision options
        with pytest.raises(openreview.OpenReviewException, match=r'accept_decision_options value/1 must be equal to one of the allowed values: Accept, Revision Needed, Reject'):
            edit = pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Decision/Decision_Options',
                content={
                    'decision_options': { 'value': ['Accept', 'Revision Needed', 'Reject'] },
                    'accept_decision_options': { 'value': ['Accept', 'Accept (Oral)'] }
                }
            )

        edit = pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision/Decision_Options',
            content={
                'decision_options': { 'value': ['Accept', 'Poster', 'Revision Needed', 'Reject'] },
                'accept_decision_options': { 'value': ['Accept', 'Poster'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Decision-0-1', count=3)

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Decision')
        assert 'accept_decision_options' in invitation.content and invitation.content['accept_decision_options']['value'] == ['Accept', 'Poster']

        venue_group = openreview_client.get_group('ABCD.cc/2025/Conference')
        assert 'accept_decision_options' in venue_group.content and venue_group.content['accept_decision_options']['value'] == ['Accept', 'Poster']

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification')
        assert invitation and not invitation.ddate

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification')
        assert invitation and not invitation.ddate

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Poster_Decision_Notification')
        assert invitation and not invitation.ddate

        invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Revision_Needed_Decision_Notification')
        assert invitation and not invitation.ddate

        now = datetime.datetime.now()
        now = openreview.tools.datetime_millis(now)

        # trigger decision upload date process with no CSV file
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision_Upload/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client,  edit_id=f'ABCD.cc/2025/Conference/-/Decision_Upload-0-1', count=3)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ABCD.cc/2025/Conference/-/Decision_Upload-0-1')
        assert any('Decisions were not posted: no decision CSV was uploaded.' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        decisions = ['Accept', 'Poster', 'Revision Needed', 'Reject']
        comment = {
            'Accept': 'Congratulations on your acceptance.',
            'Revision Needed': 'Your paper must be revised.',
            'Poster': 'Your paper has been accepted as a poster.',
            'Reject': 'We regret to inform you...'
        }

        with open(os.path.join(os.path.dirname(__file__), 'data/ABCD_decisions.csv'), 'w') as file_handle:
            writer = csv.writer(file_handle)
            writer.writerow([submissions[0].number, 'Accept', comment['Accept']])
            writer.writerow([submissions[1].number, 'Revision Needed', comment['Revision Needed']])
            writer.writerow([submissions[2].number, 'Reject', comment['Reject']])
            writer.writerow([submissions[3].number, 'Poster', comment['Poster']])
            for submission in submissions[4:-1]:
                decision = random.choice(decisions)
                writer.writerow([submission.number, decision, comment[decision]])

        url = pc_client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/ABCD_decisions.csv'),
                                         'ABCD.cc/2025/Conference/-/Decision_Upload/Decision_CSV', 'decision_CSV')

        now = datetime.datetime.now()

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision_Upload/Decision_CSV',
            content={
                'decision_CSV': { 'value': url }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Decision_Upload-0-1', count=4)

        helpers.await_queue_edit(openreview_client, invitation='ABCD.cc/2025/Conference/Submission1/-/Decision')

        decision_note = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Decision')[0]
        assert decision_note and decision_note.content['decision']['value'] == 'Accept'
        assert decision_note.readers == ['ABCD.cc/2025/Conference/Program_Chairs']

        endorsement_tags = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/-/Article_Endorsement')
        assert len(endorsement_tags) == 0

        decision_note = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission10/-/Decision')
        assert not decision_note

    def test_decision_release_stage(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Release')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Release/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Release/Readers')

        # assert reviews are visible only to PCs
        decision = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Decision', sort='number:asc')
        assert len(decision) == 1
        assert decision[0].readers == [
            'ABCD.cc/2025/Conference/Program_Chairs'
        ]
        assert decision[0].nonreaders == ['ABCD.cc/2025/Conference/Submission1/Authors']

        assert not openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission10/-/Decision', sort='number:asc')

        decision_release_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Decision_Release')
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Program_Committee',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['nonreaders'] == []

        # edit decision readers
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision_Release/Readers',
            content = {
                'readers': {
                    'value':  [
                        'ABCD.cc/2025/Conference/Program_Chairs',
                        'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
                    ]
                }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Decision_Release-0-1', count=2)

        decision_release_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Decision_Release')
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]
        assert decision_release_inv.edit['invitation']['edit']['invitation']['edit']['note']['nonreaders'] == []

        # decision release can not be postponed past the camera-ready activation date
        camera_ready_cdate = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Camera_Ready_Revision').cdate
        with pytest.raises(openreview.OpenReviewException, match=r'Decision Release activation date must be before the Camera Ready Revision activation date'):
            pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Decision_Release/Dates',
                content={
                    'activation_date': { 'value': camera_ready_cdate }
                }
            )

        # decision release can not be disabled while camera-ready is enabled
        with pytest.raises(openreview.OpenReviewException, match=r'Camera Ready Revision must be disabled before disabling Decision Release'):
            pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Edit',
                signatures=['ABCD.cc/2025/Conference'],
                invitation=openreview.api.Invitation(
                    id='ABCD.cc/2025/Conference/-/Decision_Release/Dates',
                    signatures=['ABCD.cc/2025/Conference'],
                    ddate=openreview.tools.datetime_millis(datetime.datetime.now())
                )
            )
        assert not openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Release/Dates').ddate

        # release decisions
        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Decision_Release-0-1', count=3)
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Decision-0-1', count=4)

        decision_inv = openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Decision')
        assert decision_inv.edit['invitation']['edit']['note']['readers'] == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission${5/content/noteNumber/value}/Authors'
        ]

        # assert decisions are visible to PCs and paper authors
        decisions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/Submission1/-/Decision', sort='number:asc')
        assert len(decisions) == 1
        assert decisions[0].readers == [
            'ABCD.cc/2025/Conference/Program_Chairs',
            'ABCD.cc/2025/Conference/Submission1/Authors'
        ]
        assert decisions[0].nonreaders == []

        author_accepted_group = openreview_client.get_group('ABCD.cc/2025/Conference/Authors/Accepted')
        assert 'ABCD.cc/2025/Conference/Submission1/Authors' in author_accepted_group.members

        ## test message all authors
        pc_client.post_message(
            invitation='ABCD.cc/2025/Conference/Authors/Accepted/-/Message',
            recipients=['ABCD.cc/2025/Conference/Submission1/Authors'], 
            subject='Test message to all accepted authors', 
            message='Test message to all accepted authors')
        
        messages = openreview_client.get_messages(subject='Test message to all accepted authors')
        assert len(messages) == 3

    def test_email_decisions(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content and invitation.content['message']['value'] == '''Hi {{{{fullname}}}},

We are delighted to inform you that your submission has been accepted. Congratulations!

{formatted_decision}
To view this paper, please go to https://openreview.net/forum?id={submission_forum}

Best,
ABCD 2025 Program Chairs'''

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Poster_Decision_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content and invitation.content['message']['value'] == '''Hi {{{{fullname}}}},

We are delighted to inform you that your submission has been accepted. Congratulations!

{formatted_decision}
To view this paper, please go to https://openreview.net/forum?id={submission_forum}

Best,
ABCD 2025 Program Chairs'''

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content and invitation.content['message']['value'] == '''Hi {{{{fullname}}}},

We regret to inform you that your submission was not accepted. We encourage you to consider the feedback provided and submit to future venues.

{formatted_decision}
To view this paper, please go to https://openreview.net/forum?id={submission_forum}

Best,
ABCD 2025 Program Chairs'''

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Revision_Needed_Decision_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content and invitation.content['message']['value'] == '''Hi {{{{fullname}}}},

We regret to inform you that your submission was not accepted. We encourage you to consider the feedback provided and submit to future venues.

{formatted_decision}
To view this paper, please go to https://openreview.net/forum?id={submission_forum}

Best,
ABCD 2025 Program Chairs'''

        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Poster_Decision_Notification/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Revision_Needed_Decision_Notification/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Fields_to_Include')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification/Fields_to_Include')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Poster_Decision_Notification/Fields_to_Include')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Revision_Needed_Decision_Notification/Fields_to_Include')
        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Templates')
        assert invitation
        assert all(key in invitation.edit['content'] for key in ['email_subject', 'email_content'])
        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification/Templates')
        assert invitation
        assert all(key in invitation.edit['content'] for key in ['email_subject', 'email_content'])
        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Poster_Decision_Notification/Templates')
        assert invitation
        assert all(key in invitation.edit['content'] for key in ['email_subject', 'email_content'])
        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Revision_Needed_Decision_Notification/Templates')
        assert invitation
        assert all(key in invitation.edit['content'] for key in ['email_subject', 'email_content'])

        # change accept and reject email templates
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Templates',
            content={
                'email_subject': { 'value': '[ABCD 2025] The decision for your submission #{submission_number}, titled "{submission_title}" is now available' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nWe are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted. Congratulations!\n\n{formatted_decision}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}\n\nBest,\nABCD 2025 Program Chairs' },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification/Templates',
            content={
                'email_subject': { 'value': '[ABCD 2025] The decision for your submission #{submission_number}, titled "{submission_title}" is now available' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nWe are sorry to inform you that, after consideration by reviewers, your submission has not been accepted.\n\n{formatted_decision}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}\n\nBest,\nABCD 2025 Program Chairs' }

            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification-0-1', count=2)

        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        # trigger notification date process with no fields to include
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification-0-1', count=3)

        # assert the failure was printed to the process log instead of posted to the request form
        logs = openreview_client.get_process_logs(id='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification-0-1')
        assert any('Accept decision emails were not sent: no decision fields were selected.' in '\n'.join(log.get('log', [])) for log in logs)

        venue = openreview_client.get_group('ABCD.cc/2025/Conference')
        notes = openreview_client.get_notes(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Status', forum=venue.content['request_form_id']['value'], sort='number:asc')
        assert len(notes) == 0

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision', 'comment'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification-0-1', count=4)

        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #1, titled \"Paper title 1\" is now available')
        assert messages and len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,

We are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted. Congratulations!

**decision**: Accept
**comment**: Congratulations on your acceptance.

To view this paper, please go to https://openreview.net/forum?id={submissions[0].id}

Best,
ABCD 2025 Program Chairs

Please note that responding to this email will direct your reply to abcd2025.programchairs@gmail.com.
'''

        # rejected papers and papers with no decision should not receive an email if the decision notification is sent to accepted papers only
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #3, titled \"Paper title 3\" is now available')
        assert not messages

        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #10, titled \"Paper title 10\" is now available')
        assert not messages

        # for rejected papers, do not include the comment field in the email notification
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification/Fields_to_Include',
            content={
                'fields': { 'value': ['decision'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification-0-1', count=3)

        # send emails 
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        # trigger notification date process with no fields to include
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification-0-1', count=4)

        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #3, titled \"Paper title 3\" is now available')
        assert messages and len(messages) == 1
        assert messages[0]['content']['text'] == f'''Hi SomeFirstName User,

We are sorry to inform you that, after consideration by reviewers, your submission has not been accepted.

**decision**: Reject

To view this paper, please go to https://openreview.net/forum?id={submissions[2].id}

Best,
ABCD 2025 Program Chairs

Please note that responding to this email will direct your reply to abcd2025.programchairs@gmail.com.
'''

        # papers with no decisions should not receive an email
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #10, titled \"Paper title 10\" is now available')
        assert not messages

    def test_retrigger_accept_decision_notification_with_same_subject(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        # accepted paper #1 already received an accept decision notification earlier
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #1, titled \"Paper title 1\" is now available')
        assert messages and len(messages) == 1

        # retrigger the accept decision notification
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Dates',
            content={
                'activation_date': { 'value': new_cdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification-0-1', count=5)

        # emails should not be sent again since the subject matches the subject of the email sent earlier
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] The decision for your submission #1, titled \"Paper title 1\" is now available')
        assert messages and len(messages) == 1

    def test_retrigger_accept_decision_notification_new_subject(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        # change the accept email subject
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification/Templates',
            content={
                'email_subject': { 'value': '[ABCD 2025] Update on your submission #{submission_number}, titled "{submission_title}"' },
                'email_content': { 'value': 'Hi {{{{fullname}}}},\n\nWe are happy to inform you that, based on the evaluation of the reviewers, your submission has been accepted. Congratulations!\n\n{formatted_decision}\nTo view this paper, please go to https://openreview.net/forum?id={submission_forum}\n\nBest,\nABCD 2025 Program Chairs' },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Author_Accept_Decision_Notification-0-1', count=6)

        # the email now gets sent since the subject no longer matches a previously sent email
        messages = openreview_client.get_messages(to='test@mail.com', subject='[ABCD 2025] Update on your submission #1, titled \"Paper title 1\"')
        assert messages and len(messages) == 1

    def test_camera_ready_revisions(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc', details='directReplies')

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Camera_Ready_Revision')
        assert invitation and invitation.content['source']['value'] == {
            'venueid': [
                'ABCD.cc/2025/Conference',
                'ABCD.cc/2025/Conference/Submission',
                'ABCD.cc/2025/Conference/Rejected_Submission'
            ],
            'with_decision_accept': True
        }
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Camera_Ready_Revision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Camera_Ready_Revision/Form_Fields')

        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        # camera-ready can not open before decisions are released
        decision_release_cdate = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Decision_Release').cdate
        with pytest.raises(openreview.OpenReviewException, match=r'Camera Ready Revision activation date must be after the Decision Release activation date'):
            pc_client.post_invitation_edit(
                invitations='ABCD.cc/2025/Conference/-/Camera_Ready_Revision/Dates',
                content={
                    'activation_date': { 'value': decision_release_cdate - 60000 },
                    'due_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3))},
                    'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3)) }
                }
            )

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Camera_Ready_Revision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'due_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3))},
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=3)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Camera_Ready_Revision-0-1', count=2)

        decisions = [openreview.Note.from_json(reply) for note in submissions for reply in note.details['directReplies'] if '/-/Decision' in reply['invitations'][0]]
        accept_decisions = [note for note in decisions if 'Accept' in note.content['decision']['value'] or 'Poster' in note.content['decision']['value']]

        invitations = openreview_client.get_invitations(invitation='ABCD.cc/2025/Conference/-/Camera_Ready_Revision')
        assert len(invitations) == len(accept_decisions)

    def test_release_submissions(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission1/Program_Committee',
            'ABCD.cc/2025/Conference/Submission1/Authors'
        ]
        assert not submissions[0].pdate
        assert submissions[0].content['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'
        assert submissions[0].content['venue']['value'] == 'ABCD 2025 Conference Submission'
        assert '_bibtex' not in submissions[0].content
        assert 'readers' not in submissions[0].content['pdf']
        assert 'readers' not in submissions[0].content['subject_area']
        assert 'readers' not in submissions[0].content['sensitive_notes']

        inv = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')
        assert inv and inv.content
        assert 'reveal_author_identities' not in inv.content
        assert 'authors' in inv.edit['note']['content']
        assert 'authorids' not in inv.edit['note']['content']
        assert inv.content['decision_option']['value'] == 'Accept'
        assert inv.content['source']['value'] == {
            'venueid': ['ABCD.cc/2025/Conference/Submission', 'ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Rejected_Submission'],
            'decision_options': ['Accept']
        }
        assert inv.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference'
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Form_Fields')
        assert openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Which_Submissions') is None
        assert inv.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }
        assert inv.edit['note']['content']['pdf']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['content']['*']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['pdate'] == inv.cdate

        inv = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision')
        assert inv and inv.content
        assert 'reveal_author_identities' not in inv.content
        assert 'authors' in inv.edit['note']['content']
        assert 'authorids' not in inv.edit['note']['content']
        assert inv.content['decision_option']['value'] == 'Poster'
        assert inv.content['workflow_stage_name']['value'] == 'public_release'
        assert inv.content['source']['value'] == {
            'venueid': ['ABCD.cc/2025/Conference/Submission', 'ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Rejected_Submission'],
            'decision_options': ['Poster']
        }
        assert inv.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference'
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Form_Fields')
        assert openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Which_Submissions') is None
        assert inv.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }
        assert inv.edit['note']['content']['pdf']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['content']['*']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['pdate'] == inv.cdate

        inv = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert inv and inv.content
        assert 'reveal_author_identities' not in inv.content
        assert 'authors' in inv.edit['note']['content']
        assert 'authorids' not in inv.edit['note']['content']
        assert inv.content['decision_option']['value'] == 'Reject'
        assert inv.content['source']['value'] == {
            'venueid': ['ABCD.cc/2025/Conference/Submission', 'ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Rejected_Submission'],
            'decision_options': ['Reject']
        }
        assert inv.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Form_Fields')
        assert openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Which_Submissions') is None
        assert 'pdate' not in inv.edit['note']
        assert inv.edit['note']['content']['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['content']['pdf']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['content']['*']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]

        inv = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Revision_Needed_Submission_Change_After_Decision')
        assert inv and inv.content
        assert 'reveal_author_identities' not in inv.content
        assert 'authors' in inv.edit['note']['content']
        assert 'authorids' not in inv.edit['note']['content']
        assert inv.content['decision_option']['value'] == 'Revision Needed'
        assert inv.content['workflow_stage_name']['value'] == 'decision'
        assert inv.content['source']['value'] == {
            'venueid': ['ABCD.cc/2025/Conference/Submission', 'ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Rejected_Submission'],
            'decision_options': ['Revision Needed']
        }
        assert inv.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Revision_Needed_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Revision_Needed_Submission_Change_After_Decision/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Revision_Needed_Submission_Change_After_Decision/Form_Fields')
        assert openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Revision_Needed_Submission_Change_After_Decision/Which_Submissions') is None
        assert 'pdate' not in inv.edit['note']
        assert inv.edit['note']['content']['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['content']['pdf']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert inv.edit['note']['content']['*']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]

        # select the submission readers
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Readers',
            content={
                'readers': {
                    'value': ['everyone']
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision-0-1', count=2)

        # by default, author names are released for accepted submissions
        release_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')
        assert release_invitation.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }

        # trigger the accepted submission release
        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)
        new_pdate = openreview.tools.datetime_millis(now + datetime.timedelta(days=1))
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': new_cdate },
                'publication_date': { 'value': new_pdate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision-0-1', count=3)
        inv = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')
        assert inv.edit['note']['pdate'] == new_pdate

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        assert submissions[0].readers == ['everyone']
        assert submissions[0].pdate
        assert submissions[0].pdate == new_pdate
        assert submissions[0].odate
        assert 'readers' not in submissions[0].content['authors']

        # once released to the public, every field except title, abstract and author names (paperhash)
        # must remain restricted to non-public readers
        public_fields = {'title', 'abstract', 'authors', 'paperhash', 'venue', 'venueid', '_bibtex'}
        for field, field_content in submissions[0].content.items():
            if field in public_fields:
                assert 'readers' not in field_content, f'"{field}" should be public'
                continue
            assert 'readers' in field_content and 'everyone' not in field_content['readers'], f'"{field}" is visible to the public'
        assert submissions[0].content['venueid']['value'] == 'ABCD.cc/2025/Conference'
        assert submissions[0].content['venue']['value'] == 'ABCD 2025'
        year = datetime.datetime.now().year
        assert submissions[0].content['_bibtex']['value'] == '''@inproceedings{
user'''+str(year)+'''paper,
title={Paper title 1},
author={SomeFirstName User and Andrea Amazon and NewAuthor Example},
booktitle={The ABCD Conference},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''+submissions[0].id+'''}
}'''
        assert submissions[0].content['pdf']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['subject_area']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['sensitive_notes']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['email_sharing']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']

        # poster and rejected submissions haven't been updated
        assert submissions[1].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'
        assert submissions[2].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'
        assert submissions[3].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'

        # release accepted submissions to the public
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Readers',
            content={
                'readers': {
                    'value': ['everyone']
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=2)

        # release authors names of rejected submissions to the public (along with title and abstract)
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'authors': {
                            'readers': { 'const': { 'delete': True } }
                        }
                    }
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=3)

        release_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert release_invitation.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }

        # trigger the rejected submission release
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=4)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        assert submissions[2].readers == ['everyone']
        assert not submissions[2].pdate
        assert submissions[2].odate
        assert not 'readers' in submissions[2].content['authors']
        assert not 'readers' in submissions[2].content['paperhash']
        public_fields = {'title', 'abstract', 'authors', 'paperhash', 'venue', 'venueid', '_bibtex'}
        for field, field_content in submissions[2].content.items():
            if field in public_fields:
                assert 'readers' not in field_content, f'"{field}" should be public'
                continue
            assert 'readers' in field_content and 'everyone' not in field_content['readers'], f'"{field}" is visible to the public'
        assert submissions[2].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert submissions[2].content['venue']['value'] == 'Submitted to ABCD 2025'
        assert submissions[2].content['_bibtex']['value'] == '''@misc{
user'''+str(year)+'''paper,
title={Paper title 3},
author={SomeFirstName User and Andrea Cs},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''+submissions[2].id+'''}
}'''
        assert submissions[2].content['pdf']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['subject_area']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['sensitive_notes']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['email_sharing']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']

        # re-run to hide rejected submissions and hide author names: once the activation date
        # has passed, every invitation edit re-runs the release with the updated schema
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Readers',
            content={
                'readers': {
                    'value': [
                        'ABCD.cc/2025/Conference',
                        'ABCD.cc/2025/Conference/Submission${{2/id}/number}/Program_Committee',
                        'ABCD.cc/2025/Conference/Submission${{2/id}/number}/Authors'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=5)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'authors': {
                            'readers': [
                                'ABCD.cc/2025/Conference',
                                'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
                            ]
                        }
                    }
                }
            }
        )

        release_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert release_invitation.edit['note']['content']['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]
        assert release_invitation.edit['note']['content']['*']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors'
        ]

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=6)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')

        assert submissions[2].readers == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission3/Program_Committee',
            'ABCD.cc/2025/Conference/Submission3/Authors'
        ]
        assert not submissions[2].pdate
        assert submissions[2].odate #submission already has an odate from previous release
        assert submissions[2].content['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission3/Authors'
        ]
        # paperhash readers matches authors readers
        assert submissions[2].content['paperhash']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission3/Authors'
        ]
        public_fields = {'title', 'abstract', 'venue', 'venueid', '_bibtex'}
        for field, field_content in submissions[2].content.items():
            if field in public_fields:
                assert 'readers' not in field_content, f'"{field}" should be public'
                continue
            assert 'readers' in field_content and 'everyone' not in field_content['readers'], f'"{field}" is visible to the public'
        assert submissions[2].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert submissions[2].content['venue']['value'] == 'Submitted to ABCD 2025'
        assert submissions[2].content['_bibtex']['value'] == '''@misc{
anonymous'''+str(year)+'''paper,
title={Paper title 3},
author={Anonymous},
year={'''+str(year)+'''},
url={https://openreview.net/forum?id='''+submissions[2].id+'''}
}'''
        assert submissions[2].content['pdf']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['subject_area']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['sensitive_notes']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['email_sharing']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']

        # submission #10 is ignored by Submission Release because it has no decision
        assert submissions[-1].readers == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Program_Committee',
            'ABCD.cc/2025/Conference/Submission10/Authors'
        ]
        assert not submissions[-1].pdate
        assert submissions[-1].content['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission10/Authors'
        ]
        assert '_bibtex' not in submissions[-1].content

        endorsement_tags = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/-/Article_Endorsement')
        assert endorsement_tags
        tag = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/-/Article_Endorsement', forum=submissions[0].id)
        assert tag and len(tag) == 1
        assert tag[0].label is None

        endorsement_tags = openreview_client.get_tags(parent_invitations='openreview.net/-/Article_Endorsement', stream=True)
        assert endorsement_tags

        # PDF is hidden by default upon release
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[0].content['pdf']['readers'] == [
            'ABCD.cc/2025/Conference',
            f'ABCD.cc/2025/Conference/Submission{submissions[0].number}/Authors'
        ]

        # Unhide PDF: use the escaped delete literal so the invitation stores { const: { delete: True } }
        # in the pdf readers schema and the release note edits delete the pdf readers from the notes
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'pdf': {
                            'readers': { 'const': { 'delete': True } }
                        }
                    }
                }
            }
        )

        release_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')
        assert release_invitation.edit['note']['content']['pdf']['readers'] == { 'const': { 'delete': True } }

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision-0-1', count=4)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert 'readers' not in submissions[0].content['pdf']
        assert submissions[0].content['subject_area']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['sensitive_notes']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['email_sharing']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']
        assert submissions[0].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission1/Authors']

        # Release the author identities of rejected submissions by deleting the authors
        # readers through the content schema. The note readers are unchanged: the fields become
        # visible to whoever can read the note, without knowing who the note readers are.
        assert submissions[2].content['authors']['readers'] == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission3/Authors'
        ]
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision/Form_Fields',
            content={
                'content': {
                    'value': {
                        'authors': {
                            'readers': { 'const': { 'delete': True } }
                        }
                    }
                }
            }
        )

        release_invitation = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert release_invitation.edit['note']['content']['authors']['readers'] == { 'const': { 'delete': True } }

        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision-0-1', count=7)

        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert submissions[2].readers == [
            'ABCD.cc/2025/Conference',
            'ABCD.cc/2025/Conference/Submission3/Program_Committee',
            'ABCD.cc/2025/Conference/Submission3/Authors'
        ]
        assert 'readers' not in submissions[2].content['authors']
        assert submissions[2].content['pdf']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['subject_area']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['sensitive_notes']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['email_sharing']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']
        assert submissions[2].content['data_release']['readers'] == ['ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Submission3/Authors']

        # poster and revision needed submissions haven't been updated
        assert submissions[1].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'
        assert submissions[3].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Submission'

        # re-run Submission_Change_Before_Reviewing after some submissions were accepted/rejected,
        # accepted venueid is a substring of the submission venueid, make sure they are ignored
        submission_change_inv = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing')
        assert submission_change_inv.content['source']['value']['venueid'] == ['ABCD.cc/2025/Conference/Submission']

        openreview_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Edit',
            signatures=['ABCD.cc/2025/Conference'],
            invitation=openreview.api.Invitation(
                id='ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()),
                signatures=['ABCD.cc/2025/Conference']
            )
        )
        helpers.await_queue_edit(openreview_client, 'ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing-0-1', count=4)

        domain = openreview_client.get_group('ABCD.cc/2025/Conference')
        submission_change_inv = openreview_client.get_invitation('ABCD.cc/2025/Conference/-/Submission_Change_Before_Reviewing')
        updated_submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc')
        assert updated_submissions[0].content['venueid']['value'] == 'ABCD.cc/2025/Conference'
        assert not openreview.tools.should_match_invitation_source(openreview_client, submission_change_inv, updated_submissions[0], domain=domain)
        assert updated_submissions[2].content['venueid']['value'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert not openreview.tools.should_match_invitation_source(openreview_client, submission_change_inv, updated_submissions[2], domain=domain)
        assert openreview.tools.should_match_invitation_source(openreview_client, submission_change_inv, updated_submissions[1], domain=domain)

        # accepted and rejected submissions were not modified
        assert updated_submissions[0].readers == ['everyone']
        assert updated_submissions[0].mdate == submissions[0].mdate
        assert updated_submissions[2].mdate == submissions[2].mdate

        # a source venueid stored as a string is normalized to a list, no substring matching
        submission_change_inv.content['source']['value']['venueid'] = 'ABCD.cc/2025/Conference/Submission'
        assert openreview.tools.get_invitation_source(submission_change_inv, domain)['venueid'] == ['ABCD.cc/2025/Conference/Submission']
        assert not openreview.tools.should_match_invitation_source(openreview_client, submission_change_inv, updated_submissions[0], domain=domain)

    def test_reviewer_stats_computation(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)
        submissions = openreview_client.get_notes(invitation='ABCD.cc/2025/Conference/-/Submission', sort='number:asc', details='directReplies')

        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Count')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Count/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum/Dates')

        now = datetime.datetime.now()
        new_cdate = openreview.tools.datetime_millis(now)

        ## Remove reviewer from reviewers group
        openreview_client.remove_members_from_group('ABCD.cc/2025/Conference/Program_Committee', ['~ReviewerThree_ABCD1'])

        ## Review Count stage
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Review_Count/Dates',
            content={
                'activation_date': { 'value': new_cdate },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/Program_Committee/-/Review_Count-0-1', count=2)

        tags = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Count')
        assert len(tags) == 2

        assert openreview_client.get_tags(profile='~ReviewerOne_ABCD1')[0].weight == 1
        assert openreview_client.get_tags(profile='~ReviewerTwo_ABCD1')[0].weight == 1
        assert len(openreview_client.get_tags(profile='~ReviewerThree_ABCD1')) == 0

        ## Review Assignment Count stage
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count/Dates',
            content={
                'activation_date': { 'value': new_cdate },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count-0-1', count=2)

        tags = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count')
        assert len(tags) == 3

        assert openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count', profile='~ReviewerOne_ABCD1')[0].weight == 2
        assert openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count', profile='~ReviewerTwo_ABCD1')[0].weight == 2
        assert openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Assignment_Count', profile='~ReviewerThree_ABCD1')[0].weight == 2     


        ## Review Days Late Sum stage
        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum/Dates',
            content={
                'activation_date': { 'value': new_cdate },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum-0-1', count=2)

        tags = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum')
        assert len(tags) == 3

        assert openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum', profile='~ReviewerOne_ABCD1')[0].weight == 0
        assert openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum', profile='~ReviewerTwo_ABCD1')[0].weight == 0
        assert openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/Program_Committee/-/Review_Days_Late_Sum', profile='~ReviewerThree_ABCD1')[0].weight == 0

        pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Program_Committee/Dates',
            content={
                'activation_date': { 'value': new_cdate },
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ABCD.cc/2025/Conference/-/Program_Committee-0-1', count=2)

        tags = openreview_client.get_tags(invitation='ABCD.cc/2025/Conference/-/Program_Committee')
        assert len(tags) == 2

    def test_rebucket_decision_option(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@abcd.cc', password=helpers.strong_password)

        venue_group = openreview_client.get_group('ABCD.cc/2025/Conference')
        assert venue_group.content['accept_decision_options']['value'] == ['Accept', 'Poster']

        # 'Reject' is currently a reject-bucket option: its release invitation targets the
        # rejected venue, and it has already fired (its activation date is in the past)
        reject_invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert reject_invitation.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert reject_invitation.edit['note']['content']['venue']['value']['param']['const'] == 'Submitted to ABCD 2025'
        previous_cdate = reject_invitation.cdate
        assert previous_cdate < openreview.tools.datetime_millis(datetime.datetime.now())

        # move 'Reject' into the accept bucket without changing the decision_options list itself:
        # this is a rebucket, not an addition or removal (also move 'Poster' to reject bucket)
        edit = pc_client.post_invitation_edit(
            invitations='ABCD.cc/2025/Conference/-/Decision/Decision_Options',
            content={
                'decision_options': { 'value': ['Accept', 'Poster', 'Revision Needed', 'Reject'] },
                'accept_decision_options': { 'value': ['Accept', 'Reject'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        helpers.await_queue_edit(openreview_client, invitation='openreview.net/Template/-/Author_Decision_Notification', count=8)

        venue_group = openreview_client.get_group('ABCD.cc/2025/Conference')
        assert venue_group.content['accept_decision_options']['value'] == ['Accept', 'Reject']

        # the same invitation is updated in place: its target venue reflects the new bucket,
        # activation date is reset
        reject_invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Reject_Submission_Change_After_Decision')
        assert reject_invitation.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference'
        assert reject_invitation.edit['note']['content']['venue']['value']['param']['const'] == openreview.tools.decision_to_venue('ABCD 2025', 'Reject', ['Accept', 'Poster', 'Reject'])
        assert 'readers' in reject_invitation.edit['note']['content']['pdf'] and reject_invitation.edit['note']['content']['pdf']['readers'] == [
          "ABCD.cc/2025/Conference",
          "ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors"
        ]

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Reject_Decision_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content and invitation.content['message']['value'] == '''Hi {{{{fullname}}}},

We are delighted to inform you that your submission has been accepted. Congratulations!

{formatted_decision}
To view this paper, please go to https://openreview.net/forum?id={submission_forum}

Best,
ABCD 2025 Program Chairs'''

        poster_invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision')
        assert poster_invitation and poster_invitation.content
        assert 'reveal_author_identities' not in poster_invitation.content
        assert 'authors' in poster_invitation.edit['note']['content']
        assert poster_invitation.edit['note']['content']['authors']['readers'] == [
            "ABCD.cc/2025/Conference",
            "ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors"
        ]
        assert poster_invitation.edit['note']['content']['pdf']['readers'] == [
            "ABCD.cc/2025/Conference",
            "ABCD.cc/2025/Conference/Submission${{4/id}/number}/Authors"
        ]
        assert 'authorids' not in poster_invitation.edit['note']['content']
        assert poster_invitation.content['decision_option']['value'] == 'Poster'
        assert poster_invitation.content['source']['value'] == {
            'venueid': ['ABCD.cc/2025/Conference/Submission', 'ABCD.cc/2025/Conference', 'ABCD.cc/2025/Conference/Rejected_Submission'],
            'decision_options': ['Poster']
        }
        assert poster_invitation.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference/Rejected_Submission'
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Dates')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Readers')
        assert pc_client.get_invitation('ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Form_Fields')
        assert openreview.tools.get_invitation(openreview_client, 'ABCD.cc/2025/Conference/-/Poster_Submission_Change_After_Decision/Which_Submissions') is None
        assert 'pdate' not in poster_invitation.edit['note']
        assert 'abstract' in poster_invitation.edit['note']['content'] and poster_invitation.edit['note']['content']['abstract']['readers'] == {
            'const': {
                'delete': True
            }
        }

        invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Author_Poster_Decision_Notification')
        assert invitation
        assert 'subject' in invitation.content
        assert 'message' in invitation.content and invitation.content['message']['value'] == '''Hi {{{{fullname}}}},

We regret to inform you that your submission was not accepted. We encourage you to consider the feedback provided and submit to future venues.

{formatted_decision}
To view this paper, please go to https://openreview.net/forum?id={submission_forum}

Best,
ABCD 2025 Program Chairs'''

        # decision options that weren't rebucketed are untouched
        accept_invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Accept_Submission_Change_After_Decision')
        assert accept_invitation.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference'
        assert accept_invitation.edit['note']['content']['pdf']['readers'] == { 'const': { 'delete': True } }

        revision_needed_invitation = pc_client.get_invitation('ABCD.cc/2025/Conference/-/Revision_Needed_Submission_Change_After_Decision')
        assert revision_needed_invitation.edit['note']['content']['venueid']['value']['param']['const'] == 'ABCD.cc/2025/Conference/Rejected_Submission'