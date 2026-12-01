import base64
import datetime
import json
import os
import re
import threading
import time
import openreview
import pytest
import requests
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

@pytest.fixture(scope='module')
def llm_mock():
    # stands in for the LLM gateway: records the requests of the chat process and answers in the OpenAI chat
    # completions format, the LiteLLM unified output;
    # the API process runner reaches it on localhost because the services share the network
    received = []
    # the questions whose first request failed
    failed_questions = set()

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, body):
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            received.append({ 'path': self.path, 'authorization': self.headers.get('Authorization'), 'body': body })
            question = body['messages'][-1]['content']
            if isinstance(question, list):
                question = question[-1]['text']
            # keeps the question pending for a while
            if '[slow]' in question:
                time.sleep(5)
            # fails the first request of the question, the next ones are answered
            if '[error]' in question and question not in failed_questions:
                failed_questions.add(question)
                self.respond(500, json.dumps({ 'error': { 'message': 'Internal Server Error' } }).encode('utf-8'))
                return
            # answers, so the request is charged, but the process cannot read the answer, as if it was interrupted
            # before saving it
            if '[lost]' in question:
                self.respond(200, b'not an answer')
                return
            usage = { 'prompt_tokens': 100, 'completion_tokens': 20, 'total_tokens': 120 }
            # answers as if some of the input tokens were read from the prompt cache
            if '[cached]' in question:
                # the field LiteLLM reports for every provider
                usage = { 'prompt_tokens': 100, 'completion_tokens': 20, 'total_tokens': 120, 'prompt_tokens_details': { 'cached_tokens': 80 } }
            if '[cache_read]' in question:
                # the Anthropic field
                usage = { 'prompt_tokens': 100, 'completion_tokens': 20, 'total_tokens': 120, 'cache_read_input_tokens': 80 }
            if '[fully_cached]' in question:
                usage = { 'prompt_tokens': 100, 'completion_tokens': 20, 'total_tokens': 120, 'prompt_tokens_details': { 'cached_tokens': 100 } }
            if '[cached_outside]' in question:
                # a provider that leaves the cached tokens out of prompt_tokens
                usage = { 'prompt_tokens': 50, 'completion_tokens': 20, 'total_tokens': 70, 'prompt_tokens_details': { 'cached_tokens': 80 } }
            content = f'Answer from the LLM mock to: {question}'
            # answers with the text of the placeholder, as an LLM asked to repeat it would
            if '[placeholder]' in question:
                content = 'Thinking...'
            # answers with more than the maximum length of a message
            if '[long]' in question:
                content += '\n\n' + 'a' * 25000
            answer = json.dumps({
                'id': 'chatcmpl-mock',
                'object': 'chat.completion',
                'model': body['model'],
                'choices': [{
                    'index': 0,
                    'finish_reason': 'stop',
                    'message': { 'role': 'assistant', 'content': content }
                }],
                'usage': usage
            }).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(answer)))
            self.send_header('x-litellm-response-cost-original', '0.0021')
            self.send_header('x-litellm-response-cost-discount-amount', '0.0')
            self.send_header('x-litellm-response-cost-margin-amount', '0.0')
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(('0.0.0.0', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield { 'url': f'http://localhost:{server.server_port}', 'requests': received }
    server.shutdown()

class TestCVPRConferenceWithTemplates():

    def test_setup(self, openreview_client, helpers):

        helpers.create_user('pc@cvpr.cc', 'Program', 'CVPRChair')
        helpers.create_user('sac1@cvpr.cc', 'SAC', 'CVPROne')
        helpers.create_user('ac1@cvpr.cc', 'AC', 'CVPROne')
        helpers.create_user('ac2@cvpr.cc', 'AC', 'CVPRTwo')
        helpers.create_user('ac3@cvpr.cc', 'AC', 'CVPRThree')
        helpers.create_user('reviewer1@cvpr.cc', 'Reviewer', 'CVPROne')
        helpers.create_user('reviewer2@cvpr.cc', 'Reviewer', 'CVPRTwo')
        helpers.create_user('reviewer3@cvpr.cc', 'Reviewer', 'CVPRThree')
        helpers.create_user('reviewer4@cvpr.cc', 'Reviewer', 'CVPRFour')
        helpers.create_user('reviewer5@cvpr.cc', 'Reviewer', 'CVPRFive')
        helpers.create_user('reviewer6@cvpr.cc', 'Reviewer', 'CVPRSix')
        helpers.create_user('reviewer7@gmail.com', 'Reviewer', 'CVPRSeven')
        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        request = pc_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~Program_CVPRChair1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'Conference on Computer Vision and Pattern Recognition 2027' },
                    'abbreviated_venue_name': { 'value': 'CVPR 2027' },
                    'venue_website_url': { 'value': 'https://cvpr.thecvf.com/Conferences/2027' },
                    'location': { 'value': 'Virtual' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~Program_CVPRChair1'] },
                    'contact_email': { 'value': 'pc@cvpr.cc' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(due_date) },
                    'area_chairs_support': { 'value': True },
                    'senior_area_chairs_support': { 'value': True },
                    'expected_submissions': { 'value': 100 },
                    'how_did_you_hear_about_us': { 'value': 'ML conferences' },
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
        edit = openreview_client.post_note_edit(invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                id=request['note']['id'],
                content={
                    'venue_id': { 'value': 'thecvf.com/CVPR/2027/Conference' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Bidding-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/Reviewers/-/Submission_Group-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Submission_Group-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs/-/Submission_Group-0-1', count=1)

        venue_group = openreview_client.get_group('thecvf.com/CVPR/2027/Conference')
        assert venue_group.content['senior_area_chairs_id']['value'] == 'thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs'
        assert venue_group.content['area_chairs_id']['value'] == 'thecvf.com/CVPR/2027/Conference/Area_Chairs'
        assert venue_group.content['reviewers_id']['value'] == 'thecvf.com/CVPR/2027/Conference/Reviewers'

        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs')
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Area_Chairs')
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Reviewers')
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Authors')

        submission_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/-/Submission')
        assert submission_invitation
        assert submission_invitation.duedate

        assert openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/Assignment_Configuration')
        assert openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/-/Reviewers_Assignment_Deployment')

        openreview_client.add_members_to_group('thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs', ['~SAC_CVPROne1'])
        openreview_client.add_members_to_group('thecvf.com/CVPR/2027/Conference/Area_Chairs', ['~AC_CVPROne1', '~AC_CVPRTwo1', '~AC_CVPRThree1'])
        openreview_client.add_members_to_group('thecvf.com/CVPR/2027/Conference/Reviewers', [
            '~Reviewer_CVPROne1',
            '~Reviewer_CVPRTwo1',
            '~Reviewer_CVPRThree1',
            '~Reviewer_CVPRFour1',
            '~Reviewer_CVPRFive1',
            '~Reviewer_CVPRSix1',
            '~Reviewer_CVPRSeven1'
        ])

    def test_lead_area_chairs_recruitment(self, openreview_client, helpers, selenium, request_page):

        # A new committee is created with the Committee_Group template, the same invitation the deployment
        # uses for the Reviewers, Area_Chairs and Senior_Area_Chairs groups. Only OpenReview support can
        # post to the template, after that the program chairs manage the committee and its recruitment.
        edit = openreview_client.post_group_edit(
            invitation='openreview.net/Template/-/Committee_Group',
            signatures=['openreview.net/Template'],
            content={
                'venue_id': { 'value': 'thecvf.com/CVPR/2027/Conference' },
                # name of the group, the group id is <venue_id>/<committee_name>
                'committee_name': { 'value': 'Lead_Area_Chairs' },
                # one of reviewers, area_chairs or senior_area_chairs, it selects the console of the group and
                # the committees the invitees cannot be members of when they accept
                'committee_role': { 'value': 'area_chairs' },
                # used in the recruitment emails and the instructions of the invitations
                'committee_pretty_name': { 'value': 'Lead Area Chair' },
                # groups, besides the venue and the committee itself, that can see the members of the committee
                'additional_readers': { 'value': ['thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        lead_area_chairs_group = openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs')
        assert lead_area_chairs_group.domain == 'thecvf.com/CVPR/2027/Conference'
        assert lead_area_chairs_group.readers == [
            'thecvf.com/CVPR/2027/Conference',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs',
            'thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs'
        ]
        assert lead_area_chairs_group.members == []
        assert lead_area_chairs_group.content['committee_role']['value'] == 'area_chairs'
        assert lead_area_chairs_group.content['committee_pretty_name']['value'] == 'Lead Area Chair'
        assert 'AreaChairConsole' in lead_area_chairs_group.web

        # groups to track the recruitment
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/Invited').members == []
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/Declined').members == []

        # invitations for the program chairs to manage the committee
        for invitation_id in [
            # email the members and edit the members
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Message',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Members',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/Invited/-/Message',
            # send the recruitment emails, set when they can be sent and customize the default emails
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Request',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Request/Dates',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Request/Request_Emails',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Request_Reminder',
            # the invitees accept or decline, set the response deadline, the reduced load options, the emails
            # sent after the response and the committees the invitees cannot be members of
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response/Dates',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response/Reduced_Load',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response/Response_Emails',
            'thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response/Overlap_Committees'
        ]:
            assert openreview_client.get_invitation(invitation_id)

        # as area chairs, by default the lead area chairs cannot serve as reviewers
        recruitment_response_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response')
        assert recruitment_response_invitation.invitees == ['thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/Invited']
        assert recruitment_response_invitation.content['no_overlap_committee_ids']['value'] == ['thecvf.com/CVPR/2027/Conference/Reviewers']

        # the program chairs recruit the lead area chairs, one invitee has a profile and the other one does not
        helpers.create_user('lead_ac1@cvpr.cc', 'LeadAC', 'CVPROne')
        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        edit = pc_client.post_group_edit(
            invitation='thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Request',
            content={
                'invitee_details': { 'value': 'lead_ac1@cvpr.cc, LeadAC CVPROne\nlead_ac2@cvpr.cc, LeadAC CVPRTwo' },
                'invite_message_subject_template': { 'value': '[CVPR 2027] Invitation to serve as Lead Area Chair' },
                'invite_message_body_template': { 'value': 'Dear {{fullname}},\n\nWe are pleased to invite you to serve as a Lead Area Chair for CVPR 2027.\n\nPlease accept or decline the invitation using the link below:\n\n{{invitation_url}}\n\nBest regards,\nCVPR 2027 Program Chairs' },
            },
            group=openreview.api.Group()
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        assert set(openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/Invited').members) == {'~LeadAC_CVPROne1', 'lead_ac2@cvpr.cc'}
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs').members == []

        messages = openreview_client.get_messages(to='pc@cvpr.cc', subject='Recruitment request status for CVPR 2027 Lead Area Chair Group')
        assert len(messages) == 1
        assert 'Invited: 2\nAlready invited: 0\nAlready member: 0\nErrors: 0' in messages[0]['content']['text']

        def get_invitation_url(email):
            messages = openreview_client.get_messages(to=email, subject='[CVPR 2027] Invitation to serve as Lead Area Chair')
            assert len(messages) == 1
            text = messages[0]['content']['text']
            assert text.startswith('Dear LeadAC ')
            return re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]

        # the first invitee accepts and becomes a member of the committee
        helpers.respond_invitation(selenium, request_page, get_invitation_url('lead_ac1@cvpr.cc'), accept=True)

        edits = openreview_client.get_note_edits(invitation='thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response', sort='tcdate:desc')
        assert len(edits) == 1
        assert edits[0].note.content['response']['value'] == 'Yes'
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs').members == ['~LeadAC_CVPROne1']
        assert len(openreview_client.get_messages(to='lead_ac1@cvpr.cc', subject='[CVPR 2027] Lead Area Chair Invitation accepted')) == 1

        # the second invitee declines
        helpers.respond_invitation(selenium, request_page, get_invitation_url('lead_ac2@cvpr.cc'), accept=False)

        edits = openreview_client.get_note_edits(invitation='thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/-/Recruitment_Response', sort='tcdate:desc')
        assert len(edits) == 2
        assert edits[0].note.content['response']['value'] == 'No'
        helpers.await_queue_edit(openreview_client, edit_id=edits[0].id)

        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs').members == ['~LeadAC_CVPROne1']
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Lead_Area_Chairs/Declined').members == ['lead_ac2@cvpr.cc']
        assert len(openreview_client.get_messages(to='lead_ac2@cvpr.cc', subject='[CVPR 2027] Lead Area Chair Invitation declined')) == 1

    def test_submissions(self, openreview_client, helpers, test_client):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        domains = ['umass.edu', 'amazon.com', 'fb.com', 'cs.umass.edu', 'google.com', 'mit.edu', 'deepmind.com', 'co.ux', 'apple.com', 'nvidia.com']
        for domain in domains:
            helpers.create_user(f'kai@{domain}', 'Kai', f'{domain.split(".")[0].capitalize()}')

        for i in range(1,11):
            kai_domain = domains[i % 10]
            domain_name = kai_domain.split('.')[0].capitalize()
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
                                'fullname': f'Kai {domain_name}',
                                'username': f'~Kai_{domain_name}1',
                                'institutions': [{ 'domain': kai_domain, 'country': 'US' }]
                            }
                        ]
                    },
                    'keywords': { 'value': ['computer vision', 'image segmentation'] },
                    'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' }
                }
            )
            if i == 1 or i == 10:
                note.content['authors']['value'].append({
                    'fullname': 'SAC CVPROne',
                    'username': '~SAC_CVPROne1',
                    'institutions': [{ 'domain': 'cvpr.cc', 'country': 'US' }]
                })

            # submission 2 has a real PDF, so the LLM chat can be tried on it
            if i == 2:
                note.content['pdf']['value'] = test_client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/openreview.pdf'), 'thecvf.com/CVPR/2027/Conference/-/Submission', 'pdf')

            test_client.post_note_edit(invitation='thecvf.com/CVPR/2027/Conference/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=note)

        helpers.await_queue_edit(openreview_client, invitation='thecvf.com/CVPR/2027/Conference/-/Submission', count=10)

        submissions = openreview_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == ['thecvf.com/CVPR/2027/Conference', '~SomeFirstName_User1', '~Kai_Amazon1', '~SAC_CVPROne1']
        assert submissions[0].license == 'CC BY 4.0'

        with open(os.path.join(os.path.dirname(__file__), 'data/openreview.pdf'), 'rb') as pdf_file:
            assert openreview_client.get_attachment('pdf', id=submissions[1].id) == pdf_file.read()

        authors_group = openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Authors')
        for i in range(1,11):
            assert f'thecvf.com/CVPR/2027/Conference/Submission{i}/Authors' in authors_group.members

    def test_post_submission(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        # close the submission deadline
        now = datetime.datetime.now()

        edit = pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Submission/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=2)) },
                'due_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=1)) }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/Reviewers/-/Submission_Message-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Submission_Message-0-1', count=2)

        submission_invitation = pc_client.get_invitation('thecvf.com/CVPR/2027/Conference/-/Submission')
        assert submission_invitation.expdate < openreview.tools.datetime_millis(now)

        # CVPR releases the submissions to the area chairs only, reviewers see their papers once they are assigned
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Bidding/Readers',
            content={
                'readers': {
                    'value': [
                        'thecvf.com/CVPR/2027/Conference',
                        'thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs',
                        'thecvf.com/CVPR/2027/Conference/Area_Chairs',
                        'thecvf.com/CVPR/2027/Conference/Submission${{2/id}/number}/Authors'
                    ]
                }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Bidding-0-1', count=2)

        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Bidding/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Bidding-0-1', count=3)

        submissions = pc_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 10
        assert submissions[0].readers == [
            'thecvf.com/CVPR/2027/Conference',
            'thecvf.com/CVPR/2027/Conference/Senior_Area_Chairs',
            'thecvf.com/CVPR/2027/Conference/Area_Chairs',
            'thecvf.com/CVPR/2027/Conference/Submission1/Authors'
        ]
        assert submissions[0].content['authors']['readers'] == ['thecvf.com/CVPR/2027/Conference', 'thecvf.com/CVPR/2027/Conference/Submission1/Authors']
        assert submissions[0].content['pdf']['readers'] == ['thecvf.com/CVPR/2027/Conference', 'thecvf.com/CVPR/2027/Conference/Submission1/Authors']
        assert not submissions[0].odate

        ac_client = openreview.api.OpenReviewClient(username='ac1@cvpr.cc', password=helpers.strong_password)
        assert len(ac_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission')) == 10

        reviewer_client = openreview.api.OpenReviewClient(username='reviewer1@cvpr.cc', password=helpers.strong_password)
        assert len(reviewer_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission')) == 0

        # create the per paper committee groups
        for role in ['Reviewers', 'Area_Chairs', 'Senior_Area_Chairs']:
            pc_client.post_invitation_edit(
                invitations=f'thecvf.com/CVPR/2027/Conference/{role}/-/Submission_Group/Dates',
                content={
                    'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
                }
            )

            helpers.await_queue_edit(openreview_client, edit_id=f'thecvf.com/CVPR/2027/Conference/{role}/-/Submission_Group-0-1', count=2)

        submission_groups = openreview_client.get_all_groups(prefix='thecvf.com/CVPR/2027/Conference/Submission')
        assert len([group for group in submission_groups if group.id.endswith('/Reviewers')]) == 10
        assert len([group for group in submission_groups if group.id.endswith('/Area_Chairs')]) == 10
        assert len([group for group in submission_groups if group.id.endswith('/Senior_Area_Chairs')]) == 10

    def test_supplementary_material_revision(self, openreview_client, helpers, test_client):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        venue = openreview.venue.helpers.get_venue(pc_client, 'thecvf.com/CVPR/2027/Conference', support_user='openreview.net/Support')

        now = datetime.datetime.now()
        venue.submission_revision_stage = openreview.stages.SubmissionRevisionStage(
            name='Supplementary_Material',
            start_date=now,
            due_date=now + datetime.timedelta(days=7),
            additional_fields={
                'supplementary_material': {
                    'order': 1,
                    'description': 'All supplementary material must be self-contained and zipped into a single file. The maximum file size is 100MB.',
                    'value': {
                        'param': {
                            'type': 'file',
                            'extensions': ['zip', 'pdf', 'tgz', 'gz'],
                            'maxSize': 100,
                            'deletable': True
                        }
                    }
                }
            },
            remove_fields=['title', 'abstract', 'keywords', 'TLDR', 'pdf', 'email_sharing', 'data_release'],
            allow_author_reorder=openreview.stages.AuthorReorder.DISALLOW_EDIT
        )
        venue.create_submission_revision_stage()

        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Supplementary_Material-0-1', count=1)

        assert pc_client.get_invitation('thecvf.com/CVPR/2027/Conference/-/Supplementary_Material/Dates')
        assert pc_client.get_invitation('thecvf.com/CVPR/2027/Conference/-/Supplementary_Material/Form_Fields')

        invitations = openreview_client.get_invitations(invitation='thecvf.com/CVPR/2027/Conference/-/Supplementary_Material')
        assert len(invitations) == 10

        invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Submission1/-/Supplementary_Material')
        assert invitation.invitees == ['thecvf.com/CVPR/2027/Conference', 'thecvf.com/CVPR/2027/Conference/Submission1/Authors']
        assert list(invitation.edit['note']['content'].keys()) == ['supplementary_material']

        revision_edit = test_client.post_note_edit(
            invitation='thecvf.com/CVPR/2027/Conference/Submission1/-/Supplementary_Material',
            signatures=['thecvf.com/CVPR/2027/Conference/Submission1/Authors'],
            note=openreview.api.Note(
                content={
                    'supplementary_material': { 'value': '/attachment/' + 's' * 40 + '.zip' }
                }
            ))
        helpers.await_queue_edit(openreview_client, edit_id=revision_edit['id'])

        submission = openreview_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')[0]
        assert submission.content['supplementary_material']['value'] == '/attachment/' + 's' * 40 + '.zip'
        assert submission.content['title']['value'] == 'Paper title 1'
        assert submission.content['pdf']['value'] == '/pdf/' + 'p' * 40 + '.pdf'
        assert [author['username'] for author in submission.content['authors']['value']] == ['~SomeFirstName_User1', '~Kai_Amazon1', '~SAC_CVPROne1']

        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Supplementary_Material/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(days=1)) },
                'due_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(hours=1)) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Supplementary_Material-0-1', count=2)

        invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Submission2/-/Supplementary_Material')
        assert invitation.expdate < openreview.tools.datetime_millis(now)

        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation thecvf.com/CVPR/2027/Conference/Submission2/-/Supplementary_Material has expired'):
            test_client.post_note_edit(
                invitation='thecvf.com/CVPR/2027/Conference/Submission2/-/Supplementary_Material',
                signatures=['thecvf.com/CVPR/2027/Conference/Submission2/Authors'],
                note=openreview.api.Note(
                    content={
                        'supplementary_material': { 'value': '/attachment/' + 's' * 40 + '.zip' }
                    }
                ))

    def test_reviewer_conflicts(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/Conflict/Policy',
            content={
                'conflict_policy': { 'value': 'Comprehensive' },
                'conflict_n_years': { 'value': 3 }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/Reviewers/-/Conflict-0-1', count=2)

        # trigger the conflicts date process
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/Conflict/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/Reviewers/-/Conflict-0-1', count=3)

        # the six cvpr.cc reviewers conflict with the papers 1 and 10 co-authored by SAC CVPROne
        assert len(openreview_client.get_grouped_edges(
            invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Conflict',
            groupby='id'
        )) == 12

    def test_reviewer_assignments(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        submissions = pc_client.get_notes(content={'venueid': 'thecvf.com/CVPR/2027/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        config_note = openreview_client.post_note_edit(
            invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Assignment_Configuration',
            readers=['thecvf.com/CVPR/2027/Conference'],
            writers=['thecvf.com/CVPR/2027/Conference'],
            signatures=['thecvf.com/CVPR/2027/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'reviewers-matching'},
                    'user_demand': { 'value': '3'},
                    'max_papers': { 'value': '5'},
                    'min_papers': { 'value': '0'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'thecvf.com/CVPR/2027/Conference/-/Submission&content.venueid=thecvf.com/CVPR/2027/Conference/Submission'},
                    'match_group': { 'value': 'thecvf.com/CVPR/2027/Conference/Reviewers'},
                    'scores_specification': {
                        'value': {
                            'thecvf.com/CVPR/2027/Conference/Reviewers/-/Bid': {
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
                    'aggregate_score_invitation': { 'value': 'thecvf.com/CVPR/2027/Conference/Reviewers/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'thecvf.com/CVPR/2027/Conference/Reviewers/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Assignment_Configuration')

        # spread the cvpr.cc reviewers over the papers 2 to 9, three reviewers per paper
        reviewers = ['~Reviewer_CVPROne1', '~Reviewer_CVPRTwo1', '~Reviewer_CVPRThree1', '~Reviewer_CVPRFour1', '~Reviewer_CVPRFive1', '~Reviewer_CVPRSix1']
        for idx, submission in enumerate(submissions[1:9]):
            for offset in range(3):
                openreview_client.post_edge(openreview.api.Edge(
                    invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Proposed_Assignment',
                    head=submission.id,
                    tail=reviewers[(idx * 3 + offset) % 6],
                    signatures=['thecvf.com/CVPR/2027/Conference/Program_Chairs'],
                    weight=1,
                    label='reviewers-matching'
                ))

        # the conflicted papers 1 and 10 are reviewed by the external reviewer
        for submission in [submissions[0], submissions[9]]:
            openreview_client.post_edge(openreview.api.Edge(
                invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Proposed_Assignment',
                head=submission.id,
                tail='~Reviewer_CVPRSeven1',
                signatures=['thecvf.com/CVPR/2027/Conference/Program_Chairs'],
                weight=1,
                label='reviewers-matching'
            ))

        # mark the configuration as complete and deploy the assignments
        openreview_client.post_note_edit(
            invitation='thecvf.com/CVPR/2027/Conference/-/Edit',
            signatures=['thecvf.com/CVPR/2027/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content={ 'status': { 'value': 'Complete' } }
            )
        )

        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Reviewers_Assignment_Deployment/Match',
            content={
                'match_name': { 'value': 'reviewers-matching' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Reviewers_Assignment_Deployment-0-1', count=2)

        # activate the deployment
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Reviewers_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Reviewers_Assignment_Deployment-0-1', count=3)

        # the deployment moves the Submission_Change_Before_Reviewing activation date
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Reviewing-0-1', count=2)

        config_note = openreview_client.get_note(config_note['note']['id'])
        assert config_note.content['status']['value'] == 'Deployed'

        grouped_edges = openreview_client.get_grouped_edges(invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Assignment', groupby='id')
        assert len(grouped_edges) == 26

        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission1/Reviewers').members == ['~Reviewer_CVPRSeven1']
        assert set(openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission2/Reviewers').members) == {'~Reviewer_CVPROne1', '~Reviewer_CVPRTwo1', '~Reviewer_CVPRThree1'}
        assert set(openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission3/Reviewers').members) == {'~Reviewer_CVPRFour1', '~Reviewer_CVPRFive1', '~Reviewer_CVPRSix1'}
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission10/Reviewers').members == ['~Reviewer_CVPRSeven1']

    def test_area_chair_assignments(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        submissions = pc_client.get_notes(content={'venueid': 'thecvf.com/CVPR/2027/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        config_note = openreview_client.post_note_edit(
            invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Assignment_Configuration',
            readers=['thecvf.com/CVPR/2027/Conference'],
            writers=['thecvf.com/CVPR/2027/Conference'],
            signatures=['thecvf.com/CVPR/2027/Conference'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'area-chairs-matching'},
                    'user_demand': { 'value': '1'},
                    'max_papers': { 'value': '5'},
                    'min_papers': { 'value': '0'},
                    'alternates': { 'value': '2'},
                    'paper_invitation': { 'value': 'thecvf.com/CVPR/2027/Conference/-/Submission&content.venueid=thecvf.com/CVPR/2027/Conference/Submission'},
                    'match_group': { 'value': 'thecvf.com/CVPR/2027/Conference/Area_Chairs'},
                    'scores_specification': {
                        'value': {
                            'thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Bid': {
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
                    'aggregate_score_invitation': { 'value': 'thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Aggregate_Score'},
                    'conflicts_invitation': { 'value': 'thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Conflict'},
                    'solver': { 'value': 'FairFlow'},
                    'status': { 'value': 'Initialized'},
                }
            )
        )
        helpers.await_queue_edit(openreview_client, invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Assignment_Configuration')

        # the papers 1 and 10 are co-authored by SAC CVPROne, the cvpr.cc area chairs oversee the papers 2 to 9
        area_chairs = ['~AC_CVPROne1', '~AC_CVPRTwo1']
        for idx, submission in enumerate(submissions[1:9]):
            openreview_client.post_edge(openreview.api.Edge(
                invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Proposed_Assignment',
                head=submission.id,
                tail=area_chairs[idx % 2],
                signatures=['thecvf.com/CVPR/2027/Conference/Program_Chairs'],
                weight=1,
                label='area-chairs-matching'
            ))

        # mark the configuration as complete and deploy the assignments
        openreview_client.post_note_edit(
            invitation='thecvf.com/CVPR/2027/Conference/-/Edit',
            signatures=['thecvf.com/CVPR/2027/Conference'],
            note=openreview.api.Note(
                id=config_note['note']['id'],
                content={ 'status': { 'value': 'Complete' } }
            )
        )

        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Area_Chairs_Assignment_Deployment/Match',
            content={
                'match_name': { 'value': 'area-chairs-matching' }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Area_Chairs_Assignment_Deployment-0-1', count=2)

        # activate the deployment
        now = openreview.tools.datetime_millis(datetime.datetime.now())
        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Area_Chairs_Assignment_Deployment/Dates',
            content={
                'activation_date': { 'value': now }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Area_Chairs_Assignment_Deployment-0-1', count=3)

        # the deployment moves the Submission_Change_Before_Reviewing activation date again
        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Reviewing-0-1', count=3)

        grouped_edges = openreview_client.get_grouped_edges(invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/Assignment', groupby='id')
        assert len(grouped_edges) == 8

        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission2/Area_Chairs').members == ['~AC_CVPROne1']
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission3/Area_Chairs').members == ['~AC_CVPRTwo1']
        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/Submission1/Area_Chairs').members == []

    def test_release_submissions_to_assigned_committee(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        now = datetime.datetime.now()
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Reviewing/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) }
            }
        )

        helpers.await_queue_edit(openreview_client, 'thecvf.com/CVPR/2027/Conference/-/Submission_Change_Before_Reviewing-0-1', count=4)

        submissions = pc_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')
        assert submissions[1].readers == [
            'thecvf.com/CVPR/2027/Conference',
            'thecvf.com/CVPR/2027/Conference/Submission2/Senior_Area_Chairs',
            'thecvf.com/CVPR/2027/Conference/Submission2/Area_Chairs',
            'thecvf.com/CVPR/2027/Conference/Submission2/Reviewers',
            'thecvf.com/CVPR/2027/Conference/Submission2/Authors'
        ]
        assert submissions[1].content['authors']['readers'] == ['thecvf.com/CVPR/2027/Conference', 'thecvf.com/CVPR/2027/Conference/Submission2/Authors']
        assert 'readers' not in submissions[1].content['pdf']

        # reviewers can only see the papers they are assigned to
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer1@cvpr.cc', password=helpers.strong_password)
        reviewer_submissions = reviewer_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')
        assert [submission.number for submission in reviewer_submissions] == [2, 4, 6, 8]

        reviewer_client = openreview.api.OpenReviewClient(username='reviewer7@gmail.com', password=helpers.strong_password)
        reviewer_submissions = reviewer_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')
        assert [submission.number for submission in reviewer_submissions] == [1, 10]

    def test_enable_llm_chat_interaction(self, openreview_client, helpers):

        # group used to sign the responses of the LLM
        openreview_client.post_group_edit(
            invitation='thecvf.com/CVPR/2027/Conference/-/Edit',
            signatures=['thecvf.com/CVPR/2027/Conference'],
            group=openreview.api.Group(
                id='thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                readers=['thecvf.com/CVPR/2027/Conference', 'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant'],
                writers=['thecvf.com/CVPR/2027/Conference'],
                signatures=['thecvf.com/CVPR/2027/Conference'],
                signatories=['thecvf.com/CVPR/2027/Conference'],
                members=[]
            )
        )

        assert openreview_client.get_group('thecvf.com/CVPR/2027/Conference/AI_Review_Assistant')

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(openreview_client, 'thecvf.com/CVPR/2027/Conference')
        llm_chat_process_script = edit_invitations_builder.get_process_content('workflow_process/llm_chat_process.py')

        # super invitation of the reviewer chats, one per reviewer anonymous group: its date process creates them and
        # they run the process_script stored in its content
        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Edit',
            readers=['thecvf.com/CVPR/2027/Conference'],
            writers=['thecvf.com/CVPR/2027/Conference'],
            signatures=['thecvf.com/CVPR/2027/Conference'],
            invitation=openreview.api.Invitation(
                id='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction',
                invitees=['thecvf.com/CVPR/2027/Conference'],
                readers=['thecvf.com/CVPR/2027/Conference'],
                writers=['thecvf.com/CVPR/2027/Conference'],
                signatures=['thecvf.com/CVPR/2027/Conference'],
                description='This step runs automatically at its "activation date", and creates a private chat with an AI assistant for every reviewer assigned to a submission. Configure the LLM gateway and the prompt in "Settings" and the code that answers the messages in "Process".',
                # not active yet, without a cdate the date process would run right away
                cdate=openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days=30)),
                date_processes=[{
                    'dates': ['#{4/cdate}'],
                    'script': edit_invitations_builder.get_process_content('workflow_process/llm_chat_invitations_process.py')
                }],
                content={
                    'process_script': {
                        'value': edit_invitations_builder.get_process_content('workflow_process/llm_chat_process.py')
                    },
                    'llm_prompt': {
                        'value': '''You are an AI assistant that helps a reviewer of CVPR 2027 understand the submission they were assigned to review. The submission PDF and its metadata are attached to the first message of the conversation.

- Answer the reviewer's questions based on the submission, pointing to the relevant section, figure, table or page when you can.
- If the submission does not address something, say so instead of guessing.
- Be concise and format your answers with Markdown.
- Do not try to identify the authors of the submission.
- Help the reviewer reason about the paper, but do not write the review or recommend a decision on their behalf.'''
                    },
                    'llm_base_url': {
                        'value': 'https://litellm.openreview.net'
                    },
                    # the chats need a model when they are created, before the program chairs save the settings
                    'llm_model': {
                        'value': 'claude-sonnet-4-6'
                    },
                    'llm_token_limit': {
                        'value': 1000000
                    },
                    'llm_show_usage': {
                        'value': False
                    }
                },
                edit={
                    'signatures': ['thecvf.com/CVPR/2027/Conference'],
                    'readers': ['thecvf.com/CVPR/2027/Conference'],
                    'writers': ['thecvf.com/CVPR/2027/Conference'],
                    'content': {
                        'noteId': {
                            'value': {
                                'param': {
                                    'type': 'string'
                                }
                            }
                        },
                        'noteNumber': {
                            'value': {
                                'param': {
                                    'type': 'integer'
                                }
                            }
                        },
                        'anonGroupId': {
                            'value': {
                                'param': {
                                    'type': 'string'
                                }
                            }
                        },
                        # copied from the super invitation by the date process, the chat keeps its own copy
                        'llm_model': {
                            'value': {
                                'param': {
                                    'type': 'string'
                                }
                            }
                        },
                        'llm_token_limit': {
                            'value': {
                                'param': {
                                    'type': 'integer',
                                    'minimum': 0
                                }
                            }
                        }
                    },
                    'invitation': {
                        'id': '${2/content/anonGroupId/value}/-/LLM_Interaction',
                        # one message at a time: a new message waits for the answer to the previous one
                        'preprocess': edit_invitations_builder.get_process_content('workflow_process/llm_chat_preprocess.py'),
                        # a committee member who sends more than 20 messages in an hour, e.g. through an agent, has to
                        # pass a human verification challenge; the answers are posted by the venue, which is not counted
                        'humanVerificationRequired': { 'limit': 20, 'windowMs': 3600000 },
                        'process': '''def process(client, edit, invitation):
    import base64
    import requests

    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime,
        'base64': base64,
        'requests': requests
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                        'invitees': [
                            'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                            '${3/content/anonGroupId/value}'
                        ],
                        'readers': [
                            'thecvf.com/CVPR/2027/Conference',
                            'thecvf.com/CVPR/2027/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
                            'thecvf.com/CVPR/2027/Conference/Submission${3/content/noteNumber/value}/Area_Chairs',
                            'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                            '${3/content/anonGroupId/value}'
                        ],
                        'writers': ['thecvf.com/CVPR/2027/Conference'],
                        'signatures': ['thecvf.com/CVPR/2027/Conference'],
                        # the model and the token limit of this chat, the workflow chairs can change them for this
                        # chat only; readable by the venue only, the committee member can read the chat invitation
                        'content': {
                            'llm_model': {
                                'value': '${4/content/llm_model/value}',
                                'readers': ['thecvf.com/CVPR/2027/Conference']
                            },
                            'llm_token_limit': {
                                'value': '${4/content/llm_token_limit/value}',
                                'readers': ['thecvf.com/CVPR/2027/Conference']
                            }
                        },
                        'edit': {
                            'signatures': {
                                'param': {
                                    'items': [
                                        {'value': '${7/content/anonGroupId/value}', 'optional': True},
                                        {'value': 'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant', 'optional': True}
                                    ]
                                }
                            },
                            'readers': [
                                'thecvf.com/CVPR/2027/Conference',
                                'thecvf.com/CVPR/2027/Conference/Submission${4/content/noteNumber/value}/Senior_Area_Chairs',
                                'thecvf.com/CVPR/2027/Conference/Submission${4/content/noteNumber/value}/Area_Chairs',
                                'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                                '${4/content/anonGroupId/value}'
                            ],
                            'writers': ['thecvf.com/CVPR/2027/Conference'],
                            # the model and the LLM usage of each answer, readable by the venue only
                            'content': {
                                'model': {
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                },
                                # sent before the request to the gateway, then answered or failed, so a run of the
                                # process after an interruption does not send a request that may have been charged
                                'gateway_request': {
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'enum': ['sent', 'failed', 'answered'],
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                },
                                'tokens': {
                                    'value': {
                                        'param': {
                                            'type': 'integer',
                                            'minimum': 0,
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                },
                                'cost': {
                                    'value': {
                                        'param': {
                                            'type': 'float',
                                            'minimum': 0,
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                }
                            },
                            'note': {
                                'forum': '${4/content/noteId/value}',
                                'replyto': {
                                    'param': {
                                        'withForum': '${6/content/noteId/value}'
                                    }
                                },
                                'signatures': ['${3/signatures}'],
                                'readers': [
                                    'thecvf.com/CVPR/2027/Conference',
                                    'thecvf.com/CVPR/2027/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs',
                                    'thecvf.com/CVPR/2027/Conference/Submission${5/content/noteNumber/value}/Area_Chairs',
                                    'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                                    '${5/content/anonGroupId/value}'
                                ],
                                'writers': ['thecvf.com/CVPR/2027/Conference'],
                                'content': {
                                    'message': {
                                        'order': 1,
                                        'description': 'Message',
                                        'value': {
                                            'param': {
                                                'type': 'string',
                                                'maxLength': 20000,
                                                'input': 'textarea',
                                                'markdown': True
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

        llm_super_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')
        assert llm_super_invitation.content['process_script']['value'] == llm_chat_process_script
        default_prompt = llm_super_invitation.content['llm_prompt']['value']
        assert default_prompt.startswith('You are an AI assistant that helps a reviewer of CVPR 2027')
        assert 'llm_api_key' not in llm_super_invitation.content
        assert llm_super_invitation.content['llm_base_url']['value'] == 'https://litellm.openreview.net'
        assert llm_super_invitation.content['llm_model']['value'] == 'claude-sonnet-4-6'
        assert llm_super_invitation.content['llm_token_limit']['value'] == 1000000
        assert llm_super_invitation.content['llm_show_usage']['value'] == False
        # the reviewers do not get the forum replies
        assert 'llm_reply_invitations' not in llm_super_invitation.content

        # the super invitations of both committees and their edit invitations are not filtered out of the workflow timeline
        domain = openreview_client.get_group('thecvf.com/CVPR/2027/Conference')
        for invitation_id in [f'thecvf.com/CVPR/2027/Conference/{committee}/-/LLM_Interaction{suffix}' for committee in ['Reviewers', 'Area_Chairs'] for suffix in ['', '/Dates', '/Settings', '/Process']]:
            for pattern in domain.content['exclusion_workflow_invitations']['value']:
                if pattern.startswith('/') and pattern.endswith('/'):
                    assert not re.search(pattern[1:-1], invitation_id), f'{invitation_id} is excluded from the timeline by {pattern}'
                else:
                    assert pattern != invitation_id

        # the chats are created when the super invitation is activated
        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')) == 0

        # the program chairs activate the chats through the dates invitation; the date process only runs for an
        # activation date in the future, a past date is never scheduled
        edit_invitations_builder.set_edit_dates_one_level_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)
        activation_date = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(seconds=5))
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Dates',
            content={
                'activation_date': { 'value': activation_date }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction-0-0', count=1)

        assert openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction').cdate == activation_date

        # every assigned reviewer of every submission has a chat
        submissions = openreview_client.get_notes(content={'venueid': 'thecvf.com/CVPR/2027/Conference/Submission'}, sort='number:asc')
        assert len(submissions) == 10

        for submission in submissions:
            reviewers_group = openreview_client.get_group(f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Reviewers')
            anon_groups = openreview_client.get_groups(prefix=f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Reviewer_')
            assert sorted([anon_group.members[0] for anon_group in anon_groups]) == sorted(reviewers_group.members)

            for anon_group in anon_groups:
                chat_invitation = openreview_client.get_invitation(f'{anon_group.id}/-/LLM_Interaction')
                assert chat_invitation.edit['note']['forum'] == submission.id
                assert chat_invitation.edit['note']['content']['message']['value']['param']['markdown'] == True
                # each chat has its own copy of the model and the token limit, readable by the venue only
                assert chat_invitation.content['llm_model'] == { 'value': 'claude-sonnet-4-6', 'readers': ['thecvf.com/CVPR/2027/Conference'] }
                assert chat_invitation.content['llm_token_limit'] == { 'value': 1000000, 'readers': ['thecvf.com/CVPR/2027/Conference'] }
                # more than 20 messages in an hour need a human verification challenge
                assert chat_invitation.humanVerificationRequired == { 'limit': 20, 'windowMs': 3600000 }
                # the SACs and the AC of the submission read the chats of its reviewers
                assert chat_invitation.edit['note']['readers'] == [
                    'thecvf.com/CVPR/2027/Conference',
                    f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Senior_Area_Chairs',
                    f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Area_Chairs',
                    'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                    anon_group.id
                ]
                # the model, the tokens and the cost stored in the edit of each answer are readable by the venue only
                assert chat_invitation.edit['content']['model']['readers'] == ['thecvf.com/CVPR/2027/Conference']
                assert chat_invitation.edit['content']['tokens']['readers'] == ['thecvf.com/CVPR/2027/Conference']
                assert chat_invitation.edit['content']['cost']['readers'] == ['thecvf.com/CVPR/2027/Conference']

        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')) == 26

        # the program chairs configure the LLM gateway through the settings invitation, keeping the default prompt
        edit_invitations_builder.set_edit_llm_chat_settings_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')
        # the reviewer chats get no forum replies
        assert 'llm_reply_invitations' not in openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Settings').edit['content']

        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Settings',
            content={
                'llm_api_key': { 'value': 'sk-test-key' },
                'llm_base_url': { 'value': 'https://litellm.openreview.net' },
                'llm_model': { 'value': 'claude-sonnet-4-6' },
                'llm_prompt': { 'value': default_prompt },
                'llm_token_limit': { 'value': 1000000 },
                'llm_show_usage': { 'value': False }
            }
        )

        llm_super_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')
        assert llm_super_invitation.content['llm_api_key'] == { 'value': 'sk-test-key', 'readers': ['thecvf.com/CVPR/2027/Conference'] }
        assert llm_super_invitation.content['llm_base_url']['value'] == 'https://litellm.openreview.net'
        assert llm_super_invitation.content['llm_model']['value'] == 'claude-sonnet-4-6'
        assert llm_super_invitation.content['llm_prompt']['value'] == default_prompt
        assert 'process_script' in llm_super_invitation.content

        # every setting is required, an omitted one would be saved as an unresolved reference
        with pytest.raises(openreview.OpenReviewException, match=r'.*llm_api_key.*'):
            pc_client.post_invitation_edit(
                invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Settings',
                content={
                    'llm_prompt': { 'value': 'Another prompt.' }
                }
            )

        # only the gateway models can be selected
        with pytest.raises(openreview.OpenReviewException, match=r'.*must be equal to one of the allowed values.*'):
            pc_client.post_invitation_edit(
                invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Settings',
                content={
                    'llm_api_key': { 'value': 'sk-test-key' },
                    'llm_base_url': { 'value': 'https://litellm.openreview.net' },
                    'llm_model': { 'value': 'gpt-4o' },
                    'llm_prompt': { 'value': 'Another prompt.' },
                    'llm_token_limit': { 'value': 1000000 },
                    'llm_show_usage': { 'value': False }
                }
            )

        # reviewers can not read the settings
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer1@cvpr.cc', password=helpers.strong_password)
        assert not openreview.tools.get_invitation(reviewer_client, 'thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')

        # nor the model and the token limit of their chats
        reviewer_anon_group_id = reviewer_client.get_groups(prefix='thecvf.com/CVPR/2027/Conference/Submission2/Reviewer_', signatory='~Reviewer_CVPROne1')[0].id
        reviewer_chat_invitation = reviewer_client.get_invitation(f'{reviewer_anon_group_id}/-/LLM_Interaction')
        assert (reviewer_chat_invitation.content or {}).get('llm_model', {}).get('value') is None
        assert (reviewer_chat_invitation.content or {}).get('llm_token_limit', {}).get('value') is None

        # the program chairs edit the process script of the chats through the process invitation, the chats
        # read it from the super invitation every time they run
        edit_invitations_builder.set_edit_process_script_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')

        assert 'MAX_TOKENS = 16000' in llm_chat_process_script
        edited_process_script = llm_chat_process_script.replace('MAX_TOKENS = 16000', 'MAX_TOKENS = 8000')
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Process',
            content={
                'process_script': { 'value': edited_process_script }
            }
        )

        llm_super_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')
        assert llm_super_invitation.content['process_script']['value'] == edited_process_script
        assert llm_super_invitation.content['llm_prompt']['value'] == default_prompt

        # restore the original process script
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Process',
            content={
                'process_script': { 'value': llm_chat_process_script }
            }
        )
        assert openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction').content['process_script']['value'] == llm_chat_process_script

        # super invitation of the area chair chats: the area chairs chat about the submission and the reviews,
        # rebuttals and comments of the forum
        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Edit',
            readers=['thecvf.com/CVPR/2027/Conference'],
            writers=['thecvf.com/CVPR/2027/Conference'],
            signatures=['thecvf.com/CVPR/2027/Conference'],
            invitation=openreview.api.Invitation(
                id='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction',
                invitees=['thecvf.com/CVPR/2027/Conference'],
                readers=['thecvf.com/CVPR/2027/Conference'],
                writers=['thecvf.com/CVPR/2027/Conference'],
                signatures=['thecvf.com/CVPR/2027/Conference'],
                description='This step runs automatically at its "activation date", and creates a private chat with an AI assistant for every area chair assigned to a submission. Besides the submission, the assistant gets the reviews, rebuttals and comments of the forum that the area chair can read. Configure the LLM gateway and the prompt in "Settings" and the code that answers the messages in "Process".',
                # not active yet, without a cdate the date process would run right away
                cdate=openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days=30)),
                date_processes=[{
                    'dates': ['#{4/cdate}'],
                    'script': edit_invitations_builder.get_process_content('workflow_process/llm_chat_invitations_process.py')
                }],
                content={
                    'process_script': {
                        'value': edit_invitations_builder.get_process_content('workflow_process/llm_chat_process.py')
                    },
                    'llm_prompt': {
                        'value': '''You are an AI assistant that helps an area chair of CVPR 2027 assess a submission they oversee and its review record. The submission PDF, its metadata and the reviews, rebuttals and comments of the forum are attached to the first message of the conversation.

- Explain the main strengths and weaknesses raised by each review, and where the reviews agree or disagree.
- Take into account how the authors' rebuttal and the discussion address each critique.
- When reviews disagree, weigh each competing critique against the paper, pointing to the sections, figures, tables or pages that support or contradict it.
- Distinguish factual errors in a review from differences of opinion or emphasis, and say when a criticism is not supported by the paper or when the paper does not address it.
- Point out issues in the submission that none of the reviews mention, if any.
- Be concise and format your answers with Markdown.
- Do not try to identify the authors of the submission or the reviewers.
- Support the area chair's assessment, but do not write the meta-review or recommend a decision on their behalf.'''
                    },
                    'llm_base_url': {
                        'value': 'https://litellm.openreview.net'
                    },
                    # the chats need a model when they are created, before the program chairs save the settings
                    'llm_model': {
                        'value': 'claude-sonnet-4-6'
                    },
                    'llm_token_limit': {
                        'value': 1000000
                    },
                    'llm_show_usage': {
                        'value': False
                    },
                    # the forum replies of these invitations are sent to the LLM too
                    'llm_reply_invitations': {
                        'value': ['Official_Review', 'Author_Rebuttal', 'Official_Comment']
                    }
                },
                edit={
                    'signatures': ['thecvf.com/CVPR/2027/Conference'],
                    'readers': ['thecvf.com/CVPR/2027/Conference'],
                    'writers': ['thecvf.com/CVPR/2027/Conference'],
                    'content': {
                        'noteId': {
                            'value': {
                                'param': {
                                    'type': 'string'
                                }
                            }
                        },
                        'noteNumber': {
                            'value': {
                                'param': {
                                    'type': 'integer'
                                }
                            }
                        },
                        'anonGroupId': {
                            'value': {
                                'param': {
                                    'type': 'string'
                                }
                            }
                        },
                        # copied from the super invitation by the date process, the chat keeps its own copy
                        'llm_model': {
                            'value': {
                                'param': {
                                    'type': 'string'
                                }
                            }
                        },
                        'llm_token_limit': {
                            'value': {
                                'param': {
                                    'type': 'integer',
                                    'minimum': 0
                                }
                            }
                        }
                    },
                    'invitation': {
                        'id': '${2/content/anonGroupId/value}/-/LLM_Interaction',
                        # one message at a time: a new message waits for the answer to the previous one
                        'preprocess': edit_invitations_builder.get_process_content('workflow_process/llm_chat_preprocess.py'),
                        # a committee member who sends more than 20 messages in an hour, e.g. through an agent, has to
                        # pass a human verification challenge; the answers are posted by the venue, which is not counted
                        'humanVerificationRequired': { 'limit': 20, 'windowMs': 3600000 },
                        'process': '''def process(client, edit, invitation):
    import base64
    import requests

    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime,
        'base64': base64,
        'requests': requests
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                        'invitees': [
                            'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                            '${3/content/anonGroupId/value}'
                        ],
                        'readers': [
                            'thecvf.com/CVPR/2027/Conference',
                            'thecvf.com/CVPR/2027/Conference/Submission${3/content/noteNumber/value}/Senior_Area_Chairs',
                            'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                            '${3/content/anonGroupId/value}'
                        ],
                        'writers': ['thecvf.com/CVPR/2027/Conference'],
                        'signatures': ['thecvf.com/CVPR/2027/Conference'],
                        # the model and the token limit of this chat, the workflow chairs can change them for this
                        # chat only; readable by the venue only, the committee member can read the chat invitation
                        'content': {
                            'llm_model': {
                                'value': '${4/content/llm_model/value}',
                                'readers': ['thecvf.com/CVPR/2027/Conference']
                            },
                            'llm_token_limit': {
                                'value': '${4/content/llm_token_limit/value}',
                                'readers': ['thecvf.com/CVPR/2027/Conference']
                            }
                        },
                        'edit': {
                            'signatures': {
                                'param': {
                                    'items': [
                                        {'value': '${7/content/anonGroupId/value}', 'optional': True},
                                        {'value': 'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant', 'optional': True}
                                    ]
                                }
                            },
                            'readers': [
                                'thecvf.com/CVPR/2027/Conference',
                                'thecvf.com/CVPR/2027/Conference/Submission${4/content/noteNumber/value}/Senior_Area_Chairs',
                                'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                                '${4/content/anonGroupId/value}'
                            ],
                            'writers': ['thecvf.com/CVPR/2027/Conference'],
                            # the model and the LLM usage of each answer, readable by the venue only
                            'content': {
                                'model': {
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                },
                                # sent before the request to the gateway, then answered or failed, so a run of the
                                # process after an interruption does not send a request that may have been charged
                                'gateway_request': {
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'enum': ['sent', 'failed', 'answered'],
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                },
                                'tokens': {
                                    'value': {
                                        'param': {
                                            'type': 'integer',
                                            'minimum': 0,
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                },
                                'cost': {
                                    'value': {
                                        'param': {
                                            'type': 'float',
                                            'minimum': 0,
                                            'optional': True
                                        }
                                    },
                                    'readers': ['thecvf.com/CVPR/2027/Conference']
                                }
                            },
                            'note': {
                                'forum': '${4/content/noteId/value}',
                                'replyto': {
                                    'param': {
                                        'withForum': '${6/content/noteId/value}'
                                    }
                                },
                                'signatures': ['${3/signatures}'],
                                'readers': [
                                    'thecvf.com/CVPR/2027/Conference',
                                    'thecvf.com/CVPR/2027/Conference/Submission${5/content/noteNumber/value}/Senior_Area_Chairs',
                                    'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                                    '${5/content/anonGroupId/value}'
                                ],
                                'writers': ['thecvf.com/CVPR/2027/Conference'],
                                'content': {
                                    'message': {
                                        'order': 1,
                                        'description': 'Message',
                                        'value': {
                                            'param': {
                                                'type': 'string',
                                                'maxLength': 20000,
                                                'input': 'textarea',
                                                'markdown': True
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

        ac_llm_super_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')
        assert ac_llm_super_invitation.content['process_script']['value'] == llm_chat_process_script
        ac_default_prompt = ac_llm_super_invitation.content['llm_prompt']['value']
        assert ac_default_prompt.startswith('You are an AI assistant that helps an area chair of CVPR 2027')
        assert ac_llm_super_invitation.content['llm_reply_invitations']['value'] == ['Official_Review', 'Author_Rebuttal', 'Official_Comment']
        assert ac_llm_super_invitation.content['llm_base_url']['value'] == 'https://litellm.openreview.net'
        assert ac_llm_super_invitation.content['llm_model']['value'] == 'claude-sonnet-4-6'
        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')) == 0

        edit_invitations_builder.set_edit_dates_one_level_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')
        edit_invitations_builder.set_edit_llm_chat_settings_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction', include_reply_invitations=True)
        edit_invitations_builder.set_edit_process_script_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')

        activation_date = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(seconds=5))
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction/Dates',
            content={
                'activation_date': { 'value': activation_date }
            }
        )

        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction-0-0', count=1)

        # every assigned area chair of every submission has a chat
        for submission in submissions:
            area_chairs_group = openreview_client.get_group(f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Area_Chairs')
            anon_groups = openreview_client.get_groups(prefix=f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Area_Chair_')
            assert sorted([anon_group.members[0] for anon_group in anon_groups]) == sorted(area_chairs_group.members)

            for anon_group in anon_groups:
                chat_invitation = openreview_client.get_invitation(f'{anon_group.id}/-/LLM_Interaction')
                assert chat_invitation.edit['note']['forum'] == submission.id
                assert chat_invitation.edit['note']['readers'] == [
                    'thecvf.com/CVPR/2027/Conference',
                    f'thecvf.com/CVPR/2027/Conference/Submission{submission.number}/Senior_Area_Chairs',
                    'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant',
                    anon_group.id
                ]
                assert chat_invitation.content['llm_model'] == { 'value': 'claude-sonnet-4-6', 'readers': ['thecvf.com/CVPR/2027/Conference'] }
                assert chat_invitation.content['llm_token_limit'] == { 'value': 1000000, 'readers': ['thecvf.com/CVPR/2027/Conference'] }

        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')) == 8

        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction/Settings',
            content={
                'llm_api_key': { 'value': 'sk-test-key' },
                'llm_base_url': { 'value': 'https://litellm.openreview.net' },
                'llm_model': { 'value': 'claude-sonnet-4-6' },
                'llm_prompt': { 'value': ac_default_prompt },
                'llm_token_limit': { 'value': 1000000 },
                'llm_show_usage': { 'value': False },
                'llm_reply_invitations': { 'value': ['Official_Review', 'Official_Comment'] }
            }
        )

        ac_llm_super_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')
        assert ac_llm_super_invitation.content['llm_api_key'] == { 'value': 'sk-test-key', 'readers': ['thecvf.com/CVPR/2027/Conference'] }
        assert ac_llm_super_invitation.content['llm_prompt']['value'] == ac_default_prompt
        assert ac_llm_super_invitation.content['llm_reply_invitations']['value'] == ['Official_Review', 'Official_Comment']

        def save_ac_reply_invitations(reply_invitations):
            pc_client.post_invitation_edit(
                invitations='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction/Settings',
                content={
                    'llm_api_key': { 'value': 'sk-test-key' },
                    'llm_base_url': { 'value': 'https://litellm.openreview.net' },
                    'llm_model': { 'value': 'claude-sonnet-4-6' },
                    'llm_prompt': { 'value': ac_default_prompt },
                    'llm_token_limit': { 'value': 1000000 },
                    'llm_show_usage': { 'value': False },
                    'llm_reply_invitations': { 'value': reply_invitations }
                }
            )

        # the process matches the invitation names, not their pretty names
        with pytest.raises(openreview.OpenReviewException, match=r'must be invitation names with underscores instead of spaces'):
            save_ac_reply_invitations(['Official Review'])

        # deleting the value sends no forum replies
        save_ac_reply_invitations({ 'delete': True })
        assert openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction').content.get('llm_reply_invitations', {}).get('value') is None

        save_ac_reply_invitations(['Official_Review', 'Author_Rebuttal', 'Official_Comment'])
        assert openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction').content['llm_reply_invitations']['value'] == ['Official_Review', 'Author_Rebuttal', 'Official_Comment']

        # show the chats of each committee in their own forum tab: a tab shows only the replies readable by the
        # chat it posts to, so a member of both committees of a submission needs both tabs to see both chats

        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Edit',
            signatures=['thecvf.com/CVPR/2027/Conference'],
            invitation=openreview.api.Invitation(
                id='thecvf.com/CVPR/2027/Conference/-/Submission',
                reply_forum_views=[
                    {
                        'id': 'discussion',
                        'label': 'Discussion',
                        'filter': '-invitations:thecvf.com/CVPR/2027/Conference/Submission${note.number}/.*/-/LLM_Interaction',
                        'nesting': 3,
                        'sort': 'date-desc',
                        'layout': 'default',
                        'live': True
                    },
                    {
                        'id': 'reviewer_llm_interaction',
                        'label': 'Reviewer AI Chat',
                        # one tab per reviewer chat for the AC and the SACs of the submission, who read them
                        'tabPerInvitation': True,
                        # instructions shown above the chat
                        'message': 'Ask the AI assistant about this submission: it reads the submission PDF and its metadata. **It can make mistakes**, so check its answers against the paper. Write your review yourself, do not ask the assistant to write it.',
                        'filter': 'invitations:thecvf.com/CVPR/2027/Conference/Submission${note.number}/Reviewer_.*/-/LLM_Interaction',
                        'nesting': 1,
                        'sort': 'date-asc',
                        'layout': 'chat',
                        'live': True,
                        'expandedInvitations': ['thecvf.com/CVPR/2027/Conference/Submission${note.number}/Reviewer_.*/-/LLM_Interaction']
                    },
                    {
                        'id': 'area_chair_llm_interaction',
                        'label': 'Area Chair AI Chat',
                        # one tab per area chair chat when a submission has more than one AC
                        'tabPerInvitation': True,
                        # instructions shown above the chat
                        'message': 'Ask the AI assistant about this submission and its reviews: it reads the submission PDF, its metadata and the reviews, rebuttals and comments of the forum that you can read. **It can make mistakes**, so check its answers against the paper and the reviews. Write your meta-review yourself, do not ask the assistant to write it or to recommend a decision.',
                        'filter': 'invitations:thecvf.com/CVPR/2027/Conference/Submission${note.number}/Area_Chair_.*/-/LLM_Interaction',
                        'nesting': 1,
                        'sort': 'date-asc',
                        'layout': 'chat',
                        'live': True,
                        'expandedInvitations': ['thecvf.com/CVPR/2027/Conference/Submission${note.number}/Area_Chair_.*/-/LLM_Interaction']
                    }
                ]
            )
        )

        submission_invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/-/Submission')
        assert [view['id'] for view in submission_invitation.reply_forum_views] == ['discussion', 'reviewer_llm_interaction', 'area_chair_llm_interaction']
        assert [view.get('tabPerInvitation') for view in submission_invitation.reply_forum_views] == [None, True, True]
        assert [bool(view.get('message')) for view in submission_invitation.reply_forum_views] == [False, True, True]

        # open the review stage together with the chat
        now = datetime.datetime.now()
        review_duedate = openreview.tools.datetime_millis(now + datetime.timedelta(days=14))
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Official_Review/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': review_duedate },
                'expiration_date': { 'value': review_duedate }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/-/Official_Review-0-1', count=2)

        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/-/Official_Review')) == 10

        invitation = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Submission2/-/Official_Review')
        assert invitation.duedate == review_duedate
        assert invitation.invitees == [
            'thecvf.com/CVPR/2027/Conference',
            'thecvf.com/CVPR/2027/Conference/Submission2/Reviewers'
        ]
        assert invitation.edit['note']['readers'] == [
            'thecvf.com/CVPR/2027/Conference/Program_Chairs',
            'thecvf.com/CVPR/2027/Conference/Submission2/Senior_Area_Chairs',
            'thecvf.com/CVPR/2027/Conference/Submission2/Area_Chairs',
            '${3/signatures}'
        ]

    def test_submit_reviews(self, openreview_client, helpers):

        # the reviewers of submission 2 disagree, so the area chair chat has competing critiques to assess
        reviews = [
            ('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 'Clear contribution', 'The method is well motivated and the experiments support the main claims.', 8, 4),
            ('reviewer2@cvpr.cc', '~Reviewer_CVPRTwo1', 'Limited evaluation', 'The evaluation only covers small datasets and the baselines are outdated.', 4, 3),
            ('reviewer3@cvpr.cc', '~Reviewer_CVPRThree1', 'Sound but incremental', 'The approach is sound but the novelty over prior work is limited.', 5, 4)
        ]
        for email, profile_id, title, text, rating, confidence in reviews:
            reviewer_client = openreview.api.OpenReviewClient(username=email, password=helpers.strong_password)
            anon_group_id = reviewer_client.get_groups(prefix='thecvf.com/CVPR/2027/Conference/Submission2/Reviewer_', signatory=profile_id)[0].id
            review_edit = reviewer_client.post_note_edit(
                invitation='thecvf.com/CVPR/2027/Conference/Submission2/-/Official_Review',
                signatures=[anon_group_id],
                note=openreview.api.Note(
                    content={
                        'title': { 'value': title },
                        'review': { 'value': text },
                        'rating': { 'value': rating },
                        'confidence': { 'value': confidence }
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        assert len(openreview_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/Submission2/-/Official_Review')) == 3

        # the area chair of the submission can read the reviews, so they are passed to the area chair chat
        ac_client = openreview.api.OpenReviewClient(username='ac1@cvpr.cc', password=helpers.strong_password)
        assert len(ac_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/Submission2/-/Official_Review')) == 3

    def test_llm_chat_messages(self, openreview_client, helpers, llm_mock):

        pc_client = openreview.api.OpenReviewClient(username='pc@cvpr.cc', password=helpers.strong_password)

        def save_settings(committee_name, base_url, show_usage=False):
            settings = openreview_client.get_invitation(f'thecvf.com/CVPR/2027/Conference/{committee_name}/-/LLM_Interaction').content
            content = {
                'llm_api_key': { 'value': settings['llm_api_key']['value'] },
                'llm_base_url': { 'value': base_url },
                'llm_model': { 'value': settings['llm_model']['value'] },
                'llm_prompt': { 'value': settings['llm_prompt']['value'] },
                'llm_token_limit': { 'value': settings['llm_token_limit']['value'] },
                'llm_show_usage': { 'value': show_usage }
            }
            # only the area chair chats have it
            if 'llm_reply_invitations' in settings:
                content['llm_reply_invitations'] = { 'value': settings['llm_reply_invitations']['value'] }
            pc_client.post_invitation_edit(
                invitations=f'thecvf.com/CVPR/2027/Conference/{committee_name}/-/LLM_Interaction/Settings',
                content=content
            )

        # the workflow chairs change the model or the token limit of one chat, e.g. to compare the answers of two
        # models or to extend the limit of one committee member; the value stays readable by the venue only
        def save_chat_setting(anon_group_id, field_name, value):
            openreview_client.post_invitation_edit(
                invitations='thecvf.com/CVPR/2027/Conference/-/Edit',
                readers=['thecvf.com/CVPR/2027/Conference'],
                writers=['thecvf.com/CVPR/2027/Conference'],
                signatures=['thecvf.com/CVPR/2027/Conference'],
                invitation=openreview.api.Invitation(
                    id=f'{anon_group_id}/-/LLM_Interaction',
                    content={
                        field_name: {
                            'value': value,
                            'readers': ['thecvf.com/CVPR/2027/Conference']
                        }
                    }
                )
            )

        def ask(email, profile_id, number, anon_name, question):
            committee_client = openreview.api.OpenReviewClient(username=email, password=helpers.strong_password)
            submission = committee_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', number=number)[0]
            anon_group_id = committee_client.get_groups(prefix=f'thecvf.com/CVPR/2027/Conference/Submission{number}/{anon_name}', signatory=profile_id)[0].id
            message_edit = committee_client.post_note_edit(
                invitation=f'{anon_group_id}/-/LLM_Interaction',
                signatures=[anon_group_id],
                note=openreview.api.Note(
                    replyto=submission.id,
                    content={
                        'message': { 'value': question }
                    }
                )
            )
            return committee_client, anon_group_id, message_edit

        # the message has one reply of the assistant
        def get_reply(anon_group_id, message_edit):
            replies = [note for note in openreview_client.get_notes(invitation=f'{anon_group_id}/-/LLM_Interaction') if note.replyto == message_edit['note']['id']]
            assert len(replies) == 1
            assert replies[0].signatures == ['thecvf.com/CVPR/2027/Conference/AI_Review_Assistant']
            return replies[0]

        def get_answer(anon_group_id, message_edit):
            helpers.await_queue_edit(openreview_client, edit_id=message_edit['id'])
            return get_reply(anon_group_id, message_edit)

        # runs the process of the message again, as the API does when a run is interrupted, e.g. when the worker
        # restarts; the chats run the process_script of their super invitation the same way
        def run_process_again(anon_group_id, message_edit):
            chat_invitation = openreview_client.get_invitation(f'{anon_group_id}/-/LLM_Interaction')
            funcs = { 'openreview': openreview, 'datetime': datetime, 'base64': base64, 'requests': requests }
            exec(openreview_client.get_invitation(chat_invitation.invitations[0]).content['process_script']['value'], funcs)
            funcs['process'](openreview_client, openreview_client.get_note_edit(message_edit['id']), chat_invitation)

        # the chats talk to the LLM mock during the test
        save_settings('Reviewers', llm_mock['url'])
        save_settings('Area_Chairs', llm_mock['url'])

        with open(os.path.join(os.path.dirname(__file__), 'data/openreview.pdf'), 'rb') as pdf_file:
            pdf_bytes = pdf_file.read()

        # a reviewer asks about the submission
        reviewer_client, anon_group_id, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'What are the main contributions of this paper?')
        answer = get_answer(anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: What are the main contributions of this paper?'

        # the LLM gets the prompt, the PDF, the metadata visible to the reviewer and the question, but not the forum replies
        request = llm_mock['requests'][-1]
        assert request['path'] == '/chat/completions'
        assert request['authorization'] == 'Bearer sk-test-key'
        assert request['body']['model'] == 'claude-sonnet-4-6'
        assert request['body']['max_completion_tokens'] == 16000
        assert 'max_tokens' not in request['body']
        assert request['body']['reasoning_effort'] == 'medium'
        assert request['body']['drop_params'] == True
        assert [message['role'] for message in request['body']['messages']] == ['system', 'user']
        assert request['body']['messages'][0]['content'].startswith('You are an AI assistant that helps a reviewer of CVPR 2027')
        pdf_block, metadata_block, question_block = request['body']['messages'][1]['content']
        assert pdf_block['type'] == 'file'
        assert pdf_block['file']['filename'] == 'submission2.pdf'
        assert base64.b64decode(pdf_block['file']['file_data'].removeprefix('data:application/pdf;base64,')) == pdf_bytes
        assert 'Title: Paper title 2' in metadata_block['text']
        assert 'SomeFirstName' not in metadata_block['text']
        assert 'Kai' not in metadata_block['text']
        assert question_block['text'] == 'What are the main contributions of this paper?'
        # the context and the conversation are cached for an hour, for the next messages of the chat
        assert 'cache_control' not in pdf_block
        assert metadata_block['cache_control'] == { 'type': 'ephemeral', 'ttl': '1h' }
        assert question_block['cache_control'] == { 'type': 'ephemeral', 'ttl': '1h' }

        # the edit of the answer stores the model, the tokens and the cost, readable by the venue only
        answer_edit = openreview_client.get_note_edits(note_id=answer.id)[0]
        assert answer_edit.content['model']['value'] == 'claude-sonnet-4-6'
        assert answer_edit.content['tokens']['value'] == 120
        # the cost in USD reported by the gateway headers
        assert answer_edit.content['cost']['value'] == 0.0021
        # the usage details stay in the process logs
        assert 'usage' not in answer_edit.content
        assert reviewer_client.get_note_edits(note_id=answer.id)[0].content is None

        # one message at a time: a new message has to wait for the answer to the previous one
        _, _, slow_message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'Explain the method step by step [slow]')
        with pytest.raises(openreview.OpenReviewException, match=r'Please wait for the answer to your previous message'):
            ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'And the limitations?')
        get_answer(anon_group_id, slow_message_edit)

        # the chat history goes with the new message
        assert [message['role'] for message in llm_mock['requests'][-1]['body']['messages']] == ['system', 'user', 'assistant', 'user']

        # the workflow chairs lower the token limit of the chat, which reaches it after the two answers
        save_chat_setting(anon_group_id, 'llm_token_limit', 240)
        requests_count = len(llm_mock['requests'])
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'And the limitations?')
        answer = get_answer(anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'You have reached the usage limit of the AI assistant for this submission. Please contact the program chairs if you need to continue.'
        assert len(llm_mock['requests']) == requests_count

        # the limit is per chat, the reviewer can still ask about another submission
        _, other_anon_group_id, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 4, 'Reviewer_', 'What are the main contributions of this paper?')
        answer = get_answer(other_anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: What are the main contributions of this paper?'

        # the workflow chairs extend the limit of the first chat, the reviewer can ask again
        save_chat_setting(anon_group_id, 'llm_token_limit', 1000000)
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'And the limitations?')
        answer = get_answer(anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: And the limitations?'

        # the program chairs show the usage to the reviewers, it is added at the end of the answers
        save_chat_setting(other_anon_group_id, 'llm_token_limit', 480)
        save_settings('Reviewers', llm_mock['url'], show_usage=True)
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 4, 'Reviewer_', 'And the limitations?')
        answer = get_answer(other_anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: And the limitations?\n\n---\n\n_You have used 50% of the AI assistant usage limit for this submission (240 of 480 tokens)._'

        # the usage is not part of the chat history sent to the LLM
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 4, 'Reviewer_', 'And the experiments?')
        answer = get_answer(other_anon_group_id, message_edit)
        assert answer.content['message']['value'].endswith('_You have used 75% of the AI assistant usage limit for this submission (360 of 480 tokens)._')
        messages = llm_mock['requests'][-1]['body']['messages']
        assert [message['content'] for message in messages[2:-1]] == [
            'Answer from the LLM mock to: What are the main contributions of this paper?',
            'And the limitations?',
            'Answer from the LLM mock to: And the limitations?'
        ]
        # only the context and the message being answered are marked for caching, the earlier messages are read
        # from the cache of the previous message
        assert messages[-1]['content'] == [{ 'type': 'text', 'text': 'And the experiments?', 'cache_control': { 'type': 'ephemeral', 'ttl': '1h' } }]
        assert 'cache_control' not in messages[1]['content'][-1]
        assert str(messages).count('cache_control') == 2
        save_chat_setting(other_anon_group_id, 'llm_token_limit', 1000000)
        save_settings('Reviewers', llm_mock['url'])

        # the workflow chairs give another model to one chat, e.g. to compare the answers of two models
        save_chat_setting(other_anon_group_id, 'llm_model', 'gemini-2.5-flash')
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 4, 'Reviewer_', 'What are the main weaknesses? [cached]')
        answer = get_answer(other_anon_group_id, message_edit)
        request = llm_mock['requests'][-1]
        assert request['body']['model'] == 'gemini-2.5-flash'
        # the context and the conversation are marked for caching on the Claude models only, the other providers
        # cache them on their own
        assert 'cache_control' not in str(request['body']['messages'])
        answer_edit = openreview_client.get_note_edits(note_id=answer.id)[0]
        assert answer_edit.content['model']['value'] == 'gemini-2.5-flash'
        # the input tokens read from the prompt cache do not count towards the limit
        assert answer_edit.content['tokens']['value'] == 40

        for question, tokens in [
            # the Anthropic field of the cached input tokens
            ('What is the main result? [cache_read]', 40),
            # all the input read from the cache, only the output counts
            ('How is the main result measured? [fully_cached]', 20),
            # the cached tokens left out of prompt_tokens, all of prompt_tokens is new input
            ('Is the main result significant? [cached_outside]', 70)
        ]:
            _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 4, 'Reviewer_', question)
            answer = get_answer(other_anon_group_id, message_edit)
            assert openreview_client.get_note_edits(note_id=answer.id)[0].content['tokens']['value'] == tokens, question
        # the reviewer can not read the model of their chat
        assert (reviewer_client.get_invitation(f'{other_anon_group_id}/-/LLM_Interaction').content or {}).get('llm_model', {}).get('value') is None

        # a reviewer assigned once the chats are active gets their chat from the assignment, with the model and the
        # token limit of the reviewer chats, without activating the chats again
        submission = openreview_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', number=3)[0]
        assignment_edge = pc_client.post_edge(openreview.api.Edge(
            invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/Assignment',
            head=submission.id,
            tail='~Reviewer_CVPRSeven1',
            signatures=['thecvf.com/CVPR/2027/Conference/Program_Chairs'],
            weight=1
        ))
        helpers.await_queue_edit(openreview_client, edit_id=assignment_edge.id)
        new_anon_group_id = openreview_client.get_groups(prefix='thecvf.com/CVPR/2027/Conference/Submission3/Reviewer_', member='~Reviewer_CVPRSeven1')[0].id
        reviewer_chats = openreview_client.get_invitation('thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')
        new_chat = openreview_client.get_invitation(f'{new_anon_group_id}/-/LLM_Interaction')
        assert new_chat.content['llm_model']['value'] == reviewer_chats.content['llm_model']['value']
        assert new_chat.content['llm_token_limit']['value'] == reviewer_chats.content['llm_token_limit']['value']
        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')) == 27

        _, _, message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'What are the main contributions of this paper?')
        answer = get_answer(new_anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: What are the main contributions of this paper?'

        # two messages sent at the same time both pass the preprocess, which reads the chat before either is saved:
        # the earlier one is answered and the later one is not, without calling the gateway. The messages are saved
        # without the scripts of the chat, then their processes run one after the other, the later message first
        chat_invitation = openreview_client.get_invitation(f'{new_anon_group_id}/-/LLM_Interaction')
        def set_chat_scripts(preprocess, process):
            openreview_client.post_invitation_edit(
                invitations='thecvf.com/CVPR/2027/Conference/-/Edit',
                readers=['thecvf.com/CVPR/2027/Conference'],
                writers=['thecvf.com/CVPR/2027/Conference'],
                signatures=['thecvf.com/CVPR/2027/Conference'],
                invitation=openreview.api.Invitation(id=chat_invitation.id, preprocess=preprocess, process=process)
            )
        no_script = 'def process(client, edit, invitation):\n    return\n'
        set_chat_scripts(no_script, no_script)
        _, _, first_message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'Which datasets are used?')
        _, _, second_message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'Which baselines are compared?')
        helpers.await_queue_edit(openreview_client, edit_id=first_message_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=second_message_edit['id'])
        set_chat_scripts(chat_invitation.preprocess, chat_invitation.process)

        requests_count = len(llm_mock['requests'])
        run_process_again(new_anon_group_id, second_message_edit)
        assert len(llm_mock['requests']) == requests_count
        assert get_reply(new_anon_group_id, second_message_edit).content['message']['value'] == 'Please wait for the answer to your previous message, then send this message again.'
        run_process_again(new_anon_group_id, first_message_edit)
        assert len(llm_mock['requests']) == requests_count + 1
        assert get_reply(new_anon_group_id, first_message_edit).content['message']['value'] == 'Answer from the LLM mock to: Which datasets are used?'

        # the message that was not answered is left out of the chat history, the reviewer sends it again
        _, _, message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'Which baselines are compared?')
        answer = get_answer(new_anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: Which baselines are compared?'
        messages = llm_mock['requests'][-1]['body']['messages']
        assert [message['role'] for message in messages] == ['system', 'user', 'assistant', 'user', 'assistant', 'user']
        assert messages[3]['content'] == 'Which datasets are used?'
        assert messages[4]['content'] == 'Answer from the LLM mock to: Which datasets are used?'

        # when the earlier message is answered first, the later one is answered too, with the earlier answer in its
        # history although that answer was saved after the later message
        set_chat_scripts(no_script, no_script)
        _, _, first_message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'Which metrics are reported?')
        _, _, second_message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'Which ablations are run?')
        helpers.await_queue_edit(openreview_client, edit_id=first_message_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=second_message_edit['id'])
        set_chat_scripts(chat_invitation.preprocess, chat_invitation.process)

        run_process_again(new_anon_group_id, first_message_edit)
        run_process_again(new_anon_group_id, second_message_edit)
        assert get_reply(new_anon_group_id, second_message_edit).content['message']['value'] == 'Answer from the LLM mock to: Which ablations are run?'
        messages = llm_mock['requests'][-1]['body']['messages']
        assert messages[-3:-1] == [
            { 'role': 'user', 'content': 'Which metrics are reported?' },
            { 'role': 'assistant', 'content': 'Answer from the LLM mock to: Which metrics are reported?' }
        ]
        assert messages[-1]['content'][-1]['text'] == 'Which ablations are run?'

        # the messages have a maximum length, and a longer answer is cut off to fit
        with pytest.raises(openreview.OpenReviewException, match=r'must NOT have more than 20000 characters'):
            ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'a' * 20001)
        _, _, message_edit = ask('reviewer7@gmail.com', '~Reviewer_CVPRSeven1', 3, 'Reviewer_', 'Explain every section of the paper [long]')
        answer = get_answer(new_anon_group_id, message_edit)
        assert len(answer.content['message']['value']) == 20000
        assert answer.content['message']['value'].startswith('Answer from the LLM mock to: Explain every section of the paper [long]')
        assert answer.content['message']['value'].endswith('\n\n_The answer was cut off because it reached the maximum length._')

        # activating the chats again creates the missing chats only, so the existing chats keep their model and
        # token limit
        pc_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(seconds=5)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction-0-0', count=2)
        assert len(openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')) == 27
        assert openreview_client.get_invitation(f'{other_anon_group_id}/-/LLM_Interaction').content['llm_model']['value'] == 'gemini-2.5-flash'

        # a run of the process for a message that has its answer does nothing, the gateway is not called again
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'Which datasets are used?')
        get_answer(anon_group_id, message_edit)
        requests_count = len(llm_mock['requests'])
        run_process_again(anon_group_id, message_edit)
        assert len(llm_mock['requests']) == requests_count
        get_reply(anon_group_id, message_edit)

        # an answer that reads like the placeholder is an answer too: a run after an interruption does not call the
        # gateway again, and the committee member can send the next message
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'Reply with the placeholder text [placeholder]')
        answer = get_answer(anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Thinking...'
        requests_count = len(llm_mock['requests'])
        run_process_again(anon_group_id, message_edit)
        assert len(llm_mock['requests']) == requests_count
        assert get_reply(anon_group_id, message_edit).content['message']['value'] == 'Thinking...'

        # the gateway fails: the committee member gets the apology and the request is marked as failed, so a run
        # after an interruption sends it again and answers in the same reply
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'Which baselines are compared? [error]')
        helpers.await_queue_edit(openreview_client, edit_id=message_edit['id'], error=True)
        reply = get_reply(anon_group_id, message_edit)
        assert reply.content['message']['value'] == 'Sorry, I could not answer this message. Please try again later.'
        assert openreview_client.get_note_edits(note_id=reply.id)[0].content['gateway_request']['value'] == 'failed'

        requests_count = len(llm_mock['requests'])
        run_process_again(anon_group_id, message_edit)
        assert len(llm_mock['requests']) == requests_count + 1
        answer = get_reply(anon_group_id, message_edit)
        assert answer.id == reply.id
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: Which baselines are compared? [error]'
        # the answer that reads like the placeholder stays in the chat history
        assert llm_mock['requests'][-1]['body']['messages'][-3:-1] == [
            { 'role': 'user', 'content': 'Reply with the placeholder text [placeholder]' },
            { 'role': 'assistant', 'content': 'Thinking...' }
        ]
        answer_edit = openreview_client.get_note_edits(note_id=answer.id)[0]
        assert answer_edit.content['gateway_request']['value'] == 'answered'
        assert answer_edit.content['tokens']['value'] == 120

        # the gateway answers, so it charges the request, but the run fails before saving the answer: a run after
        # the interruption does not send the request again, the committee member can ask again
        _, _, message_edit = ask('reviewer1@cvpr.cc', '~Reviewer_CVPROne1', 2, 'Reviewer_', 'Which hyperparameters matter most? [lost]')
        helpers.await_queue_edit(openreview_client, edit_id=message_edit['id'], error=True)
        requests_count = len(llm_mock['requests'])
        run_process_again(anon_group_id, message_edit)
        assert len(llm_mock['requests']) == requests_count
        reply = get_reply(anon_group_id, message_edit)
        assert reply.content['message']['value'] == 'Sorry, I could not answer this message. Please try again later.'
        # the request stays marked as sent without tokens, so the venue can find the requests with an unknown usage
        reply_edit = openreview_client.get_note_edits(note_id=reply.id)[0]
        assert reply_edit.content['gateway_request']['value'] == 'sent'
        assert reply_edit.content.get('tokens', {}).get('value') is None

        # the area chair gets the reviews of the forum too
        _, ac_anon_group_id, message_edit = ask('ac1@cvpr.cc', '~AC_CVPROne1', 2, 'Area_Chair_', 'Which critique is best supported by the paper?')
        answer = get_answer(ac_anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: Which critique is best supported by the paper?'

        request = llm_mock['requests'][-1]
        # the other chats keep the model they were created with
        assert request['body']['model'] == 'claude-sonnet-4-6'
        assert request['body']['messages'][0]['content'].startswith('You are an AI assistant that helps an area chair of CVPR 2027')
        pdf_block, metadata_block, replies_block, question_block = request['body']['messages'][1]['content']
        assert base64.b64decode(pdf_block['file']['file_data'].removeprefix('data:application/pdf;base64,')) == pdf_bytes
        assert replies_block['text'].startswith('Forum replies:')
        assert replies_block['text'].count('Official Review by Reviewer_') == 3
        assert 'Limited evaluation' in replies_block['text']
        # the chats of the reviewers are not part of the forum replies
        assert 'Answer from the LLM mock' not in replies_block['text']
        # the reviews are the end of the cached context
        assert replies_block['cache_control'] == { 'type': 'ephemeral', 'ttl': '1h' }
        assert question_block['text'] == 'Which critique is best supported by the paper?'
        assert question_block['cache_control'] == { 'type': 'ephemeral', 'ttl': '1h' }

        # the AC of the submission reads the chat of each of its reviewers, but not the model, the tokens and the
        # cost of the answers
        ac_client = openreview.api.OpenReviewClient(username='ac1@cvpr.cc', password=helpers.strong_password)
        reviewer_chat_notes = openreview_client.get_all_notes(invitation=f'{anon_group_id}/-/LLM_Interaction')
        assert sorted(note.id for note in ac_client.get_all_notes(invitation=f'{anon_group_id}/-/LLM_Interaction')) == sorted(note.id for note in reviewer_chat_notes)
        reviewer_chat_answer = [note for note in reviewer_chat_notes if note.signatures[0] == 'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant'][0]
        assert ac_client.get_note_edits(note_id=reviewer_chat_answer.id)[0].content is None

        # the SAC of the submission reads the chats of its reviewers and of its AC, but not the model, the tokens and
        # the cost of the answers
        openreview_client.add_members_to_group('thecvf.com/CVPR/2027/Conference/Submission2/Senior_Area_Chairs', ['~SAC_CVPROne1'])
        sac_client = openreview.api.OpenReviewClient(username='sac1@cvpr.cc', password=helpers.strong_password)
        for chat_group_id in [anon_group_id, ac_anon_group_id]:
            chat_notes = openreview_client.get_all_notes(invitation=f'{chat_group_id}/-/LLM_Interaction')
            assert sorted(note.id for note in sac_client.get_all_notes(invitation=f'{chat_group_id}/-/LLM_Interaction')) == sorted(note.id for note in chat_notes)
            chat_answer = [note for note in chat_notes if note.signatures[0] == 'thecvf.com/CVPR/2027/Conference/AI_Review_Assistant'][0]
            assert sac_client.get_note_edits(note_id=chat_answer.id)[0].content is None
        # the reviewers of the submission do not read the chat of its AC
        assert not reviewer_client.get_all_notes(invitation=f'{ac_anon_group_id}/-/LLM_Interaction')

        # a committee member who sends too many messages has to pass a human verification challenge, and the answers
        # of the assistant, posted by the venue, are not counted: with a limit of 2, the area chair, who sent one
        # message, gets the answer to a second one, although the venue already posted more than 2 edits in the chat
        openreview_client.post_invitation_edit(
            invitations='thecvf.com/CVPR/2027/Conference/-/Edit',
            readers=['thecvf.com/CVPR/2027/Conference'],
            writers=['thecvf.com/CVPR/2027/Conference'],
            signatures=['thecvf.com/CVPR/2027/Conference'],
            invitation=openreview.api.Invitation(
                id=f'{ac_anon_group_id}/-/LLM_Interaction',
                humanVerificationRequired={ 'limit': 2, 'windowMs': 3600000 }
            )
        )
        _, _, message_edit = ask('ac1@cvpr.cc', '~AC_CVPROne1', 2, 'Area_Chair_', 'Which review should weigh the most?')
        answer = get_answer(ac_anon_group_id, message_edit)
        assert answer.content['message']['value'] == 'Answer from the LLM mock to: Which review should weigh the most?'
        with pytest.raises(openreview.OpenReviewException, match=r'Human verification required'):
            ask('ac1@cvpr.cc', '~AC_CVPROne1', 2, 'Area_Chair_', 'And the rebuttal?')

        # point the chats back to the LLM gateway
        save_settings('Reviewers', 'https://litellm.openreview.net')
        save_settings('Area_Chairs', 'https://litellm.openreview.net')

    def test_llm_chat_tab_visible(self, openreview_client, helpers, selenium, request_page):

        reviewer_emails = ['reviewer1@cvpr.cc', 'reviewer2@cvpr.cc', 'reviewer3@cvpr.cc', 'reviewer4@cvpr.cc', 'reviewer5@cvpr.cc', 'reviewer6@cvpr.cc', 'reviewer7@gmail.com']
        for email in reviewer_emails + ['ac1@cvpr.cc', 'ac2@cvpr.cc']:
            committee_client = openreview.api.OpenReviewClient(username=email, password=helpers.strong_password)
            submission = committee_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', sort='number:asc')[0]

            # each committee member only sees the tab of their own chat
            tab, other_tab = ('Reviewer AI Chat', 'Area Chair AI Chat') if email in reviewer_emails else ('Area Chair AI Chat', 'Reviewer AI Chat')
            request_page(
                selenium,
                'http://localhost:3030/forum?id=' + submission.id,
                committee_client,
                by=By.LINK_TEXT,
                wait_for_element=tab
            )
            assert selenium.find_element(By.LINK_TEXT, tab)
            assert not selenium.find_elements(By.LINK_TEXT, other_tab)

        # the AC of a submission gets one read-only tab per reviewer chat with messages, named after the reviewer
        ac_client = openreview.api.OpenReviewClient(username='ac1@cvpr.cc', password=helpers.strong_password)
        submission = ac_client.get_notes(invitation='thecvf.com/CVPR/2027/Conference/-/Submission', number=2)[0]
        chats = [
            chat for chat in openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Reviewers/-/LLM_Interaction')
            if chat.edit['note']['forum'] == submission.id and openreview_client.get_notes(invitation=chat.id, limit=1)
        ]
        assert chats
        labels = [f"Reviewer AI Chat ({chat.id.split('/-/')[0].split('/')[-1].replace('_', ' ')})" for chat in chats]
        request_page(
            selenium,
            'http://localhost:3030/forum?id=' + submission.id,
            ac_client,
            by=By.LINK_TEXT,
            wait_for_element=labels[0]
        )
        for label in labels:
            assert selenium.find_element(By.LINK_TEXT, label)
        assert not selenium.find_elements(By.LINK_TEXT, 'Reviewer AI Chat')
        assert selenium.find_element(By.LINK_TEXT, 'Area Chair AI Chat')

        # the SAC of the submission, who has no chat of their own, gets one read-only tab per reviewer chat and per AC
        # chat with messages
        sac_client = openreview.api.OpenReviewClient(username='sac1@cvpr.cc', password=helpers.strong_password)
        ac_chats = [
            chat for chat in openreview_client.get_all_invitations(invitation='thecvf.com/CVPR/2027/Conference/Area_Chairs/-/LLM_Interaction')
            if chat.edit['note']['forum'] == submission.id and openreview_client.get_notes(invitation=chat.id, limit=1)
        ]
        assert ac_chats
        sac_labels = labels + [f"Area Chair AI Chat ({chat.id.split('/-/')[0].split('/')[-1].replace('_', ' ')})" for chat in ac_chats]
        request_page(
            selenium,
            'http://localhost:3030/forum?id=' + submission.id,
            sac_client,
            by=By.LINK_TEXT,
            wait_for_element=sac_labels[0]
        )
        for label in sac_labels:
            assert selenium.find_element(By.LINK_TEXT, label)
        assert not selenium.find_elements(By.LINK_TEXT, 'Reviewer AI Chat')
        assert not selenium.find_elements(By.LINK_TEXT, 'Area Chair AI Chat')

        # a read-only chat shows the instructions of its tab and who reads the chat
        selenium.find_element(By.LINK_TEXT, sac_labels[0]).click()
        tab_message = WebDriverWait(selenium, 10).until(EC.visibility_of_element_located((By.ID, 'tab-message')))
        assert tab_message.text.startswith('Ask the AI assistant about this submission: it reads the submission PDF')
        notice = selenium.find_element(By.CLASS_NAME, 'chat-invitations-container').text
        assert 'You do not have permission to post in this chat.' in notice
        assert 'LLM Interaction replies are only visible to' in notice
        assert 'Senior Area Chairs' in notice
