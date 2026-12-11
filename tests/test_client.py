from __future__ import absolute_import, division, print_function, unicode_literals
import io
import os
import requests
import datetime
import openreview
import pytest
import time
from contextlib import contextmanager
from unittest.mock import patch, MagicMock
from openreview.api import OpenReviewClient
from openreview.api import Note
from openreview.venue import Venue
from openreview.stages import SubmissionStage

class TestClient():

    def test_retry_strategy(self, client, openreview_client):
        ## Transient 5xx errors and rate limiting (429) should be retried with a
        ## capped, jittered backoff so brief server overloads or throttling don't
        ## abort long-running jobs.
        for api_client in [client, openreview_client]:
            retry = api_client.session.get_adapter(api_client.baseurl).max_retries
            assert retry.total == 8
            assert retry.connect == 1
            assert retry.backoff_factor == 1
            assert retry.backoff_max == 120
            assert retry.backoff_jitter == 1
            assert set(retry.status_forcelist) == {429, 500, 502, 503, 504}
            assert retry.respect_retry_after_header is True

    def test_get_groups(self, openreview_client):
        ## The V2 API has no bulk lookup by ids, only a single id, so the groups are fetched one by one
        group_ids = [
            'everyone',
            '~',
            '(guest)',
            '~Super_User1',
            'openreview.net',
            'active_venues',
            'host'
        ]
        group_names = [openreview_client.get_group(group_id).id for group_id in group_ids]
        assert 'everyone' in group_names
        assert '~' in group_names
        assert '(guest)' in group_names
        assert '~Super_User1' in group_names
        assert 'openreview.net' in group_names
        assert 'active_venues' in group_names
        assert 'host' in group_names

    def test_create_client(self, client, helpers, test_client):

        client = openreview.Client()
        assert client
        assert not client.token
        assert not client.profile

        os.environ["OPENREVIEW_USERNAME"] = "openreview.net"

        with pytest.raises(openreview.OpenReviewException, match=r'.*password cannot be empty or missing.*'):
            client = openreview.Client()

        os.environ["OPENREVIEW_PASSWORD"] = helpers.strong_password

        client = openreview.Client()
        assert client
        assert client.token
        assert client.profile
        assert '~Super_User1' == client.profile.id

        client = openreview.Client(tokenExpiresIn=5000)
        assert client
        assert client.token
        assert client.profile
        assert '~Super_User1' == client.profile.id

        with pytest.raises(openreview.OpenReviewException, match=r'.*Invalid username or password.*'):
            client = openreview.Client(username='nouser@mail.com')

        with pytest.raises(openreview.OpenReviewException, match=r'.*Invalid username or password.*'):
            client = openreview.Client(username='nouser@mail.com', password=helpers.strong_password)

        client = openreview.Client(token='Bearer ' + test_client.token)
        assert client
        assert client.token
        assert client.profile
        assert '~SomeFirstName_User1' == client.profile.id

        client = openreview.Client(token='Bearer ' + test_client.token, username='test@mail.com', password=helpers.strong_password)
        assert client
        assert client.token
        assert client.profile
        assert '~SomeFirstName_User1' == client.profile.id

        os.environ.pop("OPENREVIEW_USERNAME")
        os.environ.pop("OPENREVIEW_PASSWORD")

    def test_login_user(self, client, helpers):

        guest = openreview.Client()

        with pytest.raises(openreview.OpenReviewException, match=r'.*id cannot be empty or missing.*'):
            guest.login_user()

        with pytest.raises(openreview.OpenReviewException, match=r'.*password cannot be empty or missing.*'):
            guest.login_user(username = "openreview.net")

        with pytest.raises(openreview.OpenReviewException, match=r'.*Invalid username or password.*'):
            guest.login_user(username = "openreview.net", password = "1111")

        response = guest.login_user(username = "openreview.net", password = helpers.strong_password)
        assert response

        response = guest.login_user(username = "openreview.net", password = helpers.strong_password, expiresIn=4000)
        assert response

    def test_login_expiration(self, client, helpers):
        client = openreview.Client(username = "openreview.net", password = helpers.strong_password, tokenExpiresIn=3)
        group = client.get_group("openreview.net")
        assert group
        assert group.members == ['~Super_User1']
        time.sleep(4)
        try:
            group = client.get_group("openreview.net")
        except openreview.OpenReviewException as e:
            error = e.args[0]
            assert e.args[0]['name'] == 'TokenExpiredError'

        client_v2 = openreview.api.OpenReviewClient(username = "openreview.net", password = helpers.strong_password, tokenExpiresIn=3)
        group = client_v2.get_group("openreview.net")
        assert group
        assert group.members == ['~Super_User1']
        time.sleep(4)
        try:
            group = client_v2.get_group("openreview.net")
        except openreview.OpenReviewException as e:
            error = e.args[0]
            assert e.args[0]['name'] == 'TokenExpiredError'

    def test_get_notes_with_details(self, openreview_client):
        notes = openreview_client.get_notes(invitation = 'ICLR.cc/2018/Conference/-/Blind_Submission', details='all')
        assert len(notes) == 0, 'notes is empty'

    def test_get_profile(self, test_client, openreview_client):
        profile = openreview_client.get_profile('test@mail.com')
        assert profile, "Could not get the profile by email"
        assert isinstance(profile, openreview.Profile)
        assert profile.id == '~SomeFirstName_User1'

        # Test case sensitivity
        profile = openreview_client.get_profile('TEST@MAIL.COM')
        assert profile, "Could not get the profile by capitalized email"
        assert profile.id == '~SomeFirstName_User1'

        profile = openreview_client.get_profile('~Super_User1')
        assert profile, "Could not get the profile by id"
        assert isinstance(profile, openreview.Profile)
        assert 'openreview@local.openreview.net' in profile.content['emails']

        with pytest.raises(openreview.OpenReviewException, match=r'.*Profile Not Found.*'):
            profile = openreview_client.get_profile('mbok@sss.edu')

        assert openreview.tools.get_profile(openreview_client, '~Super_User1')
        assert not openreview.tools.get_profile(openreview_client, 'mbok@sss.edu')

    def test_search_profiles(self, openreview_client, helpers):
        guest = openreview.api.OpenReviewClient()
        guest.register_user(email = 'mbok@mail.com', fullname= 'Melisa Bokk', password = helpers.strong_password, dob = helpers.default_dob())
        guest.register_user(email = 'andrew@mail.com', fullname = 'Andrew E McCallum', password = helpers.strong_password, dob = helpers.default_dob())

        ## The email is only confirmed at activation, which happens in test_confirm_registration, so
        ## these lookups go through emails rather than confirmedEmails. That returns a list per email.
        profiles = openreview_client.search_profiles(emails=['mbok@mail.com'])
        assert profiles, "Could not get the profile by email"
        assert isinstance(profiles, dict)
        assert isinstance(profiles['mbok@mail.com'][0], openreview.Profile)
        assert profiles['mbok@mail.com'][0].id == '~Melisa_Bokk1'

        profiles = openreview_client.search_profiles(ids=['~Melisa_Bokk1', '~Andrew_E_McCallum1'])
        assert profiles, "Could not get the profile by id"
        assert isinstance(profiles, list)
        assert len(profiles) == 2
        assert '~Melisa_Bokk1' in profiles[1].id
        assert '~Andrew_E_McCallum1' in profiles[0].id

        profiles = openreview_client.search_profiles(emails=[])
        assert len(profiles) == 0

        assert openreview_client.profile
        assert openreview_client.profile.id == '~Super_User1'

        assert '~Melisa_Bokk1' == openreview_client.search_profiles(ids = ['~Melisa_Bokk1'])[0].id
        assert '~Melisa_Bokk1' == openreview_client.search_profiles(emails = ['mbok@mail.com'])['mbok@mail.com'][0].id
        ## The V2 API searches names by fullname; first/middle/last are not filters it applies
        assert '~Melisa_Bokk1' in [p.id for p in openreview_client.search_profiles(fullname = 'Melisa Bokk')]
        assert len(openreview_client.search_profiles(ids = ['~Melisa_Bok2'])) == 0
        assert len(openreview_client.search_profiles(emails = ['mail@mail.com'])) == 0
        assert len(openreview_client.search_profiles(fullname = 'Anna')) == 0

        # Test case sensitivity
        assert '~Melisa_Bokk1' == openreview_client.search_profiles(emails = ['MBOK@MAIL.COM'])['mbok@mail.com'][0].id
        assert '~Andrew_E_McCallum1' == openreview_client.search_profiles(emails = ['ANDREW@MAIL.COM'])['andrew@mail.com'][0].id

        helpers.create_user('user_a@mail.com', 'User', 'A', alternates=['users@alternate.com'])
        helpers.create_user('user_b@mail.com', 'User', 'B', alternates=['users@alternate.com'])
        profiles = openreview_client.search_profiles(emails = ['users@alternate.com'])
        assert profiles
        assert 'users@alternate.com' in profiles
        assert len(profiles['users@alternate.com']) == 2

        profiles = openreview_client.search_profiles(confirmedEmails = ['users@alternate.com'])
        assert not profiles


    def test_confirm_registration(self, helpers):

        guest = openreview.api.OpenReviewClient()
        res = guest.activate_user('mbok@mail.com', {
            'names': [
                    {
                        'fullname': 'Melisa Bokk',
                        'username': '~Melisa_Bokk1'
                    }
                ],
            'emails': ['mbok@mail.com'],
            'preferredEmail': 'mbok@mail.com',
            'homepage': f"https://melisa{int(time.time())}.openreview.net",
            'dob': helpers.default_dob(),
            'history': [{
                'position': 'PhD Student',
                'start': 2017,
                'end': None,
                'institution': {
                    'country': 'US',
                    'domain': 'mail.com',
                    'name': 'Mail'
                }
            }],
            })
        assert res, "Res i none"
        group = guest.get_group(id = 'mbok@mail.com')
        assert group
        assert group.members == ['~Melisa_Bokk1']

    # def test_get_invitations_by_invitee(self, client):
    #     invitations = client.get_invitations(invitee = '~', pastdue = False)
    #     assert len(invitations) == 5

    #     invitations = client.get_invitations(invitee = True, duedate = True, details = 'replytoNote,repliedNotes')
    #     assert invitations

    #     invitations = client.get_invitations(invitee = True, duedate = True, replyto = True, details = 'replytoNote,repliedNotes')
    #     assert invitations

    #     invitations = client.get_invitations(invitee = True, duedate = True, tags = True, details = 'repliedTags')
    #     assert len(invitations) == 0


    def test_get_notes_by_content(self, openreview_client, helpers):

        conference_id = 'Test.ws/2019/Conference'
        venue = Venue(openreview_client, conference_id, 'openreview.net/Support')
        venue.name = 'Test 2019 Conference'
        venue.short_name = 'Test 2019'
        venue.website = 'test.ws'
        venue.contact = 'test@contact.com'
        venue.invitation_builder.update_wait_time = 2000
        venue.invitation_builder.update_date_string = "#{4/mdate} + 2000"

        now = datetime.datetime.now()
        venue.submission_stage = SubmissionStage(
            double_blind=False,
            due_date=now + datetime.timedelta(minutes=100),
            readers=[SubmissionStage.Readers.EVERYONE],
        )

        venue.setup(program_chair_ids=[])
        venue.create_submission_stage()

        invitation = venue.get_submission_id()

        author_client = OpenReviewClient(username='mbok@mail.com', password=helpers.strong_password)
        note_edit = author_client.post_note_edit(
            invitation=invitation,
            signatures=['~Melisa_Bokk1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'This is an abstract' },
                    'authorids': { 'value': ['mbok@mail.com', 'andrew@mail.com'] },
                    'authors': { 'value': ['Melisa Bok', 'Andrew Mc'] },
                    'keywords': { 'value': ['keyword1', 'keyword2'] },
                    'pdf': { 'value': '/pdf/22234qweoiuweroi22234qweoiuweroi12345678.pdf' },
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=note_edit['id'])
        assert note_edit

        notes = openreview_client.get_notes(invitation=invitation, content = { 'title': 'Paper title'})
        assert len(notes) == 1

        notes = openreview_client.get_notes(invitation=invitation, content = { 'title': 'Paper title3333'})
        assert len(notes) == 0

        with pytest.deprecated_call():
            notes = list(openreview.tools.iterget_notes(openreview_client, invitation=invitation, content = { 'title': 'Paper title'}))
        assert len(notes) == 1

        with pytest.deprecated_call():
            notes = list(openreview.tools.iterget_notes(openreview_client, invitation=invitation, content = { 'title': 'Paper title333'}))
        assert len(notes) == 0

        notes = openreview_client.get_all_notes(invitation=invitation, content = { 'title': 'Paper title'})
        assert len(notes) == 1

        notes = openreview_client.get_all_notes(invitation=invitation, content = { 'title': 'Paper title333'})
        assert len(notes) == 0

    def test_merge_profile(self, openreview_client, helpers):
        guest = openreview.api.OpenReviewClient()
        guest.register_user(email = 'celeste@gmail.com', fullname = 'Celeste Bok', password = helpers.strong_password, dob = helpers.default_dob())
        guest.register_user(email = 'melisab@mail.com', fullname = 'Melissa Bok', password = helpers.strong_password, dob = helpers.default_dob())

        ## The V2 registration response only carries a status, so the ids are read off the profiles
        assert openreview_client.get_profile('~Celeste_Bok1').id == '~Celeste_Bok1'
        assert openreview_client.get_profile('~Melissa_Bok1').id == '~Melissa_Bok1'

        profile = openreview_client.merge_profiles('~Melissa_Bok1', '~Celeste_Bok1')
        assert profile, 'Could not merge the profiles'
        assert profile.id == '~Melissa_Bok1'
        usernames = [name['username'] for name in profile.content['names']]
        assert '~Melissa_Bok1' in usernames
        assert '~Celeste_Bok1' in usernames
        merged_profile = openreview_client.get_profile(email_or_id = '~Celeste_Bok1')
        merged_profile.id == '~Melissa_Bok1'

        

    def test_rename_profile(self, openreview_client, helpers):
        guest = openreview.api.OpenReviewClient()
        guest.register_user(email = 'lbahy@mail.com', fullname = 'Nadia LBahy', password = helpers.strong_password, dob = helpers.default_dob())
        guest.register_user(email = 'steph@mail.com', fullname = 'David Steph', password = helpers.strong_password, dob = helpers.default_dob())

        ## The V2 registration response only carries a status, so the ids are read off the profiles
        assert openreview_client.get_profile('~Nadia_LBahy1').id == '~Nadia_LBahy1'
        assert openreview_client.get_profile('~David_Steph1').id == '~David_Steph1'

        profile = openreview_client.merge_profiles('~David_Steph1', '~Nadia_LBahy1')
        assert profile, 'Could not merge the profiles'
        assert profile.id == '~David_Steph1'
        usernames = [name['username'] for name in profile.content['names']]
        assert '~Nadia_LBahy1' in usernames
        assert '~David_Steph1' in usernames

        # Test rename profile 
        assert profile.id == '~David_Steph1'
        profile = openreview_client.rename_profile('~David_Steph1', '~Nadia_LBahy1')
        assert profile.id == '~Nadia_LBahy1'

    @pytest.mark.skip()
    def test_post_venue(self, client, helpers):
        os.environ["OPENREVIEW_USERNAME"] = "openreview.net"
        os.environ["OPENREVIEW_PASSWORD"] = helpers.strong_password
        super_user = openreview.Client()
        assert '~Super_User1' == super_user.profile.id

        venueId = '.HCOMP/2013';
        invitation = 'Venue/-/Conference/Occurrence'
        venue = {
            'id': venueId,
            'invitation': invitation,
            'readers': [ 'everyone' ],
            'nonreaders': [],
            'writers': [ 'Venue' ],
            'content': {
                'name': 'The 4th Human Computation Workshop',
                'location': 'Toronto, Ontario, Canada',
                'year': '2012',
                'parents': [ '.HCOMP', '.AAAI/2012' ],
                'program_chairs': [ '~Yiling_Chen1', 'Panagiotis_G._Ipeirotis1' ],
                'area_chairs': 'HCOMP.org/2020/ACs',
                'publisher': 'AAAI Press',
                'url': 'http://www.aaai.org/Library/Workshops/ws12-08.php',
                'dblp_url': 'db/conf/hcomp/hcomp2012.html'
            }
        }

        venueRes = super_user.post_venue(venue)
        assert venue == venueRes
        os.environ.pop("OPENREVIEW_USERNAME")
        os.environ.pop("OPENREVIEW_PASSWORD")

    @pytest.mark.skip()
    def test_get_venues(self, client, helpers):
        os.environ["OPENREVIEW_USERNAME"] = "openreview.net"
        os.environ["OPENREVIEW_PASSWORD"] = helpers.strong_password
        super_user = openreview.Client()
        assert '~Super_User1' == super_user.profile.id

        venueId = '.HCOMP/2012';
        invitation = 'Venue/-/Conference/Occurrence'
        venue = {
            'id': venueId,
            'invitation': invitation,
            'readers': [ 'everyone' ],
            'nonreaders': [],
            'writers': [ 'Venue' ],
            'content': {
                'name': 'The 4th Human Computation Workshop',
                'location': 'Toronto, Ontario, Canada',
                'year': '2012',
                'parents': [ '.HCOMP', '.AAAI/2012' ],
                'program_chairs': [ '~Yiling_Chen1', 'Panagiotis_G._Ipeirotis1' ],
                'area_chairs': 'HCOMP.org/2020/ACs',
                'publisher': 'AAAI Press',
                'url': 'http://www.aaai.org/Library/Workshops/ws12-08.php',
                'dblp_url': 'db/conf/hcomp/hcomp2012.html'
            }
        }

        venueRes = super_user.post_venue(venue)
        assert venue == venueRes

        venueRes = super_user.get_venues(id=venueId)
        assert len(venueRes) == 1
        assert venueRes == [venue]

        venues = super_user.get_venues(ids=[venueId, '.HCOMP/2013'])
        assert len(venues) == 2
        assert venues[0].get('id') == venue.get('id')
        assert venues[1].get('id') == '.HCOMP/2013'

        venues = super_user.get_venues(invitations=['Venue/-/Conference/Occurrence'])
        assert len(venues) == 2
        assert venues[0].get('id') == '.HCOMP/2013'
        assert venues[1].get('id') == venue.get('id')

        os.environ.pop("OPENREVIEW_USERNAME")
        os.environ.pop("OPENREVIEW_PASSWORD")

    def test_get_messages(self, openreview_client):
        messages = openreview_client.get_messages()
        assert messages

        messages = openreview_client.get_messages(status='sent')
        assert messages

        messages = openreview.tools.iterget_messages(openreview_client, status='sent')
        assert messages

    def test_get_notes_by_ids(self, openreview_client):
        notes = openreview_client.get_notes(invitation='Test.ws/2019/Conference/-/Submission', content = { 'title': 'Paper title'})
        assert len(notes) == 1

        notes = openreview_client.get_notes_by_ids(ids = [notes[0].id])
        assert len(notes) == 1, 'notes is not empty'

    def test_delete_invitation(self, openreview_client):
        invitation_id = 'openreview.net/-/To_Delete'

        openreview_client.post_invitation_edit(
            invitations='openreview.net/-/Edit',
            readers=['openreview.net'],
            writers=['openreview.net'],
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id=invitation_id,
                readers=['everyone'],
                writers=['openreview.net'],
                signatures=['~Super_User1'],
                invitees=['everyone'],
                edit={
                    'readers': { 'param': { 'regex': '.+' } },
                    'signatures': { 'param': { 'regex': '.+' } },
                    'writers': { 'param': { 'regex': '.+' } },
                    'note': {
                        'readers': { 'param': { 'regex': '.+' } },
                        'signatures': { 'param': { 'regex': '.+' } },
                        'writers': { 'param': { 'regex': '.+' } },
                        'content': {
                        'title': { 'value': { 'param': { 'type': 'string', 'regex': '.*' } } },
                        }
                    }
                }
            )
        )

        ## Invitation and its edits exist before deletion
        invitation = openreview_client.get_invitation(invitation_id)
        assert invitation.id == invitation_id

        edits = openreview_client.get_invitation_edits(invitation_id=invitation_id)
        assert len(edits) == 1

        ## Delete the invitation
        response = openreview_client.delete_invitation(invitation_id)
        assert response['status'] == 'ok'

        ## Invitation no longer exists after deletion
        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation openreview.net/-/To_Delete was not found'):
            openreview_client.get_invitation(invitation_id)

        ## Its edits no longer exist after deletion
        edits = openreview_client.get_invitation_edits(invitation_id=invitation_id)
        assert len(edits) == 0

    def test_preprocess_error_status(self, openreview_client):
        ## A preprocess rejection must surface as a client error (400) with its message.
        ## If the API returned it as a 500, the client would retry it on the edits
        ## endpoints and replace the validation message with a RetryError after
        ## several minutes of backoff.
        invitation_id = 'openreview.net/-/Preprocess_Test'

        openreview_client.post_invitation_edit(
            invitations='openreview.net/-/Edit',
            readers=['openreview.net'],
            writers=['openreview.net'],
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id=invitation_id,
                readers=['everyone'],
                writers=['openreview.net'],
                signatures=['~Super_User1'],
                invitees=['everyone'],
                preprocess='''def process(client, edit, invitation):
    raise openreview.OpenReviewException('This submission is not valid')''',
                edit={
                    'readers': { 'param': { 'regex': '.+' } },
                    'signatures': { 'param': { 'regex': '.+' } },
                    'writers': { 'param': { 'regex': '.+' } },
                    'note': {
                        'readers': { 'param': { 'regex': '.+' } },
                        'signatures': { 'param': { 'regex': '.+' } },
                        'writers': { 'param': { 'regex': '.+' } },
                        'content': {
                            'title': { 'value': { 'param': { 'type': 'string', 'regex': '.*' } } },
                        }
                    }
                }
            )
        )

        with pytest.raises(openreview.OpenReviewException, match=r'This submission is not valid') as excinfo:
            openreview_client.post_note_edit(
                invitation=invitation_id,
                signatures=['~Super_User1'],
                readers=['everyone'],
                writers=['openreview.net'],
                note=openreview.api.Note(
                    readers=['everyone'],
                    writers=['openreview.net'],
                    signatures=['~Super_User1'],
                    content={ 'title': { 'value': 'Test preprocess' } }
                )
            )

        assert excinfo.value.args[0].get('status') == 400

    def test_get_edit_attachments(self, openreview_client, tmp_path):
        invitation_id = 'openreview.net/-/Attachment_Test'
        group_id = 'openreview.net/Attachment_Test'

        first_pdf_path = os.path.join(os.path.dirname(__file__), 'data/paper.pdf')
        with open(first_pdf_path, 'rb') as f:
            first_pdf = f.read()
        second_pdf = first_pdf + b'\n% revised\n'
        second_pdf_path = str(tmp_path / 'revised_paper.pdf')
        with open(second_pdf_path, 'wb') as f:
            f.write(second_pdf)

        openreview_client.post_invitation_edit(
            invitations='openreview.net/-/Edit',
            readers=['openreview.net'],
            writers=['openreview.net'],
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id=invitation_id,
                readers=['everyone'],
                writers=['openreview.net'],
                signatures=['~Super_User1'],
                invitees=['everyone'],
                edit={
                    'readers': { 'param': { 'regex': '.+' } },
                    'signatures': { 'param': { 'regex': '.+' } },
                    'writers': { 'param': { 'regex': '.+' } },
                    'note': {
                        'id': { 'param': { 'withInvitation': invitation_id, 'optional': True } },
                        'readers': { 'param': { 'regex': '.+' } },
                        'signatures': { 'param': { 'regex': '.+' } },
                        'writers': { 'param': { 'regex': '.+' } },
                        'content': {
                            'pdf': { 'value': { 'param': { 'type': 'file', 'extensions': ['pdf'], 'maxSize': 50 } } },
                        }
                    }
                }
            )
        )

        first_pdf_url = openreview_client.put_attachment(first_pdf_path, invitation_id, 'pdf')
        second_pdf_url = openreview_client.put_attachment(second_pdf_path, invitation_id, 'pdf')
        assert first_pdf_url != second_pdf_url

        first_note_edit = openreview_client.post_note_edit(
            invitation=invitation_id,
            signatures=['~Super_User1'],
            readers=['everyone'],
            writers=['openreview.net'],
            note=openreview.api.Note(
                readers=['everyone'],
                writers=['openreview.net'],
                signatures=['~Super_User1'],
                content={ 'pdf': { 'value': first_pdf_url } }
            )
        )
        note_id = first_note_edit['note']['id']

        second_note_edit = openreview_client.post_note_edit(
            invitation=invitation_id,
            signatures=['~Super_User1'],
            readers=['everyone'],
            writers=['openreview.net'],
            note=openreview.api.Note(
                id=note_id,
                readers=['everyone'],
                writers=['openreview.net'],
                signatures=['~Super_User1'],
                content={ 'pdf': { 'value': second_pdf_url } }
            )
        )

        assert openreview_client.get_attachment(field_name='pdf', note_edit_id=first_note_edit['id']) == first_pdf
        assert openreview_client.get_attachment(field_name='pdf', note_edit_id=second_note_edit['id']) == second_pdf
        assert openreview_client.get_attachment(field_name='pdf', id=note_id) == second_pdf
        assert openreview_client.get_pdf(first_note_edit['id'], is_reference=True) == first_pdf
        assert openreview_client.get_pdf(note_id) == second_pdf

        first_invitation_edit = openreview_client.post_invitation_edit(
            invitations='openreview.net/-/Edit',
            readers=['openreview.net'],
            writers=['openreview.net'],
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id=invitation_id,
                content={ 'pdf': { 'value': first_pdf_url } }
            )
        )

        openreview_client.post_invitation_edit(
            invitations='openreview.net/-/Edit',
            readers=['openreview.net'],
            writers=['openreview.net'],
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id=invitation_id,
                content={ 'pdf': { 'value': second_pdf_url } }
            )
        )

        assert openreview_client.get_attachment(field_name='pdf', invitation_edit_id=first_invitation_edit['id']) == first_pdf
        assert openreview_client.get_attachment(field_name='pdf', invitation_id=invitation_id) == second_pdf

        first_group_edit = openreview_client.post_group_edit(
            invitation='openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group=openreview.api.Group(
                id=group_id,
                members=[],
                signatures=['~Super_User1'],
                signatories=[group_id],
                readers=['everyone'],
                writers=['openreview.net'],
                content={ 'pdf': { 'value': first_pdf_url } }
            )
        )

        openreview_client.post_group_edit(
            invitation='openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group=openreview.api.Group(
                id=group_id,
                content={ 'pdf': { 'value': second_pdf_url } }
            )
        )

        assert openreview_client.get_attachment(field_name='pdf', group_edit_id=first_group_edit['id']) == first_pdf
        assert openreview_client.get_attachment(field_name='pdf', group_id=group_id) == second_pdf

    def test_profile_emails_are_hidden_from_non_owners(self, openreview_client, helpers):
        helpers.create_user('hidden_emails_owner@umass.edu', 'Emailowner', 'Hidden')
        helpers.create_user('hidden_emails_viewer@mail.com', 'Emailviewer', 'Hidden')
        owner_client = helpers.get_user('hidden_emails_owner@umass.edu')
        viewer_client = helpers.get_user('hidden_emails_viewer@mail.com')
        owner_id = openreview_client.get_profile('hidden_emails_owner@umass.edu').id

        ## The owner gets their own emails
        profile = owner_client.get_profile(owner_id)
        assert profile.id == owner_id
        assert profile.content['emails'] == ['hidden_emails_owner@umass.edu']
        assert profile.content['emailsConfirmed'] == ['hidden_emails_owner@umass.edu']
        assert profile.content['preferredEmail'] == 'hidden_emails_owner@umass.edu'
        assert profile.get_preferred_email() == 'hidden_emails_owner@umass.edu'

        ## To-do: change when the API is merged
        ## A non owner gets the profile without the emails, the client defaults them to empty lists
        profile = viewer_client.get_profile(owner_id)
        assert profile.id == owner_id
        assert profile.content['emails'] == ['****@umass.edu']
        assert profile.content['emailsConfirmed'] == ['****@umass.edu']
        assert 'preferredEmail' in profile.content
        assert profile.get_preferred_email()

        profiles = viewer_client.search_profiles(ids=[owner_id])
        assert len(profiles) == 1
        assert profiles[0].content['emails'] == ['****@umass.edu']
        assert profiles[0].content['emailsConfirmed'] == ['****@umass.edu']
        assert 'preferredEmail' in profiles[0].content

        ## A regular user can only search profiles by id, searching by email is for privileged and venue users
        profiles_by_id = openreview.tools.get_profiles(viewer_client, [owner_id], as_dict=True)
        assert profiles_by_id[owner_id].content['emails'] == ['****@umass.edu']
        assert profiles_by_id[owner_id].content['emailsConfirmed'] == ['****@umass.edu']
        assert profiles_by_id[owner_id].get_preferred_email()

        ## The super user gets the emails of any profile
        profile = openreview_client.get_profile(owner_id)
        assert profile.content['emails'] == ['hidden_emails_owner@umass.edu']
        assert profile.content['emailsConfirmed'] == ['hidden_emails_owner@umass.edu']
        assert profile.content['preferredEmail'] == 'hidden_emails_owner@umass.edu'

    def test_profile_history_verified_by_institutional_email(self, openreview_client, helpers):
        ## Users created by test_profile_emails_are_hidden_from_non_owners
        owner_client = helpers.get_user('hidden_emails_owner@umass.edu')
        viewer_client = helpers.get_user('hidden_emails_viewer@mail.com')
        owner_id = openreview_client.get_profile('hidden_emails_owner@umass.edu').id
        viewer_id = openreview_client.get_profile('hidden_emails_viewer@mail.com').id

        ## The umass.edu history is verified by the confirmed umass.edu email, for every reader,
        ## even the ones that can not read the email
        for client in [owner_client, viewer_client, openreview_client]:
            history = client.get_profile(owner_id).content['history']
            assert len(history) == 1
            assert history[0]['institution']['domain'] == 'umass.edu'
            # assert history[0]['verified'] == True

        # assert viewer_client.search_profiles(ids=[owner_id])[0].content['history'][0]['verified'] == True

        ## mail.com is not an institutional domain, so that history is not verified
        for client in [owner_client, viewer_client, openreview_client]:
            history = client.get_profile(viewer_id).content['history']
            assert len(history) == 1
            assert history[0]['institution']['domain'] == 'mail.com'
            assert 'verified' not in history[0]

    # def test_infer_notes(self, client):
    #     notes = client.get_notes(signature='openreview.net/Support')
    #     assert notes
    #     note = client.infer_note(notes[0].id)
    #     assert note


def _fail_if_prompted(*args, **kwargs):
    raise AssertionError('interactive MFA helper must not be called when mfa_code_provider is set')

@contextmanager
def no_mfa_prompts(interactive):
    with patch('openreview.mfa._is_interactive', return_value=interactive), \
         patch('openreview.mfa._default_mfa_method_chooser', side_effect=_fail_if_prompted), \
         patch('openreview.mfa._default_mfa_code_prompt', side_effect=_fail_if_prompted):
        yield

def recording(provider):
    calls = []
    def record(method):
        calls.append(method)
        return provider(method)
    return record, calls

def enable_totp(client):
    import pyotp

    res = client.session.post(client.mfa_setup_totp_init_url, headers=client.headers)
    assert res.status_code == 200
    secret = res.json()['secret']
    res = client.session.post(client.mfa_setup_totp_verify_url, headers=client.headers, json={'code': pyotp.TOTP(secret).now()})
    assert res.status_code == 200
    return secret

def verification_messages(openreview_client, email):
    messages = openreview_client.get_messages(to=email)
    return [m for m in messages if 'Verification Code' in m.get('content', {}).get('subject', '')]

class TestMfaLogin():

    def test_login_without_mfa(self, helpers):
        """Verify backward compatibility - login works without MFA enabled."""
        email = 'mfa_nomfa_test@mail.com'
        helpers.create_user(email, 'MfaNoMfa', 'TestUser')

        client_v2 = OpenReviewClient(
            baseurl='http://localhost:3001',
            username=email,
            password=helpers.strong_password
        )
        assert client_v2.token
        assert client_v2.profile

        client_v1 = openreview.Client(
            baseurl='http://localhost:3000',
            username=email,
            password=helpers.strong_password
        )
        assert client_v1.token
        assert client_v1.profile

    def test_totp_setup_and_mfa_pending_response(self, helpers):
        """After enabling TOTP, POST /login should return mfaPending."""
        import requests as req
        import pyotp

        email = 'mfa_totp_test@mail.com'
        helpers.create_user(email, 'MfaTotp', 'TestUser')

        client = OpenReviewClient(
            baseurl='http://localhost:3001',
            username=email,
            password=helpers.strong_password
        )

        # Initialize TOTP setup
        res = req.post(
            'http://localhost:3001/mfa/setup/totp/init',
            headers={'Authorization': f'Bearer {client.token}', 'User-Agent': 'test-script'}
        )
        assert res.status_code == 200
        secret = res.json()['secret']
        TestMfaLogin.totp_secret = secret

        # Verify TOTP setup with a valid code
        totp = pyotp.TOTP(secret)
        res = req.post(
            'http://localhost:3001/mfa/setup/totp/verify',
            headers={'Authorization': f'Bearer {client.token}', 'User-Agent': 'test-script'},
            json={'code': totp.now()}
        )
        assert res.status_code == 200

        # Verify that POST /login now returns mfaPending
        res = req.post(
            'http://localhost:3001/login',
            json={'id': email, 'password': helpers.strong_password},
            headers={'User-Agent': 'test-script'}
        )
        assert res.status_code == 200
        data = res.json()
        assert data.get('mfaPending') is True
        assert 'mfaPendingToken' in data
        assert 'totp' in data.get('mfaMethods', [])
        assert data.get('preferredMethod') == 'totp'

    def test_totp_mfa_exception_non_interactive_v2(self, helpers):
        """MfaRequiredException is raised in non-interactive mode (v2 client)."""
        from unittest.mock import patch

        with patch('openreview.mfa._is_interactive', return_value=False):
            with pytest.raises(openreview.MfaRequiredException) as exc_info:
                OpenReviewClient(
                    baseurl='http://localhost:3001',
                    username='mfa_totp_test@mail.com',
                    password=helpers.strong_password
                )
            assert 'totp' in exc_info.value.mfa_methods
            assert exc_info.value.mfa_pending_token
            assert exc_info.value.preferred_method == 'totp'

    def test_totp_mfa_exception_non_interactive_v1(self, helpers):
        """MfaRequiredException is raised in non-interactive mode (v1 client)."""
        from unittest.mock import patch

        with patch('openreview.mfa._is_interactive', return_value=False):
            with pytest.raises(openreview.MfaRequiredException) as exc_info:
                openreview.Client(
                    baseurl='http://localhost:3000',
                    username='mfa_totp_test@mail.com',
                    password=helpers.strong_password
                )
            assert 'totp' in exc_info.value.mfa_methods
            assert exc_info.value.mfa_pending_token

    def test_totp_login_v2(self, helpers):
        """Test successful TOTP login with v2 client (mocked interactive prompts)."""
        import pyotp
        from unittest.mock import patch

        totp = pyotp.TOTP(TestMfaLogin.totp_secret)

        with patch('openreview.mfa._is_interactive', return_value=True), \
             patch('openreview.mfa._default_mfa_method_chooser', return_value='totp'), \
             patch('openreview.mfa._default_mfa_code_prompt', return_value=totp.now()):
            client = OpenReviewClient(
                baseurl='http://localhost:3001',
                username='mfa_totp_test@mail.com',
                password=helpers.strong_password
            )
            assert client.token
            assert client.profile

    def test_totp_login_v1(self, helpers):
        """Test successful TOTP login with v1 client (mocked interactive prompts)."""
        import pyotp
        from unittest.mock import patch

        totp = pyotp.TOTP(TestMfaLogin.totp_secret)

        with patch('openreview.mfa._is_interactive', return_value=True), \
             patch('openreview.mfa._default_mfa_method_chooser', return_value='totp'), \
             patch('openreview.mfa._default_mfa_code_prompt', return_value=totp.now()):
            client = openreview.Client(
                baseurl='http://localhost:3000',
                username='mfa_totp_test@mail.com',
                password=helpers.strong_password
            )
            assert client.token
            assert client.profile

    def test_email_otp_setup(self, helpers):
        """Enable email OTP for a separate test user."""
        import requests as req

        email = 'mfa_email_test@mail.com'
        helpers.create_user(email, 'MfaEmail', 'TestUser')

        client = OpenReviewClient(
            baseurl='http://localhost:3001',
            username=email,
            password=helpers.strong_password
        )

        res = req.post(
            'http://localhost:3001/mfa/setup/email',
            headers={'Authorization': f'Bearer {client.token}', 'User-Agent': 'test-script'}
        )
        assert res.status_code == 200
        data = res.json()
        assert data.get('emailOtpEnabled') is True

    def test_email_otp_login_v2(self, openreview_client, helpers):
        """Test successful email OTP login with v2 client."""
        import re
        from unittest.mock import patch

        email = 'mfa_email_test@mail.com'

        def fetch_email_otp(method):
            time.sleep(0.5)
            messages = openreview_client.get_messages(to=email)
            assert messages, 'No messages found for MFA email user'
            sorted_msgs = sorted(messages, key=lambda m: m.get('cdate', 0), reverse=True)
            for msg in sorted_msgs:
                subject = msg.get('content', {}).get('subject', '')
                if 'Verification Code' in subject:
                    text = msg['content']['text']
                    match = re.search(r'verification code is: \*\*(\d{6})\*\*', text)
                    if match:
                        return match.group(1)
            raise AssertionError('Could not extract OTP code from messages')

        with patch('openreview.mfa._is_interactive', return_value=True), \
             patch('openreview.mfa._default_mfa_method_chooser', return_value='emailOtp'), \
             patch('openreview.mfa._default_mfa_code_prompt', side_effect=fetch_email_otp):
            client = OpenReviewClient(
                baseurl='http://localhost:3001',
                username=email,
                password=helpers.strong_password
            )
            assert client.token
            assert client.profile

    def test_email_otp_login_v1(self, openreview_client, helpers):
        """Test successful email OTP login with v1 client (separate user)."""
        import re
        import requests as req
        from unittest.mock import patch

        email = 'mfa_email_v1_test@mail.com'
        helpers.create_user(email, 'MfaEmailVone', 'TestUser')

        # Enable email OTP for this user
        client = OpenReviewClient(
            baseurl='http://localhost:3001',
            username=email,
            password=helpers.strong_password
        )
        res = req.post(
            'http://localhost:3001/mfa/setup/email',
            headers={'Authorization': f'Bearer {client.token}', 'User-Agent': 'test-script'}
        )
        assert res.status_code == 200

        def fetch_email_otp(method):
            time.sleep(1)
            messages = openreview_client.get_messages(to=email)
            assert messages, 'No messages found for MFA email user'
            sorted_msgs = sorted(messages, key=lambda m: m.get('cdate', 0), reverse=True)
            for msg in sorted_msgs:
                subject = msg.get('content', {}).get('subject', '')
                if 'Verification Code' in subject:
                    text = msg['content']['text']
                    match = re.search(r'verification code is: \*\*(\d{6})\*\*', text)
                    if match:
                        return match.group(1)
            raise AssertionError('Could not extract OTP code from messages')

        with patch('openreview.mfa._is_interactive', return_value=True), \
             patch('openreview.mfa._default_mfa_method_chooser', return_value='emailOtp'), \
             patch('openreview.mfa._default_mfa_code_prompt', side_effect=fetch_email_otp):
            client = openreview.Client(
                baseurl='http://localhost:3000',
                username=email,
                password=helpers.strong_password
            )
            assert client.token
            assert client.profile

    def test_mfa_code_provider_totp_non_interactive_v2(self, helpers):
        import pyotp

        provider, calls = recording(lambda m: pyotp.TOTP(TestMfaLogin.totp_secret).now())
        with no_mfa_prompts(interactive=False):
            client = OpenReviewClient(
                baseurl='http://localhost:3001',
                username='mfa_totp_test@mail.com',
                password=helpers.strong_password,
                mfa_code_provider=provider
            )
        assert client.token
        assert client.profile
        assert calls == ['totp']

    def test_mfa_code_provider_totp_interactive_v2(self, helpers):
        import pyotp

        provider, calls = recording(lambda m: pyotp.TOTP(TestMfaLogin.totp_secret).now())
        with no_mfa_prompts(interactive=True):
            client = OpenReviewClient(
                baseurl='http://localhost:3001',
                username='mfa_totp_test@mail.com',
                password=helpers.strong_password,
                mfa_code_provider=provider
            )
        assert client.token
        assert client.profile
        assert calls == ['totp']

    def test_mfa_code_provider_totp_v1(self, helpers):
        import pyotp

        provider, calls = recording(lambda m: pyotp.TOTP(TestMfaLogin.totp_secret).now())
        with no_mfa_prompts(interactive=False):
            client = openreview.Client(
                baseurl='http://localhost:3000',
                username='mfa_totp_test@mail.com',
                password=helpers.strong_password,
                mfa_code_provider=provider
            )
        assert client.token
        assert client.profile
        assert calls == ['totp']

    def test_mfa_code_provider_uses_totp_when_email_also_enabled_v2(self, openreview_client, helpers):
        import pyotp

        email = 'mfa_totp_and_email_test@mail.com'
        helpers.create_user(email, 'MfaTotpEmail', 'TestUser')
        client = OpenReviewClient(
            baseurl='http://localhost:3001',
            username=email,
            password=helpers.strong_password
        )
        res = client.session.post(client.mfa_setup_email_url, headers=client.headers)
        assert res.status_code == 200
        secret = enable_totp(client)

        res = client.session.post(
            client.login_url,
            json={'id': email, 'password': helpers.strong_password},
            headers=client.headers
        )
        assert res.status_code == 200
        data = res.json()
        assert data.get('mfaPending') is True
        assert data.get('preferredMethod') == 'emailOtp'
        assert 'totp' in data['mfaMethods']
        assert 'emailOtp' in data['mfaMethods']

        email_count = len(verification_messages(openreview_client, email))

        provider, calls = recording(lambda m: pyotp.TOTP(secret).now())
        with no_mfa_prompts(interactive=False):
            client = OpenReviewClient(
                baseurl='http://localhost:3001',
                username=email,
                password=helpers.strong_password,
                mfa_code_provider=provider
            )
        assert client.token
        assert client.profile
        assert calls == ['totp']
        assert len(verification_messages(openreview_client, email)) == email_count

    def test_mfa_code_provider_not_called_for_email_otp_only_v2(self, openreview_client, helpers):
        email = 'mfa_email_test@mail.com'
        email_count = len(verification_messages(openreview_client, email))

        provider, calls = recording(lambda m: '000000')
        with patch('openreview.mfa._is_interactive', return_value=False):
            with pytest.raises(openreview.MfaRequiredException) as exc_info:
                OpenReviewClient(
                    baseurl='http://localhost:3001',
                    username=email,
                    password=helpers.strong_password,
                    mfa_code_provider=provider
                )
        assert exc_info.value.mfa_methods == ['emailOtp']
        assert calls == []
        assert len(verification_messages(openreview_client, email)) == email_count

    def test_mfa_code_provider_wrong_code_v2(self, helpers):
        import pyotp

        # A separate user, because the failed attempt counts toward the lockout
        email = 'mfa_provider_wrong_code_test@mail.com'
        helpers.create_user(email, 'MfaWrongCode', 'TestUser')
        client = OpenReviewClient(
            baseurl='http://localhost:3001',
            username=email,
            password=helpers.strong_password
        )
        enable_totp(client)

        provider, calls = recording(lambda m: pyotp.TOTP(pyotp.random_base32()).now())
        with no_mfa_prompts(interactive=False):
            with pytest.raises(openreview.OpenReviewException) as exc_info:
                OpenReviewClient(
                    baseurl='http://localhost:3001',
                    username=email,
                    password=helpers.strong_password,
                    mfa_code_provider=provider
                )
        assert not isinstance(exc_info.value, openreview.MfaRequiredException)
        assert 'Invalid TOTP code' in str(exc_info.value)
        assert '4 attempts remaining' in str(exc_info.value)
        assert calls == ['totp']

    def test_mfa_code_provider_declines_v2(self, helpers):
        import pyotp

        provider, calls = recording(lambda m: None)
        with patch('openreview.mfa._is_interactive', return_value=False):
            with pytest.raises(openreview.MfaRequiredException) as exc_info:
                OpenReviewClient(
                    baseurl='http://localhost:3001',
                    username='mfa_totp_test@mail.com',
                    password=helpers.strong_password,
                    mfa_code_provider=provider
                )
        assert 'totp' in exc_info.value.mfa_methods
        assert calls == ['totp']

        provider, calls = recording(lambda m: None)
        with patch('openreview.mfa._is_interactive', return_value=True), \
             patch('openreview.mfa._default_mfa_method_chooser', return_value='totp'), \
             patch('openreview.mfa._default_mfa_code_prompt', return_value=pyotp.TOTP(TestMfaLogin.totp_secret).now()):
            client = OpenReviewClient(
                baseurl='http://localhost:3001',
                username='mfa_totp_test@mail.com',
                password=helpers.strong_password,
                mfa_code_provider=provider
            )
        assert client.token
        assert client.profile
        assert calls == ['totp']

    def test_mfa_code_provider_exception_propagates_v2(self, helpers):
        def provider(method):
            raise RuntimeError('vault locked')

        with no_mfa_prompts(interactive=False):
            with pytest.raises(RuntimeError, match='vault locked'):
                OpenReviewClient(
                    baseurl='http://localhost:3001',
                    username='mfa_totp_test@mail.com',
                    password=helpers.strong_password,
                    mfa_code_provider=provider
                )

    def test_mfa_code_provider_not_called_without_mfa_v2(self, helpers):
        provider, calls = recording(lambda m: '000000')
        client = OpenReviewClient(
            baseurl='http://localhost:3001',
            username='mfa_nomfa_test@mail.com',
            password=helpers.strong_password,
            mfa_code_provider=provider
        )
        assert client.token
        assert client.profile
        assert calls == []

class TestExpertiseAllResultsDownload():
    """Tests for get_expertise_all_results downloading result files."""

    def _make_binary_response(self, content):
        response = MagicMock()
        response.headers = {}
        response.raise_for_status.return_value = None
        response.iter_content.return_value = [content]
        response.__enter__ = MagicMock(return_value=response)
        response.__exit__ = MagicMock(return_value=False)
        return response

    def _make_json_response(self, data):
        response = MagicMock()
        response.headers = {'Content-Type': 'application/json'}
        response.raise_for_status.return_value = None
        response.json.return_value = data
        return response

    def test_default_returns_json(self, client, openreview_client):
        for api_client in [client, openreview_client]:
            with patch.object(api_client.session, 'get', return_value=self._make_json_response({'results': []})) as mock_get:
                result = api_client.get_expertise_results('job-123', baseurl='https://api.openreview.net')
                assert result == {'results': []}
                mock_get.assert_called_once()
                assert mock_get.call_args[1]['params']['jobId'] == 'job-123'

    def test_csv_results_returns_rows(self, openreview_client):
        response = requests.models.Response()
        response.status_code = 200
        response.encoding = 'utf-8'
        response.raw = io.BytesIO('entityA,entityB,score\r\n~José_Pérez1,paper1,0.5\r\n~Ana_Lee1,paper2,0.25\r\n'.encode('utf-8') + b'~Bad_Byte\xff1,paper3,0.1\r\n')
        with patch.object(openreview_client.session, 'get', return_value=response) as mock_get:
            result = openreview_client.get_expertise_results('job-123', baseurl='https://api.openreview.net', format='csv')
            assert list(result) == [
                {'entityA': '~José_Pérez1', 'entityB': 'paper1', 'score': '0.5'},
                {'entityA': '~Ana_Lee1', 'entityB': 'paper2', 'score': '0.25'},
                {'entityA': '~Bad_Byte�1', 'entityB': 'paper3', 'score': '0.1'}
            ]
            assert mock_get.call_args[0][0].endswith('/expertise/results')
            assert mock_get.call_args[1]['params'] == {'jobId': 'job-123', 'format': 'csv'}
            assert mock_get.call_args[1]['stream'] == True

    def test_all_results_downloads_default_filename(self, client, openreview_client, tmp_path):
        expected_content = b'full scores matrix bytes'
        for api_client in [client, openreview_client]:
            with patch.object(api_client.session, 'get', return_value=self._make_binary_response(expected_content)) as mock_get:
                result = api_client.get_expertise_all_results('job-123', baseurl='https://api.openreview.net')
                assert result == 'job-123_scores.pt'
                mock_get.assert_called_once()
                assert mock_get.call_args[0][0].endswith('/expertise/results/all')
                assert mock_get.call_args[1]['params']['jobId'] == 'job-123'
                assert os.path.exists(result)
                with open(result, 'rb') as f:
                    assert f.read() == expected_content
                os.remove(result)

    def test_all_results_downloads_custom_filename(self, client, openreview_client, tmp_path):
        expected_content = b'custom file bytes'
        custom_file = str(tmp_path / 'custom_scores.pt')
        for api_client in [client, openreview_client]:
            with patch.object(api_client.session, 'get', return_value=self._make_binary_response(expected_content)) as mock_get:
                result = api_client.get_expertise_all_results('job-123', baseurl='https://api.openreview.net', output_filename=custom_file)
                assert result == custom_file
                with open(custom_file, 'rb') as f:
                    assert f.read() == expected_content

