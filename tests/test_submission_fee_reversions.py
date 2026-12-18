import time
import pytest
import datetime
import openreview

class TestSubmissionFeeReversions():

    venue_id = 'FEEREVERSION.cc/2027/Conference'

    titles = [
        'Withdrawn before the fee opened, restored before it opened',
        'Withdrawn before the fee opened, restored after it opened',
        'Desk rejected before the fee opened, restored after it opened with a fee of 0',
        'Withdrawn after the fee opened, restored after the fee changed',
        'Desk rejected after the fee opened, restored after its fee expired and the fee changed',
        'Never left'
    ]

    def test_setup(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = 'openreview.net/Support'

        pc_client = helpers.create_user('programchair@feereversion.cc', 'ProgramChair', 'FeeReversion')

        now = datetime.datetime.now()
        abstract_due_date = now + datetime.timedelta(days=2)
        full_submission_due_date = abstract_due_date + datetime.timedelta(days=4)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_FeeReversion1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'Submission Fee Reversion Conference 2027' },
                    'abbreviated_venue_name': { 'value': 'FEEREVERSION 2027' },
                    'venue_website_url': { 'value': 'https://feereversion.cc/Conferences/2027' },
                    'location': { 'value': 'Vienna, Austria' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_FeeReversion1'] },
                    'contact_email': { 'value': 'feereversion2027.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=1)) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(abstract_due_date) },
                    'full_submission_deadline': { 'value': openreview.tools.datetime_millis(full_submission_due_date) },
                    'expected_submissions': { 'value': 100 },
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
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Withdrawal-0-1', count=1)
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Desk_Rejection-0-1', count=1)
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Full_Submission-0-1', count=1)

    def test_submit_papers(self, openreview_client, helpers):

        venue_id = self.venue_id

        author_one_client = helpers.create_user('authorone@feereversion.cc', 'AuthorOne', 'FeeReversion')
        helpers.create_user('authortwo@feereversion.cc', 'AuthorTwo', 'FeeReversion')
        author_three_client = helpers.create_user('authorthree@feereversion.et', 'AuthorThree', 'FeeReversion', country='ET')

        us_authors = [
            { 'fullname': 'AuthorOne FeeReversion', 'username': '~AuthorOne_FeeReversion1', 'institutions': [{ 'name': 'feereversion.cc', 'domain': 'feereversion.cc', 'country': 'US' }] },
            { 'fullname': 'AuthorTwo FeeReversion', 'username': '~AuthorTwo_FeeReversion1', 'institutions': [{ 'name': 'feereversion.cc', 'domain': 'feereversion.cc', 'country': 'US' }] }
        ]
        et_authors = [
            { 'fullname': 'AuthorThree FeeReversion', 'username': '~AuthorThree_FeeReversion1', 'institutions': [{ 'name': 'feereversion.et', 'domain': 'feereversion.et', 'country': 'ET' }] }
        ]

        for index, title in enumerate(self.titles):
            submitter_client = author_three_client if index == 2 else author_one_client
            submitter_client.post_note_edit(
                invitation=f'{venue_id}/-/Submission',
                signatures=['~AuthorThree_FeeReversion1' if index == 2 else '~AuthorOne_FeeReversion1'],
                note=openreview.api.Note(
                    license='CC BY 4.0',
                    content={
                        'title': { 'value': title },
                        'abstract': { 'value': f'This submission shows the submission fee of a restored submission: {title}' },
                        'authors': { 'value': et_authors if index == 2 else us_authors },
                        'keywords': { 'value': ['machine learning'] },
                        'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                        'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' }
                    }
                )
            )

        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Submission', count=6)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        assert [submission.content['title']['value'] for submission in submissions] == self.titles

        pc_client = openreview.api.OpenReviewClient(username='programchair@feereversion.cc', password=helpers.strong_password)
        submission_invitation = pc_client.get_invitation(f'{venue_id}/-/Submission')

        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission/Dates',
            content={
                'activation_date': { 'value': submission_invitation.cdate },
                'due_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now() - datetime.timedelta(hours=3)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

    def test_leave_before_the_fee_opens(self, openreview_client, helpers):

        venue_id = self.venue_id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@feereversion.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@feereversion.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        submission_invitation = pc_client.get_invitation(f'{venue_id}/-/Submission')

        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': submission_invitation.expdate },
                'due_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=2)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=1, minutes=30)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Full_Submission-0-1', count=2)

        withdrawal_invitation = pc_client.get_invitation(f'{venue_id}/-/Withdrawal')
        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Withdrawal/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': withdrawal_invitation.edit['invitation']['expdate'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Withdrawal-0-1', count=2)

        desk_rejection_invitation = pc_client.get_invitation(f'{venue_id}/-/Desk_Rejection')
        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Desk_Rejection/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) },
                'expiration_date': { 'value': desk_rejection_invitation.edit['invitation']['expdate'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Desk_Rejection-0-1', count=2)

        for withdrawal_count, number in enumerate([1, 2], start=1):
            withdraw_note = author_one_client.post_note_edit(
                invitation=f'{venue_id}/Submission{number}/-/Withdrawal',
                signatures=[f'{venue_id}/Submission{number}/Authors'],
                note=openreview.api.Note(
                    content={
                        'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
            helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Withdrawn_Submission', count=withdrawal_count)

        desk_reject_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission3/-/Desk_Rejection',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'desk_reject_comments': { 'value': 'The submission is out of scope.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=desk_reject_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Desk_Rejected_Submission', count=1)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        assert [submission.content['venueid']['value'] for submission in submissions] == [
            f'{venue_id}/Withdrawn_Submission',
            f'{venue_id}/Withdrawn_Submission',
            f'{venue_id}/Desk_Rejected_Submission',
            f'{venue_id}/Submission',
            f'{venue_id}/Submission',
            f'{venue_id}/Submission'
        ]

    def test_restore_before_the_fee_opens(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        pc_client = openreview.api.OpenReviewClient(username='programchair@feereversion.cc', password=helpers.strong_password)

        now = datetime.datetime.now()

        venue = openreview.venue.helpers.get_venue(openreview_client, venue_id, support_group_id)
        venue.submission_fee_stage = openreview.stages.SubmissionFeeStage(
            start_date=now + datetime.timedelta(days=1),
            due_date=now + datetime.timedelta(weeks=3),
            exp_date=now + datetime.timedelta(weeks=3, minutes=30),
            amount=2000,
            country_fees={ 'ET': 0 }
        )
        venue.create_submission_fee_stage()
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=1)

        assert openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment') == []

        reversion_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission1/-/Withdrawal_Reversion',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'revert_withdrawal_confirmation': { 'value': 'We approve the reversion of withdrawn submission.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission1/-/Withdrawal_Reversion')

        submission = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', number=1)[0]
        assert submission.content['venueid']['value'] == f'{venue_id}/Submission'
        assert openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment') == []

        fee_invitation = pc_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        due_date = openreview.tools.datetime_millis(now + datetime.timedelta(weeks=3))
        pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission_Fee_Payment/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=1)) },
                'due_date': { 'value': due_date },
                'expiration_date': { 'value': fee_invitation.edit['invitation']['expdate'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=2)

        fee_invitations = openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment')
        assert { invitation.id: invitation.content['amount']['value'] for invitation in fee_invitations } == {
            f'{venue_id}/Submission1/-/Submission_Fee_Payment': 2000,
            f'{venue_id}/Submission4/-/Submission_Fee_Payment': 2000,
            f'{venue_id}/Submission5/-/Submission_Fee_Payment': 2000,
            f'{venue_id}/Submission6/-/Submission_Fee_Payment': 2000
        }
        assert all(invitation.duedate == due_date for invitation in fee_invitations)

    def test_restore_after_the_fee_opened(self, openreview_client, helpers):

        venue_id = self.venue_id

        author_two_client = openreview.api.OpenReviewClient(username='authortwo@feereversion.cc', password=helpers.strong_password)
        author_three_client = openreview.api.OpenReviewClient(username='authorthree@feereversion.et', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@feereversion.cc', password=helpers.strong_password)

        reversion_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission2/-/Withdrawal_Reversion',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'revert_withdrawal_confirmation': { 'value': 'We approve the reversion of withdrawn submission.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission2/-/Withdrawal_Reversion')

        reversion_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission3/-/Desk_Rejection_Reversion',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'revert_desk_rejection_confirmation': { 'value': 'We approve the reversion of desk-rejected submission.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission3/-/Desk_Rejection_Reversion')

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        assert all(submission.content['venueid']['value'] == f'{venue_id}/Submission' for submission in submissions[:3])

        assert { invitation.id for invitation in openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment') } == {
            f'{venue_id}/Submission1/-/Submission_Fee_Payment',
            f'{venue_id}/Submission4/-/Submission_Fee_Payment',
            f'{venue_id}/Submission5/-/Submission_Fee_Payment',
            f'{venue_id}/Submission6/-/Submission_Fee_Payment'
        }
        assert openreview_client.get_notes(invitation=f'{venue_id}/-/Submission_Fee_Waiver') == []

        for number in [2, 3]:
            pc_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Submission_Fee_Payment',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                content={
                    'noteId': { 'value': submissions[number - 1].id },
                    'noteNumber': { 'value': number },
                    'amount': { 'value': 2000 }
                },
                invitation=openreview.api.Invitation()
            )

        closing_date = openreview.tools.datetime_millis(datetime.datetime.now())
        pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/Submission3/-/Submission_Fee_Payment',
                signatures=[venue_id],
                duedate=closing_date,
                expdate=closing_date,
                content={ 'country_waiver': { 'value': ['ET'] } }
            )
        )

        support_group_id = openreview_client.get_group('openreview.net/Support').id
        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            signatures=[support_group_id],
            invitation=openreview.api.Invitation(id=f'{venue_id}/-/Submission_Fee_Waiver', cdate=openreview.tools.datetime_millis(datetime.datetime.now()))
        )
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Waiver-0-1', count=2)
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission3/-/Submission_Fee_Payment', count=1)

        fee_step = pc_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        fee_invitation = author_two_client.get_invitation(f'{venue_id}/Submission2/-/Submission_Fee_Payment')
        assert (fee_invitation.content['amount']['value'], fee_invitation.duedate, fee_invitation.expdate) == (2000, fee_step.edit['invitation']['duedate'], fee_step.edit['invitation']['expdate'])
        fee_invitation = pc_client.get_invitation(f'{venue_id}/Submission3/-/Submission_Fee_Payment')
        assert (fee_invitation.content['amount']['value'], fee_invitation.duedate, fee_invitation.expdate) == (2000, closing_date, closing_date)
        assert fee_invitation.content['country_waiver']['value'] == ['ET']

        assert openreview_client.get_notes(invitation=f'{venue_id}/-/Submission_Fee_Waiver') == []

        payments = pc_client.get_payments(note=submissions[2].id)
        assert [(payment.status, payment.amount) for payment in payments] == [('waived', 2000)]
        assert payments[0].content['comment']['value'] == 'Every institution of every author is in a country with a fee of 0: ET.'
        assert [payment.status for payment in author_three_client.get_payments(note=submissions[2].id)] == ['waived']
        assert author_two_client.get_payments(note=submissions[1].id) == []

    def test_restore_after_the_fee_changed(self, openreview_client, helpers):

        venue_id = self.venue_id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@feereversion.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@feereversion.cc', password=helpers.strong_password)

        withdraw_note = author_one_client.post_note_edit(
            invitation=f'{venue_id}/Submission4/-/Withdrawal',
            signatures=[f'{venue_id}/Submission4/Authors'],
            note=openreview.api.Note(
                content={
                    'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Withdrawn_Submission', count=3)
        helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        fee_step = pc_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        closing_date = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(minutes=2))
        pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission_Fee_Payment/Dates',
            content={
                'activation_date': { 'value': fee_step.edit['invitation']['cdate'] },
                'due_date': { 'value': closing_date },
                'expiration_date': { 'value': closing_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=3)

        desk_reject_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission5/-/Desk_Rejection',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'desk_reject_comments': { 'value': 'The submission is out of scope.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=desk_reject_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Desk_Rejected_Submission', count=2)
        helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        now = openreview.tools.datetime_millis(datetime.datetime.now())
        withdrawn_fee_invitation = openreview_client.get_invitation(f'{venue_id}/Submission4/-/Submission_Fee_Payment')
        assert withdrawn_fee_invitation.ddate <= now
        assert withdrawn_fee_invitation.expdate == fee_step.edit['invitation']['expdate']
        desk_rejected_fee_invitation = openreview_client.get_invitation(f'{venue_id}/Submission5/-/Submission_Fee_Payment')
        assert desk_rejected_fee_invitation.ddate <= now
        assert desk_rejected_fee_invitation.expdate == closing_date

        time.sleep((closing_date - openreview.tools.datetime_millis(datetime.datetime.now())) / 1000 + 5)

        pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission_Fee_Payment/Amount',
            content={ 'amount': { 'value': 2500 } }
        )
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=4)

        due_date = fee_step.edit['invitation']['duedate'] + 7 * 24 * 60 * 60 * 1000
        expiration_date = fee_step.edit['invitation']['expdate'] + 7 * 24 * 60 * 60 * 1000
        pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission_Fee_Payment/Dates',
            content={
                'activation_date': { 'value': fee_step.edit['invitation']['cdate'] },
                'due_date': { 'value': due_date },
                'expiration_date': { 'value': expiration_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=5)

        reversion_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission4/-/Withdrawal_Reversion',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'revert_withdrawal_confirmation': { 'value': 'We approve the reversion of withdrawn submission.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission4/-/Withdrawal_Reversion')

        reversion_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission5/-/Desk_Rejection_Reversion',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'revert_desk_rejection_confirmation': { 'value': 'We approve the reversion of desk-rejected submission.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission5/-/Desk_Rejection_Reversion')

        withdrawn_fee_invitation = openreview_client.get_invitation(f'{venue_id}/Submission4/-/Submission_Fee_Payment')
        assert (withdrawn_fee_invitation.content['amount']['value'], withdrawn_fee_invitation.duedate, withdrawn_fee_invitation.expdate, withdrawn_fee_invitation.ddate) == (2000, fee_step.edit['invitation']['duedate'], fee_step.edit['invitation']['expdate'], None)
        desk_rejected_fee_invitation = openreview_client.get_invitation(f'{venue_id}/Submission5/-/Submission_Fee_Payment')
        assert desk_rejected_fee_invitation.ddate
        assert desk_rejected_fee_invitation.expdate == closing_date

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        for number in [4, 5]:
            pc_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Submission_Fee_Payment',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                content={
                    'noteId': { 'value': submissions[number - 1].id },
                    'noteNumber': { 'value': number },
                    'amount': { 'value': 2500 }
                },
                invitation=openreview.api.Invitation()
            )

        now = openreview.tools.datetime_millis(datetime.datetime.now())
        fee_invitations = openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment', expired=True)
        assert { invitation.id: (invitation.content['amount']['value'], invitation.duedate, invitation.expdate, invitation.ddate) for invitation in fee_invitations if invitation.id != f'{venue_id}/Submission3/-/Submission_Fee_Payment' } == {
            f'{venue_id}/Submission{number}/-/Submission_Fee_Payment': (2500, due_date, expiration_date, None) for number in [1, 2, 4, 5, 6]
        }
        fee_invitation = [invitation for invitation in fee_invitations if invitation.id == f'{venue_id}/Submission3/-/Submission_Fee_Payment'][0]
        assert fee_invitation.content['amount']['value'] == 2500
        assert fee_invitation.content['country_waiver']['value'] == ['ET']
        assert fee_invitation.expdate <= now
        assert not fee_invitation.ddate

        assert openreview_client.get_notes(invitation=f'{venue_id}/-/Submission_Fee_Waiver') == []

    def test_extend_the_deadline_after_deleting_the_fee(self, openreview_client, helpers):

        venue_id = self.venue_id

        pc_client = openreview.api.OpenReviewClient(username='programchair@feereversion.cc', password=helpers.strong_password)

        fee_step = openreview_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        submission_invitation = pc_client.get_invitation(f'{venue_id}/-/Submission')
        expiration_date = fee_step.edit['invitation']['duedate'] + 24 * 60 * 60 * 1000

        with pytest.raises(openreview.OpenReviewException, match=r'Full Submission expiration date must be earlier than or equal to the submission fee due date'):
            pc_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Full_Submission/Dates',
                content={
                    'activation_date': { 'value': submission_invitation.expdate },
                    'due_date': { 'value': expiration_date - 30 * 60 * 1000 },
                    'expiration_date': { 'value': expiration_date }
                }
            )

        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Submission_Fee_Payment',
                ddate=openreview.tools.datetime_millis(datetime.datetime.now())
            )
        )

        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Full_Submission/Dates',
            content={
                'activation_date': { 'value': submission_invitation.expdate },
                'due_date': { 'value': expiration_date - 30 * 60 * 1000 },
                'expiration_date': { 'value': expiration_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, f'{venue_id}/-/Full_Submission-0-1', count=3)

        assert openreview_client.get_invitation(f'{venue_id}/-/Full_Submission').edit['invitation']['expdate'] == expiration_date

        deleted_fee_step = openreview_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        assert deleted_fee_step.ddate
        assert deleted_fee_step.cdate == fee_step.cdate
        assert deleted_fee_step.edit['invitation']['cdate'] == fee_step.edit['invitation']['cdate']
