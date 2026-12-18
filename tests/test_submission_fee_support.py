import pytest
import datetime
import openreview
from openreview.api import Payment
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TestSubmissionFeeSupport():

    venue_id = 'FEESUPPORT.cc/2027/Conference'

    titles = [
        'Refunded in the Stripe dashboard, then waived',
        'Disputed, then the dispute was won',
        'Expired fee, refunded, then waived',
        'Expired fee, charge mismatch checked at Stripe',
        'Expired fee, abandoned checkout, then reopened',
        'Expired fee, not paid, then reopened',
        'Paid, desk rejected by mistake, then reverted',
        'Withdrawn with a checkout left pending, then cancelled'
    ]

    payment_labels = ['Pay Submission Fee', 'Submission Fee Paid', 'Submission Fee Waived', 'Continue Payment', 'Cancel Payment', 'Payment in Progress', 'Payment Disputed', 'Payment Reversed']

    @pytest.fixture(scope="class")
    def support_client(self, openreview_client, helpers):

        helpers.create_user('feesupport@support.org', 'Fee', 'Support', alternates=[], institution='openreview.net')
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['openreview.net'],
            group = openreview.api.Group(
                id = 'openreview.net/Support',
                members = {
                    'append': ['~Fee_Support1']
                }
            )
        )

        return openreview.api.OpenReviewClient(username='feesupport@support.org', password=helpers.strong_password)

    def test_setup(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = 'openreview.net/Support'

        pc_client = helpers.create_user('programchair@feesupport.cc', 'ProgramChair', 'FeeSupport')

        now = datetime.datetime.now()
        abstract_due_date = now + datetime.timedelta(days=2)
        full_submission_due_date = abstract_due_date + datetime.timedelta(days=4)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_FeeSupport1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'Submission Fee Support Conference 2027' },
                    'abbreviated_venue_name': { 'value': 'FEESUPPORT 2027' },
                    'venue_website_url': { 'value': 'https://feesupport.cc/Conferences/2027' },
                    'location': { 'value': 'Lisbon, Portugal' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_FeeSupport1'] },
                    'contact_email': { 'value': 'feesupport2027.programchairs@gmail.com' },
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

        meta_invitation = openreview_client.get_invitation(f'{venue_id}/-/Edit')
        assert meta_invitation.invitees == [venue_id, support_group_id]
        assert meta_invitation.readers == [venue_id, support_group_id]

    def test_submit_papers(self, openreview_client, helpers):

        venue_id = self.venue_id

        author_one_client = helpers.create_user('authorone@feesupport.cc', 'AuthorOne', 'FeeSupport')
        author_two_client = helpers.create_user('authortwo@feesupport.cc', 'AuthorTwo', 'FeeSupport')

        for index, title in enumerate(self.titles):
            submitter_client = author_one_client if index % 2 == 0 else author_two_client
            submitter_client.post_note_edit(
                invitation=f'{venue_id}/-/Submission',
                signatures=['~AuthorOne_FeeSupport1' if index % 2 == 0 else '~AuthorTwo_FeeSupport1'],
                note=openreview.api.Note(
                    license='CC BY 4.0',
                    content={
                        'title': { 'value': title },
                        'abstract': { 'value': f'This submission shows how Support helps an author whose fee is stuck: {title}' },
                        'authors': {
                            'value': [
                                { 'fullname': 'AuthorOne FeeSupport', 'username': '~AuthorOne_FeeSupport1', 'institutions': [{ 'name': 'feesupport.cc', 'domain': 'feesupport.cc', 'country': 'US' }] },
                                { 'fullname': 'AuthorTwo FeeSupport', 'username': '~AuthorTwo_FeeSupport1', 'institutions': [{ 'name': 'feesupport.cc', 'domain': 'feesupport.cc', 'country': 'US' }] }
                            ]
                        },
                        'keywords': { 'value': ['machine learning'] },
                        'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                        'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' }
                    }
                )
            )

        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Submission', count=8)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        assert [submission.content['title']['value'] for submission in submissions] == self.titles

        pc_client = openreview.api.OpenReviewClient(username='programchair@feesupport.cc', password=helpers.strong_password)
        submission_invitation = pc_client.get_invitation(f'{venue_id}/-/Submission')

        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission/Dates',
            content={
                'activation_date': { 'value': submission_invitation.cdate },
                'due_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now() - datetime.timedelta(hours=3)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

    def test_enable_submission_fee(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        pc_client = openreview.api.OpenReviewClient(username='programchair@feesupport.cc', password=helpers.strong_password)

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

        venue = openreview.venue.helpers.get_venue(openreview_client, venue_id, support_group_id)
        venue.submission_fee_stage = openreview.stages.SubmissionFeeStage(
            start_date=now - datetime.timedelta(hours=1),
            due_date=now + datetime.timedelta(weeks=2),
            exp_date=now + datetime.timedelta(weeks=2, minutes=30),
            amount=2000,
            country_fees={},
            reminder_days=[3, 10]
        )
        venue.create_submission_fee_stage()
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=1)

        fee_step = openreview_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        assert fee_step.date_processes[1]['dates'] == ['#{4/edit/invitation/duedate} - 864000000', '#{4/edit/invitation/duedate} - 259200000']
        assert 'Authors are reminded by email 10 days and 3 days before the due date while the fee of their submission is unpaid' in fee_step.description

        assert len(openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment')) == 8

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

    def test_authors_get_stuck(self, openreview_client, helpers, support_client):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@feesupport.cc', password=helpers.strong_password)
        author_two_client = openreview.api.OpenReviewClient(username='authortwo@feesupport.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@feesupport.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        for number in [1, 2, 3, 4, 5, 7, 8]:
            checkout = author_one_client.checkout_payment(invitation=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment', payment=Payment(note=submissions[number - 1].id))
            helpers.await_queue_edit(openreview_client, edit_id=checkout['paymentId'], count=1)

        for number in [1, 2, 3, 7]:
            payment = support_client.get_payments(note=submissions[number - 1].id)[0]
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status='paid')
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=2)

        payment = support_client.get_payments(note=submissions[0].id)[0]
        support_client.post_payment_edit(
            invitation=f'{venue_id}/-/Payment_Revision',
            signature=support_group_id,
            payment=Payment(id=payment.id, status='refunded', content={ 'comment': { 'value': 'Refunded in the dashboard of the payment processor.' } })
        )
        helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=3)

        payment = support_client.get_payments(note=submissions[0].id)[0]
        assert payment.status == 'refunded'
        assert payment.signature == '~AuthorOne_FeeSupport1'
        assert payment.note == submissions[0].id
        assert payment.content['comment']['value'] == 'Refunded in the dashboard of the payment processor.'
        assert payment.content['comment']['readers'] == [venue_id, support_group_id]
        assert pc_client.get_payments(note=submissions[0].id)[0].content['comment']['value'] == 'Refunded in the dashboard of the payment processor.'
        assert not author_one_client.get_payments(note=submissions[0].id)[0].content

        for number, status in [(2, 'disputed'), (3, 'refunded')]:
            payment = support_client.get_payments(note=submissions[number - 1].id)[0]
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status=status)
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=3)

        closing_date = openreview.tools.datetime_millis(datetime.datetime.now() - datetime.timedelta(minutes=1))
        for number in [3, 4, 5, 6]:
            pc_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Edit',
                signatures=[venue_id],
                invitation=openreview.api.Invitation(
                    id=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment',
                    duedate=closing_date,
                    expdate=closing_date
                )
            )

        desk_reject_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission7/-/Desk_Rejection',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'desk_reject_comments': { 'value': 'The submission fee was not paid.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=desk_reject_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Desk_Rejected_Submission', count=1)

        withdraw_note = author_two_client.post_note_edit(
            invitation=f'{venue_id}/Submission8/-/Withdrawal',
            signatures=[f'{venue_id}/Submission8/Authors'],
            note=openreview.api.Note(
                content={
                    'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Withdrawn_Submission', count=1)
        helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        payment = support_client.get_payments(note=submissions[7].id)[0]
        assert payment.status == 'expired'
        openreview_client.post_payment_edit(
            invitation=f'{venue_id}/-/Edit',
            signature=support_group_id,
            readers=payment.readers,
            payment=Payment(id=payment.id, status='pending')
        )

        now = openreview.tools.datetime_millis(datetime.datetime.now())
        for number in [3, 4, 5, 6]:
            assert openreview_client.get_invitation(f'{venue_id}/Submission{number}/-/Submission_Fee_Payment').expdate <= now
        for number in [7, 8]:
            assert openreview_client.get_invitation(f'{venue_id}/Submission{number}/-/Submission_Fee_Payment').ddate <= now

        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation FEESUPPORT.cc/2027/Conference/Submission6/-/Submission_Fee_Payment has expired'):
            author_one_client.checkout_payment(invitation=f'{venue_id}/Submission6/-/Submission_Fee_Payment', payment=Payment(note=submissions[5].id))

        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation FEESUPPORT.cc/2027/Conference/Submission5/-/Submission_Fee_Payment has expired'):
            author_two_client.cancel_payment(openreview_client.get_payments(note=submissions[4].id)[0].id)

        assert { submission.number: [payment.status for payment in author_two_client.get_payments(note=submission.id)] for submission in submissions } == {
            1: ['refunded'],
            2: ['disputed'],
            3: ['refunded'],
            4: ['pending'],
            5: ['pending'],
            6: [],
            7: ['paid'],
            8: ['pending']
        }

    def test_support_fixes(self, openreview_client, helpers, support_client):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        author_two_client = openreview.api.OpenReviewClient(username='authortwo@feesupport.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@feesupport.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        for number in [1, 3]:
            fee_invitation = support_client.get_invitation(f'{venue_id}/Submission{number}/-/Submission_Fee_Payment')
            waiver = support_client.post_payment_edit(
                invitation=fee_invitation.id,
                signature=support_group_id,
                payment=Payment(
                    note=submissions[number - 1].id,
                    amount=fee_invitation.content['amount']['value'],
                    currency=fee_invitation.content['currency']['value'],
                    status='waived',
                    signature=support_group_id,
                    content={
                        'comment': { 'value': 'Waived by OpenReview support at the request of the program chairs.' }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=waiver['payment']['id'], count=1)

        for number in [1, 3]:
            waived_payment = support_client.get_payments(note=submissions[number - 1].id, status='waived')[0]
            assert waived_payment.content['comment']['value'] == 'Waived by OpenReview support at the request of the program chairs.'
            assert not author_two_client.get_payments(note=submissions[number - 1].id, status='waived')[0].content

        messages = openreview_client.get_messages(to='authorone@feesupport.cc', subject='[FEESUPPORT 2027] The submission fee has been waived for submission number 3')
        assert len(messages) == 1

        payment = support_client.get_payments(note=submissions[3].id)[0]
        with pytest.raises(openreview.OpenReviewException, match=r'The property amount must NOT be present'):
            support_client.post_payment_edit(
                invitation=f'{venue_id}/-/Payment_Revision',
                signature=support_group_id,
                payment=Payment(id=payment.id, status='paid', amount=1000, content={ 'comment': { 'value': 'Checked the charge in the dashboard of the payment processor.' } })
            )

        with pytest.raises(openreview.OpenReviewException, match=r'The field id cannot be empty or missing'):
            support_client.post_payment_edit(
                invitation=f'{venue_id}/-/Payment_Revision',
                signature=support_group_id,
                payment=Payment(status='paid', content={ 'comment': { 'value': 'Checked the charge in the dashboard of the payment processor.' } })
            )

        with pytest.raises(openreview.OpenReviewException, match=r'The property signature must NOT be present'):
            support_client.post_payment_edit(
                invitation=f'{venue_id}/-/Payment_Revision',
                signature=support_group_id,
                payment=Payment(id=payment.id, signature=support_group_id, status='paid', content={ 'comment': { 'value': 'Checked the charge in the dashboard of the payment processor.' } })
            )

        with pytest.raises(openreview.OpenReviewException, match=r'The property note must NOT be present'):
            support_client.post_payment_edit(
                invitation=f'{venue_id}/-/Payment_Revision',
                signature=support_group_id,
                payment=Payment(id=payment.id, note=submissions[1].id, status='paid', content={ 'comment': { 'value': 'Checked the charge in the dashboard of the payment processor.' } })
            )

        with pytest.raises(openreview.OpenReviewException, match=r'status must be equal to one of the allowed values: paid, refunded'):
            support_client.post_payment_edit(
                invitation=f'{venue_id}/-/Payment_Revision',
                signature=support_group_id,
                payment=Payment(id=payment.id, status='expired', content={ 'comment': { 'value': 'Checked the charge in the dashboard of the payment processor.' } })
            )

        with pytest.raises(openreview.OpenReviewException, match=r'The field comment( value)? cannot be empty or missing'):
            support_client.post_payment_edit(
                invitation=f'{venue_id}/-/Payment_Revision',
                signature=support_group_id,
                payment=Payment(id=payment.id, status='paid')
            )

        support_client.post_payment_edit(
            invitation=f'{venue_id}/-/Payment_Revision',
            signature=support_group_id,
            payment=Payment(id=payment.id, status='paid', content={ 'comment': { 'value': 'Checked the charge in the dashboard of the payment processor.' } })
        )
        helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=2)

        payment = support_client.get_payments(note=submissions[1].id)[0]
        openreview_client.post_payment_edit(
            invitation=f'{venue_id}/-/Edit',
            signature=support_group_id,
            readers=payment.readers,
            payment=Payment(id=payment.id, status='paid')
        )
        helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=4)

        messages = openreview_client.get_messages(to='authorone@feesupport.cc', subject='[FEESUPPORT 2027] The submission fee has been paid for submission number 4')
        assert len(messages) == 1

        payment = support_client.get_payments(note=submissions[3].id)[0]
        assert payment.signature == '~AuthorOne_FeeSupport1'
        assert payment.note == submissions[3].id
        assert payment.invitations == [f'{venue_id}/Submission4/-/Submission_Fee_Payment', f'{venue_id}/-/Payment_Revision']
        assert payment.content['comment']['value'] == 'Checked the charge in the dashboard of the payment processor.'
        revision_edits = support_client.get_payment_edits(payment_id=payment.id, invitation=f'{venue_id}/-/Payment_Revision')
        assert [(edit['signature'], edit['readers'], edit['payment']['status']) for edit in revision_edits] == [(support_group_id, [venue_id, support_group_id], 'paid')]
        assert revision_edits[0]['payment']['content']['comment']['value'] == 'Checked the charge in the dashboard of the payment processor.'

        for number in [5, 8]:
            payment = support_client.get_payments(note=submissions[number - 1].id)[0]
            cancelled = support_client.cancel_payment(payment.id)
            assert cancelled['status'] == 'expired'

        reopening_date = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days=1))

        for number in [5, 6]:
            support_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Edit',
                signatures=[support_group_id],
                invitation=openreview.api.Invitation(
                    id=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment',
                    duedate=reopening_date,
                    expdate=reopening_date
                )
            )

        reversion_note = pc_client.post_note_edit(
            invitation=f'{venue_id}/Submission7/-/Desk_Rejection_Reversion',
            signatures=[f'{venue_id}/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'revert_desk_rejection_confirmation': { 'value': 'We approve the reversion of desk-rejected submission.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission7/-/Desk_Rejection_Reversion')

        assert openreview_client.get_note(submissions[6].id).content['venueid']['value'] == f'{venue_id}/Submission'
        assert author_two_client.get_invitation(f'{venue_id}/Submission7/-/Submission_Fee_Payment').ddate is None

        for number in [5, 6]:
            assert author_two_client.get_invitation(f'{venue_id}/Submission{number}/-/Submission_Fee_Payment').expdate == reopening_date

        assert { submission.number: sorted([payment.status for payment in author_two_client.get_payments(note=submission.id)]) for submission in submissions } == {
            1: ['refunded', 'waived'],
            2: ['paid'],
            3: ['refunded', 'waived'],
            4: ['paid'],
            5: ['expired'],
            6: [],
            7: ['paid'],
            8: ['expired']
        }

    def test_forum_page_after_fixes(self, openreview_client, helpers, selenium, request_page):

        venue_id = self.venue_id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@feesupport.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        expected_labels = {
            1: 'Submission Fee Waived',
            2: 'Submission Fee Paid',
            3: 'Submission Fee Waived',
            4: 'Submission Fee Paid',
            5: 'Pay Submission Fee',
            6: 'Pay Submission Fee',
            7: 'Submission Fee Paid',
            8: None
        }

        shown_labels = {}
        for submission in submissions:
            request_page(selenium, f'http://localhost:3030/forum?id={submission.id}', author_one_client, by=By.CLASS_NAME, wait_for_element='forum-note')
            if expected_labels[submission.number]:
                WebDriverWait(selenium, 10).until(EC.text_to_be_present_in_element((By.CSS_SELECTOR, '.forum-note .invitation-buttons'), expected_labels[submission.number]))
            actions = selenium.find_element(By.CSS_SELECTOR, '.forum-note .invitation-buttons').text
            shown_labels[submission.number] = [label for label in self.payment_labels if label in actions]

        assert shown_labels == { number: [label] if label else [] for number, label in expected_labels.items() }

    def test_authors_pay_after_reopening(self, openreview_client, helpers, support_client):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@feesupport.cc', password=helpers.strong_password)
        author_two_client = openreview.api.OpenReviewClient(username='authortwo@feesupport.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        for number in [5, 6]:
            checkout = author_one_client.checkout_payment(invitation=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment', payment=Payment(note=submissions[number - 1].id))
            helpers.await_queue_edit(openreview_client, edit_id=checkout['paymentId'], count=1)

            payment = support_client.get_payments(id=checkout['paymentId'])[0]
            assert payment.amount == 2000
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status='paid')
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=2)

        assert { number: sorted([payment.status for payment in author_two_client.get_payments(note=submissions[number - 1].id)]) for number in [5, 6] } == {
            5: ['expired', 'paid'],
            6: ['paid']
        }

    def test_fees_page(self, openreview_client, helpers, selenium, request_page, support_client):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        pc_client = openreview.api.OpenReviewClient(username='programchair@feesupport.cc', password=helpers.strong_password)
        author_one_client = openreview.api.OpenReviewClient(username='authorone@feesupport.cc', password=helpers.strong_password)

        fee_step = support_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')
        assert fee_step.readers == [venue_id, support_group_id]
        assert fee_step.web.startswith('// Webfield component')
        assert "component: 'SubmissionFeesViewer'" in fee_step.web

        with pytest.raises(openreview.OpenReviewException, match=r'Forbidden'):
            author_one_client.get_invitation(f'{venue_id}/-/Submission_Fee_Payment')

        expected_statuses = {
            1: 'Waived',
            2: 'Paid',
            3: 'Waived',
            4: 'Paid',
            5: 'Paid',
            6: 'Paid',
            7: 'Paid'
        }

        request_page(selenium, f'http://localhost:3030/group?id={venue_id}/Program_Chairs', pc_client, wait_for_element='header')
        fees_link = selenium.find_element(By.CSS_SELECTOR, '#header').find_element(By.LINK_TEXT, 'Submission Fees')
        assert fees_link.get_attribute('href') == f'http://localhost:3030/invitation?id={venue_id}/-/Submission_Fee_Payment'
        console_window = selenium.current_window_handle
        fees_link.click()
        WebDriverWait(selenium, 10).until(lambda driver: len(driver.window_handles) == 2)
        selenium.switch_to.window([handle for handle in selenium.window_handles if handle != console_window][0])
        WebDriverWait(selenium, 10).until(lambda driver: len(driver.find_elements(By.CSS_SELECTOR, '#invitation-container .ant-table-row')) == len(expected_statuses))

        assert selenium.find_element(By.CSS_SELECTOR, '#header h1').text == 'FEESUPPORT 2027 Submission Fees'
        rows = [[cell.text for cell in row.find_elements(By.TAG_NAME, 'td')] for row in selenium.find_elements(By.CSS_SELECTOR, '#invitation-container .ant-table-row')]
        assert [(row[0], row[1], row[2], row[4]) for row in rows] == [
            (str(number), self.titles[number - 1], status, '$20.00' if status == 'Paid' else '') for number, status in expected_statuses.items()
        ]
        assert selenium.find_elements(By.CSS_SELECTOR, '#invitation-container .ant-statistic') == []
        selenium.close()
        selenium.switch_to.window(console_window)

        request_page(selenium, f'http://localhost:3030/invitation?id={venue_id}/-/Submission_Fee_Payment', support_client, wait_for_element='header')
        WebDriverWait(selenium, 10).until(lambda driver: len(driver.find_elements(By.CSS_SELECTOR, '#invitation-container .ant-table-row')) == len(expected_statuses))

        rows = [[cell.text for cell in row.find_elements(By.TAG_NAME, 'td')] for row in selenium.find_elements(By.CSS_SELECTOR, '#invitation-container .ant-table-row')]
        assert [(row[0], row[1], row[2], row[4]) for row in rows] == [
            (str(number), f'Submission {number}', status, '$20.00' if status == 'Paid' else '') for number, status in expected_statuses.items()
        ]
        statistics = [element.text.split('\n') for element in selenium.find_elements(By.CSS_SELECTOR, '#invitation-container .ant-statistic')]
        assert ['Collected', '$100.00'] in statistics
