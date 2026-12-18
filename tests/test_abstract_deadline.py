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

class TestAbstractDeadline():

    def test_setup(self, openreview_client, helpers):

        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'

        helpers.create_user('programchair@emas.cc', 'ProgramChair', 'EMAS')
        helpers.create_user('author_one@emas.cc', 'AuthorOne', 'EMAS')
        pc_client=openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=2)
        full_submission_due_date = due_date + datetime.timedelta(days=4)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_EMAS1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': '14th International Workshop on Engineering Multi-Agent Systems' },
                    'abbreviated_venue_name': { 'value': 'EMAS 2026' },
                    'venue_website_url': { 'value': 'https://emas.cc/Conferences/2026' },
                    'location': { 'value': 'Paphos, Cyprus' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_EMAS1'] },
                    'contact_email': { 'value': 'emas2026.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=1)) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'full_submission_deadline': { 'value': openreview.tools.datetime_millis(full_submission_due_date) },
                    'expected_submissions': { 'value': 20 },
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
                    'venue_id': { 'value': 'ifaamas.org/AAMAS/2026/Workshop/EMAS' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Bidding-0-1', count=1)

        group = openreview.tools.get_group(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Program_Chairs')
        assert group.members == ['~ProgramChair_EMAS1']
        assert group.domain == 'ifaamas.org/AAMAS/2026/Workshop/EMAS'

        domain_group = openreview_client.get_group('ifaamas.org/AAMAS/2026/Workshop/EMAS')
        assert 'full_submission_invitation_id' in domain_group.content and domain_group.content['full_submission_invitation_id']['value'] == 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission'

        submission_inv = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission')
        assert submission_inv and submission_inv.cdate == openreview.tools.datetime_millis(now - datetime.timedelta(days=1))
        assert submission_inv.duedate == openreview.tools.datetime_millis(due_date)
        assert submission_inv.expdate == submission_inv.duedate + (30*60*1000)
        submission_deadline_inv = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Dates')
        assert submission_deadline_inv and submission_inv.id in submission_deadline_inv.edit['invitation']['id']
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Form_Fields')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Notifications')

        full_submission_inv = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')
        assert full_submission_inv and full_submission_inv.edit['invitation']['cdate'] == submission_inv.expdate
        assert full_submission_inv.edit['invitation']['duedate'] == openreview.tools.datetime_millis(full_submission_due_date)
        assert full_submission_inv.edit['invitation']['expdate'] == full_submission_inv.edit['invitation']['duedate'] + (30*60*1000)

        deletion_invitation = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion')
        assert deletion_invitation and deletion_invitation.edit['invitation']['cdate'] == submission_inv.expdate
        assert not 'duedate' in deletion_invitation.edit['invitation']
        assert deletion_invitation.edit['invitation']['expdate'] == full_submission_inv.edit['invitation']['duedate'] + (30*60*1000)

        post_submission_inv = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Bidding')
        assert post_submission_inv and post_submission_inv.cdate == full_submission_inv.edit['invitation']['expdate']
        assert post_submission_inv.edit['note']['readers'] == [
            'ifaamas.org/AAMAS/2026/Workshop/EMAS',
            'ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers',
            'ifaamas.org/AAMAS/2026/Workshop/EMAS/Submission${{2/id}/number}/Authors'
        ]

        invitation = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group')
        assert invitation and invitation.edit['group']['deanonymizers'] == ['ifaamas.org/AAMAS/2026/Workshop/EMAS', 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Program_Chairs']
        assert invitation.cdate == full_submission_inv.edit['invitation']['expdate']
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group/Dates')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group/Deanonymizers')

        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Bidding')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Reviewing')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Official_Review')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Official_Review_Release')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Decision')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Decision_Release')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Camera_Ready_Revision')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawn_Submission')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdraw_Expiration')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal_Reversion')
        desk_rejection_inv = openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection')
        assert desk_rejection_inv.edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['expdate']
        # the 90-day desk rejection window counts from the full submission deadline, not the abstract deadline
        assert desk_rejection_inv.edit['invitation']['expdate'] == openreview.tools.datetime_millis(full_submission_due_date + datetime.timedelta(days=90))
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejected_Submission')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Reject_Expiration')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection_Reversion')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Bid')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Venue_Information')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Author_Reviews_Notification')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Author_Accept_Decision_Notification')
        assert openreview_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Author_Reject_Decision_Notification')

    def test_submission_full_submission_dates_validation(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission')
        full_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')

        # sanity check: the Full_Submission activation date currently matches the Submission expiration date exactly
        assert full_submission_inv.edit['invitation']['cdate'] == submission_inv.expdate

        # extending the Submission deadline so its expiration date moves past the Full_Submission
        # activation date should be rejected by edit_submission_dates_preprocess.py
        new_duedate = submission_inv.duedate + (24*60*60*1000)  # push due date forward by 1 day
        with pytest.raises(openreview.OpenReviewException, match=r'Submission expiration date must be less than or equal to the Full Submission activation date'):
            pc_client.post_invitation_edit(
                invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Dates',
                content={
                    'activation_date': { 'value': submission_inv.cdate },
                    'due_date': { 'value': new_duedate }
                }
            )

        # moving the Full_Submission activation date earlier than the current Submission expiration date
        # should be rejected by edit_full_submission_dates_preprocess.py
        earlier_cdate = submission_inv.expdate - (60*60*1000)  # 1 hour before the current expiration date
        with pytest.raises(openreview.OpenReviewException, match=r'Full Submission activation date must be later than or equal to the Submission deadline \+ grace period \(30 minutes\)'):
            pc_client.post_invitation_edit(
                invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission/Dates',
                content={
                    'activation_date': { 'value': earlier_cdate },
                    'due_date': { 'value': full_submission_inv.edit['invitation']['duedate'] },
                    'expiration_date': { 'value': full_submission_inv.edit['invitation']['expdate'] }
                }
            )

        # neither invitation should have been modified by the rejected edits
        assert pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission').duedate == submission_inv.duedate
        assert pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission').edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['cdate']

    def test_update_submission_deadline(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        # extend submission deadline
        now = datetime.datetime.now()
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))

        submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission')

        with pytest.raises(openreview.OpenReviewException, match=r'The field due_date value cannot be empty or missing'):
        # try to remove submission deadline, should not be allowed
            edit = pc_client.post_invitation_edit(
                invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Dates',
                content={
                    'activation_date': { 'value': submission_inv.cdate },
                    'due_date': { 'value': None }
                }
            )

        new_expdate = new_duedate + (30*60*1000)

        # extending the Submission deadline so its expiration date would move past the Full_Submission
        # activation date is rejected until the Full_Submission dates are moved forward first
        with pytest.raises(openreview.OpenReviewException, match=r'Submission expiration date must be less than or equal to the Full Submission activation date'):
            pc_client.post_invitation_edit(
                invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Dates',
                content={
                    'activation_date': { 'value': submission_inv.cdate },
                    'due_date': { 'value': new_duedate }
                }
            )

        # PCs now move the Full_Submission activation date forward explicitly, since it is no
        # longer kept in sync automatically with the Submission deadline
        full_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')
        edit = pc_client.post_invitation_edit(
            invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': new_expdate },
                'due_date': { 'value': full_submission_inv.edit['invitation']['duedate'] },
                'expiration_date': { 'value': full_submission_inv.edit['invitation']['expdate'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission-0-1', count=2)

        full_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')
        assert full_submission_inv.edit['invitation']['cdate'] == new_expdate

        # extend Submission duedate with Submission/Dates invitation, now that it no longer conflicts
        edit = pc_client.post_invitation_edit(
            invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Dates',
            content={
                'activation_date': { 'value': submission_inv.cdate },
                'due_date': { 'value': new_duedate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Message-0-1', count=2)

        # Full_Submission dates are no longer changed as a side effect of the Submission deadline edit
        full_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')
        assert full_submission_inv.edit['invitation']['cdate'] == new_expdate

        # assert other invitations were not changed
        withdrawal_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal')
        assert withdrawal_invitation.edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['expdate']

        desk_rejection_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection')
        assert desk_rejection_invitation.edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['expdate']

        submission_group_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group')
        assert submission_group_invitation.cdate == full_submission_inv.edit['invitation']['expdate']

        post_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Bidding')
        assert post_submission_inv.cdate == full_submission_inv.edit['invitation']['expdate']

        # Deletion cdate is no longer synced with the Submission deadline directly, but it does still
        # track the Full_Submission cdate, which we moved forward above
        deletion_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion')
        assert deletion_invitation.edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['cdate']
        assert deletion_invitation.edit['invitation']['expdate'] == full_submission_inv.edit['invitation']['duedate'] + (30*60*1000)

        submission_message_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Message')
        assert submission_message_inv and submission_message_inv.cdate == new_duedate + (30*60*1000)
        assert submission_message_inv.edit['invitation']['cdate'] == new_duedate + (30*60*1000)

    def test_update_full_submission_deadline(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        # extend full submission deadline
        now = datetime.datetime.now()
        new_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=6))
        new_expdate = new_duedate + (30*60*1000)

        full_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')

        edit = pc_client.post_invitation_edit(
            invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': full_submission_inv.edit['invitation']['cdate'] },
                'due_date': { 'value': new_duedate },
                'expiration_date': { 'value': new_expdate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission-0-1', count=3)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Bidding-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion-0-1', count=2)

        withdrawal_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal')
        assert withdrawal_invitation.edit['invitation']['cdate'] == new_expdate
        desk_rejection_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection')
        assert desk_rejection_invitation.edit['invitation']['cdate'] == new_expdate
        submission_group_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Group')
        assert submission_group_invitation.cdate == new_expdate
        post_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission_Change_Before_Bidding')
        assert post_submission_inv.cdate == new_expdate
        deletion_invitation = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion')
        assert deletion_invitation.edit['invitation']['expdate'] == new_expdate
        # cdate was left unchanged on Full_Submission in this edit, so Deletion cdate tracks that
        assert deletion_invitation.edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['cdate']

    def test_post_submissions(self, openreview_client, test_client, helpers):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        test_client.post_note_edit(
            invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note = openreview.api.Note(
                license = 'CC BY 4.0',
                content = {
                    'title': { 'value': 'Test Submission 1' },
                    'abstract': { 'value': 'This is an abstract for submission 1' },
                    'authors': {
                        'value': [
                            {
                                'fullname': 'SomeFirstName User',
                                'username': '~SomeFirstName_User1',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US', 'name': 'mail.com' }]
                            },
                            {
                                'fullname': 'AuthorOne EMAS',
                                'username': '~AuthorOne_EMAS1',
                                'institutions': [{ 'domain': 'emas.cc', 'country': 'US', 'name': 'emas.cc' }]
                            }
                        ]
                    },
                    'keywords': { 'value': ['machine learning', 'artificial intelligence'] },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' },
                }
            )
        )

        helpers.await_queue_edit(openreview_client, invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission', count=1)

        submissions = openreview_client.get_notes(invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission', sort='number:asc')
        assert len(submissions) == 1
        assert submissions[0].readers == ['ifaamas.org/AAMAS/2026/Workshop/EMAS', '~SomeFirstName_User1', '~AuthorOne_EMAS1']

        pc_client=openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        new_duedate = openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30))

        submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission')

        # extend Submission duedate with Submission/Deadline invitation
        edit = pc_client.post_invitation_edit(
            invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission/Dates',
            content={
                'activation_date': { 'value': submission_inv.cdate },
                'due_date': { 'value': new_duedate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission-0-1', count=3)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion-0-1', count=3)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Message-0-1', count=3)

        # enable the Full_Submission invitation so per-paper invitations get created for the
        # already-submitted paper: since its cdate is no longer synced from the Submission
        # deadline automatically, the PC needs to move it into the past explicitly
        submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Submission')
        full_submission_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')
        edit = pc_client.post_invitation_edit(
            invitations='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': submission_inv.expdate },
                'due_date': { 'value': full_submission_inv.edit['invitation']['duedate'] },
                'expiration_date': { 'value': full_submission_inv.edit['invitation']['expdate'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission-0-1', count=4)
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion-0-1', count=4)

        full_submission_invitations = pc_client.get_invitations(invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Full_Submission')
        assert len(full_submission_invitations) == 1

        deletion_invitations = pc_client.get_invitations(invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Deletion')
        assert len(deletion_invitations) == 1

        withdrawal_invitations = pc_client.get_invitations(invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Withdrawal')
        assert len(withdrawal_invitations) == 0

        desk_rejection_invitations = pc_client.get_invitations(invitation='ifaamas.org/AAMAS/2026/Workshop/EMAS/-/Desk_Rejection')
        assert len(desk_rejection_invitations) == 0

        submission_message_inv = pc_client.get_invitation('ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Message')
        assert submission_message_inv and submission_message_inv.cdate == new_duedate + (30*60*1000)
        assert submission_message_inv.edit['invitation']['cdate'] == new_duedate + (30*60*1000)

    def test_update_submission_deadline_with_disabled_full_submission(self, openreview_client, helpers):

        pc_client=openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        venue_id = 'ifaamas.org/AAMAS/2026/Workshop/EMAS'

        submission_inv = pc_client.get_invitation(f'{venue_id}/-/Submission')
        full_submission_inv = pc_client.get_invitation(f'{venue_id}/-/Full_Submission')

        # a deadline that pushes the Submission expiration date past the Full_Submission
        # activation date is still rejected while the Full_Submission invitation is enabled
        new_duedate = full_submission_inv.cdate + (24*60*60*1000)
        with pytest.raises(openreview.OpenReviewException, match=r'Submission expiration date must be less than or equal to the Full Submission activation date'):
            pc_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Submission/Dates',
                content={
                    'activation_date': { 'value': submission_inv.cdate },
                    'due_date': { 'value': new_duedate }
                }
            )

        # disable the Full_Submission invitation and its sub-invitations
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        for invitation_id in [f'{venue_id}/-/Full_Submission/Dates',f'{venue_id}/-/Full_Submission/Form_Fields', f'{venue_id}/-/Full_Submission']:
            pc_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Edit',
                signatures=[venue_id],
                invitation=openreview.api.Invitation(
                    id=invitation_id,
                    ddate=now,
                    signatures=[venue_id]
                )
            )

        assert pc_client.get_invitation(f'{venue_id}/-/Full_Submission').ddate == now

        # the same edit is now accepted, the preprocess ignores the disabled Full_Submission invitation
        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission/Dates',
            content={
                'activation_date': { 'value': submission_inv.cdate },
                'due_date': { 'value': new_duedate }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'ifaamas.org/AAMAS/2026/Workshop/EMAS/Reviewers/-/Submission_Message-0-1', count=4)

        submission_inv = pc_client.get_invitation(f'{venue_id}/-/Submission')
        assert submission_inv.duedate == new_duedate
        assert submission_inv.expdate == new_duedate + (30*60*1000)
        # the new expiration date is later than the activation date of the disabled Full_Submission invitation
        assert submission_inv.expdate > full_submission_inv.cdate

        submission_message_inv = pc_client.get_invitation(f'{venue_id}/Reviewers/-/Submission_Message')
        assert submission_message_inv.cdate == new_duedate + (30*60*1000)
        assert submission_message_inv.edit['invitation']['cdate'] == new_duedate + (30*60*1000)


    def test_deploy_with_full_submission_deadline_over_90_days_after_abstract_deadline(self, openreview_client, helpers):

        support_group_id = 'openreview.net/Support'
        venue_id = 'ifaamas.org/AAMAS/2027/Workshop/EMAS'
        pc_client = openreview.api.OpenReviewClient(username='programchair@emas.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=2)
        # more than 90 days between the abstract and full submission deadlines: the per-paper desk rejection invitations
        # used to get cdate = full submission deadline and expdate = abstract deadline + 90 days, and since cdate > expdate
        # the API rejected them, so no per-paper desk rejection invitations were created
        full_submission_due_date = due_date + datetime.timedelta(days=120)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_EMAS1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': '15th International Workshop on Engineering Multi-Agent Systems' },
                    'abbreviated_venue_name': { 'value': 'EMAS 2027' },
                    'venue_website_url': { 'value': 'https://emas.cc/Conferences/2027' },
                    'location': { 'value': 'Paphos, Cyprus' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_EMAS1'] },
                    'contact_email': { 'value': 'emas2027.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=1)) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'full_submission_deadline': { 'value': openreview.tools.datetime_millis(full_submission_due_date) },
                    'expected_submissions': { 'value': 20 },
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

        edit = openreview_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=[support_group_id],
            note=openreview.api.Note(
                id=request['note']['id'],
                content={
                    'venue_id': { 'value': venue_id }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Desk_Rejection-0-1', count=1)

        full_submission_inv = openreview_client.get_invitation(f'{venue_id}/-/Full_Submission')
        assert full_submission_inv.edit['invitation']['duedate'] == openreview.tools.datetime_millis(full_submission_due_date)

        desk_rejection_inv = openreview_client.get_invitation(f'{venue_id}/-/Desk_Rejection')
        assert desk_rejection_inv.edit['invitation']['cdate'] == full_submission_inv.edit['invitation']['expdate']
        assert desk_rejection_inv.edit['invitation']['expdate'] == openreview.tools.datetime_millis(full_submission_due_date + datetime.timedelta(days=90))
        assert desk_rejection_inv.edit['invitation']['expdate'] > desk_rejection_inv.edit['invitation']['cdate']
