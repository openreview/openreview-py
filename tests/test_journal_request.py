import datetime
import openreview
import pytest
from selenium.webdriver.common.by import By
import re
from openreview.api import OpenReviewClient
from openreview.api import Invitation
from openreview.api import Note
from openreview.journal import JournalRequest

class TestJournalRequest():

    @pytest.fixture(scope='class')
    def journal(self, openreview_client):

        requests = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'TJ22' })

        return JournalRequest.get_journal(openreview_client, requests[0].id)

    @pytest.fixture(scope='class')
    def journal_number(self, openreview_client):

        requests = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'TJ22' })

        return requests[0].number

    def test_journal_setup(self, openreview_client, helpers, journal_request):

        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'

        assert journal_request.support_group.id == support_group_id
        journal_request_invitation = openreview_client.get_invitation(id = support_group_id + '/-/Journal_Request')
        assert journal_request_invitation

        request_form = openreview_client.post_note_edit(invitation= support_group_id + '/-/Journal_Request',
            signatures = [support_group_id],
            note = Note(
                signatures = [support_group_id],
                content = {
                    'official_venue_name': {'value': 'Test Journal 2022'},
                    'abbreviated_venue_name' : {'value': 'TJ22'},
                    'contact_info': {'value': 'test@venue.org'},
                    'support_role': {'value': 'support_role@mail.com' },
                    'editors': {'value': ['editor1@mail.com', 'editor2@mail.com'] },
                    'website': {'value': 'testjournal.org' }
                }
            ))

        helpers.await_queue_edit(openreview_client, request_form['id'])

        deployment_edit = openreview_client.post_note_edit(invitation = support_group_id + '/-/Journal_Request_Deployment',
            signatures = [support_group_id],
            note = Note(
                id = request_form['note']['id'],
                content = {
                    'venue_id': {'value': 'TJ22'}
                }
            ))

        helpers.await_queue_edit(openreview_client, deployment_edit['id'])

    def test_journal_deployment(self, openreview_client, test_client, selenium, request_page, helpers):

        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'

        expdate = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days = 10))

        request_form = openreview_client.post_note_edit(invitation = support_group_id + '/-/Journal_Request',
            signatures = [support_group_id],
            note = Note(
                signatures = [support_group_id],
                content = {
                    'official_venue_name': {'value': 'Test Journal 2040'},
                    'abbreviated_venue_name' : {'value': 'TJ40'},
                    'contact_info': {'value': 'test@journal.org'},
                    'support_role': {'value': 'support_role@mail.com' },
                    'editors': {'value': ['editor1@mail.com', 'editor2@mail.com'] },
                    'website': {'value': 'testjournal.org' },
                    'settings': {
                        'value': {
                            'submission_deadline': expdate
                        }
                    }
                }
            ))

        helpers.await_queue_edit(openreview_client, request_form['id'])

        deployment_edit = openreview_client.post_note_edit(invitation = support_group_id + '/-/Journal_Request_Deployment',
            signatures = [support_group_id],
            note = Note(
                id = request_form['note']['id'],
                content = {
                    'venue_id': {'value': 'TJ40'}
                }
            ))

        helpers.await_queue_edit(openreview_client, deployment_edit['id'])
        request_page(selenium, 'http://localhost:3030/forum?id=' + request_form['note']['id'], openreview_client)

        helpers.create_user('support_role@mail.com', 'Support', 'Role')
        test_client = OpenReviewClient(username='support_role@mail.com', password=helpers.strong_password)

        request_page(selenium, 'http://localhost:3030/forum?id=' + request_form['note']['id'], openreview_client, by=By.CLASS_NAME, wait_for_element='invitations-container')
        invitations_container = selenium.find_element(By.CLASS_NAME, 'invitations-container')
        invitation_buttons = invitations_container.find_element(By.CLASS_NAME, 'invitation-buttons')
        buttons = invitation_buttons.find_elements(By.TAG_NAME, 'button')
        assert len(buttons) ==  4
        assert [btn for btn in buttons if btn.text == 'Comment']

        #check request form id is added to AE console
        AE_group = openreview_client.get_group('TJ40/Action_Editors')
        assert "var JOURNAL_REQUEST_ID = '{}';".format(request_form['note']['id']) in AE_group.web

        journal = JournalRequest.get_journal(openreview_client, request_form['note']['id'])
        journal.invitation_builder.expire_reviewer_responsibility_invitations()
        journal.invitation_builder.expire_assignment_availability_invitations()

        submission_inv = openreview_client.get_invitation('TJ40/-/Submission')
        assert submission_inv and submission_inv.expdate == expdate

        ## The EICs open and close submissions through the Dates sub-invitation
        cdate = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days = 5))
        new_expdate = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days = 30))

        openreview_client.post_invitation_edit(
            invitations='TJ40/-/Submission/Dates',
            signatures=['TJ40'],
            content={
                'activation_date': { 'value': cdate },
                'expiration_date': { 'value': new_expdate }
            }
        )

        submission_inv = openreview_client.get_invitation('TJ40/-/Submission')
        assert submission_inv.cdate == cdate
        assert submission_inv.expdate == new_expdate

    def test_journal_reviewer_recruitment(self, openreview_client, selenium, request_page, helpers, journal_request, journal, journal_number):

        rev_template = '''Hi {{fullname}},

Greetings! You have been nominated by the program chair committee of TJ22 to serve as reviewer.

{{invitation_url}}

Cheers!
TJ22 Editors-in-Chief
'''
        journal_request.setup_recruitment_invitations(journal.request_form_id, reviewer_template=rev_template)

        test_client = OpenReviewClient(username='support_role@mail.com', password=helpers.strong_password)

        request_page(selenium, 'http://localhost:3030/forum?id={}'.format(journal.request_form_id), test_client, by=By.CLASS_NAME, wait_for_element='invitations-container')
        invitations_container = selenium.find_element(By.CLASS_NAME, 'invitations-container')
        invitation_buttons = invitations_container.find_element(By.CLASS_NAME, 'invitation-buttons')
        buttons = invitation_buttons.find_elements(By.TAG_NAME, 'button')
        assert len(buttons) ==  3

        assert [btn for btn in buttons if btn.text == 'Reviewer Recruitment']

        invitation = test_client.get_invitation(id=f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment')
        assert 'Hi {{fullname}},\n\nGreetings! You have been nominated by the program chair committee of TJ22' in invitation.edit['note']['content']['email_content']['value']['param']['default']
        assert invitation.signatures == ['TJ22']

        helpers.create_user('reviewer_journal2@mail.com', 'Second', 'Reviewer')

        #add reviewer to invited group
        openreview_client.add_members_to_group('TJ22/Reviewers/Invited', 'reviewer_journal3@mail.com')

        # allow to reinvite a reviewer who has already been invited
        reviewer_details = { 'value': '''reviewer_journal1@mail.com, First Reviewer\n~Second_Reviewer1\nreviewer_journal3@mail.com'''}
        recruitment_note = test_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment',
            signatures = ['~Support_Role1'],
            note = Note(
                content = {
                    'title': { 'value': 'Recruitment' },
                    'invitee_details': reviewer_details,
                    'email_subject': { 'value': '[TJ22] Invitation to serve as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated by the program chair committee of TJ22 to serve as reviewer.\n\n{{invitation_url}}\n\nCheers!'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~Support_Role1']
            ))
        assert recruitment_note

        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        invited_group = openreview_client.get_group('TJ22/Reviewers/Invited')
        assert invited_group
        assert len(invited_group.members) == 3
        assert 'reviewer_journal1@mail.com' in invited_group.members
        assert '~Second_Reviewer1' in invited_group.members
        assert 'reviewer_journal3@mail.com' in invited_group.members

        messages = openreview_client.get_messages(to = 'reviewer_journal1@mail.com', subject = '[TJ22] Invitation to serve as Reviewer for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear First Reviewer,\n\nYou have been nominated by the program chair committee of TJ22 to serve as reviewer.')

        messages = openreview_client.get_messages(to = 'reviewer_journal2@mail.com', subject = '[TJ22] Invitation to serve as Reviewer for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear Second Reviewer,\n\nYou have been nominated by the program chair committee of TJ22 to serve as reviewer.')

        messages = openreview_client.get_messages(to = 'reviewer_journal3@mail.com')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear invitee,\n\nYou have been nominated by the program chair committee of TJ22 to serve as reviewer.')

        inv = f'openreview.net/Support/Journal_Request{journal_number}/-/Comment'
        recruitment_status = openreview_client.get_notes(invitation=inv, replyto=recruitment_note['note']['id'])

        assert recruitment_status
        assert recruitment_status[0].content['title']['value'] == 'Recruitment Status'
        assert '**Invited**: 3 Reviewer(s).' in recruitment_status[0].content['comment']['value']
        assert recruitment_status[0].signatures == ['TJ22']

        ## make sure recruitment templates are not overwitten
        requests = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'TJ22' })

        super_id = 'openreview.net'
        support_group_id = super_id + '/Support'
    
        request_form = openreview_client.post_note_edit(invitation= support_group_id + '/Journal_Request' + str(requests[0].number) + '/-/Revision',
            signatures = [support_group_id],
            note = Note(
                id = requests[0].id,
                signatures = [support_group_id],
                content = {
                    'official_venue_name': {'value': 'Test Journal 2022'},
                    'abbreviated_venue_name' : {'value': 'TJ22'},
                    'contact_info': {'value': 'test@venue.org'},
                    'support_role': {'value': 'support_role@mail.com' },
                    'editors': {'value': ['editor1@mail.com', 'editor2@mail.com'] },
                    'website': {'value': 'www.testjournal.org' }
                }
            ))

        helpers.await_queue_edit(openreview_client, request_form['id'])

        invitation = test_client.get_invitation(id=f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment')
        assert 'Hi {{fullname}},\n\nGreetings! You have been nominated by the program chair committee of TJ22' in invitation.edit['note']['content']['email_content']['value']['param']['default']


    def test_journal_action_editor_recruitment(self, openreview_client, selenium, request_page, helpers, journal, journal_number):

        test_client = OpenReviewClient(username='support_role@mail.com', password=helpers.strong_password)

        invitation = test_client.get_invitation(id=f'openreview.net/Support/Journal_Request{journal_number}/-/Action_Editor_Recruitment')
        assert 'Dear {{fullname}},\n\nYou have been nominated by the program chair committee of TJ22' in invitation.edit['note']['content']['email_content']['value']['param']['default']
        assert invitation.signatures == ['TJ22']

        #add ae to invited group
        openreview_client.add_members_to_group('TJ22/Action_Editors/Invited', 'ae_journal1@mail.com')

        #add ae to action editors group
        openreview_client.add_members_to_group('TJ22/Action_Editors', 'already_actioneditor@mail.com')

        ae_details = { 'value': '''ae_journal1@mail.com, First AE\nae_journal2@mail.com, Second AE\nnewactioneditor@mail.com;, New AE\nae_journal3@mail.com, Third AE\nalready_actioneditor@mail.com, Action Editor'''}
        recruitment_note = test_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Action_Editor_Recruitment',
            signatures = ['~Support_Role1'],
            note = Note(
                content = {
                    'title': { 'value': 'Recruitment' },
                    'invitee_details': ae_details,
                    'email_subject': { 'value': '[TJ22] Invitation to serve as {{role}} for TJ22' },
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated by the program chair committee of TJ22 to serve as {{role}}.\n\n{{invitation_url}}\n\nCheers!'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~Support_Role1']
            ))
        assert recruitment_note

        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        messages = openreview_client.get_messages(to = 'ae_journal1@mail.com', subject = '[TJ22] Invitation to serve as Action Editor for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear First AE,\n\nYou have been nominated by the program chair committee of TJ22 to serve as Action Editor.')

        messages = openreview_client.get_messages(to = 'already_actioneditor@mail.com')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to = 'ae_journal2@mail.com', subject = '[TJ22] Invitation to serve as Action Editor for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear Second AE,\n\nYou have been nominated by the program chair committee of TJ22 to serve as Action Editor.')

        messages = openreview_client.get_messages(to = 'ae_journal3@mail.com', subject = '[TJ22] Invitation to serve as Action Editor for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear Third AE,\n\nYou have been nominated by the program chair committee of TJ22 to serve as Action Editor.')

        inv = f'openreview.net/Support/Journal_Request{journal_number}/-/Comment'
        recruitment_status = openreview_client.get_notes(invitation=inv, replyto=recruitment_note['note']['id'])

        assert recruitment_status
        assert recruitment_status[0].content['title']['value'] == 'Recruitment Status'
        assert '**Invited**: 3 Action Editor(s).' in recruitment_status[0].content['comment']['value']
        assert recruitment_status[0].signatures == ['TJ22']
        assert 'No recruitment invitation was sent to the following users because they are already members of the Action Editor group:' in recruitment_status[0].content['comment']['value']
        assert "'InvalidGroup': ['newactioneditor@mail.com;']" in recruitment_status[0].content['comment']['value']

    def test_journal_reviewer_recruitment_by_ae(self, openreview_client, selenium, request_page, helpers, journal, journal_number):

        #add aes to action editors group
        openreview_client.add_members_to_group('TJ22/Action_Editors', ['ae_journal1@mail.com', 'ae_journal2@mail.com'])

        helpers.create_user('ae_journal1@mail.com', 'First', 'AE')
        ae_client = OpenReviewClient(username='ae_journal1@mail.com', password=helpers.strong_password)
        helpers.create_user('ae_journal2@mail.com', 'Second', 'AE')

        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Edit',
            signatures=['~Super_User1'],
            invitation=Invitation(
                id='TJ22/-/Preferred_Emails',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 2000,
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id='TJ22/-/Preferred_Emails-0-0', count=2)

        assert [edge.tail for edge in openreview_client.get_edges(invitation='TJ22/-/Preferred_Emails', head='~First_AE1')] == ['ae_journal1@mail.com']
        assert [edge.tail for edge in openreview_client.get_edges(invitation='TJ22/-/Preferred_Emails', head='~Second_AE1')] == ['ae_journal2@mail.com']

        request_page(selenium, 'http://localhost:3030/forum?id={}'.format(journal.request_form_id), ae_client, by=By.CLASS_NAME, wait_for_element='invitations-container')
        invitations_container = selenium.find_element(By.CLASS_NAME, 'invitations-container')
        invitation_buttons = invitations_container.find_element(By.CLASS_NAME, 'invitation-buttons')
        buttons = invitation_buttons.find_elements(By.TAG_NAME, 'button')
        assert len(buttons) == 1
        assert [btn for btn in buttons if btn.text == 'Reviewer Recruitment by AE']

        recruitment_note = ae_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE',
            signatures = ['~First_AE1'],
            note = Note(
                content = {
                    'invitee_name': { 'value': 'New Reviewer'},
                    'invitee_email': { 'value': 'new_reviewer@mail.com'},
                    'email_subject': { 'value': '[TJ22] Invitation to act as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated to serve as reviewer for TJ22 by {{inviter}}.\n\n{{invitation_url}}\n\nCheers!\n{{inviter}}'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~First_AE1']
            ))
        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        recruitment_note = openreview_client.get_note(recruitment_note['note']['id'])
        assert recruitment_note.readers == ['openreview.net/Support', 'TJ22', '~First_AE1']

        messages = openreview_client.get_messages(to = 'new_reviewer@mail.com', subject = '[TJ22] Invitation to act as Reviewer for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['text'].startswith('Dear New Reviewer,\n\nYou have been nominated to serve as reviewer for TJ22 by First AE.')
        assert messages[0]['content']['replyTo'] == 'ae_journal1@mail.com'

        inv = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment'
        recruitment_status = ae_client.get_notes(invitation=inv, replyto=recruitment_note.id)

        assert recruitment_status
        assert recruitment_status[0].content['title']['value'] == 'Recruitment Status'
        assert '**Invited**: 1 reviewer' in recruitment_status[0].content['comment']['value']
        assert recruitment_status[0].readers == ['openreview.net/Support', 'TJ22', '~First_AE1']
        assert recruitment_status[0].signatures == ['TJ22']
        assert openreview_client.get_invitation(f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE').signatures == ['TJ22']

        # catch group not found error
        recruitment_note = ae_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE',
            signatures = ['~First_AE1'],
            note = Note(
                content = {
                    'invitee_name': { 'value': 'New Reviewer'},
                    'invitee_email': { 'value': 'new_reviewer@mail.com;'},
                    'email_subject': { 'value': '[TJ22] Invitation to act as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated to serve as reviewer for TJ22 by {{inviter}}.\n\n{{invitation_url}}\n\nCheers!\n{{inviter}}'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~First_AE1']
            ))
        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        recruitment_note = openreview_client.get_note(recruitment_note['note']['id'])
        assert recruitment_note.readers == ['openreview.net/Support', 'TJ22', '~First_AE1']

        inv = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment'
        recruitment_status = ae_client.get_notes(invitation=inv, replyto=recruitment_note.id)

        assert recruitment_status
        assert recruitment_status[0].content['title']['value'] == 'Recruitment Status'
        assert '**Invited**: 0 reviewer' in recruitment_status[0].content['comment']['value']
        assert "'InvalidGroup': ['new_reviewer@mail.com;']" in recruitment_status[0].content['comment']['value']
        assert recruitment_status[0].readers == ['openreview.net/Support', 'TJ22', '~First_AE1']

        ae2_client = OpenReviewClient(username='ae_journal2@mail.com', password=helpers.strong_password)

        #re-invite reviewer by another AE
        recruitment_note = ae2_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE',
            signatures = ['~Second_AE1'],
            note = Note(
                content = {
                    'invitee_name': { 'value': 'New Reviewer'},
                    'invitee_email': { 'value': 'new_reviewer@mail.com'},
                    'email_subject': { 'value': '[TJ22] Invitation to act as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated to serve as reviewer for TJ22 by {{inviter}}.\n\{{invitation_url}}\n\nCheers!\n{{inviter}}'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~Second_AE1']
            ))
        assert recruitment_note

        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        recruitment_note = openreview_client.get_note(recruitment_note['note']['id'])
        assert recruitment_note.readers == ['openreview.net/Support', 'TJ22', '~Second_AE1']

        ## the API does not guarantee the order of the messages, sort them by creation date
        messages = sorted(openreview_client.get_messages(to = 'new_reviewer@mail.com', subject = '[TJ22] Invitation to act as Reviewer for TJ22'), key = lambda message: message['cdate'])
        assert len(messages) == 2
        assert messages[1]['content']['text'].startswith('Dear New Reviewer,\n\nYou have been nominated to serve as reviewer for TJ22 by Second AE.')
        assert messages[1]['content']['replyTo'] == 'ae_journal2@mail.com'

        inv = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment'
        recruitment_status = ae2_client.get_notes(invitation=inv, replyto=recruitment_note.id)

        assert recruitment_status
        assert recruitment_status[0].content['title']['value'] == 'Recruitment Status'
        assert '**Invited**: 1 reviewer' in recruitment_status[0].content['comment']['value']
        assert recruitment_status[0].readers == ['openreview.net/Support', 'TJ22', '~Second_AE1']

        #decline reviewer invitation
        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=False)

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=1)
        helpers.await_queue_edit(openreview_client, invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment', count=4)

        #check recruitment response posted as reply of lastest recruitment note
        # recruitment_response = openreview_client.get_notes(invitation=inv, replyto=recruitment_note['note']['id'], sort='tcdate:desc')[0]
        # assert recruitment_response
        # assert 'The user new_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' in recruitment_response.content['comment']['value']

        #check email sent only to latest AE to invite this reviewer
        messages = openreview_client.get_messages(subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022')
        assert len(messages) == 1
        assert messages[0]['content']['to'] == 'ae_journal2@mail.com'
        assert 'The user new_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' in messages[0]['content']['text']

        recruitment_note = ae2_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE',
            signatures = ['~Second_AE1'],
            note = Note(
                content = {
                    'invitee_name': { 'value': 'New Reviewer'},
                    'invitee_email': { 'value': 'new_reviewer@mail.com'},
                    'email_subject': { 'value': '[TJ22] Invitation to act as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated to serve as reviewer for TJ22 by {{inviter}}.\n\n{{invitation_url}}\n\nCheers!\n{{inviter}}'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~Second_AE1']
            ))
        assert recruitment_note

        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        #check reviewer received another invitation even after declining
        messages = sorted(openreview_client.get_messages(to = 'new_reviewer@mail.com', subject = '[TJ22] Invitation to act as Reviewer for TJ22'), key = lambda message: message['cdate'])
        assert len(messages) == 3
        assert messages[2]['content']['text'].startswith('Dear New Reviewer,\n\nYou have been nominated to serve as reviewer for TJ22 by Second AE.')
        assert messages[2]['content']['replyTo'] == 'ae_journal2@mail.com'

        #accept reviewer invitation
        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)        

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=2)
        helpers.await_queue_edit(openreview_client, invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment', count=6)

        #check recruitment response posted as reply of lastest recruitment note
        recruitment_response = openreview_client.get_notes(invitation=inv, replyto=recruitment_note['note']['id'], sort='tcdate:desc')
        assert recruitment_response and len(recruitment_response) == 2
        assert recruitment_response[1].content['title']['value'] == 'Recruitment Status'
        assert recruitment_response[0].content['title']['value'] == 'New Recruitment Response'
        assert 'The user new_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in recruitment_response[0].content['comment']['value']

        #check AC was notified
        ae_messages = sorted(openreview_client.get_messages(subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022'), key = lambda message: message['cdate'])
        assert len(ae_messages) == 2
        assert ae_messages[1]['content']['to'] == 'ae_journal2@mail.com'
        assert 'The user new_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in ae_messages[1]['content']['text']

        #accept reviewer invitation again
        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True) 

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=3)
        #helpers.await_queue_edit(openreview_client, invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment', count=6)

        # #check no new note was posted
        recruitment_response = openreview_client.get_notes(invitation=inv, replyto=recruitment_note['note']['id'], sort='tcdate:desc')
        assert recruitment_response and len(recruitment_response) == 2
        assert recruitment_response[0].content['title']['value'] == 'New Recruitment Response'
        assert recruitment_response[0].readers == ['openreview.net/Support', 'TJ22', '~Second_AE1']
        assert 'The user new_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in recruitment_response[0].content['comment']['value']
        edits = openreview_client.get_note_edits(recruitment_response[0].id)
        assert edits and len(edits) == 1

        #check AC was NOT notified
        ae_messages = openreview_client.get_messages(subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022')
        assert len(ae_messages) == 2

        #decline reviewer invitation
        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]        
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=False)         

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=4)
        helpers.await_queue_edit(openreview_client, invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment', count=7)        

        #check recruitment response was updated
        recruitment_response = openreview_client.get_notes(invitation=inv, replyto=recruitment_note['note']['id'], sort='tcdate:desc')
        assert recruitment_response and len(recruitment_response) == 2
        assert recruitment_response[1].content['title']['value'] == 'Recruitment Status'
        assert recruitment_response[0].content['title']['value'] == 'New Recruitment Response'
        assert recruitment_response[0].readers == ['openreview.net/Support', 'TJ22', '~Second_AE1']
        assert 'The user new_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' in recruitment_response[0].content['comment']['value']
        references = openreview_client.get_note_edits(recruitment_response[0].id)
        assert references and len(references) == 2

        #check AC was notified
        ae_messages = openreview_client.get_messages(subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022')
        assert len(ae_messages) == 3
        assert ae_messages[2]['content']['to'] == 'ae_journal2@mail.com'
        assert 'The user new_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' in ae_messages[2]['content']['text']

        journal.invitation_builder.expire_reviewer_responsibility_invitations()
        journal.invitation_builder.expire_assignment_availability_invitations()

    def test_journal_recruitment_comment_invitation(self, openreview_client, selenium, request_page, helpers, journal_request, journal, journal_number):

        comment_invitation_id = f'openreview.net/Support/Journal_Request{journal_number}/-/Comment'
        recruitment_comment_invitation_id = f'openreview.net/Support/Journal_Request{journal_number}/-/Recruitment_Comment'

        comment_invitation = openreview_client.get_invitation(comment_invitation_id)
        assert comment_invitation.edit['note']['readers'] == { 'param': { 'enum': ['openreview.net/Support', 'TJ22'] } }

        recruitment_comment_invitation = openreview_client.get_invitation(recruitment_comment_invitation_id)
        assert recruitment_comment_invitation.invitees == ['TJ22', 'openreview.net/Support']
        assert recruitment_comment_invitation.edit['note']['readers'] == ['${{2/replyto}/readers}']

        with pytest.raises(openreview.OpenReviewException, match=r'must be equal to one of the allowed values'):
            openreview_client.post_note_edit(
                invitation = comment_invitation_id,
                signatures = ['TJ22'],
                note = Note(
                    forum = journal.request_form_id,
                    replyto = journal.request_form_id,
                    readers = ['openreview.net/Support', 'TJ22', '~First_AE1'],
                    content = {
                        'title': { 'value': 'Comment with an Action Editor as reader' },
                        'comment': { 'value': 'This comment should not be posted.' }
                    }
                ))

        helpers.create_user('ae_journal4@mail.com', 'Fourth', 'AE')
        openreview_client.add_members_to_group('TJ22/Action_Editors', '~Fourth_AE1')

        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Edit',
            signatures=['~Super_User1'],
            invitation=Invitation(
                id='TJ22/-/Preferred_Emails',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 2000,
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id='TJ22/-/Preferred_Emails-0-0', count=3)

        assert [edge.tail for edge in openreview_client.get_edges(invitation='TJ22/-/Preferred_Emails', head='~Fourth_AE1')] == ['ae_journal4@mail.com']

        ae_client = OpenReviewClient(username='ae_journal4@mail.com', password=helpers.strong_password)
        profile = ae_client.get_profile(ae_client.profile.id)
        profile.content['names'].append({
            'fullname': 'Fourth Editor',
            'preferred': False
        })
        ae_client.post_profile(profile)

        recruitment_note = ae_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE',
            signatures = ['~Fourth_Editor1'],
            note = Note(
                content = {
                    'invitee_name': { 'value': 'Another Reviewer'},
                    'invitee_email': { 'value': 'another_reviewer@mail.com'},
                    'email_subject': { 'value': '[TJ22] Invitation to act as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated to serve as reviewer for TJ22 by {{inviter}}.\n\n{{invitation_url}}\n\nCheers!\n{{inviter}}'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~Fourth_Editor1']
            ))
        helpers.await_queue_edit(openreview_client, recruitment_note['id'])

        recruitment_note = openreview_client.get_note(recruitment_note['note']['id'])
        assert recruitment_note.readers == ['openreview.net/Support', 'TJ22', '~Fourth_Editor1']

        recruitment_status = ae_client.get_notes(invitation=recruitment_comment_invitation_id, replyto=recruitment_note.id)
        assert len(recruitment_status) == 1
        assert recruitment_status[0].content['title']['value'] == 'Recruitment Status'
        assert '**Invited**: 1 reviewer' in recruitment_status[0].content['comment']['value']
        assert recruitment_status[0].readers == ['openreview.net/Support', 'TJ22', '~Fourth_Editor1']

        messages = openreview_client.get_messages(to = 'another_reviewer@mail.com', subject = '[TJ22] Invitation to act as Reviewer for TJ22')
        assert len(messages) == 1
        assert messages[0]['content']['replyTo'] == 'ae_journal4@mail.com'

        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=5)

        recruitment_response = ae_client.get_notes(invitation=recruitment_comment_invitation_id, replyto=recruitment_note.id, sort='tcdate:desc')
        assert len(recruitment_response) == 2
        assert recruitment_response[0].content['title']['value'] == 'New Recruitment Response'
        assert recruitment_response[0].readers == ['openreview.net/Support', 'TJ22', '~Fourth_Editor1']
        assert 'The user another_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in recruitment_response[0].content['comment']['value']

        for edit in openreview_client.get_note_edits(note_id=recruitment_response[0].id):
            helpers.await_queue_edit(openreview_client, edit_id=edit.id)

        ae_messages = openreview_client.get_messages(to = 'ae_journal4@mail.com', subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022')
        assert len(ae_messages) == 1
        assert 'The user another_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in ae_messages[0]['content']['text']

        helpers.respond_invitation(selenium, request_page, invitation_url, accept=False)

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=6)

        recruitment_response = ae_client.get_notes(invitation=recruitment_comment_invitation_id, replyto=recruitment_note.id, sort='tcdate:desc')
        assert len(recruitment_response) == 2
        assert recruitment_response[0].content['title']['value'] == 'New Recruitment Response'
        assert recruitment_response[0].readers == ['openreview.net/Support', 'TJ22', '~Fourth_Editor1']
        assert 'The user another_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' in recruitment_response[0].content['comment']['value']

        edits = openreview_client.get_note_edits(note_id=recruitment_response[0].id)
        assert len(edits) == 2
        for edit in edits:
            helpers.await_queue_edit(openreview_client, edit_id=edit.id)

        ae_messages = openreview_client.get_messages(to = 'ae_journal4@mail.com', subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022')
        assert len(ae_messages) == 2

        legacy_recruitment_note = ae_client.post_note_edit(
            invitation = f'openreview.net/Support/Journal_Request{journal_number}/-/Reviewer_Recruitment_by_AE',
            signatures = ['~Fourth_Editor1'],
            note = Note(
                content = {
                    'invitee_name': { 'value': 'Legacy Reviewer'},
                    'invitee_email': { 'value': 'legacy_reviewer@mail.com'},
                    'email_subject': { 'value': '[TJ22] Invitation to act as Reviewer for TJ22'},
                    'email_content': {'value': 'Dear {{fullname}},\n\nYou have been nominated to serve as reviewer for TJ22 by {{inviter}}.\n\n{{invitation_url}}\n\nCheers!\n{{inviter}}'}
                },
                forum = journal.request_form_id,
                replyto = journal.request_form_id,
                signatures = ['~Fourth_Editor1']
            ))
        helpers.await_queue_edit(openreview_client, legacy_recruitment_note['id'])
        legacy_recruitment_note = openreview_client.get_note(legacy_recruitment_note['note']['id'])

        openreview_client.post_invitation_edit(
            invitations = 'openreview.net/Support/-/Edit',
            readers = ['~Super_User1'],
            writers = ['~Super_User1'],
            signatures = ['~Super_User1'],
            invitation = Invitation(
                id = comment_invitation_id,
                edit = {
                    'note': {
                        'readers': { 'param': { 'enum': ['openreview.net/Support', 'TJ22', '~.*'] } }
                    }
                }
            )
        )

        legacy_response = openreview_client.post_note_edit(
            invitation = comment_invitation_id,
            signatures = ['TJ22'],
            note = Note(
                forum = journal.request_form_id,
                replyto = legacy_recruitment_note.id,
                readers = legacy_recruitment_note.readers,
                content = {
                    'title': { 'value': 'New Recruitment Response' },
                    'comment': { 'value': 'The user legacy_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' }
                }
            ))
        helpers.await_queue_edit(openreview_client, edit_id=legacy_response['id'])

        journal_request.setup_comment_invitation(journal.request_form_id)
        comment_invitation = openreview_client.get_invitation(comment_invitation_id)
        assert comment_invitation.edit['note']['readers'] == { 'param': { 'enum': ['openreview.net/Support', 'TJ22'] } }

        messages = openreview_client.get_messages(to = 'legacy_reviewer@mail.com', subject = '[TJ22] Invitation to act as Reviewer for TJ22')
        assert len(messages) == 1
        text = messages[0]['content']['text']
        invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation = 'TJ22/Reviewers/-/Recruitment', count=7)

        legacy_response = openreview_client.get_note(legacy_response['note']['id'])
        assert legacy_response.invitations == [comment_invitation_id]
        assert 'The user legacy_reviewer@mail.com has declined an invitation to be a reviewer for TJ22.' in legacy_response.content['comment']['value']
        assert len(openreview_client.get_note_edits(note_id=legacy_response.id)) == 1

        recruitment_response = ae_client.get_notes(invitation=recruitment_comment_invitation_id, replyto=legacy_recruitment_note.id, sort='tcdate:desc')
        assert len(recruitment_response) == 2
        assert recruitment_response[0].content['title']['value'] == 'New Recruitment Response'
        assert recruitment_response[0].readers == ['openreview.net/Support', 'TJ22', '~Fourth_Editor1']
        assert 'The user legacy_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in recruitment_response[0].content['comment']['value']

        for edit in openreview_client.get_note_edits(note_id=recruitment_response[0].id):
            helpers.await_queue_edit(openreview_client, edit_id=edit.id)

        assert len(openreview_client.get_notes(replyto=legacy_recruitment_note.id)) == 3

        ae_messages = openreview_client.get_messages(to = 'ae_journal4@mail.com', subject = 'A new recruitment response has been posted to your journal request: Test Journal 2022')
        assert len(ae_messages) == 4
        assert [message for message in ae_messages if 'The user legacy_reviewer@mail.com has accepted an invitation to be a reviewer for TJ22.' in message['content']['text']]

    def test_form_fields_sub_invitations(self, openreview_client, helpers, journal):

        for invitation_id in [
            'TJ22/-/Submission/Form_Fields',
            'TJ22/-/Submission/Dates',
            'TJ22/-/Review/Form_Fields',
            'TJ22/-/Official_Recommendation/Form_Fields',
            'TJ22/-/Decision/Form_Fields',
            'TJ22/-/Revision/Form_Fields',
            'TJ22/-/Camera_Ready_Revision/Form_Fields',
            'TJ22/-/EIC_Revision/Form_Fields',
            'TJ22/-/Official_Recommendation/Description',
            'TJ22/-/Official_Recommendation/Preprocess'
        ]:
            invitation = openreview_client.get_invitation(invitation_id)
            assert invitation.preprocess is None
            assert invitation.process is None

        ## A custom field added to the submission form is not copied to the revision forms
        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Submission/Form_Fields',
            signatures=['TJ22'],
            content={
                'content': {
                    'value': {
                        'data_statement': {
                            'order': 12,
                            'description': 'Data statement',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 500,
                                    'optional': True
                                }
                            },
                            'readers': ['TJ22', 'TJ22/Paper${4/number}/Action_Editors']
                        }
                    }
                }
            }
        )

        assert openreview_client.get_invitation('TJ22/-/Submission').edit['note']['content']['data_statement']['readers'] == ['TJ22', 'TJ22/Paper${4/number}/Action_Editors']
        for revision_id in ['TJ22/-/Revision', 'TJ22/-/Camera_Ready_Revision', 'TJ22/-/EIC_Revision']:
            assert 'data_statement' not in openreview_client.get_invitation(revision_id).edit['invitation']['edit']['note']['content']

        ## Each revision form gets its fields from its own sub-invitation
        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Revision/Form_Fields',
            signatures=['TJ22'],
            content={
                'content': {
                    'value': {
                        'data_statement': {
                            'order': 12,
                            'description': 'Data statement',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 500,
                                    'optional': True
                                }
                            },
                            'readers': ['TJ22', 'TJ22/Paper${7/content/noteNumber/value}/Action_Editors']
                        }
                    }
                }
            }
        )

        revision_content = openreview_client.get_invitation('TJ22/-/Revision').edit['invitation']['edit']['note']['content']
        assert revision_content['data_statement']['description'] == 'Data statement'
        assert revision_content['data_statement']['readers'] == ['TJ22', 'TJ22/Paper${7/content/noteNumber/value}/Action_Editors']
        assert 'data_statement' not in openreview_client.get_invitation('TJ22/-/Camera_Ready_Revision').edit['invitation']['edit']['note']['content']

        ## Deleting the field from the submission form leaves the revision form alone
        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Submission/Form_Fields',
            signatures=['TJ22'],
            content={
                'content': {
                    'value': {
                        'data_statement': { 'delete': True }
                    }
                }
            }
        )

        assert 'data_statement' not in openreview_client.get_invitation('TJ22/-/Submission').edit['note']['content']
        assert 'data_statement' in openreview_client.get_invitation('TJ22/-/Revision').edit['invitation']['edit']['note']['content']

        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Revision/Form_Fields',
            signatures=['TJ22'],
            content={
                'content': {
                    'value': {
                        'data_statement': { 'delete': True }
                    }
                }
            }
        )

        assert 'data_statement' not in openreview_client.get_invitation('TJ22/-/Revision').edit['invitation']['edit']['note']['content']

        ## Official recommendation description and preprocess
        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Official_Recommendation/Description',
            signatures=['TJ22'],
            content={
                'description': { 'value': 'Read the criteria.' }
            }
        )

        assert openreview_client.get_invitation('TJ22/-/Official_Recommendation').edit['invitation']['description'] == 'Read the criteria.'

        current = openreview_client.get_invitation('TJ22/-/Official_Recommendation').content['preprocess_script']['value']
        new_script = current.rstrip('\n') + "\n\n    print('extra')\n"
        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Official_Recommendation/Preprocess',
            signatures=['TJ22'],
            content={
                'preprocess_script': { 'value': new_script }
            }
        )

        assert openreview_client.get_invitation('TJ22/-/Official_Recommendation').content['preprocess_script']['value'] == new_script

    def test_setup_does_not_repost_forms(self, openreview_client, helpers):

        form_ids = [
            'TJ22/-/Submission',
            'TJ22/-/Review',
            'TJ22/-/Official_Recommendation',
            'TJ22/-/Decision',
            'TJ22/-/Revision',
            'TJ22/-/Camera_Ready_Revision',
            'TJ22/-/EIC_Revision'
        ]

        def post_request_revision(settings_changes):
            journal_request = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'TJ22' })[0]
            settings = journal_request.content.get('settings', {}).get('value', {})
            settings.update(settings_changes)
            request_form = openreview_client.post_note_edit(invitation=f'openreview.net/Support/Journal_Request{journal_request.number}/-/Revision',
                signatures = ['openreview.net/Support'],
                note = Note(
                    id=journal_request.id,
                    signatures = ['openreview.net/Support'],
                    content = {
                        'official_venue_name': journal_request.content['official_venue_name'],
                        'abbreviated_venue_name' : journal_request.content['abbreviated_venue_name'],
                        'contact_info': journal_request.content['contact_info'],
                        'support_role': journal_request.content['support_role'],
                        'editors': journal_request.content['editors'],
                        'website': journal_request.content['website'],
                        'settings': { 'value': settings }
                    }
                ))
            helpers.await_queue_edit(openreview_client, request_form['id'])

        ## EIC edits through the sub-invitations and directly on the invitations
        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Review/Form_Fields',
            signatures=['TJ22'],
            content={
                'content': {
                    'value': {
                        'extra_review_field': {
                            'order': 7,
                            'description': 'Extra review field',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'optional': True
                                }
                            }
                        }
                    }
                }
            }
        )

        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Edit',
            readers=['TJ22'],
            writers=['TJ22'],
            signatures=['TJ22'],
            invitation=Invitation(
                id='TJ22/-/Decision',
                signatures=['TJ22'],
                edit={
                    'invitation': {
                        'edit': {
                            'note': {
                                'content': {
                                    'direct_field': {
                                        'order': 9,
                                        'description': 'Field added directly on the invitation',
                                        'value': {
                                            'param': {
                                                'type': 'string',
                                                'optional': True
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            )
        )

        openreview_client.post_invitation_edit(
            invitations='TJ22/-/Submission/Form_Fields',
            signatures=['TJ22'],
            content={
                'content': {
                    'value': {
                        'data_statement': {
                            'order': 12,
                            'description': 'Data statement',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 500,
                                    'optional': True
                                }
                            },
                            'readers': ['TJ22', 'TJ22/Paper${4/number}/Action_Editors']
                        },
                        'track': {
                            'order': 6,
                            'description': 'Select the track of your submission.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum': ['Track A', 'Track B'],
                                    'input': 'select'
                                }
                            }
                        }
                    }
                }
            }
        )

        form_tmdates = { form_id: openreview_client.get_invitation(form_id).tmdate for form_id in form_ids }

        ## Adding tracks creates the action editor track invitations and keeps the live fields
        post_request_revision({ 'tracks': ['Track A', 'Track B'] })

        assert openreview_client.get_invitation('TJ22/Action_Editors/-/Track')
        submission_content = openreview_client.get_invitation('TJ22/-/Submission').edit['note']['content']
        assert submission_content['track']['value']['param']['enum'] == ['Track A', 'Track B']
        assert 'data_statement' in submission_content
        assert 'extra_review_field' in openreview_client.get_invitation('TJ22/-/Review').edit['invitation']['edit']['note']['content']
        assert 'direct_field' in openreview_client.get_invitation('TJ22/-/Decision').edit['invitation']['edit']['note']['content']

        ## Emptying tracks leaves the track field to the EICs
        post_request_revision({ 'tracks': [] })

        submission_content = openreview_client.get_invitation('TJ22/-/Submission').edit['note']['content']
        assert submission_content['track']['value']['param']['enum'] == ['Track A', 'Track B']
        assert 'data_statement' in submission_content
        assert 'extra_review_field' in openreview_client.get_invitation('TJ22/-/Review').edit['invitation']['edit']['note']['content']
        assert 'direct_field' in openreview_client.get_invitation('TJ22/-/Decision').edit['invitation']['edit']['note']['content']

        ## The forms are set up at deployment, later settings changes leave them to the EICs
        post_request_revision({ 'submission_length': ['Regular', 'Long'], 'certifications': ['Featured Certification'] })

        assert 'submission_length' not in openreview_client.get_invitation('TJ22/-/Submission').edit['note']['content']
        assert 'submission_length' not in openreview_client.get_invitation('TJ22/-/Revision').edit['invitation']['edit']['note']['content']
        assert 'certifications' not in openreview_client.get_invitation('TJ22/-/EIC_Revision').edit['invitation']['edit']['note']['content']
        assert 'certifications' not in openreview_client.get_invitation('TJ22/-/Decision').edit['invitation']['edit']['note']['content']
        assert 'certification_recommendations' not in openreview_client.get_invitation('TJ22/-/Official_Recommendation').edit['invitation']['edit']['note']['content']
        assert 'direct_field' in openreview_client.get_invitation('TJ22/-/Decision').edit['invitation']['edit']['note']['content']
        assert 'data_statement' in openreview_client.get_invitation('TJ22/-/Submission').edit['note']['content']

        ## The official recommendation description and preprocess survive the request revisions
        recommendation_invitation = openreview_client.get_invitation('TJ22/-/Official_Recommendation')
        assert recommendation_invitation.edit['invitation']['description'] == 'Read the criteria.'
        assert recommendation_invitation.content['preprocess_script']['value'].endswith("\n\n    print('extra')\n")

        ## Setup created the forms at deployment and never posts them again
        for form_id in form_ids:
            assert openreview_client.get_invitation(form_id).tmdate == form_tmdates[form_id]

    def test_deployment_comment_mentions_journal_configuration(self, openreview_client, journal_number):

        request_note = openreview_client.get_notes(invitation='openreview.net/Support/-/Journal_Request', content={ 'venue_id': 'TJ22' })[0]
        comments = openreview_client.get_notes(invitation=f'openreview.net/Support/Journal_Request{journal_number}/-/Comment', forum=request_note.id)
        deployment_comments = [c for c in comments if c.content['title']['value'] == 'Your journal is available in OpenReview']
        assert len(deployment_comments) == 1
        assert 'Journal Configuration' in deployment_comments[0].content['comment']['value']
