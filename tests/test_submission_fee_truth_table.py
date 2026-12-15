import pytest
import datetime
import openreview
from openreview.api import Payment
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class TestSubmissionFeeTruthTable():

    venue_id = 'FEES.cc/2027/Conference'

    titles = [
        'Open fee, paid',
        'Open fee, waived',
        'Open fee, disputed',
        'Open fee, refunded',
        'Open fee, checkout in progress',
        'Open fee, not paid',
        'Open fee, withdrawn submission',
        'Expired fee, paid',
        'Expired fee, waived',
        'Expired fee, refunded',
        'Expired fee, checkout in progress',
        'Expired fee, not paid',
        'Expired fee, withdrawn submission',
        'Deleted fee, paid then withdrawn',
        'Deleted fee, waived then desk rejected',
        'Deleted fee, disputed after withdrawal',
        'Deleted fee, checkout left pending after withdrawal',
        'Deleted fee, desk rejected without payment'
    ]

    payment_labels = ['Pay Submission Fee', 'Fee paid', 'Fee waived', 'Continue Payment', 'Cancel Payment', 'Payment in Progress', 'Payment Failed']

    def test_setup(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = 'openreview.net/Support'

        pc_client = helpers.create_user('programchair@fees.cc', 'ProgramChair', 'Fees')

        now = datetime.datetime.now()
        abstract_due_date = now + datetime.timedelta(days=2)
        full_submission_due_date = abstract_due_date + datetime.timedelta(days=4)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_Fees1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'Submission Fee Scenarios Conference 2027' },
                    'abbreviated_venue_name': { 'value': 'FEES 2027' },
                    'venue_website_url': { 'value': 'https://fees.cc/Conferences/2027' },
                    'location': { 'value': 'Montreal, Canada' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_Fees1'] },
                    'contact_email': { 'value': 'fees2027.programchairs@gmail.com' },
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

        assert openreview.tools.get_invitation(openreview_client, f'{venue_id}/-/Submission_Fee_Payment') is None

    def test_submit_papers(self, openreview_client, helpers):

        venue_id = self.venue_id

        author_one_client = helpers.create_user('authorone@fees.cc', 'AuthorOne', 'Fees')
        author_two_client = helpers.create_user('authortwo@fees.cc', 'AuthorTwo', 'Fees')

        for index, title in enumerate(self.titles):
            submitter_client = author_one_client if index % 2 == 0 else author_two_client
            submitter_client.post_note_edit(
                invitation=f'{venue_id}/-/Submission',
                signatures=['~AuthorOne_Fees1' if index % 2 == 0 else '~AuthorTwo_Fees1'],
                note=openreview.api.Note(
                    license='CC BY 4.0',
                    content={
                        'title': { 'value': title },
                        'abstract': { 'value': f'This submission shows the submission fee when: {title}' },
                        'authors': {
                            'value': [
                                { 'fullname': 'AuthorOne Fees', 'username': '~AuthorOne_Fees1', 'institutions': [{ 'domain': 'fees.cc', 'country': 'US' }] },
                                { 'fullname': 'AuthorTwo Fees', 'username': '~AuthorTwo_Fees1', 'institutions': [{ 'domain': 'fees.cc', 'country': 'US' }] }
                            ]
                        },
                        'keywords': { 'value': ['machine learning'] },
                        'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                        'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' }
                    }
                )
            )

        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Submission', count=18)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        assert [submission.content['title']['value'] for submission in submissions] == self.titles

        pc_client = openreview.api.OpenReviewClient(username='programchair@fees.cc', password=helpers.strong_password)
        submission_invitation = pc_client.get_invitation(f'{venue_id}/-/Submission')

        edit = pc_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Submission/Dates',
            content={
                'activation_date': { 'value': submission_invitation.cdate },
                'due_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now() - datetime.timedelta(hours=3)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        assert pc_client.get_invitation(f'{venue_id}/-/Submission').expdate < openreview.tools.datetime_millis(datetime.datetime.now())

    def test_no_fee_invitation(self, openreview_client, helpers, selenium, request_page):

        venue_id = self.venue_id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@fees.cc', password=helpers.strong_password)
        submission = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', number=1)[0]

        assert author_one_client.get_invitations(replyForum=submission.id, type='payment', expired=True) == []

        request_page(selenium, f'http://localhost:3030/forum?id={submission.id}', author_one_client, by=By.CLASS_NAME, wait_for_element='forum-note')
        actions = selenium.find_element(By.CLASS_NAME, 'top-level-actions').text
        assert [label for label in self.payment_labels if label in actions] == []

        request_page(selenium, 'http://localhost:3030/payments', author_one_client, by=By.TAG_NAME, wait_for_element='h1')
        empty_message = WebDriverWait(selenium, 10).until(EC.presence_of_element_located((By.CLASS_NAME, 'empty-message')))
        assert empty_message.text == 'No submission fees for papers you are an author of'

    def test_enable_submission_fee(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        pc_client = openreview.api.OpenReviewClient(username='programchair@fees.cc', password=helpers.strong_password)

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

        openreview_client.post_invitation_edit(
            invitations='openreview.net/Template/-/Fee_Waiver',
            signatures=[support_group_id],
            content={
                'venue_id': { 'value': venue_id },
                'name': { 'value': 'Fee_Waiver' },
                'payment_name': { 'value': 'Submission_Fee_Payment' },
                'submission_name': { 'value': 'Submission' }
            }
        )

        edit = openreview_client.post_invitation_edit(
            invitations='openreview.net/Template/-/Submission_Fee_Payment',
            signatures=[support_group_id],
            content={
                'venue_id': { 'value': venue_id },
                'name': { 'value': 'Submission_Fee_Payment' },
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=1)) },
                'due_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=2)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=2, minutes=30)) },
                'amount': { 'value': 2000 },
                'currency': { 'value': 'USD' },
                'country_fees': { 'value': {} },
                'waiver_name': { 'value': 'Fee_Waiver' },
                'submission_name': { 'value': 'Submission' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=f'{venue_id}/-/Submission_Fee_Payment-0-1', count=1)

        fee_invitations = openreview_client.get_all_invitations(invitation=f'{venue_id}/-/Submission_Fee_Payment')
        assert len(fee_invitations) == 18
        assert all(fee_invitation.content['amount']['value'] == 2000 for fee_invitation in fee_invitations)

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

        assert openreview_client.get_invitation(f'{venue_id}/Submission18/-/Withdrawal')
        assert openreview_client.get_invitation(f'{venue_id}/Submission18/-/Desk_Rejection')

    def test_open_fee_scenarios(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@fees.cc', password=helpers.strong_password)
        author_two_client = openreview.api.OpenReviewClient(username='authortwo@fees.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@fees.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        for number in [1, 3, 4, 5]:
            checkout = author_one_client.checkout_payment(invitation=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment', payment=Payment(note=submissions[number - 1].id))
            helpers.await_queue_edit(openreview_client, edit_id=checkout['paymentId'], count=1)

        for number in [1, 3, 4]:
            payment = openreview_client.get_payments(note=submissions[number - 1].id)[0]
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status='paid')
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=2)

        for number, status in [(3, 'disputed'), (4, 'refunded')]:
            payment = openreview_client.get_payments(note=submissions[number - 1].id)[0]
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status=status)
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=3)

        pc_client.post_note_edit(
            invitation=f'{venue_id}/-/Fee_Waiver',
            signatures=[venue_id],
            note=openreview.api.Note(
                forum=submissions[1].id,
                replyto=submissions[1].id,
                content={ 'comment': { 'value': 'Waived by the program chairs' } }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Fee_Waiver', count=1)
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission2/-/Submission_Fee_Payment', count=1)

        withdraw_note = author_two_client.post_note_edit(
            invitation=f'{venue_id}/Submission7/-/Withdrawal',
            signatures=[f'{venue_id}/Submission7/Authors'],
            note=openreview.api.Note(
                content={
                    'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Withdrawn_Submission', count=1)
        helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        assert openreview_client.get_invitation(f'{venue_id}/Submission7/-/Submission_Fee_Payment').ddate <= openreview.tools.datetime_millis(datetime.datetime.now())

        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/Submission7/-/Submission_Fee_Payment',
                ddate={ 'delete': True }
            )
        )

        fee_invitation = author_one_client.get_invitation(f'{venue_id}/Submission7/-/Submission_Fee_Payment')
        assert fee_invitation.ddate is None
        assert fee_invitation.expdate > openreview.tools.datetime_millis(datetime.datetime.now())

        assert { submission.number: openreview_client.get_note(submission.id).content['venueid']['value'] for submission in submissions[:7] } == {
            1: f'{venue_id}/Submission',
            2: f'{venue_id}/Submission',
            3: f'{venue_id}/Submission',
            4: f'{venue_id}/Submission',
            5: f'{venue_id}/Submission',
            6: f'{venue_id}/Submission',
            7: f'{venue_id}/Withdrawn_Submission'
        }

        assert { submission.number: [payment.status for payment in author_two_client.get_payments(note=submission.id)] for submission in submissions[:7] } == {
            1: ['paid'],
            2: ['waived'],
            3: ['disputed'],
            4: ['refunded'],
            5: ['pending'],
            6: [],
            7: []
        }

        assert author_two_client.get_payments(note=submissions[4].id)[0].signature == '~AuthorOne_Fees1'

    def test_expired_fee_scenarios(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@fees.cc', password=helpers.strong_password)
        author_two_client = openreview.api.OpenReviewClient(username='authortwo@fees.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@fees.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        for number in [8, 10, 11]:
            checkout = author_one_client.checkout_payment(invitation=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment', payment=Payment(note=submissions[number - 1].id))
            helpers.await_queue_edit(openreview_client, edit_id=checkout['paymentId'], count=1)

        for number in [8, 10]:
            payment = openreview_client.get_payments(note=submissions[number - 1].id)[0]
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status='paid')
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=2)

        payment = openreview_client.get_payments(note=submissions[9].id)[0]
        openreview_client.post_payment_edit(
            invitation=f'{venue_id}/-/Edit',
            signature=support_group_id,
            readers=payment.readers,
            payment=Payment(id=payment.id, status='refunded')
        )
        helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=3)

        pc_client.post_note_edit(
            invitation=f'{venue_id}/-/Fee_Waiver',
            signatures=[venue_id],
            note=openreview.api.Note(
                forum=submissions[8].id,
                replyto=submissions[8].id,
                content={ 'comment': { 'value': 'Waived by the program chairs' } }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Fee_Waiver', count=2)
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission9/-/Submission_Fee_Payment', count=1)

        closing_date = openreview.tools.datetime_millis(datetime.datetime.now() - datetime.timedelta(minutes=1))
        for number in [8, 9, 10, 11, 12, 13]:
            openreview_client.post_invitation_edit(
                invitations=f'{venue_id}/-/Edit',
                signatures=[venue_id],
                invitation=openreview.api.Invitation(
                    id=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment',
                    duedate=closing_date,
                    expdate=closing_date
                )
            )

        assert [openreview_client.get_invitation(f'{venue_id}/Submission{number}/-/Submission_Fee_Payment').expdate for number in [8, 9, 10, 11, 12, 13]] == [closing_date] * 6
        assert openreview_client.get_invitation(f'{venue_id}/Submission7/-/Submission_Fee_Payment').expdate > closing_date

        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation FEES.cc/2027/Conference/Submission12/-/Submission_Fee_Payment has expired'):
            author_one_client.checkout_payment(invitation=f'{venue_id}/Submission12/-/Submission_Fee_Payment', payment=Payment(note=submissions[11].id))

        withdraw_note = author_two_client.post_note_edit(
            invitation=f'{venue_id}/Submission13/-/Withdrawal',
            signatures=[f'{venue_id}/Submission13/Authors'],
            note=openreview.api.Note(
                content={
                    'withdrawal_confirmation': { 'value': 'I have read and agree with the venue\'s withdrawal policy on behalf of myself and my co-authors.' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=withdraw_note['id'])
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Withdrawn_Submission', count=2)
        helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        assert openreview_client.get_note(submissions[12].id).content['venueid']['value'] == f'{venue_id}/Withdrawn_Submission'
        assert openreview_client.get_invitation(f'{venue_id}/Submission13/-/Submission_Fee_Payment').ddate is None

        assert { submission.number: [payment.status for payment in author_two_client.get_payments(note=submission.id)] for submission in submissions[7:13] } == {
            8: ['paid'],
            9: ['waived'],
            10: ['refunded'],
            11: ['pending'],
            12: [],
            13: []
        }

    def test_deleted_fee_scenarios(self, openreview_client, helpers):

        venue_id = self.venue_id
        support_group_id = openreview_client.get_group('openreview.net/Support').id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@fees.cc', password=helpers.strong_password)
        author_two_client = openreview.api.OpenReviewClient(username='authortwo@fees.cc', password=helpers.strong_password)
        pc_client = openreview.api.OpenReviewClient(username='programchair@fees.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        for number in [14, 16, 17]:
            checkout = author_one_client.checkout_payment(invitation=f'{venue_id}/Submission{number}/-/Submission_Fee_Payment', payment=Payment(note=submissions[number - 1].id))
            helpers.await_queue_edit(openreview_client, edit_id=checkout['paymentId'], count=1)

        for number in [14, 16]:
            payment = openreview_client.get_payments(note=submissions[number - 1].id)[0]
            openreview_client.post_payment_edit(
                invitation=f'{venue_id}/-/Edit',
                signature=support_group_id,
                readers=payment.readers,
                payment=Payment(id=payment.id, status='paid')
            )
            helpers.await_queue_edit(openreview_client, edit_id=payment.id, count=2)

        pc_client.post_note_edit(
            invitation=f'{venue_id}/-/Fee_Waiver',
            signatures=[venue_id],
            note=openreview.api.Note(
                forum=submissions[14].id,
                replyto=submissions[14].id,
                content={ 'comment': { 'value': 'Waived by the program chairs' } }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Fee_Waiver', count=3)
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/Submission15/-/Submission_Fee_Payment', count=1)

        for withdrawal_count, number in enumerate([14, 16, 17], start=3):
            withdraw_note = author_two_client.post_note_edit(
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
            helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        for desk_rejection_count, number in enumerate([15, 18], start=1):
            desk_reject_note = pc_client.post_note_edit(
                invitation=f'{venue_id}/Submission{number}/-/Desk_Rejection',
                signatures=[f'{venue_id}/Program_Chairs'],
                note=openreview.api.Note(
                    content={
                        'desk_reject_comments': { 'value': 'The submission is out of scope.' }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=desk_reject_note['id'])
            helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Desk_Rejected_Submission', count=desk_rejection_count)

        now = openreview.tools.datetime_millis(datetime.datetime.now())
        for number in [14, 15, 16, 17, 18]:
            assert openreview_client.get_invitation(f'{venue_id}/Submission{number}/-/Submission_Fee_Payment').ddate <= now

        assert [payment.status for payment in author_two_client.get_payments(note=submissions[16].id)] == ['expired']

        payment = openreview_client.get_payments(note=submissions[15].id)[0]
        openreview_client.post_payment_edit(
            invitation=f'{venue_id}/-/Edit',
            signature=support_group_id,
            readers=payment.readers,
            payment=Payment(id=payment.id, status='disputed')
        )

        payment = openreview_client.get_payments(note=submissions[16].id)[0]
        openreview_client.post_payment_edit(
            invitation=f'{venue_id}/-/Edit',
            signature=support_group_id,
            readers=payment.readers,
            payment=Payment(id=payment.id, status='pending')
        )

        assert { submission.number: openreview_client.get_note(submission.id).content['venueid']['value'] for submission in submissions[13:] } == {
            14: f'{venue_id}/Withdrawn_Submission',
            15: f'{venue_id}/Desk_Rejected_Submission',
            16: f'{venue_id}/Withdrawn_Submission',
            17: f'{venue_id}/Withdrawn_Submission',
            18: f'{venue_id}/Desk_Rejected_Submission'
        }

        assert { submission.number: [payment.status for payment in author_two_client.get_payments(note=submission.id)] for submission in submissions[13:] } == {
            14: ['paid'],
            15: ['waived'],
            16: ['disputed'],
            17: ['pending'],
            18: []
        }

    def test_forum_page(self, openreview_client, helpers, selenium, request_page):

        venue_id = self.venue_id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@fees.cc', password=helpers.strong_password)
        author_two_client = openreview.api.OpenReviewClient(username='authortwo@fees.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        expected_labels = {
            1: 'Fee paid',
            2: 'Fee waived',
            3: 'Payment Failed',
            4: 'Payment Failed',
            5: 'Continue Payment',
            6: 'Pay Submission Fee',
            7: None,
            8: 'Fee paid',
            9: 'Fee waived',
            10: 'Payment Failed',
            11: 'Payment in Progress',
            12: None,
            13: None,
            14: None,
            15: None,
            16: None,
            17: None,
            18: None
        }

        shown_labels = {}
        for submission in submissions:
            request_page(selenium, f'http://localhost:3030/forum?id={submission.id}', author_one_client, by=By.CLASS_NAME, wait_for_element='forum-note')
            if expected_labels[submission.number]:
                WebDriverWait(selenium, 10).until(EC.text_to_be_present_in_element((By.CLASS_NAME, 'top-level-actions'), expected_labels[submission.number]))
            actions = selenium.find_element(By.CLASS_NAME, 'top-level-actions').text
            shown_labels[submission.number] = [label for label in self.payment_labels if label in actions]
            if submission.number == 6:
                assert 'Pay Submission Fee ($20.00)' in actions

        assert shown_labels == { number: [label] if label else [] for number, label in expected_labels.items() }

        expected_co_author_labels = {
            5: 'Cancel Payment',
            11: 'Payment in Progress'
        }

        shown_co_author_labels = {}
        for number, label in expected_co_author_labels.items():
            request_page(selenium, f'http://localhost:3030/forum?id={submissions[number - 1].id}', author_two_client, by=By.CLASS_NAME, wait_for_element='forum-note')
            WebDriverWait(selenium, 10).until(EC.text_to_be_present_in_element((By.CLASS_NAME, 'top-level-actions'), label))
            actions = selenium.find_element(By.CLASS_NAME, 'top-level-actions').text
            shown_co_author_labels[number] = [label for label in self.payment_labels if label in actions]

        assert shown_co_author_labels == { number: [label] for number, label in expected_co_author_labels.items() }

    def test_payments_page(self, openreview_client, helpers, selenium, request_page):

        venue_id = self.venue_id

        author_one_client = openreview.api.OpenReviewClient(username='authorone@fees.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')

        expected_fees = {
            1: ('Settled', ['Fee paid']),
            2: ('Settled', ['Fee waived']),
            3: ('Pending', ['Payment failed']),
            4: ('Pending', ['Payment failed']),
            5: ('Pending', ['Payment in progress', 'Cancel Payment']),
            6: ('Pending', []),
            7: None,
            8: ('Settled', ['Fee paid']),
            9: ('Settled', ['Fee waived']),
            10: ('Pending', ['Payment failed']),
            11: ('Pending', ['Payment in progress']),
            12: None,
            13: None,
            14: ('Settled', ['Fee paid', 'Withdrawn']),
            15: ('Settled', ['Fee waived', 'Desk rejected']),
            16: None,
            17: None,
            18: None
        }
        fee_tags = ['Fee paid', 'Fee waived', 'Payment failed', 'Payment in progress', 'Cancel Payment', 'Withdrawn', 'Desk rejected']

        request_page(selenium, 'http://localhost:3030/payments', author_one_client, by=By.TAG_NAME, wait_for_element='h1')
        WebDriverWait(selenium, 10).until(EC.presence_of_element_located((By.XPATH, "//h4[text()='Settled']")))

        shown_fees = {}
        payable_numbers = []
        for submission in submissions:
            links = selenium.find_elements(By.CSS_SELECTOR, f'a[href="/forum?id={submission.id}"]')
            if not links:
                shown_fees[submission.number] = None
                continue
            section = links[0].find_element(By.XPATH, 'preceding::h4[1]').text
            row = links[0].find_element(By.XPATH, './ancestor::div[1]').text.replace(submission.content['title']['value'], '')
            shown_fees[submission.number] = (section, [tag for tag in fee_tags if tag in row])
            if section == 'Pending' and links[0].find_element(By.XPATH, './ancestor::div[2]//input[@type="checkbox"]').is_enabled():
                payable_numbers.append(submission.number)

        assert shown_fees == expected_fees
        assert payable_numbers == [6]
