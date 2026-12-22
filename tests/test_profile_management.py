from __future__ import absolute_import, division, print_function, unicode_literals

import openreview
import datetime
import os
import shutil
import time
import re
from selenium.webdriver.common.by import By
from openreview.api import OpenReviewClient
from openreview.api import Note
import openreview.api
from openreview.journal import Journal
from openreview.venue import Venue
import pytest

class TestProfileManagement():

    @pytest.fixture(scope="class")
    def support_client(self, openreview_client, helpers):

        support_client = helpers.create_user('chris@support.org', 'Chris', 'Support', alternates=[], institution='openreview.net')
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['openreview.net'],
            group = openreview.api.Group(
                id = 'openreview.net/Support',
                members={
                    'append': ['~Chris_Support1']
                }
            )
        )

        return support_client

    def test_create_profile(self, client, openreview_client, helpers, support_client):

        amelia_client = helpers.create_user('amelia@profile.org', 'Amelia', 'One', alternates=[], institution='google.com')

        support_client.post_tag(
            openreview.api.Tag(
                invitation='openreview.net/Support/-/Profile_Moderation_Label',
                signature='openreview.net/Support',
                profile='~Amelia_One1',
                label='test label',
            )
        )

        tags = support_client.get_tags(invitation='openreview.net/Support/-/Profile_Moderation_Label')
        assert len(tags) == 1

        tag = tags[0]
        tag.ddate = openreview.tools.datetime_millis(datetime.datetime.utcnow())
        tag = support_client.post_tag(tag)

        assert len(client.get_tags(invitation='openreview.net/Support/-/Profile_Moderation_Label')) == 0

    def test_profile_assertion_moderation(self, helpers, support_client):

        ## Profile assertions record moderation assertions about a profile without modifying it.
        gwen_client = helpers.create_user('gwen@profile.org', 'Gwen', 'Verified', alternates=[], institution='profile.org')
        profile_content_before = gwen_client.get_profile('~Gwen_Verified1').content

        ## 1. The user uploaded an identity document: support confirms the name and dob
        ## as read off the document, and records which kind of document it was.
        identity_assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Passport' } },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'names': { 'value': { 'add': [{ 'fullname': 'Gwen Verified' }] } },
                    'dob': { 'value': helpers.default_dob() }
                }
            }
        )
        assert identity_assertion['readers'] == ['openreview.net/Support']

        ## The document source is required: it says where the data was read from.
        with pytest.raises(openreview.OpenReviewException):
            support_client.post_profile_assertion(
                invitation='openreview.net/Support/-/Identity_Verification',
                signatures=['openreview.net/Support'],
                profile={
                    'id': '~Gwen_Verified1',
                    'content': {
                        'names': { 'value': { 'add': [{ 'fullname': 'Gwen Verified' }] } }
                    }
                }
            )

        ## The record is visible to the support team only.
        assertions = support_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 1
        assert assertions[0].invitation == 'openreview.net/Support/-/Identity_Verification'
        assert assertions[0].content['source']['value'] == 'Passport'
        assert assertions[0].profile['content']['names']['value']['add'][0]['fullname'] == 'Gwen Verified'
        assert assertions[0].profile['content']['dob']['value'] == helpers.default_dob()

        ## Neither the profile owner nor other users can see the identity verification record.
        assert len(gwen_client.get_profile_assertions(profile_id='~Gwen_Verified1')) == 0
        amelia_client = helpers.get_user('amelia@profile.org')
        assertions = amelia_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 0

        ## 2. The user uploaded a document proving affiliation: support confirms the
        ## institution and position, plus the name because this enrollment letter
        ## happens to show it — institution documents may also carry identity data,
        ## so the identity fields are optional here.
        affiliation_assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Affiliation_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Enrollment Letter' } },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'names': { 'value': { 'add': [{ 'fullname': 'Gwen Verified' }] } },
                    'history': {
                        'value': {
                            'add': [{
                                'position': 'PhD Student',
                                'start': 2017,
                                'institution': {
                                    'domain': 'profile.org',
                                    'name': 'Profile Org'
                                }
                            }]
                        }
                    }
                }
            }
        )

        assert affiliation_assertion['readers'] == ['openreview.net/Support']
        assert affiliation_assertion['content']['source']['value'] == 'Enrollment Letter'

        ## The affiliation record is not public either.
        assertions = amelia_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 0

        ## 3. The user uploaded a parental consent document: support confirms the parent
        ## relation. Visible to the support team only.
        parent_consent_assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Parent_Consent',
            signatures=['openreview.net/Support'],
            content={ 'comment': { 'value': 'Consent form signed by the parent on file.' } },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'relations': {
                        'value': {
                            'add': [{
                                'relation': 'Parent',
                                'name': 'Gustavo Verified',
                                'email': 'gustavo@profile.org'
                            }]
                        }
                    }
                }
            }
        )
        assert parent_consent_assertion['readers'] == ['openreview.net/Support']
        assert parent_consent_assertion['content']['comment']['value'] == 'Consent form signed by the parent on file.'

        ## The relation type and the parent's name are mandatory in the consent record.
        with pytest.raises(openreview.OpenReviewException):
            support_client.post_profile_assertion(
                invitation='openreview.net/Support/-/Parent_Consent',
                signatures=['openreview.net/Support'],
                content={ 'comment': { 'value': 'Missing the parent name.' } },
                profile={
                    'id': '~Gwen_Verified1',
                    'content': {
                        'relations': {
                            'value': {
                                'add': [{
                                    'relation': 'Parent',
                                    'email': 'gustavo@profile.org'
                                }]
                            }
                        }
                    }
                }
            )
        with pytest.raises(openreview.OpenReviewException):
            support_client.post_profile_assertion(
                invitation='openreview.net/Support/-/Parent_Consent',
                signatures=['openreview.net/Support'],
                content={ 'comment': { 'value': 'Missing the relation type.' } },
                profile={
                    'id': '~Gwen_Verified1',
                    'content': {
                        'relations': {
                            'value': {
                                'add': [{
                                    'name': 'Gustavo Verified',
                                    'email': 'gustavo@profile.org'
                                }]
                            }
                        }
                    }
                }
            )

        ## Support sees all the records, the owner and other users none of them.
        assertions = gwen_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 0
        assertions = support_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 3
        assertions = amelia_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 0

        ## 4. Moderation changes the state of the profile: the moderation endpoint
        ## changes the state and records every decision as a Profile_State assertion.
        ## The labels enum in the assertion schema is the controlled
        ## vocabulary of moderation reasons: support manages it by editing the
        ## invitation, and every record is validated against it. Every entry carries
        ## a description, the default message sent with that label.
        invitation = support_client.get_invitation('openreview.net/Support/-/Profile_State')
        label_options = invitation.assertion['content']['labels']['value']['param']['enum']
        assert len(label_options) == 13
        assert len([option for option in label_options if 'description' in option]) == 13

        ## A label outside the vocabulary is rejected by the assertion schema.
        with pytest.raises(openreview.OpenReviewException):
            support_client.post_profile_assertion(
                invitation='openreview.net/Support/-/Profile_State',
                signatures=['openreview.net/Support'],
                content={
                    'labels': { 'value': ['Not A Vocabulary Label'] }
                },
                profile={ 'id': '~Gwen_Verified1', 'state': 'Blocked' }
            )
        support_client.moderate_profile('~Gwen_Verified1', 'block', 'Suspicious activity detected in the profile.', labels=['Suspicious Activity'])
        support_client.moderate_profile('~Gwen_Verified1', 'unblock')

        state_assertions = support_client.get_profile_assertions(profile_id='~Gwen_Verified1', invitation='openreview.net/Support/-/Profile_State', sort='tcdate:asc')
        assert len(state_assertions) == 2
        assert state_assertions[0].profile['state'] == 'Blocked'
        assert state_assertions[0].content['reason']['value'] == 'Suspicious activity detected in the profile.'
        assert state_assertions[0].content['labels']['value'] == ['Suspicious Activity']
        ## Unblocking leaves the profile pending re-activation
        assert state_assertions[1].profile['state'] == 'Inactive'
        assert not (state_assertions[1].content or {}).get('reason')

        ## A verification record can be retracted with a soft delete. The consent record is
        ## mandatory in a Parent_Consent assertion, so the delete carries it like any other
        ## update: an assertion is validated against the invitation whether or not it has a ddate.
        support_client.post_profile_assertion(
            id=parent_consent_assertion['id'],
            invitation='openreview.net/Support/-/Parent_Consent',
            signatures=['openreview.net/Support'],
            ddate=openreview.tools.datetime_millis(datetime.datetime.now()),
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'relations': {
                        'value': {
                            'add': [{
                                'relation': 'Parent',
                                'name': 'Gustavo Verified',
                                'email': 'gustavo@profile.org'
                            }]
                        }
                    }
                }
            }
        )
        assertions = support_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 4
        assertions = support_client.get_profile_assertions(profile_id='~Gwen_Verified1', trash=True)
        assert len(assertions) == 5

        ## And restored with a ddate delete, so the verified relation stays visible in
        ## the profile UI even though it is not listed in the profile itself. Updates
        ## replace the record, so the restore has to
        ## carry the whole content: an undelete that omitted it would restore an
        ## empty record.
        support_client.post_profile_assertion(
            id=parent_consent_assertion['id'],
            invitation='openreview.net/Support/-/Parent_Consent',
            signatures=['openreview.net/Support'],
            ddate={ 'delete': True },
            content={ 'comment': { 'value': 'Consent form signed by the parent on file.' } },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'relations': {
                        'value': {
                            'add': [{
                                'relation': 'Parent',
                                'name': 'Gustavo Verified',
                                'email': 'gustavo@profile.org'
                            }]
                        }
                    }
                }
            }
        )
        assertions = support_client.get_profile_assertions(profile_id='~Gwen_Verified1')
        assert len(assertions) == 5
        restored = [assertion for assertion in assertions if assertion.invitation == 'openreview.net/Support/-/Parent_Consent'][0]
        assert restored.profile['content']['relations']['value']['add'][0]['name'] == 'Gustavo Verified'
        assert restored.content['comment']['value'] == 'Consent form signed by the parent on file.'

        ## None of the records modified the profile itself. The API always materializes
        ## content.relations on read, so an untouched profile has an empty list there.
        profile = support_client.get_profile('~Gwen_Verified1')
        assert profile.content['names'] == profile_content_before['names']
        assert profile.content['history'] == profile_content_before['history']
        assert profile.content['relations'] == []
        assert 'dob' not in profile.content or profile.content['dob'] == profile_content_before['dob']

        ## A verification may assert data that differs from the profile, e.g. a date of
        ## birth confirmed from an identity document that does not match the declared
        ## one. The record keeps the verified value and the profile keeps its own, so
        ## the UI can surface the mismatch.
        different_dob = helpers.dob_for_age(25)
        assert different_dob != profile_content_before['dob']
        mismatch_assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Government ID' } },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'dob': { 'value': different_dob }
                }
            }
        )
        assert mismatch_assertion['profile']['content']['dob']['value'] == different_dob

        profile = support_client.get_profile('~Gwen_Verified1')
        assert profile.content['dob'] == profile_content_before['dob']

        ## The same applies to slightly different affiliations: a student ID may show
        ## the position ends in a given year while the profile says Present. A verified
        ## end year that has not passed yet still agrees with Present; one already in
        ## the past is a mismatch the UI surfaces next to the profile dates.
        current_year = datetime.datetime.now().year
        for end_year in [current_year, current_year - 1]:
            assertion = support_client.post_profile_assertion(
                invitation='openreview.net/Support/-/Affiliation_Verification',
                signatures=['openreview.net/Support'],
                content={ 'source': { 'value': 'Student ID' } },
                profile={
                    'id': '~Gwen_Verified1',
                    'content': {
                        'history': {
                            'value': {
                                'add': [{
                                    'position': 'PhD Student',
                                    'start': 2017,
                                    'end': end_year,
                                    'institution': {
                                        'domain': 'profile.org',
                                        'name': 'Profile Org'
                                    }
                                }]
                            }
                        }
                    }
                }
            )
            assert assertion['profile']['content']['history']['value']['add'][0]['end'] == end_year

        ## The profile still lists the position as Present
        profile = support_client.get_profile('~Gwen_Verified1')
        assert profile.content['history'] == profile_content_before['history']
        assert profile.content['history'][0]['end'] is None

        ## A student ID may show only the institution name, not its email domain, so
        ## the domain is optional in the asserted history entry.
        assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Affiliation_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Student ID' } },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'history': {
                        'value': {
                            'add': [{
                                'position': 'PhD Student',
                                'institution': {
                                    'name': 'Profile Org'
                                }
                            }]
                        }
                    }
                }
            }
        )
        assert 'domain' not in assertion['profile']['content']['history']['value']['add'][0]['institution']

        ## The document type enums end with a '.*' prefix option, so a document that
        ## matches none of the named types can be recorded verbatim. Support can also
        ## attach an optional free-text comment to the record.
        assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Affiliation_Verification',
            signatures=['openreview.net/Support'],
            content={
                'source': { 'value': 'Notarized letter from the registrar' },
                'comment': { 'value': 'Letter countersigned by the department head; registrar stamp verified by phone.' }
            },
            profile={
                'id': '~Gwen_Verified1',
                'content': {
                    'history': {
                        'value': {
                            'add': [{
                                'position': 'PhD Student',
                                'institution': {
                                    'name': 'Profile Org'
                                }
                            }]
                        }
                    }
                }
            }
        )
        assert assertion['content']['source']['value'] == 'Notarized letter from the registrar'
        assert assertion['content']['comment']['value'] == 'Letter countersigned by the department head; registrar stamp verified by phone.'

    def test_profile_state_email_visibility(self, openreview_client, helpers, support_client):

        hugo_client = helpers.create_user('hugo@umass.edu', 'Hugo', 'Institutional', institution='umass.edu')
        assert openreview_client.get_profile('~Hugo_Institutional1').state == 'Active Institutional'

        assertions = support_client.get_profile_assertions(profile_id='~Hugo_Institutional1', invitation='openreview.net/Support/-/Profile_State')
        assert len(assertions) == 1
        assert assertions[0].profile['state'] == 'Active Institutional'
        assert assertions[0].content['email']['value'] == 'hugo@umass.edu'
        assert assertions[0].readers == ['openreview.net/Support']

        assert len(hugo_client.get_profile_assertions(profile_id='~Hugo_Institutional1', invitation='openreview.net/Support/-/Profile_State')) == 0

        amelia_client = helpers.get_user('amelia@profile.org')
        assert len(amelia_client.get_profile_assertions(profile_id='~Hugo_Institutional1', invitation='openreview.net/Support/-/Profile_State')) == 0

    def test_import_deprecated_dblp_notes(self, client, openreview_client, test_client, helpers):

        test_client_v2 = openreview.api.OpenReviewClient(username='test@mail.com', password=helpers.strong_password)

        edit = test_client_v2.post_note_edit(
            invitation = 'DBLP.org/-/Record',
            signatures = ['~SomeFirstName_User1'],
            content = {
                'xml': {
                    'value': '<article key=\"journals/iotj/WangJWSGZ23\" mdate=\"2023-04-16\">\n<author orcid=\"0000-0003-4015-0348\" pid=\"188/7759-93\">Chao Wang 0093</author>\n              <author orcid=\"0000-0002-3703-121X\" pid=\"00/8334\">Chunxiao Jiang</author>\n<author orcid=\"0000-0003-3170-8952\" pid=\"62/2631-1\">Jingjing Wang 0001</author>\n<author orcid=\"0000-0002-7558-5379\" pid=\"66/800\">Shigen Shen</author>\n<author orcid=\"0000-0001-9831-2202\" pid=\"01/267-1\">Song Guo 0001</author>\n<author orcid=\"0000-0002-0990-5581\" pid=\"24/9047\">Peiying Zhang</author>\n<title>Blockchain-Aided Network Resource Orchestration in Intelligent Internet of Things.</title>\n<pages>6151-6163</pages>\n<year>2023</year>\n<month>April 1</month>\n<volume>10</volume>\n<journal>IEEE Internet Things J.</journal>\n<number>7</number>\n<ee>https://doi.org/10.1109/JIOT.2022.3222911</ee>\n<url>db/journals/iotj/iotj10.html#WangJWSGZ23</url>\n</article>'

                }
            },
            note = openreview.api.Note(
                content={
                    'title': {
                        'value': 'Blockchain-Aided Network Resource Orchestration in Intelligent Internet of Things',
                    },
                    'authors': {
                        'value': ['Chao Wang 0093', 'Chunxiao Jiang', 'Jingjing Wang 0001', 'Shigen Shen', 'Song Guo 0001', 'Peiying Zhang'],
                    },
                    'venue': {
                        'value': 'WangJWSGZ23',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        note = test_client_v2.get_note(edit['note']['id'])
        assert note.invitations == ['DBLP.org/-/Record', 'DBLP.org/-/Edit']
        assert note.cdate
        assert note.pdate
        assert '_bibtex' in note.content
        assert 'authorids' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert note.external_ids is None

        andrew_client = helpers.create_user('mccallum@profile.org', 'Andrew', 'McCallum', alternates=[], institution='google.com')

        xml = '''<inproceedings key="conf/acl/ChangSRM23" mdate="2023-08-10">
<author pid="130/1022">Haw-Shiuan Chang</author>
<author pid="301/6251">Ruei-Yao Sun</author>
<author pid="331/1034">Kathryn Ricci</author>
<author pid="m/AndrewMcCallum">Andrew McCallum</author>
<title>Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling.</title>
<pages>821-854</pages>
<year>2023</year>
<booktitle>ACL (1)</booktitle>
<ee type="oa">https://doi.org/10.18653/v1/2023.acl-long.48</ee>
<ee type="oa">https://aclanthology.org/2023.acl-long.48</ee>
<crossref>conf/acl/2023-1</crossref>
<url>db/conf/acl/acl2023-1.html#ChangSRM23</url>
</inproceedings>
'''

        edit = andrew_client.post_note_edit(
            invitation = 'DBLP.org/-/Record',
            signatures = ['~Andrew_McCallum1'],
            content = {
                'xml': {
                    'value': xml
                }
            },
            note = openreview.api.Note(
                content={
                    'title': {
                        'value': 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling.',
                    },
                    'authors': {
                        'value': ['Haw-Shiuan Chang', 'Ruei-Yao Sun', 'Kathryn Ricci', 'Andrew McCallum'],
                    },
                    'authorids': {
                        'value': ['', '', '', '~Andrew_McCallum1'],
                    },
                    'venue': {
                        'value': 'ACL (1)',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        note = andrew_client.get_note(edit['note']['id'])
        assert note.invitations == ['DBLP.org/-/Record', 'DBLP.org/-/Edit']
        assert note.cdate
        assert note.pdate
        assert '_bibtex' in note.content
        assert 'authorids' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert note.content['title']['value'] == 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
        assert note.content['authors']['value'] == [
            "Haw-Shiuan Chang",
            "Ruei-Yao Sun",
            "Kathryn Ricci",
            "Andrew McCallum"
        ]
        assert note.content['authorids']['value'] == [
            "",
            "",
            "",
            "~Andrew_McCallum1"
        ]
        assert note.external_ids is None

        haw_shiuan_client = helpers.create_user('haw@profile.org', 'Haw-Shiuan', 'Chang', alternates=[], institution='umass.edu')

        edit = haw_shiuan_client.post_note_edit(
            invitation = 'DBLP.org/-/Author_Coreference',
            signatures = ['~Haw-Shiuan_Chang1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '~Haw-Shiuan_Chang1' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = haw_shiuan_client.get_note(edit['note']['id'])
        assert note.invitations == ['DBLP.org/-/Record', 'DBLP.org/-/Edit', 'DBLP.org/-/Author_Coreference']
        assert note.cdate
        assert note.mdate
        assert note.pdate
        assert '_bibtex' in note.content
        assert 'authorids' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert note.content['title']['value'] == 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
        assert note.content['authorids']['value'] == [
            "~Haw-Shiuan_Chang1",
            "",
            "",
            "~Andrew_McCallum1"
        ]

        with pytest.raises(openreview.OpenReviewException, match=r'The author id ~Andrew_McCallum1 doesn\'t match with the names listed in your profile'):
            edit = haw_shiuan_client.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~Haw-Shiuan_Chang1'],
                content = {
                    'author_index': { 'value': 3 },
                    'author_id': { 'value': '~Andrew_McCallum1' },
                },                
                note = openreview.api.Note(
                    id = note.id
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'The author name Andrew McCallum from index 3 doesn\'t match with the names listed in your profile'):
            edit = haw_shiuan_client.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~Haw-Shiuan_Chang1'],
                content = {
                    'author_index': { 'value': 3 },
                    'author_id': { 'value': '~Haw-Shiuan_Chang1' },
                },                  
                note = openreview.api.Note(
                    id = note.id
                )
            )            


        with pytest.raises(openreview.OpenReviewException, match=r'The author name Ruei-Yao Sun from index 1 doesn\'t match with the names listed in your profile'):
            edit = test_client_v2.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~SomeFirstName_User1'],
                content = {
                    'author_index': { 'value': 1 },
                    'author_id': { 'value': '~SomeFirstName_User1' },
                },                 
                note = openreview.api.Note(
                    id = note.id
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'Invalid author index'):
            edit = haw_shiuan_client.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~Haw-Shiuan_Chang1'],
                content = {
                    'author_index': { 'value': 13 },
                    'author_id': { 'value': '~Haw-Shiuan_Chang1' },
                },                
                note = openreview.api.Note(
                    id = note.id
                )
            )             

        edit = haw_shiuan_client.post_note_edit(
            invitation = 'DBLP.org/-/Author_Coreference',
            signatures = ['~Haw-Shiuan_Chang1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '' },
            },             
            note = openreview.api.Note(
                id = note.id
            )
        )

        with pytest.raises(openreview.OpenReviewException, match=r'The author name  from index 0 doesn\'t match with the names listed in your profile'):
            edit = andrew_client.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~Andrew_McCallum1'],
                content = {
                    'author_index': { 'value': 0 },
                    'author_id': { 'value': '' },
                },                
                note = openreview.api.Note(
                    id = note.id
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'Invalid author index'):
            edit = andrew_client.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~Andrew_McCallum1'],
                content = {
                    'author_index': { 'value': 11 },
                    'author_id': { 'value': '' },
                },                 
                note = openreview.api.Note(
                    id = note.id
                )
            )                        

        note = haw_shiuan_client.get_note(edit['note']['id'])
        assert note.invitations == ['DBLP.org/-/Record', 'DBLP.org/-/Edit', 'DBLP.org/-/Author_Coreference']
        assert note.cdate
        assert note.mdate
        assert note.pdate
        assert '_bibtex' in note.content
        assert 'authorids' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert note.content['title']['value'] == 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
        assert note.content['authorids']['value'] == [
            '',
            "",
            "",
            "~Andrew_McCallum1"
        ]                    

        edit = openreview_client.post_note_edit(
            invitation = 'DBLP.org/-/Abstract',
            signatures = ['DBLP.org/Uploader'],
            note = openreview.api.Note(
                id = note.id,
                content={
                    'abstract': {
                        'value': 'this is an abstract'
                    }
                }
            )
        )
        
        note = haw_shiuan_client.get_note(edit['note']['id'])
        assert note.invitations == ['DBLP.org/-/Record', 'DBLP.org/-/Edit', 'DBLP.org/-/Author_Coreference', 'DBLP.org/-/Abstract']
        assert note.content['abstract']['value'] == 'this is an abstract'

        ## claim dblp paper using another tilde id
        kate_client = helpers.create_user('kate@profile.org', 'Kate', 'Ricci', alternates=[], institution='umass.edu')

        with pytest.raises(openreview.OpenReviewException, match=r'The author name Kathryn Ricci from index 2 doesn\'t match with the names listed in your profile'):
            edit = kate_client.post_note_edit(
                invitation = 'DBLP.org/-/Author_Coreference',
                signatures = ['~Kate_Ricci1'],
                content = {
                    'author_index': { 'value': 2 },
                    'author_id': { 'value': '~Kate_Ricci1' },
                },                 
                note = openreview.api.Note(
                    id = note.id
                )
            ) 

        profile = kate_client.get_profile(kate_client.profile.id)

        profile.content['homepage'] = 'https://kate.google.com'
        profile.content['names'].append({
            'first': 'Kathryn',
            'last': 'Ricci'
            })
        kate_client.post_profile(profile)

        edit = kate_client.post_note_edit(
            invitation = 'DBLP.org/-/Author_Coreference',
            signatures = ['~Kate_Ricci1'],
            content = {
                'author_index': { 'value': 2 },
                'author_id': { 'value': '~Kate_Ricci1' },
            },                 
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = haw_shiuan_client.get_note(edit['note']['id'])
        assert note.invitations == ['DBLP.org/-/Record', 'DBLP.org/-/Edit', 'DBLP.org/-/Author_Coreference', 'DBLP.org/-/Abstract']
        assert note.cdate
        assert note.mdate
        assert note.pdate
        assert '_bibtex' in note.content
        assert 'authorids' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert note.content['title']['value'] == 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
        assert note.content['authorids']['value'] == [
            '',
            "",
            "~Kate_Ricci1",
            "~Andrew_McCallum1"
        ] 

        ## claim paper using the super user crendetials
        helpers.create_user('ruei@profile.org', 'Ruei-Yao', 'Sun', alternates=[], institution='google.com')

        edit = openreview_client.post_note_edit(
            invitation = 'DBLP.org/-/Author_Coreference',
            signatures = ['openreview.net/Support'],
            content = {
                'author_index': { 'value': 1 },
                'author_id': { 'value': '~Ruei-Yao_Sun1' },
            },                 
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = haw_shiuan_client.get_note(edit['note']['id'])
        assert note.content['authorids']['value'] == [
            '',
            "~Ruei-Yao_Sun1",
            "~Kate_Ricci1",
            "~Andrew_McCallum1"
        ]        

    def test_import_dblp_notes(self, client, openreview_client, test_client, helpers):

        test_client_v2 = openreview.api.OpenReviewClient(username='test@mail.com', password=helpers.strong_password)

        record_invitation = openreview_client.get_invitation('openreview.net/Public_Article/arXiv.org/-/Record')
        assert record_invitation.humanVerificationRequired is None

        edit = test_client_v2.post_note_edit(
            invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
            signatures = ['~SomeFirstName_User1'],
            content = {
                'xml': {
                    'value': '''<inproceedings key="conf/aaai/JiangXFBK0025" mdate="2025-04-17">
<author>Pengcheng Jiang</author>
<author>Cao Xiao</author>
<author>Tianfan Fu</author>
<author>Parminder Bhatia</author>
<author>Taha A. Kass-Hout</author>
<author>Jimeng Sun 0001</author>
<author>Jiawei Han 0001</author>
<title>Bi-level Contrastive Learning for Knowledge-Enhanced Molecule Representations.</title>
<pages>352-360</pages>
<year>2025</year>
<booktitle>AAAI</booktitle>
<ee type="oa">https://doi.org/10.1609/aaai.v39i1.32013</ee>
<crossref>conf/aaai/2025</crossref>
<url>db/conf/aaai/aaai2025.html#JiangXFBK0025</url>
</inproceedings>
'''

                }
            },
            note = openreview.api.Note(
                external_id = 'dblp:conf/aaai/JiangXFBK0025',
                content={
                    'title': {
                        'value': 'Bi-level Contrastive Learning for Knowledge-Enhanced Molecule Representations',
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Pengcheng Jiang', 'username': ''},
                            {'fullname': 'Cao Xiao', 'username': ''},
                            {'fullname': 'Tianfan Fu', 'username': ''},
                            {'fullname': 'Parminder Bhatia', 'username': ''},
                            {'fullname': 'Taha A. Kass-Hout', 'username': ''},
                            {'fullname': 'Jimeng Sun 0001', 'username': ''},
                            {'fullname': 'Jiawei Han 0001', 'username': ''},
                        ],
                    },
                    'venue': {
                        'value': 'JiangXFBK0025',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        note = test_client_v2.get_note(edit['note']['id'])
        assert note.invitations == ['openreview.net/Public_Article/DBLP.org/-/Record', 'openreview.net/Public_Article/-/Edit']
        assert note.cdate
        assert note.pdate
        assert note.external_ids == ['dblp:conf/aaai/JiangXFBK0025']
        assert '_bibtex' in note.content
        assert 'authors' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert 'abstract' not in note.content

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        andrew_client = helpers.create_user('mccallum@profile.org', 'Andrew', 'McCallum', alternates=[], institution='google.com', dblp_url='https://dblp.org/pid/m/AndrewMcCallum')

        xml = '''<article key="journals/corr/abs-2508-04024" publtype="informal" mdate="2025-09-10">
<author>Nihar B. Shah</author>
<author>Melisa Bok</author>
<author>Xukun Liu</author>
<author>Andrew McCallum</author>
<title>Identity Theft in AI Conference Peer Review.</title>
<year>2025</year>
<month>August</month>
<volume>abs/2508.04024</volume>
<journal>CoRR</journal>
<ee type="oa">https://doi.org/10.48550/arXiv.2508.04024</ee>
<url>db/journals/corr/corr2508.html#abs-2508-04024</url>
<stream>streams/journals/corr</stream>
</article>
'''

        edit = andrew_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
            signatures = ['~Andrew_McCallum1'],
            content = {
                'xml': {
                    'value': xml
                }
            },
            note = openreview.api.Note(
                external_id = 'dblp:journals/corr/abs-2508-04024',
                content={
                    'title': {
                        'value': 'Identity Theft in AI Conference Peer Review',
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Nihar B. Shah', 'username': ''},
                            {'fullname': 'Melisa Bok', 'username': ''},
                            {'fullname': 'Xukun Liu', 'username': ''},
                            {'fullname': 'Andrew McCallum', 'username': ''},
                        ],
                    },
                    'venue': {
                        'value': 'CoRR',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        note = andrew_client.get_note(edit['note']['id'])

        edit = andrew_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Andrew_McCallum1'],
            content = {
                'author_index': { 'value': 3 },
                'author_id': { 'value': '~Andrew_McCallum1' },
                'author_name': { 'value': 'Andrew McCallum' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = andrew_client.get_note(edit['note']['id'])
        assert note.invitations == ['openreview.net/Public_Article/DBLP.org/-/Record',
                                    'openreview.net/Public_Article/-/Edit',
                                    'openreview.net/Public_Article/-/Authorship_Claim']
        assert note.cdate
        assert note.pdate
        assert note.external_ids == ['dblp:journals/corr/abs-2508-04024']
        assert '_bibtex' in note.content
        assert 'authors' in note.content
        assert 'venue' in note.content
        assert 'venueid' in note.content
        assert 'html' in note.content
        assert 'abstract' not in note.content
        assert note.content['title']['value'] == 'Identity Theft in AI Conference Peer Review'
        assert note.content['authors']['value'] == [
            {"fullname": "Nihar B. Shah", "username": ""},
            {"fullname": "Melisa Bok", "username": ""},
            {"fullname": "Xukun Liu", "username": ""},
            {"fullname": "Andrew McCallum", "username": "~Andrew_McCallum1"}
        ]

        nihar_client = helpers.create_user('nihar@profile.org', 'Nihar B.', 'Shah', alternates=[], institution='google.com')

        edit = nihar_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Nihar_B._Shah1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '~Nihar_B._Shah1' },
                'author_name': { 'value': 'Nihar B. Shah' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = andrew_client.get_note(edit['note']['id'])

        assert note.content['authors']['value'] == [
            {"fullname": "Nihar B. Shah", "username": "~Nihar_B._Shah1"},
            {"fullname": "Melisa Bok", "username": ""},
            {"fullname": "Xukun Liu", "username": ""},
            {"fullname": "Andrew McCallum", "username": "~Andrew_McCallum1"}
        ]

        with pytest.raises(openreview.OpenReviewException, match=r'The author name Nihar Shah doesn\'t match with the author name Nihar B. Shah from index 0'):
            edit = nihar_client.post_note_edit(
                invitation = 'openreview.net/Public_Article/-/Author_Removal',
                signatures = ['~Nihar_B._Shah1'],
                content = {
                    'author_index': { 'value': 0 },
                    'author_id': { 'value': '' },
                    'author_name': { 'value': 'Nihar Shah' },
                },
                note = openreview.api.Note(
                    id = note.id
                )
            )

        edit = nihar_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Author_Removal',
            signatures = ['~Nihar_B._Shah1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '' },
                'author_name': { 'value': 'Nihar B. Shah' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = andrew_client.get_note(edit['note']['id'])

        assert note.content['authors']['value'] == [
            {"fullname": "Nihar B. Shah", "username": ""},
            {"fullname": "Melisa Bok", "username": ""},
            {"fullname": "Xukun Liu", "username": ""},
            {"fullname": "Andrew McCallum", "username": "~Andrew_McCallum1"}
        ]

        notes = andrew_client.search_notes('Identity Theft')
        assert len(notes) >= 1
        assert notes[0].id == note.id
        assert notes[0].content['authors']['value'] == [
            {"fullname": "Nihar B. Shah", "username": ""},
            {"fullname": "Melisa Bok", "username": ""},
            {"fullname": "Xukun Liu", "username": ""},
            {"fullname": "Andrew McCallum", "username": "~Andrew_McCallum1"}
        ]
        assert 'authorids' not in notes[0].content


    def test_dblp_record_publication_conflict(self, openreview_client, helpers):

        carlos_client = helpers.create_user('carlos@conflictrecord.org', 'Carlos', 'Conflict', alternates=[], institution='institution-one.edu')
        diana_client = helpers.create_user('diana@conflictrecord.net', 'Diana', 'Conflict', alternates=[], institution='institution-two.edu')

        xml = '''<inproceedings key="conf/conflict/CarlosDiana25" mdate="2025-04-17">
<author>Carlos Conflict</author>
<author>Diana Conflict</author>
<title>A Paper Co-Authored By Two Profiles.</title>
<pages>1-10</pages>
<year>2025</year>
<booktitle>CONFLICT</booktitle>
<url>db/conf/conflict/conflict2025.html#CarlosDiana25</url>
</inproceedings>
'''

        edit = carlos_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
            signatures = ['~Carlos_Conflict1'],
            content = {
                'xml': { 'value': xml }
            },
            note = openreview.api.Note(
                external_id = 'dblp:conf/conflict/CarlosDiana25',
                content = {
                    'title': {
                        'value': 'A Paper Co-Authored By Two Profiles',
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Carlos Conflict', 'username': ''},
                            {'fullname': 'Diana Conflict', 'username': ''},
                        ],
                    },
                    'venue': {
                        'value': 'CONFLICT',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        note = carlos_client.get_note(edit['note']['id'])

        carlos_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Carlos_Conflict1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '~Carlos_Conflict1' },
                'author_name': { 'value': 'Carlos Conflict' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        diana_edit = diana_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Diana_Conflict1'],
            content = {
                'author_index': { 'value': 1 },
                'author_id': { 'value': '~Diana_Conflict1' },
                'author_name': { 'value': 'Diana Conflict' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = carlos_client.get_note(diana_edit['note']['id'])
        assert note.content['authors']['value'] == [
            {'fullname': 'Carlos Conflict', 'username': '~Carlos_Conflict1'},
            {'fullname': 'Diana Conflict', 'username': '~Diana_Conflict1'},
        ]

        carlos_profile, diana_profile = openreview.tools.get_profiles(
            openreview_client,
            ['~Carlos_Conflict1', '~Diana_Conflict1'],
            with_publications=True
        )
        if carlos_profile.id != '~Carlos_Conflict1':
            carlos_profile, diana_profile = diana_profile, carlos_profile

        carlos_publication_ids = {p.id for p in carlos_profile.content.get('publications', [])}
        diana_publication_ids = {p.id for p in diana_profile.content.get('publications', [])}
        assert note.id in carlos_publication_ids
        assert note.id in diana_publication_ids

        conflicts = openreview.tools.get_conflicts([carlos_profile], diana_profile)
        assert note.id in conflicts


    @pytest.mark.skip(reason="Skipping this test until we decide to enable comments")
    def test_dblp_enable_comments(self, client, openreview_client, test_client, helpers):

        dblp_notes = openreview_client.get_notes(invitation='openreview.net/Public_Article/DBLP.org/-/Record', sort='number:asc')
        assert len(dblp_notes) == 3

        dblp_forum = dblp_notes[1].forum

        invitations = openreview_client.get_invitations(replyForum=dblp_forum)
        #assert len(invitations) == 5 ## Author Coreference, Abstract, Comment, Notification Subscription, Bookmark
        names = [invitation.id for invitation in invitations]
        assert 'openreview.net/Public_Article/-/Authorship_Claim' in names
        assert 'openreview.net/Public_Article/DBLP.org/-/Record' in names
        assert 'openreview.net/Public_Article/arXiv.org/-/Record' in names
        assert 'openreview.net/Public_Article/DBLP.org/-/Abstract' in names
        assert 'openreview.net/Public_Article/-/Comment' in names
        assert 'openreview.net/Public_Article/-/Notification_Subscription' in names
        assert 'openreview.net/Public_Article/-/Bookmark' in names

        test_client = openreview.api.OpenReviewClient(username='test@mail.com', password=helpers.strong_password)
        edit = test_client.post_note_edit(
            invitation='openreview.net/Public_Article/-/Comment',
            signatures=['~SomeFirstName_User1'],
            note = openreview.api.Note(
                forum = dblp_forum,
                replyto = dblp_forum,
                content = {
                    'comment': { 'value': 'this is a comment' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] SomeFirstName User commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] Your comment was received on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1        

        messages = openreview_client.get_messages(to='mccallum@profile.org', subject='[OpenReview] SomeFirstName User commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        messages = openreview_client.get_messages(to='kate@profile.org', subject='[OpenReview] SomeFirstName User commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        ## unsubscribe from comments
        andrew_client = openreview.api.OpenReviewClient(username='mccallum@profile.org', password=helpers.strong_password)
        subscribe_tag = andrew_client.get_tags(invitation='openreview.net/Public_Article/-/Notification_Subscription', note=dblp_forum, signature='~Andrew_McCallum1')[0]
        subscribe_tag.ddate = openreview.tools.datetime_millis(datetime.datetime.now())
        andrew_client.post_tag(
            subscribe_tag
        )

        edit = test_client.post_note_edit(
            invitation='openreview.net/Public_Article/-/Comment',
            signatures=['~SomeFirstName_User1'],
            note = openreview.api.Note(
                forum = dblp_forum,
                replyto = dblp_forum,
                content = {
                    'comment': { 'value': 'This is another comment' }
                }
            )
        )
            
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] SomeFirstName User commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] Your comment was received on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 2        

        messages = openreview_client.get_messages(to='mccallum@profile.org', subject='[OpenReview] SomeFirstName User commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        messages = openreview_client.get_messages(to='kate@profile.org', subject='[OpenReview] SomeFirstName User commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 2

        guest_client = helpers.create_user('justin@profile.org', 'Justin', 'Last', alternates=[], institution='google.com')
        edit = guest_client.post_tag(
            openreview.api.Tag(
                invitation='openreview.net/Public_Article/-/Notification_Subscription',
                signature='~Justin_Last1',
                forum=dblp_forum,
                note=dblp_forum
            )
        )

        edit = test_client.post_note_edit(
            invitation='openreview.net/Public_Article/-/Comment',
            signatures=['~SomeFirstName_User1'],
            note = openreview.api.Note(
                forum = dblp_forum,
                replyto = dblp_forum,
                content = {
                    'comment': { 'value': 'This is another comment #3' }
                }
            )
        )
            
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] SomeFirstName User commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] Your comment was received on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 3        

        messages = openreview_client.get_messages(to='mccallum@profile.org', subject='[OpenReview] SomeFirstName User commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        messages = openreview_client.get_messages(to='kate@profile.org', subject='[OpenReview] SomeFirstName User commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 3        

        messages = openreview_client.get_messages(to='justin@profile.org', subject='[OpenReview] SomeFirstName User commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        ## post a comment and be automatically subscribed
        guest_client = helpers.create_user('sue@profile.org', 'Sue', 'Last', alternates=[], institution='google.com')

        edit = guest_client.post_note_edit(
            invitation='openreview.net/Public_Article/-/Comment',
            signatures=['~Sue_Last1'],
            note = openreview.api.Note(
                forum = dblp_forum,
                replyto = dblp_forum,
                content = {
                    'comment': { 'value': 'This is another comment #4' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] Sue Last commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        messages = openreview_client.get_messages(to='mccallum@profile.org', subject='[OpenReview] Sue Last commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to='kate@profile.org', subject='[OpenReview] Sue Last commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1        

        messages = openreview_client.get_messages(to='justin@profile.org', subject='[OpenReview] Sue Last commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1        

        messages = openreview_client.get_messages(to='sue@profile.org', subject='[OpenReview] Sue Last commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to='sue@profile.org', subject='[OpenReview] Your comment was received on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        edit = andrew_client.post_note_edit(
            invitation='openreview.net/Public_Article/-/Comment',
            signatures=['~Andrew_McCallum1'],
            note = openreview.api.Note(
                forum = dblp_forum,
                replyto = dblp_forum,
                content = {
                    'comment': { 'value': 'This is another comment #5' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview] Andrew McCallum commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1

        messages = openreview_client.get_messages(to='mccallum@profile.org', subject='[OpenReview] Andrew McCallum commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 0

        messages = openreview_client.get_messages(to='mccallum@profile.org', subject='[OpenReview] Your comment was received on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1        

        messages = openreview_client.get_messages(to='kate@profile.org', subject='[OpenReview] Andrew McCallum commented on your publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1        

        messages = openreview_client.get_messages(to='justin@profile.org', subject='[OpenReview] Andrew McCallum commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1       

        messages = openreview_client.get_messages(to='sue@profile.org', subject='[OpenReview] Andrew McCallum commented on a publication with title: "Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling"')
        assert len(messages) == 1        
   
    
    def test_import_arxiv_notes(self, client, openreview_client, test_client, helpers):

        andrew_client = openreview.api.OpenReviewClient(username='mccallum@profile.org', password=helpers.strong_password)
        edit = andrew_client.post_note_edit(
            invitation='openreview.net/Public_Article/arXiv.org/-/Record',
            signatures=['~Andrew_McCallum1'],
            content = {
                'xml': {
                    'value': '''<entry>
    <id>http://arxiv.org/abs/2502.10875v1</id>
    <updated>2025-02-15T18:18:00Z</updated>
    <published>2025-02-15T18:18:00Z</published>
    <title>A Geometric Approach to Personalized Recommendation with Set-Theoretic
  Constraints Using Box Embeddings</title>
    <summary>  Personalized item recommendation typically suffers from data sparsity, which
is most often addressed by learning vector representations of users and items
via low-rank matrix factorization. While this effectively densifies the matrix
by assuming users and movies can be represented by linearly dependent latent
features, it does not capture more complicated interactions. For example,
vector representations struggle with set-theoretic relationships, such as
negation and intersection, e.g. recommending a movie that is "comedy and
action, but not romance". In this work, we formulate the problem of
personalized item recommendation as matrix completion where rows are
set-theoretically dependent. To capture this set-theoretic dependence we
represent each user and attribute by a hyper-rectangle or box (i.e. a Cartesian
product of intervals). Box embeddings can intuitively be understood as
trainable Venn diagrams, and thus not only inherently represent similarity (via
the Jaccard index), but also naturally and faithfully support arbitrary
set-theoretic relationships. Queries involving set-theoretic constraints can be
efficiently computed directly on the embedding space by performing geometric
operations on the representations. We empirically demonstrate the superiority
of box embeddings over vector-based neural methods on both simple and complex
item recommendation queries by up to 30 \\% overall.
</summary>
    <author>
      <name>Shib Dasgupta</name>
    </author>
    <author>
      <name>Michael Boratko</name>
    </author>
    <author>
      <name>Andrew McCallum</name>
    </author>
    <link href="http://arxiv.org/abs/2502.10875v1" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2502.10875v1" rel="related" type="application/pdf"/>
    <arxiv:primary_category xmlns:arxiv="http://arxiv.org/schemas/atom" term="cs.IR" scheme="http://arxiv.org/schemas/atom"/>
    <category term="cs.IR" scheme="http://arxiv.org/schemas/atom"/>
    <category term="cs.AI" scheme="http://arxiv.org/schemas/atom"/>
    <category term="cs.LG" scheme="http://arxiv.org/schemas/atom"/>
  </entry>'''
                }
            },
            note = openreview.api.Note(
                external_id = 'arxiv:2502.10875',
                pdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
                mdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
                content={
                    'title': {
                        'value': 'A Geometric Approach to Personalized Recommendation with Set-Theoretic Constraints Using Box Embeddings'
                    },
                    'abstract': {
                        'value': 'Personalized item recommendation typically suffers from data sparsity, which is most often addressed by learning vector representations of users and items via low-rank matrix factorization. While this effectively densifies the matrix by assuming users and movies can be represented by linearly dependent latent features, it does not capture more complicated interactions. For example, vector representations struggle with set-theoretic relationships, such as negation and intersection, e.g. recommending a movie that is "comedy and action, but not romance". In this work, we formulate the problem of personalized item recommendation as matrix completion where rows are set-theoretically dependent. To capture this set-theoretic dependence we represent each user and attribute by a hyper-rectangle or box (i.e. a Cartesian product of intervals). Box embeddings can intuitively be understood as trainable Venn diagrams, and thus not only inherently represent similarity (via the Jaccard index), but also naturally and faithfully support arbitrary set-theoretic relationships. Queries involving set-theoretic constraints can be efficiently computed directly on the embedding space by performing geometric operations on the representations. We empirically demonstrate the superiority of box embeddings over vector-based neural methods on both simple and complex item recommendation queries by up to 30 \\% overall.'
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Shib Dasgupta', 'username': ''},
                            {'fullname': 'Michael Boratko', 'username': ''},
                            {'fullname': 'Andrew McCallum', 'username': ''},
                        ]
                    },
                    'subject_areas': {
                        'value': ['cs.IR', 'cs.AI', 'cs.LG']
                    },
                    'pdf': {
                        'value': 'https://arxiv.org/pdf/2502.10875.pdf'
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        geometric_note = andrew_client.get_note(edit['note']['id'])
        assert geometric_note.content['authors']['value'] == [
            {"fullname": "Shib Dasgupta", "username": ""},
            {"fullname": "Michael Boratko", "username": ""},
            {"fullname": "Andrew McCallum", "username": ""}
        ]

        edit = andrew_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Andrew_McCallum1'],
            content = {
                'author_index': { 'value': 2 },
                'author_id': { 'value': '~Andrew_McCallum1' },
                'author_name': { 'value': 'Andrew McCallum' },
            },
            note = openreview.api.Note(
                id = geometric_note.id
            )
        )

        geometric_note = andrew_client.get_note(edit['note']['id'])
        assert geometric_note.content['authors']['value'] == [
            {"fullname": "Shib Dasgupta", "username": ""},
            {"fullname": "Michael Boratko", "username": ""},
            {"fullname": "Andrew McCallum", "username": "~Andrew_McCallum1"}
        ]

        # Do not merge publications for now
        # dblp_arxiv_notes = openreview_client.get_notes(paper_hash='chang|multicls_bert_an_efficient_alternative_to_traditional_ensembling', content={ 'venue': 'CoRR 2022' })
        # assert len(dblp_arxiv_notes) == 1
        # existing_note = dblp_arxiv_notes[0]
        
        edit = andrew_client.post_note_edit(
            invitation='openreview.net/Public_Article/arXiv.org/-/Record',
            signatures=['~Andrew_McCallum1'],
            content={
                'xml': {
                    'value': '''  <entry>
    <id>http://arxiv.org/abs/2210.05043v2</id>
    <updated>2023-05-20T21:47:18Z</updated>
    <published>2022-10-10T23:15:17Z</published>
    <title>Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling</title>
    <summary>  Ensembling BERT models often significantly improves accuracy, but at the cost
of significantly more computation and memory footprint. In this work, we
propose Multi-CLS BERT, a novel ensembling method for CLS-based prediction
tasks that is almost as efficient as a single BERT model. Multi-CLS BERT uses
multiple CLS tokens with a parameterization and objective that encourages their
diversity. Thus instead of fine-tuning each BERT model in an ensemble (and
running them all at test time), we need only fine-tune our single Multi-CLS
BERT model (and run the one model at test time, ensembling just the multiple
final CLS embeddings). To test its effectiveness, we build Multi-CLS BERT on
top of a state-of-the-art pretraining method for BERT (Aroca-Ouellette and
Rudzicz, 2020). In experiments on GLUE and SuperGLUE we show that our Multi-CLS
BERT reliably improves both overall accuracy and confidence estimation. When
only 100 training samples are available in GLUE, the Multi-CLS BERT_Base model
can even outperform the corresponding BERT_Large model. We analyze the behavior
of our Multi-CLS BERT, showing that it has many of the same characteristics and
behavior as a typical BERT 5-way ensemble, but with nearly 4-times less
computation and memory.
</summary>
    <author>
      <name>Haw-Shiuan Chang</name>
    </author>
    <author>
      <name>Ruei-Yao Sun</name>
    </author>
    <author>
      <name>Kathryn Ricci</name>
    </author>
    <author>
      <name>Andrew McCallum</name>
    </author>
    <arxiv:comment xmlns:arxiv="http://arxiv.org/schemas/atom">ACL 2023</arxiv:comment>
    <link href="http://arxiv.org/abs/2210.05043v2" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2210.05043v2" rel="related" type="application/pdf"/>
    <arxiv:primary_category xmlns:arxiv="http://arxiv.org/schemas/atom" term="cs.CL" scheme="http://arxiv.org/schemas/atom"/>
    <category term="cs.CL" scheme="http://arxiv.org/schemas/atom"/>
    <category term="cs.LG" scheme="http://arxiv.org/schemas/atom"/>
  </entry>'''
                }
            },
            note = openreview.api.Note(
                external_id = 'arxiv:2210.05043v2',
                pdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
                mdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
                content={
                    'title': {
                        'value': 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
                    },
                    'abstract': {
                        'value': 'Ensembling BERT models often significantly improves accuracy, but at the cost of significantly more computation and memory footprint. In this work, we propose Multi-CLS BERT, a novel ensembling method for CLS-based prediction tasks that is almost as efficient as a single BERT model. Multi-CLS BERT uses multiple CLS tokens with a parameterization and objective that encourages their diversity. Thus instead of fine-tuning each BERT model in an ensemble (and running them all at test time), we need only fine-tune our single Multi-CLS BERT model (and run the one model at test time, ensembling just the multiple final CLS embeddings). To test its effectiveness, we build Multi-CLS BERT on top of a state-of-the-art pretraining method for BERT (Aroca-Ouellette and Rudzicz, 2020). In experiments on GLUE and SuperGLUE we show that our Multi-CLS BERT reliably improves both overall accuracy and confidence estimation. When only 100 training samples are available in GLUE, the Multi-CLS BERT_Base model can even outperform the corresponding BERT_Large model. We analyze the behavior of our Multi-CLS BERT, showing that it has many of the same characteristics and behavior as a typical BERT 5-way ensemble, but with nearly 4-times less computation and memory.'
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Haw-Shiuan Chang', 'username': ''},
                            {'fullname': 'Ruei-Yao Sun', 'username': ''},
                            {'fullname': 'Kathryn Ricci', 'username': ''},
                            {'fullname': 'Andrew McCallum', 'username': ''},
                        ]
                    },
                    'subject_areas': {
                        'value': ['cs.CL', 'cs.LG']
                    },
                    'pdf': {
                        'value': 'https://arxiv.org/pdf/2210.05043.pdf'
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        updated_note = andrew_client.get_note(edit['note']['id'])
        assert updated_note.external_ids == ['arxiv:2210.05043v2']
        assert updated_note.content['authors']['value'] == [
            {"fullname": "Haw-Shiuan Chang", "username": ""},
            {"fullname": "Ruei-Yao Sun", "username": ""},
            {"fullname": "Kathryn Ricci", "username": ""},
            {"fullname": "Andrew McCallum", "username": ""}
        ]

        edit = andrew_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Andrew_McCallum1'],
            content = {
                'author_index': { 'value': 3 },
                'author_id': { 'value': '~Andrew_McCallum1' },
                'author_name': { 'value': 'Andrew McCallum' },
            },
            note = openreview.api.Note(
                id = updated_note.id
            )
        )

        updated_note = andrew_client.get_note(edit['note']['id'])
        assert updated_note.content['authors']['value'] == [
            {"fullname": "Haw-Shiuan Chang", "username": ""},
            {"fullname": "Ruei-Yao Sun", "username": ""},
            {"fullname": "Kathryn Ricci", "username": ""},
            {"fullname": "Andrew McCallum", "username": "~Andrew_McCallum1"}
        ]
        

        # Update an existing arxiv note 
#         xml = '''<article key="journals/corr/abs-2502-10875" publtype="informal" mdate="2025-03-17">
# <author>Shib Sankar Dasgupta</author>
# <author>Michael Boratko</author>
# <author>Andrew McCallum</author>
# <title>A Geometric Approach to Personalized Recommendation with Set-Theoretic Constraints Using Box Embeddings.</title>
# <year>2025</year>
# <month>February</month>
# <volume>abs/2502.10875</volume>
# <journal>CoRR</journal>
# <ee type="oa">https://doi.org/10.48550/arXiv.2502.10875</ee>
# <url>db/journals/corr/corr2502.html#abs-2502-10875</url>
# <stream>streams/journals/corr</stream>
# </article>
# '''

#         edit = andrew_client.post_note_edit(
#             invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
#             signatures = ['~Andrew_McCallum1'],
#             content = {
#                 'xml': {
#                     'value': xml
#                 }
#             },
#             note = openreview.api.Note(
#                 id = geometric_note.id,
#                 external_id = 'dblp:journals/corr/abs-2502-10875',
#                 content={
#                     'title': {
#                         'value': 'A Geometric Approach to Personalized Recommendation with Set-Theoretic Constraints Using Box Embeddings.',
#                     },
#                     'authors': {
#                         'value': ['Shib Dasgupta', 'Michael Boratko', 'Andrew McCallum']
#                     },
#                     'venue': {
#                         'value': 'CoRR 2025',
#                     }
#                 }
#             )
#         )

#         helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

#         helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1, error=True)

#         updated_geometric_note = andrew_client.get_note(geometric_note.id)
#         assert updated_geometric_note.external_ids == ['arxiv:2502.10875', 'dblp:journals/corr/abs-2502-10875']
#         assert '~Andrew_McCallum1' in updated_geometric_note.content['authorids']['value']

        # michael_client = helpers.create_user('michael@profile.org', 'Michael', 'Boratko', alternates=[], institution='google.com')        
        
        # with pytest.raises(openreview.OpenReviewException, match=r'A document with the value dblp:journals/corr/abs-2502-10875 in externalIds already exists.'): 
        #     edit = michael_client.post_note_edit(
        #         invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
        #         signatures = ['~Michael_Boratko1'],
        #         content = {
        #             'xml': {
        #                 'value': xml
        #             }
        #         },
        #         note = openreview.api.Note(
        #             external_id = 'dblp:journals/corr/abs-2502-10875',
        #             content={
        #                 'title': {
        #                     'value': 'A Geometric Approach to Personalized Recommendation with Set-Theoretic Constraints Using Box Embeddings.',
        #                 },
        #                 'authors': {
        #                     'value': ['Shib Dasgupta', 'Michael Boratko', 'Andrew McCallum']
        #                 },
        #                 'venue': {
        #                     'value': 'CoRR 2025',
        #                 }
        #             }
        #         )
        #     )

        #     helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        #     helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1, error=True)

        ## import and arxiv note and then try to import a DBLP note and throw an error
        # edit = andrew_client.post_note_edit(
        #     invitation='openreview.net/Public_Article/arXiv.org/-/Record',
        #     signatures=['~Andrew_McCallum1'],
        #     note = openreview.api.Note(
        #         external_id = 'arxiv:2401.08047',
        #         pdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
        #         mdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
        #         content={
        #             'title': {
        #                 'value': 'Incremental Extractive Opinion Summarization Using Cover Trees'
        #             },
        #             'abstract': {
        #                 'value': 'Extractive opinion summarization involves automatically producing a summary of text about an entity (e.g., a product\'s reviews) by extracting representative sentences that capture prevalent opinions in the review set. Typically, in online marketplaces user reviews accumulate over time, and opinion summaries need to be updated periodically to provide customers with up-to-date information. In this work, we study the task of extractive opinion summarization in an incremental setting, where the underlying review set evolves over time. Many of the state-of-the-art extractive opinion summarization approaches are centrality-based, such as CentroidRank (Radev et al., 2004; Chowdhury et al., 2022). CentroidRank performs extractive summarization by selecting a subset of review sentences closest to the centroid in the representation space as the summary. However, these methods are not capable of operating efficiently in an incremental setting, where reviews arrive one at a time. In this paper, we present an efficient algorithm for accurately computing the CentroidRank summaries in an incremental setting. Our approach, CoverSumm, relies on indexing review representations in a cover tree and maintaining a reservoir of candidate summary review sentences. CoverSumm\'s efficacy is supported by a theoretical and empirical analysis of running time. Empirically, on a diverse collection of data (both real and synthetically created to illustrate scaling considerations), we demonstrate that CoverSumm is up to 36x faster than baseline methods, and capable of adapting to nuanced changes in data distribution. We also conduct human evaluations of the generated summaries and find that CoverSumm is capable of producing informative summaries consistent with the underlying review set.'
        #             },
        #             'authors': {
        #                 'value': ['Somnath Basu Roy Chowdhury', 'Nicholas Monath', 'Avinava Dubey', 'Manzil Zaheer', 'Andrew McCallum', 'Amr Ahmed', 'Snigdha Chaturvedi']
        #             },
        #             'subject_areas': {
        #                 'value': ['cs.CL', 'cs.LG']
        #             },
        #             'pdf': {
        #                 'value': 'https://arxiv.org/pdf/2401.08047.pdf'
        #             }
        #         }
        #     )
        # )
        # helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        # incremental_note = andrew_client.get_note(edit['note']['id'])
        # assert incremental_note.external_ids == ['arxiv:2401.08047']
        # assert '~Andrew_McCallum1' not in incremental_note.content['authorids']['value']

        # edit = andrew_client.post_note_edit(
        #     invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
        #     signatures = ['~Andrew_McCallum1'],
        #     content = {
        #         'author_index': { 'value': 4 },
        #         'author_id': { 'value': '~Andrew_McCallum1' },
        #     },                 
        #     note = openreview.api.Note(
        #         id = incremental_note.id
        #     )
        # )

#         incremental_note = andrew_client.get_note(edit['note']['id'])
#         assert incremental_note.external_ids == ['arxiv:2401.08047']
#         assert 'authorids' in incremental_note.content
#         assert '~Andrew_McCallum1' in incremental_note.content['authorids']['value']
#         assert 'https://arxiv.org/search/?query=Somnath Basu Roy Chowdhury&searchtype=all' in incremental_note.content['authorids']['value']
#         assert 'https://arxiv.org/search/?query=Nicholas Monath&searchtype=all' in incremental_note.content['authorids']['value']
#         assert 'https://arxiv.org/search/?query=Avinava Dubey&searchtype=all' in incremental_note.content['authorids']['value']
#         assert 'https://arxiv.org/search/?query=Manzil Zaheer&searchtype=all' in incremental_note.content['authorids']['value']
#         assert 'https://arxiv.org/search/?query=Amr Ahmed&searchtype=all' in incremental_note.content['authorids']['value']
#         assert 'https://arxiv.org/search/?query=Snigdha Chaturvedi&searchtype=all' in incremental_note.content['authorids']['value']

#         with pytest.raises(openreview.OpenReviewException, match=r'A public article from Arxiv is already present.'): 
#             edit = andrew_client.post_note_edit(
#                 invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
#                 signatures = ['~Andrew_McCallum1'],
#                 content = {
#                     'xml': {
#                         'value': '''<article key="journals/corr/abs-2401-08047" publtype="informal" mdate="2024-02-01">
# <author>Somnath Basu Roy Chowdhury</author>
# <author>Nicholas Monath</author>
# <author>Avinava Dubey</author>
# <author>Manzil Zaheer</author>
# <author>Andrew McCallum</author>
# <author>Amr Ahmed 0001</author>
# <author>Snigdha Chaturvedi</author>
# <title>Incremental Extractive Opinion Summarization Using Cover Trees.</title>
# <year>2024</year>
# <volume>abs/2401.08047</volume>
# <journal>CoRR</journal>
# <ee type="oa">https://doi.org/10.48550/arXiv.2401.08047</ee>
# <url>db/journals/corr/corr2401.html#abs-2401-08047</url>
# </article>'''
#                     }
#                 },
#                 note = openreview.api.Note(
#                     external_id = 'dblp:journals/corr/abs-2401-08047',
#                     content={
#                         'title': {
#                             'value': 'Incremental Extractive Opinion Summarization Using Cover Trees.',
#                         },
#                         'authors': {
#                             'value': ['Somnath Basu Roy Chowdhury', 'Nicholas Monath', 'Avinava Dubey', 'Manzil Zaheer', 'Andrew McCallum', 'Amr Ahmed', 'Snigdha Chaturvedi']
#                         },
#                         'venue': {
#                             'value': 'CoRR 2024',
#                         }
#                     }
#                 )
#             )

#         nick_client = helpers.create_user('nick@profile.org', 'Nicholas', 'Monath', alternates=[], institution='google.com')

#         edit = nick_client.post_note_edit(
#             invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
#             signatures = ['~Nicholas_Monath1'],
#             content = {
#                 'xml': {
#                     'value': '''<article key="journals/corr/abs-2401-08047" publtype="informal" mdate="2024-02-01">
# <author>Somnath Basu Roy Chowdhury</author>
# <author>Nicholas Monath</author>
# <author>Avinava Dubey</author>
# <author>Manzil Zaheer</author>
# <author>Andrew McCallum</author>
# <author>Amr Ahmed 0001</author>
# <author>Snigdha Chaturvedi</author>
# <title>Incremental Extractive Opinion Summarization Using Cover Trees.</title>
# <year>2024</year>
# <volume>abs/2401.08047</volume>
# <journal>CoRR</journal>
# <ee type="oa">https://doi.org/10.48550/arXiv.2401.08047</ee>
# <url>db/journals/corr/corr2401.html#abs-2401-08047</url>
# </article>'''
#                 }
#             },
#             note = openreview.api.Note(
#                 id = incremental_note.id,
#                 external_id = 'dblp:journals/corr/abs-2401-08047',
#                 content={
#                     'title': {
#                         'value': 'Incremental Extractive Opinion Summarization Using Cover Trees.',
#                     },
#                     'authors': {
#                         'value': ['Somnath Basu Roy Chowdhury', 'Nicholas Monath', 'Avinava Dubey', 'Manzil Zaheer', 'Andrew McCallum', 'Amr Ahmed', 'Snigdha Chaturvedi']
#                     },
#                     'venue': {
#                         'value': 'CoRR 2024',
#                     }
#                 }
#             )
#         )
#         helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

#         helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1, error=True)

#         incremental_note = andrew_client.get_note(edit['note']['id'])
#         assert incremental_note.external_ids == ['arxiv:2401.08047', 'dblp:journals/corr/abs-2401-08047']
#         assert '~Andrew_McCallum1' in incremental_note.content['authorids']['value']
#         assert '~Nicholas_Monath1' in incremental_note.content['authorids']['value']


#         edit = andrew_client.post_note_edit(
#             invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
#             signatures = ['~Andrew_McCallum1'],
#             content = {
#                 'xml': {
#                     'value': '''<article key="journals/corr/abs-2301-09809" publtype="informal" mdate="2023-02-02">
# <author>Subendhu Rongali</author>
# <author>Mukund Sridhar</author>
# <author>Haidar Khan</author>
# <author>Konstantine Arkoudas</author>
# <author>Wael Hamza</author>
# <author>Andrew McCallum</author>
# <title>Low-Resource Compositional Semantic Parsing with Concept Pretraining.</title>
# <year>2023</year>
# <volume>abs/2301.09809</volume>
# <journal>CoRR</journal>
# <ee type="oa">https://doi.org/10.48550/arXiv.2301.09809</ee>
# <url>db/journals/corr/corr2301.html#abs-2301-09809</url>
# </article>'''
#                 }
#             },
#             note = openreview.api.Note(
#                 external_id = 'dblp:journals/corr/abs-2301-09809',
#                 content={
#                     'title': {
#                         'value': 'Low-Resource Compositional Semantic Parsing with Concept Pretraining',
#                     },
#                     'authors': {
#                         'value': ['Subendhu Rongali', 'Mukund Sridhar', 'Haidar Khan', 'Konstantine Arkoudas', 'Wael Hamza', 'Andrew McCallum']
#                     },
#                     'venue': {
#                         'value': 'CoRR 2023',
#                     }
#                 }
#             )
#         )            

#         with pytest.raises(openreview.OpenReviewException, match=r'A public article from DBLP is already present.'):
#             edit = andrew_client.post_note_edit(
#                 invitation='openreview.net/Public_Article/arXiv.org/-/Record',
#                 signatures=['~Andrew_McCallum1'],
#                 note = openreview.api.Note(
#                     external_id = 'arxiv:2301.09809',
#                     pdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
#                     mdate= openreview.tools.datetime_millis(datetime.datetime(2025, 2, 15)),
#                     content={
#                         'title': {
#                             'value': 'Low-Resource Compositional Semantic Parsing with Concept Pretraining'
#                         },
#                         'abstract': {
#                             'value': 'Semantic parsing plays a key role in digital voice assistants such as Alexa, Siri, and Google Assistant by mapping natural language to structured meaning representations. When we want to improve the capabilities of a voice assistant by adding a new domain, the underlying semantic parsing model needs to be retrained using thousands of annotated examples from the new domain, which is time-consuming and expensive. In this work, we present an architecture to perform such domain adaptation automatically, with only a small amount of metadata about the new domain and without any new training data (zero-shot) or with very few examples (few-shot). We use a base seq2seq (sequence-to-sequence) architecture and augment it with a concept encoder that encodes intent and slot tags from the new domain. We also introduce a novel decoder-focused approach to pretrain seq2seq models to be concept aware using Wikidata and use it to help our model learn important concepts and perform well in low-resource settings. We report few-shot and zero-shot results for compositional semantic parsing on the TOPv2 dataset and show that our model outperforms prior approaches in few-shot settings for the TOPv2 and SNIPS datasets.'
#                         },
#                         'authors': {
#                             'value': ['Subendhu Rongali', 'Mukund Sridhar', 'Haidar Khan', 'Konstantine Arkoudas', 'Wael Hamza', 'Andrew McCallum']
#                         },
#                         'subject_areas': {
#                             'value': ['cs.CL']
#                         },
#                         'pdf': {
#                             'value': 'https://arxiv.org/pdf/2301.09809.pdf'
#                         }
#                     }
#                 )
#             )                                         

    def test_import_orcid_notes(self, client, openreview_client, test_client, helpers):

        josiah_client = helpers.create_user('josiah@profile.org', 'Josiah', 'Couch')

        edit = josiah_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/ORCID.org/-/Record',
            signatures = ['~Josiah_Couch1'],
            content = {
                'json': {
                    'value': {
      "created-date" : {
        "value" : 1708964039610
      },
      "last-modified-date" : {
        "value" : 1708964039610
      },
      "source" : {
        "source-orcid" : None,
        "source-client-id" : {
          "uri" : "https://orcid.org/client/0000-0001-8607-8906",
          "path" : "0000-0001-8607-8906",
          "host" : "orcid.org"
        },
        "source-name" : {
          "value" : "INSPIRE-HEP"
        },
        "assertion-origin-orcid" : None,
        "assertion-origin-client-id" : None,
        "assertion-origin-name" : None
      },
      "put-code" : 154061860,
      "path" : "/0000-0002-7416-5858/work/154061860",
      "title" : {
        "title" : {
          "value" : "Possibility of entanglement of purification to be less than half of the reflected entropy"
        },
        "subtitle" : None,
        "translated-title" : None
      },
      "journal-title" : {
        "value" : "Phys.Rev.A"
      },
      "short-description" : None,
      "citation" : {
        "citation-type" : "bibtex",
        "citation-value" : "@article{Couch:2023pav,\n    author = \"Couch, Josiah and Nguyen, Phuc and Racz, Sarah and Stratis, Georgios and Zhang, Yuxuan\",\n    title = \"{Possibility of entanglement of purification to be less than half of the reflected entropy}\",\n    eprint = \"2309.02506\",\n    archivePrefix = \"arXiv\",\n    primaryClass = \"quant-ph\",\n    doi = \"10.1103/PhysRevA.109.022426\",\n    journal = \"Phys. Rev. A\",\n    volume = \"109\",\n    number = \"2\",\n    pages = \"022426\",\n    year = \"2024\"\n}\n"
      },
      "type" : "journal-article",
      "publication-date" : {
        "year" : {
          "value" : "2024"
        },
        "month" : {
          "value" : "02"
        },
        "day" : {
          "value" : "20"
        }
      },
      "external-ids" : {
        "external-id" : [ {
          "external-id-type" : "other-id",
          "external-id-value" : "2760289",
          "external-id-normalized" : {
            "value" : "2760289",
            "transient" : True
          },
          "external-id-normalized-error" : None,
          "external-id-url" : {
            "value" : "http://inspirehep.net/record/2760289"
          },
          "external-id-relationship" : "self"
        }, {
          "external-id-type" : "doi",
          "external-id-value" : "10.1103/PhysRevA.109.022426",
          "external-id-normalized" : {
            "value" : "10.1103/physreva.109.022426",
            "transient" : True
          },
          "external-id-normalized-error" : None,
          "external-id-url" : {
            "value" : "http://dx.doi.org/10.1103/PhysRevA.109.022426"
          },
          "external-id-relationship" : "self"
        }, {
          "external-id-type" : "arxiv",
          "external-id-value" : "2309.02506",
          "external-id-normalized" : {
            "value" : "arXiv:2309.02506",
            "transient" : True
          },
          "external-id-normalized-error" : None,
          "external-id-url" : {
            "value" : "http://arxiv.org/abs/2309.02506"
          },
          "external-id-relationship" : "self"
        } ]
      },
      "url" : {
        "value" : "http://inspirehep.net/record/2760289"
      },
      "contributors" : {
        "contributor" : [ {
          "contributor-orcid" : {
            "uri" : "http://orcid.org/0000-0002-7416-5858",
            "path" : "0000-0002-7416-5858",
            "host" : "orcid.org"
          },
          "credit-name" : {
            "value" : "Couch, Josiah"
          },
          "contributor-email" : None,
          "contributor-attributes" : {
            "contributor-sequence" : "first",
            "contributor-role" : "author"
          }
        }, {
          "contributor-orcid" : None,
          "credit-name" : {
            "value" : "Nguyen, Phuc"
          },
          "contributor-email" : None,
          "contributor-attributes" : {
            "contributor-sequence" : "additional",
            "contributor-role" : "author"
          }
        }, {
          "contributor-orcid" : None,
          "credit-name" : {
            "value" : "Racz, Sarah"
          },
          "contributor-email" : None,
          "contributor-attributes" : {
            "contributor-sequence" : "additional",
            "contributor-role" : "author"
          }
        }, {
          "contributor-orcid" : {
            "uri" : "http://orcid.org/0000-0002-1346-8417",
            "path" : "0000-0002-1346-8417",
            "host" : "orcid.org"
          },
          "credit-name" : {
            "value" : "Stratis, Georgios"
          },
          "contributor-email" : None,
          "contributor-attributes" : {
            "contributor-sequence" : "additional",
            "contributor-role" : "author"
          }
        }, {
          "contributor-orcid" : {
            "uri" : "http://orcid.org/0000-0001-5477-8924",
            "path" : "0000-0001-5477-8924",
            "host" : "orcid.org"
          },
          "credit-name" : {
            "value" : "Zhang, Yuxuan"
          },
          "contributor-email" : None,
          "contributor-attributes" : {
            "contributor-sequence" : "additional",
            "contributor-role" : "author"
          }
        } ]
      },
      "language-code" : None,
      "country" : None,
      "visibility" : "public"
    }
             }
            },
            note = openreview.api.Note(
                external_id = 'doi:10.1103/physreva.109.022426',
                content={
                    'title': {
                        'value': 'Possibility of entanglement of purification to be less than half of the reflected entropy',
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Josiah Couch', 'username': '~Josiah_Couch1'},
                            {'fullname': 'Nguyen, Phuc', 'username': ''},
                            {'fullname': 'Racz, Sarah', 'username': ''},
                            {'fullname': 'Stratis, Georgios', 'username': ''},
                            {'fullname': 'Zhang, Yuxuan', 'username': ''},
                        ],
                    },
                    'venue': {
                        'value': 'Phys.Rev.A',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        note = josiah_client.get_note(edit['note']['id'])
        assert note.external_ids == ['doi:10.1103/physreva.109.022426']
        assert note.content['authors']['value'][0] == {'fullname': 'Josiah Couch', 'username': '~Josiah_Couch1'}
        assert note.content['authors']['value'][2] == {'fullname': 'Sarah Racz', 'username': 'https://orcid.org/orcid-search/search?searchQuery=Sarah%20Racz'}

        sarah_client = helpers.create_user('sarah@profile.org', 'Sarah', 'Racz', alternates=[], institution='google.com')

        with pytest.raises(openreview.OpenReviewException, match=r'The author id ~Sarah_Middle_Racz1 doesn\'t match with the names listed in your profile'):
            edit = sarah_client.post_note_edit(
                invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
                signatures = ['~Sarah_Racz1'],
                content = {
                    'author_index': { 'value': 2 },
                    'author_id': { 'value': '~Sarah_Middle_Racz1' },
                    'author_name': { 'value': 'Sarah Middle Racz' },
                },
                note = openreview.api.Note(
                    id = note.id
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'The author id ~Sarah_Racz1 doesn\'t match with the author name Sarah Middle Racz'):
            edit = sarah_client.post_note_edit(
                invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
                signatures = ['~Sarah_Racz1'],
                content = {
                    'author_index': { 'value': 2 },
                    'author_id': { 'value': '~Sarah_Racz1' },
                    'author_name': { 'value': 'Sarah Middle Racz' },
                },
                note = openreview.api.Note(
                    id = note.id
                )
            )            

        edit = sarah_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Sarah_Racz1'],
            content = {
                'author_index': { 'value': 2 },
                'author_id': { 'value': '~Sarah_Racz1' },
                'author_name': { 'value': 'Sarah Racz' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = josiah_client.get_note(edit['note']['id'])
        assert note.external_ids == ['doi:10.1103/physreva.109.022426']
        assert note.content['authors']['value'][0] == {'fullname': 'Josiah Couch', 'username': '~Josiah_Couch1'}
        assert note.content['authors']['value'][2] == {'fullname': 'Sarah Racz', 'username': '~Sarah_Racz1'}

    def test_remove_orcid_author_with_credit_name_different_from_profile_name(self, openreview_client, helpers):

        nuzhin_client = helpers.create_user('nuzhin@profile.org', 'Nuzhin', 'E.E.')

        profile = nuzhin_client.get_profile(nuzhin_client.profile.id)
        profile.content['names'].append({ 'fullname': 'E.E. Nuzhin' })
        nuzhin_client.post_profile(profile)

        edit = nuzhin_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/ORCID.org/-/Record',
            signatures = ['~Nuzhin_E.E.1'],
            content = {
                'json': {
                    'value': {
                        'created-date': { 'value': 1708964039610 },
                        'title': { 'title': { 'value': 'Credit Names in ORCID Records' } },
                        'journal-title': { 'value': 'Phys.Rev.A' },
                        'type': 'journal-article',
                        'publication-date': {
                            'year': { 'value': '2024' },
                            'month': { 'value': '02' },
                            'day': { 'value': '20' }
                        },
                        'external-ids': {
                            'external-id': [{
                                'external-id-type': 'doi',
                                'external-id-value': '10.1103/PhysRevA.109.099999',
                                'external-id-relationship': 'self'
                            }]
                        },
                        'contributors': {
                            'contributor': [{
                                'contributor-orcid': {
                                    'uri': 'http://orcid.org/0000-0002-0000-0001',
                                    'path': '0000-0002-0000-0001',
                                    'host': 'orcid.org'
                                },
                                'credit-name': { 'value': 'Nuzhin, E.E.' },
                                'contributor-attributes': { 'contributor-sequence': 'first', 'contributor-role': 'author' }
                            }, {
                                'contributor-orcid': None,
                                'credit-name': { 'value': 'Petrov, Ivan' },
                                'contributor-attributes': { 'contributor-sequence': 'additional', 'contributor-role': 'author' }
                            }]
                        },
                        'visibility': 'public'
                    }
                }
            },
            note = openreview.api.Note(
                external_id = 'doi:10.1103/physreva.109.099999',
                content = {
                    'title': { 'value': 'Credit Names in ORCID Records' },
                    'authors': {
                        'value': [
                            {'fullname': 'E.E. Nuzhin', 'username': '~Nuzhin_E.E.1'},
                            {'fullname': 'Petrov, Ivan', 'username': ''},
                        ]
                    },
                    'venue': { 'value': 'Phys.Rev.A' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        note = nuzhin_client.get_note(edit['note']['id'])
        assert note.content['authors']['value'] == [
            {'fullname': 'E.E. Nuzhin', 'username': '~Nuzhin_E.E.1'},
            {'fullname': 'Ivan Petrov', 'username': 'https://orcid.org/orcid-search/search?searchQuery=Ivan%20Petrov'},
        ]

        with pytest.raises(openreview.OpenReviewException, match=r'The author name Nuzhin E.E. doesn\'t match with the author name E.E. Nuzhin from index 0'):
            nuzhin_client.post_note_edit(
                invitation = 'openreview.net/Public_Article/-/Author_Removal',
                signatures = ['~Nuzhin_E.E.1'],
                content = {
                    'author_index': { 'value': 0 },
                    'author_id': { 'value': '' },
                    'author_name': { 'value': 'Nuzhin E.E.' },
                },
                note = openreview.api.Note(
                    id = note.id
                )
            )

        nuzhin_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Author_Removal',
            signatures = ['~Nuzhin_E.E.1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '' },
                'author_name': { 'value': 'E.E. Nuzhin' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        assert nuzhin_client.get_note(note.id).content['authors']['value'] == [
            {'fullname': 'E.E. Nuzhin', 'username': ''},
            {'fullname': 'Ivan Petrov', 'username': 'https://orcid.org/orcid-search/search?searchQuery=Ivan%20Petrov'},
        ]


    def test_import_acl_anthology_notes(self, client, openreview_client, test_client, helpers):

        andrew_client = openreview.api.OpenReviewClient(username='mccallum@profile.org', password=helpers.strong_password)

        ## the ACL Anthology record for the paper already imported from DBLP earlier in this
        ## file, which is how a publication ends up grouped under both sources on a profile
        edit = andrew_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/ACL_Anthology.org/-/Record',
            signatures = ['~Andrew_McCallum1'],
            content = {
                'json': {
                    'value': {
                        'id': '2023.acl-long.48',
                        'bibkey': 'chang-etal-2023-multi',
                        'title': 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling',
                        'abstract': 'Ensembling BERT models often significantly improves accuracy, but at the cost of significantly more computation and memory footprint.',
                        'authors': [
                            { 'first': 'Haw-Shiuan', 'last': 'Chang', 'full': 'Haw-Shiuan Chang', 'id': 'haw-shiuan-chang' },
                            { 'first': 'Ruei-Yao', 'last': 'Sun', 'full': 'Ruei-Yao Sun', 'id': 'ruei-yao-sun' },
                            { 'first': 'Kathryn', 'last': 'Ricci', 'full': 'Kathryn Ricci', 'id': 'kathryn-ricci' },
                            { 'first': 'Andrew', 'last': 'McCallum', 'full': 'Andrew McCallum', 'id': 'andrew-mccallum' }
                        ],
                        'editors': [
                            { 'first': 'Anna', 'last': 'Rogers', 'full': 'Anna Rogers', 'id': 'anna-rogers' }
                        ],
                        'year': '2023',
                        'month': 'July',
                        'venueIds': ['acl'],
                        'venueAcronyms': ['ACL'],
                        'booktitle': 'Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)',
                        'publisher': 'Association for Computational Linguistics',
                        'address': 'Toronto, Canada',
                        'pages': '821-854',
                        'doi': '10.18653/v1/2023.acl-long.48',
                        'url': 'https://aclanthology.org/2023.acl-long.48/',
                        'pdf': 'https://aclanthology.org/2023.acl-long.48.pdf',
                        'bibtex': '@inproceedings{chang-etal-2023-multi,\n    title = "Multi-{CLS} {BERT}: An Efficient Alternative to Traditional Ensembling"\n}'
                    }
                }
            },
            note = openreview.api.Note(
                external_id = 'acl:2023.acl-long.48',
                content = {
                    'title': {
                        'value': 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Haw-Shiuan Chang', 'username': ''},
                            {'fullname': 'Ruei-Yao Sun', 'username': ''},
                            {'fullname': 'Kathryn Ricci', 'username': ''},
                            {'fullname': 'Andrew McCallum', 'username': '~Andrew_McCallum1'}
                        ]
                    },
                    'venue': {
                        'value': 'ACL 2023'
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        note = andrew_client.get_note(edit['note']['id'])
        assert note.invitations == ['openreview.net/Public_Article/ACL_Anthology.org/-/Record', 'openreview.net/Public_Article/-/Edit']
        assert note.external_ids == ['acl:2023.acl-long.48']
        assert note.pdate == openreview.tools.datetime_millis(datetime.datetime(2023, 7, 1, tzinfo=datetime.timezone.utc))
        assert note.content['title']['value'] == 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling'
        assert note.content['abstract']['value'].startswith('Ensembling BERT models')
        assert note.content['venue']['value'] == 'ACL 2023'
        assert note.content['venueid']['value'] == 'openreview.net/Public_Article'
        assert note.content['html']['value'] == 'https://aclanthology.org/2023.acl-long.48/'
        assert note.content['pdf']['value'] == 'https://aclanthology.org/2023.acl-long.48.pdf'
        assert '_bibtex' in note.content

        ## the poster keeps the profile id they claimed, everybody else is linked to their
        ## Anthology page. The names match the DBLP note, so a profile groups the two.
        assert note.content['authors']['value'] == [
            {'fullname': 'Haw-Shiuan Chang', 'username': 'https://aclanthology.org/people/haw-shiuan-chang/'},
            {'fullname': 'Ruei-Yao Sun', 'username': 'https://aclanthology.org/people/ruei-yao-sun/'},
            {'fullname': 'Kathryn Ricci', 'username': 'https://aclanthology.org/people/kathryn-ricci/'},
            {'fullname': 'Andrew McCallum', 'username': '~Andrew_McCallum1'}
        ]

        ## an author can claim a publication imported from the Anthology
        haw_shiuan_client = openreview.api.OpenReviewClient(username='haw@profile.org', password=helpers.strong_password)
        haw_shiuan_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Haw-Shiuan_Chang1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '~Haw-Shiuan_Chang1' },
                'author_name': { 'value': 'Haw-Shiuan Chang' },
            },
            note = openreview.api.Note(
                id = note.id
            )
        )

        note = andrew_client.get_note(note.id)
        assert note.content['authors']['value'][0] == {'fullname': 'Haw-Shiuan Chang', 'username': '~Haw-Shiuan_Chang1'}

        ## the same publication is now on the profile from both sources
        dblp_notes = openreview_client.get_notes(content={ 'authorids': '~Andrew_McCallum1' }, invitation='DBLP.org/-/Record')
        assert any(n.content['title']['value'] == 'Multi-CLS BERT: An Efficient Alternative to Traditional Ensembling' for n in dblp_notes)


    def test_acl_import_leaves_an_unlinked_publication_alone(self, openreview_client, helpers):

        ## Min Zhang is a name the Anthology itself cannot always tell apart, so the OpenReview
        ## id it records for an author can belong to another person of the same name
        first_zhang_client = helpers.create_user('min_one@profile.org', 'Min', 'Zhang', alternates=[], institution='tsinghua.edu.cn')
        second_zhang_client = helpers.create_user('min_two@profile.org', 'Min', 'Zhang', alternates=[], institution='suda.edu.cn')

        ## the metadata openreview.profile.acl_anthology.paper_to_json reads out of the Anthology
        publications = [
            {
                'id': '2021.emnlp-main.100',
                'title': 'A Publication Min Zhang Keeps',
                'authors': [
                    { 'first': 'Min', 'last': 'Zhang', 'full': 'Min Zhang', 'id': 'min-zhang' }
                ],
                'year': '2021',
                'month': 'November',
                'venueAcronyms': ['EMNLP'],
                'url': 'https://aclanthology.org/2021.emnlp-main.100/',
                'bibtex': '@inproceedings{zhang-2021-keeps}'
            },
            {
                'id': '2021.emnlp-main.101',
                'title': 'A Publication Min Zhang Unlinks',
                'authors': [
                    { 'first': 'Min', 'last': 'Zhang', 'full': 'Min Zhang', 'id': 'min-zhang' }
                ],
                'year': '2021',
                'month': 'November',
                'venueAcronyms': ['EMNLP'],
                'url': 'https://aclanthology.org/2021.emnlp-main.101/',
                'bibtex': '@inproceedings{zhang-2021-unlinks}'
            }
        ]

        ## an authorship claim is signed by the ACL Anthology group, so the import runs with a
        ## client that can sign for it
        result = openreview.profile.acl_anthology.post_publications(
            openreview_client, publications, 'min-zhang', profile_id='~Min_Zhang1')
        assert result['created'] == 2
        assert result['claimed'] == 0
        for edit in result['edits']:
            helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)

        kept = openreview_client.get_notes(external_id='acl:2021.emnlp-main.100')[0]
        unlinked = openreview_client.get_notes(external_id='acl:2021.emnlp-main.101')[0]
        assert kept.content['authors']['value'] == [{'fullname': 'Min Zhang', 'username': '~Min_Zhang1'}]
        assert unlinked.content['authors']['value'] == [{'fullname': 'Min Zhang', 'username': '~Min_Zhang1'}]
        assert kept.content['venue']['value'] == 'EMNLP 2021'

        ## the owner of the profile unlinks one of the imported publications
        first_zhang_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Author_Removal',
            signatures = ['~Min_Zhang1'],
            note = openreview.api.Note(
                id = unlinked.id
            ),
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '' },
                'author_name': { 'value': 'Min Zhang' },
            }
        )

        ## Author_Removal has only a preprocess, so the author list is updated with the edit
        assert openreview_client.get_note(unlinked.id).content['authors']['value'] == [
            {'fullname': 'Min Zhang', 'username': ''}
        ]

        ## running the import again must not link the author back
        result = openreview.profile.acl_anthology.post_publications(
            openreview_client, publications, 'min-zhang', profile_id='~Min_Zhang1')
        assert result == { 'created': 0, 'claimed': 0, 'skipped': 2, 'edits': [] }

        assert openreview_client.get_note(unlinked.id).content['authors']['value'] == [
            {'fullname': 'Min Zhang', 'username': ''}
        ]
        assert openreview_client.get_note(kept.id).content['authors']['value'] == [
            {'fullname': 'Min Zhang', 'username': '~Min_Zhang1'}
        ]

        ## the other Min Zhang can still claim the publication the first one unlinked: a removal
        ## binds the profile that made it. The publication already linked to the first one is
        ## left alone.
        result = openreview.profile.acl_anthology.post_publications(
            openreview_client, publications, 'min-zhang', profile_id='~Min_Zhang2')
        assert result['created'] == 0
        assert result['claimed'] == 1
        assert result['skipped'] == 1

        assert openreview_client.get_note(unlinked.id).content['authors']['value'] == [
            {'fullname': 'Min Zhang', 'username': '~Min_Zhang2'}
        ]
        assert openreview_client.get_note(kept.id).content['authors']['value'] == [
            {'fullname': 'Min Zhang', 'username': '~Min_Zhang1'}
        ]

        ## and their own removal is respected for them in turn
        second_zhang_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Author_Removal',
            signatures = ['~Min_Zhang2'],
            note = openreview.api.Note(
                id = unlinked.id
            ),
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '' },
                'author_name': { 'value': 'Min Zhang' },
            }
        )

        result = openreview.profile.acl_anthology.post_publications(
            openreview_client, publications, 'min-zhang', profile_id='~Min_Zhang2')
        assert result['claimed'] == 0
        assert openreview_client.get_note(unlinked.id).content['authors']['value'] == [
            {'fullname': 'Min Zhang', 'username': ''}
        ]


    def test_remove_alternate_name(self, openreview_client, support_client, helpers):

        john_client = helpers.create_user('john@profile.org', 'John', 'Last', alternates=[], institution='google.com')

        profile = john_client.get_profile(john_client.profile.id)

        profile.content['homepage'] = 'https://john.google.com'
        profile.content['names'].append({
            'first': 'John',
            'middle': 'Alternate',
            'last': 'Last'
            })
        profile.content['relations'].append({
            'relation': 'Advisor',
            'name': 'SomeFirstName User',
            'username': '~SomeFirstName_User1',
            'start': 2015,
            'end': None
        })
        john_client.post_profile(profile)


        profile = john_client.get_profile(email_or_id='~John_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~John_Alternate_Last1'
        assert profile.content['relations'][0]['username'] == '~SomeFirstName_User1'
        
        assert openreview_client.get_group('~John_Last1').members == ['john@profile.org']
        assert openreview_client.get_group('john@profile.org').members == ['~John_Last1', '~John_Alternate_Last1']
        assert openreview_client.get_group('~John_Alternate_Last1').members == ['john@profile.org']

        assert openreview_client.get_invitation('openreview.net/Support/-/Profile_Name_Removal').humanVerificationRequired == openreview.tools.DEFAULT_HUMAN_VERIFICATION

        ## Try to remove the unexisting name and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Profile not found for ~John_Lasst1'):
            request_note = john_client.post_note_edit(
                invitation='openreview.net/Support/-/Profile_Name_Removal',
                signatures=['~John_Last1'],
                note = openreview.api.Note(
                    content={
                        'name': { 'value': 'John Last' },
                        'usernames': { 'value': ['~John_Lasst1'] },
                        'comment': { 'value': 'typo in my name' }
                    }
                )
            )

        ## Try to remove the name that is marked as preferred and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Can not remove preferred name'):
            request_note = john_client.post_note_edit(
                invitation='openreview.net/Support/-/Profile_Name_Removal',
                signatures=['~John_Last1'],
                note = openreview.api.Note(
                    content={
                        'name': { 'value': 'John Last' },
                        'usernames': { 'value': ['~John_Last1'] },
                        'comment': { 'value': 'typo in my name' }
                    }
                )
            )

        ## Try to remove the name that doesn't match with the username and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Name does not match with username'):
            request_note = john_client.post_note_edit(
                invitation='openreview.net/Support/-/Profile_Name_Removal',
                signatures=['~John_Last1'],
                note = openreview.api.Note(
                    content={
                        'name': { 'value': 'Melisa Bok' },
                        'usernames': { 'value': ['~John_Alternate_Last1'] },
                        'comment': { 'value': 'typo in my name' }
                    }
                )
            )

        ## Try to remove a name from another user's profile and get an error
        intruder_client = helpers.create_user('intruder@profile.org', 'Ivan', 'Intruder', alternates=[], institution='google.com')
        with pytest.raises(openreview.OpenReviewException, match=r'You can only remove names from your own profile, ~John_Alternate_Last1 does not belong to ~Ivan_Intruder1'):
            request_note = intruder_client.post_note_edit(
                invitation='openreview.net/Support/-/Profile_Name_Removal',
                signatures=['~Ivan_Intruder1'],
                note = openreview.api.Note(
                    content={
                        'name': { 'value': 'John Alternate Last' },
                        'usernames': { 'value': ['~John_Alternate_Last1'] },
                        'comment': { 'value': 'not my name' }
                    }
                )
            )
                    
        ## Archive Direct_Upload gets the default human verification rate limit
        direct_upload_invitation = john_client.get_invitation('openreview.net/Archive/-/Direct_Upload')
        assert direct_upload_invitation.humanVerificationRequired == { 'limit': 15, 'windowMs': 3600000 }

        assert direct_upload_invitation.expdate is None
        assert openreview_client.get_group('openreview.net/Archive').content['direct_upload_enabled']['value'] == True

        ## Add publications
        edit = john_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~John_Alternate_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['John Alternate Last', 'Test Client'] },
                    'authorids': { 'value': ['~John_Alternate_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' },
                    'html': { 'value': 'https://arxiv.org/abs/test' }
                },
                license = 'CC BY-SA 4.0'
        ))
        note_number = edit['note']['number']

        ## Enable comment invitation
        openreview_client.post_invitation_edit(
            invitations='openreview.net/Archive/-/Comment',
            signatures=['openreview.net/Archive'],
            content={
                'noteNumber': { 'value': 1 },
                'noteId': { 'value': edit['note']['id'] }
            }
        )

        comment_invitation = openreview_client.get_invitation('openreview.net/Archive/Submission1/-/Comment')
        assert comment_invitation.invitees == ['~']
        assert comment_invitation.humanVerificationRequired == openreview.tools.DEFAULT_HUMAN_VERIFICATION


        edit = john_client.post_note_edit(
            invitation='openreview.net/Archive/Submission1/-/Comment',
            signatures=['~John_Alternate_Last1'],
            note = openreview.api.Note(
                replyto = edit['note']['id'],
                content = {
                    'comment': { 'value': 'more details about our submission' },
                }   
            )                         
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[OpenReview Archive] John Alternate Last commented on your submission. Paper Title: "Paper title 1"')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''John Alternate Last commented on your submission.\n    \nPaper number: {note_number}\n\nPaper title: Paper title 1\n\nComment: more details about our submission\n\nTo view the comment, click here: https://openreview.net/forum?id={edit['note']['forum']}&noteId={edit['note']['id']}'''        

        ## Add a subscribe tag
        dblp_notes = openreview_client.get_notes(invitation='openreview.net/Public_Article/DBLP.org/-/Record', sort='number:asc')
        assert len(dblp_notes) == 3

        john_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~John_Alternate_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['John Alternate Last', 'Test Client', 'Another Author'] },
                    'authorids': { 'value': ['~John_Alternate_Last1', 'test@mail.com', 'another@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        )) 

        ## Create committee groups
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group  = openreview.api.Group(
                id='ICLRR.cc',
                readers=['everyone'],
                writers=['ICLRR.cc'],
                signatories=[],
                members=[],
                signatures=['~Super_User1']
            )
        )

        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group  = openreview.api.Group(
                id='ICLRR.cc/Reviewers',
                readers=['everyone'],
                writers=['ICLRR.cc'],
                signatories=[],
                members=['~John_Alternate_Last1'],
                signatures=['~Super_User1'],
                anonids=True
            )
        )        

        anon_groups = openreview_client.get_groups(prefix='ICLRR.cc/Reviewer_')
        assert len(anon_groups) == 1
        assert '~John_Alternate_Last1' in anon_groups[0].members
        first_anon_group_id = anon_groups[0].id                

        publications = john_client.get_notes(content={ 'authorids': '~John_Last1'})
        assert len(publications) == 2



        request_note = john_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~John_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'John Alternate Last' },
                    'usernames': { 'value': ['~John_Alternate_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )        

        helpers.await_queue_edit(openreview_client, edit_id=request_note['id'])

        messages = openreview_client.get_messages(to='john@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi John Last,

We have received your request to remove the name "John Alternate Last" from your profile: https://openreview.net/profile?id=~John_Last1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        note = john_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        publications = john_client.get_notes(content={ 'authorids': '~John_Last1'})
        assert len(publications) == 2
        assert '~John_Last1' in publications[0].writers
        assert '~John_Last1' in publications[0].signatures
        assert ['John Last', 'Test Client', 'Another Author'] == publications[0].content['authors']['value']
        assert ['~John_Last1', 'test@mail.com', 'another@mail.com'] == publications[0].content['authorids']['value']
        assert '~John_Last1' in publications[1].writers
        assert '~John_Last1' in publications[1].signatures
        publication_edits = openreview_client.get_note_edits(note_id=publications[0].id)
        assert publication_edits[0].readers == [publications[0].domain]
        assert publication_edits[0].content['origin']['value'] == 'remove name process function'

        group = openreview_client.get_group('ICLRR.cc/Reviewers')
        assert '~John_Alternate_Last1' not in group.members
        assert '~John_Last1' in group.members

        anon_groups = openreview_client.get_groups(prefix='ICLRR.cc/Reviewer_')
        assert len(anon_groups) == 1
        assert '~John_Alternate_Last1' not in anon_groups[0].members
        assert '~John_Last1' in anon_groups[0].members
        assert anon_groups[0].id == first_anon_group_id

        profile = john_client.get_profile(email_or_id='~John_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert profile.content['names'][0]['username'] == '~John_Last1'

        found_profiles = openreview_client.search_profiles(fullname='John Last', use_ES=True)
        assert len(found_profiles) == 1
        assert len(found_profiles[0].content['names']) == 1
        assert 'username' in found_profiles[0].content['names'][0]
        assert found_profiles[0].content['names'][0]['username'] == '~John_Last1'        

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~John_Alternate_Last1'):
            openreview_client.get_group('~John_Alternate_Last1')

        assert openreview_client.get_group('~John_Last1').members == ['john@profile.org']
        assert openreview_client.get_group('john@profile.org').members == ['~John_Last1']

        messages = openreview_client.get_messages(to='john@profile.org', subject='Profile name removal request has been accepted')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi John Last,

We have received your request to remove the name "John Alternate Last" from your profile: https://openreview.net/profile?id=~John_Last1.

The name has been removed from your profile. Please check that the information listed in your profile is correct.

Thanks,

The OpenReview Team.
'''


        ##Make another profile with the same name:
        john_two_client = helpers.create_user('john2@profile.org', 'John', 'Last', alternates=[], institution='google.com')

        profile = john_two_client.get_profile(john_two_client.profile.id)

        profile.content['homepage'] = 'https://john.google.com'
        profile.content['names'].append({
            'first': 'John',
            'middle': 'Alternate',
            'last': 'Last'
            })
        profile.content['relations'].append({
            'relation': 'Advisor',
            'name': 'SomeFirstName User',
            'username': '~SomeFirstName_User1',
            'start': 2015,
            'end': None
        })
        john_two_client.post_profile(profile)



        #Try to automatically remove a name with different spacing/capitalization
        profile=john_two_client.get_profile(john_two_client.profile.id)
        profile.content['names'].append(
            {'fullname':'johnlast'}
            )
        john_two_client.post_profile(profile)


        ## add a publication
        john_two_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~johnlast1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['John Last'] },
                    'authorids': { 'value': ['~johnlast1'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        )) 
        profile=john_two_client.get_profile('~John_Last2')

        request_note = john_two_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~John_Last2'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'johnlast' },
                    'usernames': { 'value': ['~johnlast1'] },
                    'comment': { 'value': 'add space' }
                }
            )
        )        
        helpers.await_queue_edit(openreview_client, edit_id=request_note['id'])

        time.sleep(5)

        note = john_two_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        #Try to automatically automatically remove a reversed name 
        profile = john_two_client.get_profile('~John_Last2')
        profile.content['names'].append(
            {'first':'Last',
             'last': 'John'}
            )
        john_two_client.post_profile(profile)

        ## add a publication
        john_two_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Last_John1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Last John'] },
                    'authorids': { 'value': ['~Last_John1'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        )) 
        profile=john_two_client.get_profile('~John_Last2')

        request_note = john_two_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~John_Last2'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Last John' },
                    'usernames': { 'value': ['~Last_John1'] },
                    'comment': { 'value': 'add space' }
                }
            )
        )        
        helpers.await_queue_edit(openreview_client, edit_id=request_note['id'])

        note = john_two_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'


    def test_remove_name_with_dblp_publication(self, openreview_client, support_client, test_client, helpers):

        edith_client = helpers.create_user('edith@profile.org', 'Edith', 'Last', alternates=[], institution='google.com')

        profile = edith_client.get_profile(edith_client.profile.id)
        profile.content['names'].append({
            'first': 'Edith',
            'middle': 'Alternate',
            'last': 'Last'
        })
        edith_client.post_profile(profile)

        profile = edith_client.get_profile(email_or_id='~Edith_Last1')
        assert len(profile.content['names']) == 2
        assert profile.content['names'][1]['username'] == '~Edith_Alternate_Last1'

        ## Import a DBLP publication where Edith's alternate name appears in the authors array
        test_client_v2 = openreview.api.OpenReviewClient(username='test@mail.com', password=helpers.strong_password)

        xml = '''<inproceedings key="conf/test/EdithRemoveName2025" mdate="2025-04-15">
<author>Edith Alternate Last</author>
<author>Test Coauthor</author>
<title>A Paper About Removing Names From DBLP.</title>
<pages>1-10</pages>
<year>2025</year>
<booktitle>TestConf</booktitle>
<url>db/conf/test/test2025.html#EdithRemoveName2025</url>
</inproceedings>
'''

        edit = test_client_v2.post_note_edit(
            invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
            signatures = ['~SomeFirstName_User1'],
            content = {
                'xml': { 'value': xml }
            },
            note = openreview.api.Note(
                external_id = 'dblp:conf/test/EdithRemoveName2025',
                content={
                    'title': {
                        'value': 'A Paper About Removing Names From DBLP',
                    },
                    'authors': {
                        'value': [
                            {'fullname': 'Edith Alternate Last', 'username': ''},
                            {'fullname': 'Test Coauthor', 'username': ''},
                        ],
                    },
                    'venue': {
                        'value': 'TestConf',
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'], process_index=1)

        dblp_note_id = edit['note']['id']

        ## Edith claims authorship of the DBLP record using her alternate name
        edit = edith_client.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Edith_Alternate_Last1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '~Edith_Alternate_Last1' },
                'author_name': { 'value': 'Edith Alternate Last' },
            },
            note = openreview.api.Note(
                id = dblp_note_id
            )
        )

        note = edith_client.get_note(dblp_note_id)
        assert note.content['authors']['value'][0] == {'fullname': 'Edith Alternate Last', 'username': '~Edith_Alternate_Last1'}
        assert 'authorids' not in note.content

        ## Request to remove the alternate name
        request_note = edith_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Edith_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Edith Alternate Last' },
                    'usernames': { 'value': ['~Edith_Alternate_Last1'] },
                    'comment': { 'value': 'no longer use this name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=request_note['id'])

        ## Accept the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=decision_note['id'])

        edith_client = openreview.api.OpenReviewClient(username='edith@profile.org', password=helpers.strong_password)
        note = edith_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        profile = edith_client.get_profile(email_or_id='~Edith_Last1')
        assert len(profile.content['names']) == 1
        assert profile.content['names'][0]['username'] == '~Edith_Last1'

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Edith_Alternate_Last1'):
            openreview_client.get_group('~Edith_Alternate_Last1')

        ## The alternate username embedded in the DBLP authors array should be replaced
        ## with the preferred name and id of the profile.
        note = edith_client.get_note(dblp_note_id)
        assert note.content['authors']['value'][0] == {'fullname': 'Edith Last', 'username': '~Edith_Last1'}
        assert note.content['authors']['value'][1] == {'fullname': 'Test Coauthor', 'username': ''}
        assert 'authorids' not in note.content


    def test_remove_name_and_rename_profile_id(self, support_client, openreview_client, helpers):

        ana_client = helpers.create_user('ana@profile.org', 'Ana', 'Last', alternates=[], institution='google.com')

        support_client.post_tag(
            openreview.api.Tag(
                invitation='openreview.net/Support/-/Profile_Moderation_Label',
                signature='openreview.net/Support',
                profile='~Ana_Last1',
                label='test label',
            )
        )

        tags = openreview_client.get_tags(invitation='openreview.net/Support/-/Profile_Moderation_Label', profile='~Ana_Last1')
        assert len(tags) == 1

        ana_assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Passport' } },
            profile={
                'id': '~Ana_Last1',
                'content': {
                    'names': { 'value': { 'add': [{ 'fullname': 'Ana Last' }] } }
                }
            }
        )
    
        profile = ana_client.get_profile(ana_client.profile.id)

        profile.content['homepage'] = 'https://ana.google.com'
        profile.content['names'].append({
            'first': 'Ana',
            'middle': 'Alternate',
            'last': 'Last',
            'preferred': True
            })
        ana_client.post_profile(profile)
        profile = ana_client.get_profile(email_or_id='~Ana_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Ana_Alternate_Last1'
        assert profile.content['names'][1]['preferred'] == True
        assert profile.content['names'][0]['preferred'] == False

        assert openreview_client.get_group('~Ana_Last1').members == ['ana@profile.org']
        assert openreview_client.get_group('ana@profile.org').members == ['~Ana_Last1', '~Ana_Alternate_Last1']
        assert openreview_client.get_group('~Ana_Alternate_Last1').members == ['ana@profile.org']        

        ## Try to remove the name that is marked as preferred an get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Can not remove preferred name'):
            request_note = ana_client.post_note_edit(
                invitation='openreview.net/Support/-/Profile_Name_Removal',
                signatures=['~Ana_Alternate_Last1'],
                note = openreview.api.Note(
                    content={
                        'name': { 'value': 'Ana Alternate Last' },
                        'usernames': { 'value': ['~Ana_Alternate_Last1'] },
                        'comment': { 'value': 'typo in my name' }
                    }
                )
            )                    


        ## Add publications
        ana_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Ana_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['Ana Last', 'Test Client'] },
                    'authorids': { 'value': ['~Ana_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))        

        ana_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Ana_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Ana Last', 'Test Client'] },
                    'authorids': { 'value': ['~Ana_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))        

        publications = openreview_client.get_notes(content={ 'authorids': '~Ana_Alternate_Last1'})
        assert len(publications) == 2

        request_note = ana_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Ana_Alternate_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Ana Last' },
                    'usernames': { 'value': ['~Ana_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])

        messages = openreview_client.get_messages(to='ana@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Ana Alternate Last,

We have received your request to remove the name "Ana Last" from your profile: https://openreview.net/profile?id=~Ana_Alternate_Last1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        ana_client = openreview.api.OpenReviewClient(username='ana@profile.org', password=helpers.strong_password)
        note = ana_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        tags = openreview_client.get_tags(invitation='openreview.net/Support/-/Profile_Moderation_Label', profile='~Ana_Alternate_Last1')
        assert len(tags) == 1        

        publications = openreview_client.get_notes(content={ 'authorids': '~Ana_Alternate_Last1'})
        assert len(publications) == 2
        assert '~Ana_Alternate_Last1' in publications[0].writers
        assert '~Ana_Alternate_Last1' in publications[0].signatures
        assert '~Ana_Alternate_Last1' in publications[1].writers
        assert '~Ana_Alternate_Last1' in publications[1].signatures


        profile = ana_client.get_profile(email_or_id='~Ana_Alternate_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert profile.content['names'][0]['username'] == '~Ana_Alternate_Last1'

        found_profiles = openreview_client.search_profiles(fullname='Ana Last', use_ES=True)
        assert len(found_profiles) == 1
        assert len(found_profiles[0].content['names']) == 1
        assert 'username' in found_profiles[0].content['names'][0]
        assert found_profiles[0].content['names'][0]['username'] == '~Ana_Alternate_Last1'        

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Ana_Last1'):
            openreview_client.get_group('~Ana_Last1')

        assert openreview_client.get_group('ana@profile.org').members == ['~Ana_Alternate_Last1']
        assert openreview_client.get_group('~Ana_Alternate_Last1').members == ['ana@profile.org']              

        messages = openreview_client.get_messages(to='ana@profile.org', subject='Profile name removal request has been accepted')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Ana Alternate Last,

We have received your request to remove the name "Ana Last" from your profile: https://openreview.net/profile?id=~Ana_Alternate_Last1.

The name has been removed from your profile. Please check that the information listed in your profile is correct.

Thanks,

The OpenReview Team.
'''

        support_client.post_profile_assertion(
            id=ana_assertion['id'],
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            ddate=openreview.tools.datetime_millis(datetime.datetime.now()),
            content={ 'source': { 'value': 'Passport' } },
            profile={ 'id': '~Ana_Alternate_Last1' }
        )

        assertions = support_client.get_profile_assertions(profile_id='~Ana_Alternate_Last1', invitation='openreview.net/Support/-/Identity_Verification', trash=True)
        assert len(assertions) == 1
        assert assertions[0].id == ana_assertion['id']
        assert assertions[0].ddate

    def test_request_remove_name_and_decline(self, openreview_client, support_client, helpers):

        peter_client = helpers.create_user('peter@profile.org', 'Peter', 'Last', alternates=[], institution='google.com')

        profile = peter_client.get_profile(peter_client.profile.id)

        profile.content['homepage'] = 'https://peter.google.com'
        profile.content['names'].append({
            'first': 'Peter',
            'middle': 'Alternate',
            'last': 'Last'
            })
        peter_client.post_profile(profile)
        profile = peter_client.get_profile(email_or_id='~Peter_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Peter_Alternate_Last1'
        assert profile.content['names'][1]['preferred'] == False
        assert profile.content['names'][0]['preferred'] == True

        peter_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Peter_Alternate_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['Peter Alternate Last', 'Test Client'] },
                    'authorids': { 'value': ['~Peter_Alternate_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))                      

        request_note = peter_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Peter_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Peter Alternate Last' },
                    'usernames': { 'value': ['~Peter_Alternate_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])        

        messages = openreview_client.get_messages(to='peter@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Peter Last,

We have received your request to remove the name "Peter Alternate Last" from your profile: https://openreview.net/profile?id=~Peter_Last1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Decline the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Rejected' },
                    'support_comment': { 'value': 'Name the is left is not descriptive' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        note = peter_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Rejected'

        messages = openreview_client.get_messages(to='peter@profile.org', subject='Profile name removal request has been rejected')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Peter Last,

We have received your request to remove the name "Peter Alternate Last" from your profile: https://openreview.net/profile?id=~Peter_Last1.

We can not remove the name from the profile for the following reason:

Name the is left is not descriptive

Regards,

The OpenReview Team.
'''

    def test_remove_name_from_merged_profile(self, openreview_client, support_client, helpers):

        ella_client = helpers.create_user('ella@profile.org', 'Ella', 'Last', alternates=[], institution='google.com')

        profile = ella_client.get_profile(ella_client.profile.id)

        profile.content['homepage'] = 'https://ella.google.com'
        profile.content['names'].append({
            'first': 'Ella',
            'middle': 'Alternate',
            'last': 'Last'
            })
        ella_client.post_profile(profile)
        profile = ella_client.get_profile(email_or_id='~Ella_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Ella_Alternate_Last1'

        assert openreview_client.get_group('~Ella_Last1').members == ['ella@profile.org']
        assert openreview_client.get_group('ella@profile.org').members == ['~Ella_Last1', '~Ella_Alternate_Last1']
        assert openreview_client.get_group('~Ella_Alternate_Last1').members == ['ella@profile.org']        

        ## Add publications
        ella_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Ella_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Ella Last', 'Test Client'] },
                    'authorids': { 'value': ['~Ella_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))         

        publications = openreview_client.get_notes(content={ 'authorids': '~Ella_Last1'})
        assert len(publications) == 1


        ella_client_2 = helpers.create_user('ella_two@profile.org', 'Ela', 'Last', alternates=[], institution='deepmind.com')

        profile = ella_client_2.get_profile(ella_client_2.profile.id)
        assert '~Ela_Last1' == profile.id

        assert openreview_client.get_group('~Ela_Last1').members == ['ella_two@profile.org']
        assert openreview_client.get_group('ella_two@profile.org').members == ['~Ela_Last1']

        ella_client_2.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Ela_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Ela Last', 'Test Client'] },
                    'authorids': { 'value': ['~Ela_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))

        publications = openreview_client.get_notes(content={ 'authorids': '~Ela_Last1'})
        assert len(publications) == 1


        support_client.merge_profiles('~Ella_Last1', '~Ela_Last1')
        profile = ella_client.get_profile(ella_client.profile.id)
        assert len(profile.content['names']) == 3
        profile.content['names'][0]['username'] == '~Ella_Last1'
        profile.content['names'][0]['preferred'] == True
        profile.content['names'][1]['username'] == '~Ella_Alternate_Last1'
        profile.content['names'][2]['username'] == '~Ela_Last1'

        found_profiles = openreview_client.search_profiles(fullname='Ella Last', use_ES=True)
        assert len(found_profiles) == 1
        assert len(found_profiles[0].content['names']) == 3

        assert openreview_client.get_group('~Ella_Last1').members == ['ella@profile.org', 'ella_two@profile.org']
        assert openreview_client.get_group('~Ela_Last1').members == ['ella_two@profile.org']
        assert openreview_client.get_group('ella@profile.org').members == ['~Ella_Last1', '~Ella_Alternate_Last1']
        assert openreview_client.get_group('ella_two@profile.org').members == ['~Ela_Last1', '~Ella_Last1']
        assert openreview_client.get_group('~Ella_Alternate_Last1').members == ['ella@profile.org']             
 
        request_note = ella_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Ella_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Ela Last' },
                    'usernames': { 'value': ['~Ela_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])        

        messages = openreview_client.get_messages(to='ella@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Ella Last,

We have received your request to remove the name "Ela Last" from your profile: https://openreview.net/profile?id=~Ella_Last1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        note = ella_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        publications = openreview_client.get_notes(content={ 'authorids': '~Ella_Last1'})
        assert len(publications) == 2
        assert '~Ella_Last1' in publications[0].writers
        assert '~Ella_Last1' in publications[0].signatures
        assert '~Ella_Last1' in publications[1].writers
        assert '~Ella_Last1' in publications[1].signatures


        profile = ella_client.get_profile(email_or_id='~Ella_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][0]
        assert profile.content['names'][0]['username'] == '~Ella_Last1'
        assert profile.content['names'][1]['username'] == '~Ella_Alternate_Last1'

        found_profiles = openreview_client.search_profiles(fullname='Ella Alternate', use_ES=True)
        assert len(found_profiles) == 1
        assert len(found_profiles[0].content['names']) == 2        

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Ela_Last1'):
            openreview_client.get_group('~Ela_Last1')

        assert openreview_client.get_group('~Ella_Last1').members == ['ella@profile.org', 'ella_two@profile.org']
        assert openreview_client.get_group('ella@profile.org').members == ['~Ella_Last1', '~Ella_Alternate_Last1']
        assert openreview_client.get_group('ella_two@profile.org').members == ['~Ella_Last1']
        assert openreview_client.get_group('~Ella_Alternate_Last1').members == ['ella@profile.org']            

        messages = openreview_client.get_messages(to='ella@profile.org', subject='Profile name removal request has been accepted')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Ella Last,

We have received your request to remove the name "Ela Last" from your profile: https://openreview.net/profile?id=~Ella_Last1.

The name has been removed from your profile. Please check that the information listed in your profile is correct.

Thanks,

The OpenReview Team.
'''

    def test_remove_duplicated_name(self, openreview_client, support_client, helpers):

        javier_client = helpers.create_user('javier@profile.org', 'Javier', 'Last', alternates=[], institution='google.com')

        profile = javier_client.get_profile(javier_client.profile.id)

        profile.content['homepage'] = 'https://javier.google.com'
        profile.content['names'].append({
            'first': 'Javier',
            'middle': 'Alternate',
            'last': 'Last',
            'preferred': True
            })
        javier_client.post_profile(profile)
        profile = javier_client.get_profile(email_or_id='~Javier_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Javier_Alternate_Last1'
        assert profile.content['names'][1]['preferred'] == True

        ## Add publications
        javier_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Javier_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Javier Last', 'Test Client'] },
                    'authorids': { 'value': ['~Javier_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))      

        publications = openreview_client.get_notes(content={ 'authorids': '~Javier_Last1'})
        assert len(publications) == 1

        javier_client_2 = helpers.create_user('javier_two@profile.org', 'Javier', 'Last', alternates=[], institution='deepmind.com')
        profile = javier_client_2.get_profile(javier_client_2.profile.id)
        assert '~Javier_Last2' == profile.id

        javier_client_2.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Javier_Last2'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Javier Last', 'Test Client'] },
                    'authorids': { 'value': ['~Javier_Last2', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))        

        publications = openreview_client.get_notes(content={ 'authorids': '~Javier_Last2'})
        assert len(publications) == 1


        support_client.merge_profiles('~Javier_Last1', '~Javier_Last2')
        profile = javier_client.get_profile(javier_client.profile.id)
        assert len(profile.content['names']) == 3
        profile.content['names'][0]['username'] == '~Javier_Last1'
        profile.content['names'][1]['username'] == '~Javier_Alternate_Last1'
        profile.content['names'][1]['preferred'] == True
        profile.content['names'][2]['username'] == '~Javier_Last2'
    
        request_note = javier_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Javier_Alternate_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Javier Last' },
                    'usernames': { 'value': ['~Javier_Last1', '~Javier_Last2'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])        

        messages = openreview_client.get_messages(to='javier@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Javier Alternate Last,

We have received your request to remove the name "Javier Last" from your profile: https://openreview.net/profile?id=~Javier_Alternate_Last1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        javier_client = openreview.api.OpenReviewClient(username='javier@profile.org', password=helpers.strong_password)
        note = javier_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        publications = openreview_client.get_notes(content={ 'authorids': '~Javier_Alternate_Last1'})
        assert len(publications) == 2
        assert '~Javier_Alternate_Last1' in publications[0].writers
        assert '~Javier_Alternate_Last1' in publications[0].signatures
        assert '~Javier_Alternate_Last1' in publications[1].writers
        assert '~Javier_Alternate_Last1' in publications[1].signatures


        profile = javier_client.get_profile(email_or_id='~Javier_Alternate_Last1')
        assert len(profile.content['names']) == 1
        assert profile.content['names'][0]['username'] == '~Javier_Alternate_Last1'

        found_profiles = openreview_client.search_profiles(fullname='Javier Alternate', use_ES=True)
        assert len(found_profiles) == 1
        assert len(found_profiles[0].content['names']) == 1
        assert found_profiles[0].content['names'][0]['username'] == '~Javier_Alternate_Last1'       

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Javier_Last1'):
            openreview_client.get_group('~Javier_Last1')

        messages = openreview_client.get_messages(to='javier@profile.org', subject='Profile name removal request has been accepted')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Javier Alternate Last,

We have received your request to remove the name "Javier Last" from your profile: https://openreview.net/profile?id=~Javier_Alternate_Last1.

The name has been removed from your profile. Please check that the information listed in your profile is correct.

Thanks,

The OpenReview Team.
'''

    def test_rename_publications_from_api2(self, test_client, helpers, openreview_client, support_client):

        journal=Journal(openreview_client, 'CABJ', '1234', contact_info='cabj@mail.org', full_name='Transactions on Machine Learning Research', short_name='CABJ', submission_name='Submission')
        journal.setup(support_role='test@mail.com', editors=[])

        venue = Venue(openreview_client, 'ACMM.org/2023/Conference', 'openreview.net/Support')        
        venue.submission_stage = openreview.stages.SubmissionStage(double_blind=True, due_date=datetime.datetime.now() + datetime.timedelta(minutes = 30))
        venue.review_stage = openreview.stages.ReviewStage()
        venue.comment_stage = openreview.stages.CommentStage(enable_chat=True)
        venue.setup(program_chair_ids=['venue_pc@mail.com'])
        venue.create_submission_stage()
        venue.registration_stages.append(openreview.stages.RegistrationStage(committee_id = venue.get_reviewers_id(),
            name = 'Registration',
            start_date = None,
            due_date = None,
            instructions = 'TODO: instructions',
            title = 'ACMM 2023 Conference - Reviewer registration'))
        venue.create_registration_stages()        
        
        paul_client = helpers.create_user('paul@profile.org', 'Paul', 'Last', alternates=[], institution='google.com')
        profile = paul_client.get_profile(paul_client.profile.id)

        profile.content['homepage'] = 'https://paul.google.com'
        profile.content['names'].append({
            'first': 'Paul',
            'middle': 'Alternate',
            'last': 'Last'
            })
        paul_client.post_profile(profile)
        profile = paul_client.get_profile(email_or_id='~Paul_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Paul_Alternate_Last1'

        assert openreview_client.get_group('~Paul_Last1').members == ['paul@profile.org']
        assert openreview_client.get_group('paul@profile.org').members == ['~Paul_Last1', '~Paul_Alternate_Last1']
        assert openreview_client.get_group('~Paul_Alternate_Last1').members == ['paul@profile.org']

        ## post vouch tag
        ## A profile can only be vouched for while it is under moderation or after the
        ## moderation team has rejected it, so reject Paul's profile first. The vouch below
        ## reactivates it.
        support_client.moderate_profile('~Paul_Last1', 'reject', 'Please ask an OpenReview user to vouch for you.', labels=['Request supervisor or coauthor to vouch'])
        assert openreview_client.get_profile('~Paul_Last1').state == 'Rejected'

        ## The voucher must be an active institutional user with a confirmed institutional email
        rename_voucher_client = helpers.create_user('renamevoucher@umass.edu', 'Renamevoucher', 'Voucher', institution='umass.edu')
        assert openreview_client.get_profile('~Renamevoucher_Voucher1').state == 'Active Institutional'

        ## The voucher must have declared a relation to the user they vouch for
        voucher_profile = rename_voucher_client.get_profile(rename_voucher_client.profile.id)
        voucher_profile.content.setdefault('relations', []).append({
            'relation': 'Colleague',
            'name': 'Paul Last',
            'username': '~Paul_Last1',
            'start': 2020,
            'end': None
        })
        rename_voucher_client.post_profile(voucher_profile)

        vouch_tag = rename_voucher_client.post_tag(
            openreview.api.Tag(
                invitation='openreview.net/Support/-/Vouch',
                signature='~Renamevoucher_Voucher1',
                profile='~Paul_Alternate_Last1',
                label='Colleague|Massachusetts Institute of Technology'
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=vouch_tag.id)

        ## Capture the vouch tag's original id and creation date so we can confirm that the
        ## profile/signature remaps triggered by the name removals below update the tag in
        ## place (same id) and preserve its original cdate end-to-end.
        original_vouch_tags = openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Paul_Alternate_Last1')
        assert len(original_vouch_tags) == 1
        vouch_tag_id = original_vouch_tags[0].id
        vouch_tag_cdate = original_vouch_tags[0].cdate

        ## The vouch reactivated Paul's profile
        assert openreview_client.get_profile('~Paul_Last1').state == 'Active'

        openreview_client.add_members_to_group('ACMM.org/2023/Conference/Reviewers', ['~Paul_Alternate_Last1'])

        ## post block status tag
        tag = support_client.post_tag(
            openreview.api.Tag(
                invitation='openreview.net/Support/-/Profile_Blocked_Status',
                signature='openreview.net/Support',
                profile='~Paul_Alternate_Last1',
                label='Impersonating Paul MacCartney',
                readers=['openreview.net/Support'],
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=tag.id)

        tags = support_client.get_tags(invitation='openreview.net/Support/-/Profile_Blocked_Status', profile='~Paul_Alternate_Last1')
        assert len(tags) == 1
        assert tags[0].readers == ['openreview.net/Support', 'ACMM.org/2023/Conference']

        ## Add Registration note
        paul_client.post_note_edit(
            invitation='ACMM.org/2023/Conference/Reviewers/-/Registration',
            signatures=['~Paul_Alternate_Last1'],
            note = openreview.api.Note(
                content={
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                }
            )
        )

        ## Add publications
        paul_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Paul_Alternate_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['Paul Alternate Last', 'Test Client'] },
                    'authorids': { 'value': ['~Paul_Alternate_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))         
        

        paul_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Paul_Alternate_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Paul Alternate Last', 'Test Client'] },
                    'authorids': { 'value': ['~Paul_Alternate_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))         

        submission_note_1 = paul_client.post_note_edit(invitation='CABJ/-/Submission',
            signatures=['~Paul_Alternate_Last1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Paul Alternate Last']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Paul_Alternate_Last1']},
                    'pdf': {'value': helpers.upload_file(paul_client, 'CABJ/-/Submission', 'pdf') },
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'}
                }
            ))
        
        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])                   

        openreview_client.add_members_to_group('CABJ/Reviewers', ['~Paul_Alternate_Last1'])

        paul_client.post_edge(openreview.api.Edge(
            invitation='CABJ/Reviewers/-/Assignment_Availability',
            signatures=['~Paul_Alternate_Last1'],
            head='CABJ/Reviewers',
            tail='~Paul_Alternate_Last1',
            label='Unavailable'
        ))

        submission_note_2 = paul_client.post_note_edit(invitation='CABJ/-/Submission',
            signatures=['~Paul_Alternate_Last1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Paul Alternate Last']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Paul_Alternate_Last1']},
                    'pdf': {'value': helpers.upload_file(paul_client, 'CABJ/-/Submission', 'pdf') },
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'}
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=submission_note_2['id'])
        note_id_2=submission_note_2['note']['id']

        submission = openreview_client.get_note(note_id_2)

        helpers.create_user('carlos@cabj.org', 'Carlos', 'Tevez')
        openreview_client.add_members_to_group('CABJ/Action_Editors', ['~Carlos_Tevez1'])
                       
        paper_assignment_edge = openreview_client.post_edge(openreview.Edge(invitation='CABJ/Action_Editors/-/Assignment',
            readers=['CABJ', 'CABJ/Editors_In_Chief', '~Carlos_Tevez1'],
            writers=['CABJ', 'CABJ/Editors_In_Chief'],
            signatures=['CABJ/Editors_In_Chief'],
            head=note_id_2,
            tail='~Carlos_Tevez1',
            weight=1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=paper_assignment_edge.id)

        carlos_client = openreview.api.OpenReviewClient(username='carlos@cabj.org', password=helpers.strong_password)

        carlos_paper2_anon_groups = carlos_client.get_groups(prefix=f'CABJ/Paper2/Action_Editor_.*', signatory='~Carlos_Tevez1')
        assert len(carlos_paper2_anon_groups) == 1
        carlos_paper2_anon_group = carlos_paper2_anon_groups[0]

        under_review_note = carlos_client.post_note_edit(invitation= 'CABJ/Paper2/-/Review_Approval',
                                    signatures=[carlos_paper2_anon_group.id],
                                    note=Note(content={
                                        'under_review': { 'value': 'Appropriate for Review' }
                                    }))

        helpers.await_queue_edit(openreview_client, edit_id=under_review_note['id'])

        acceptance_note = openreview_client.post_note_edit(invitation=journal.get_accepted_id(),
            signatures=['CABJ'],
            note=openreview.api.Note(id=submission.id,
                pdate = openreview.tools.datetime_millis(datetime.datetime.now()),
                content= {
                    '_bibtex': {
                        'value': journal.get_bibtex(submission, journal.accepted_venue_id, certifications=[])
                    }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=acceptance_note['id'])

        note = openreview_client.get_note(note_id_2)
        assert note.content['_bibtex']['value'] == '''@article{
user''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''paper,
title={Paper title 2},
author={SomeFirstName User and Paul Alternate Last},
journal={Transactions on Machine Learning Research},
year={''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''},
url={https://openreview.net/forum?id=''' + note_id_2 + '''},
note={}
}'''

        ## Invitations
        journal.invitation_builder.set_note_camera_ready_revision_invitation(submission, journal.get_due_date(weeks = journal.get_camera_ready_period_length()))
        invitation = openreview_client.get_invitation('CABJ/Paper2/-/Camera_Ready_Revision')
        assert invitation.edit['note']['content']['authorids']['value'] == ['~SomeFirstName_User1', '~Paul_Alternate_Last1']
        
        
        test_client = openreview.api.OpenReviewClient(username='test@mail.com', password=helpers.strong_password)
        submission_note_1 = test_client.post_note_edit(invitation='ACMM.org/2023/Conference/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Paul Alternate Last', 'Ana Alternate Last']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Paul_Alternate_Last1', '~Ana_Alternate_Last1']},
                    'keywords': { 'value': ['data', 'mining']},
                    'pdf': {'value': helpers.upload_file(test_client, 'ACMM.org/2023/Conference/-/Submission', 'pdf') }
                }
            ))
        
        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])

        venue.create_comment_stage()     

        ## Create committee groups
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group  = openreview.api.Group(
                id='ICLRR.cc',
                readers=['everyone'],
                writers=['ICLRR.cc'],
                signatories=[],
                members=[],
                signatures=['~Super_User1']
            )
        )

        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group  = openreview.api.Group(
                id='ICLRR.cc/Reviewers',
                readers=['everyone'],
                writers=['ICLRR.cc'],
                signatories=[],
                members=['~Paul_Alternate_Last1'],
                signatures=['~Super_User1']
            )
        ) 

        publications = openreview_client.get_notes(content={ 'authorids': '~Paul_Last1'})
        assert len(publications) == 5

        request_note = paul_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Paul_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Paul Alternate Last' },
                    'usernames': { 'value': ['~Paul_Alternate_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])        

        messages = openreview_client.get_messages(to='paul@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Paul Last,

We have received your request to remove the name "Paul Alternate Last" from your profile: https://openreview.net/profile?id=~Paul_Last1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        note = paul_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

        registration_notes = openreview_client.get_notes(invitation='ACMM.org/2023/Conference/Reviewers/-/Registration')
        assert len(registration_notes) == 1
        assert registration_notes[0].signatures == ['~Paul_Last1']        
        
        publications = openreview_client.get_notes(content={ 'authorids': '~Paul_Last1'})
        assert len(publications) == 5
        assert ['ACMM.org/2023/Conference', '~SomeFirstName_User1', '~Paul_Last1', '~Ana_Alternate_Last1'] == publications[0].writers
        assert ['ACMM.org/2023/Conference', '~SomeFirstName_User1', '~Paul_Last1', '~Ana_Alternate_Last1'] == publications[0].readers
        assert ['~SomeFirstName_User1', '~Paul_Last1', '~Ana_Alternate_Last1'] == publications[0].content['authorids']['value']
        assert ['SomeFirstName User', 'Paul Last', 'Ana Alternate Last'] == publications[0].content['authors']['value']
        assert ['~SomeFirstName_User1'] == publications[0].signatures

        note = openreview_client.get_note(note_id_2)
        assert note.content['_bibtex']['value'] == '''@article{
user''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''paper,
title={Paper title 2},
author={SomeFirstName User and Paul Last},
journal={Transactions on Machine Learning Research},
year={''' + str(datetime.datetime.fromtimestamp(note.cdate/1000).year) + '''},
url={https://openreview.net/forum?id=''' + note_id_2 + '''},
note={}
}'''         

        group = openreview_client.get_group('ICLRR.cc/Reviewers')
        assert '~Paul_Alternate_Last1' not in group.members
        assert '~Paul_Last1' in group.members

        group = openreview_client.get_group('CABJ/Paper1/Authors')
        assert '~Paul_Alternate_Last1' not in group.members
        assert '~Paul_Last1' in group.members

        invitation = openreview_client.get_invitation('CABJ/Paper2/-/Camera_Ready_Revision')
        assert invitation.edit['note']['content']['authorids']['value'] == ['~SomeFirstName_User1', '~Paul_Last1']

        openreview_client.post_note_edit(
            invitation='CABJ/Paper2/-/Camera_Ready_Revision',
            signatures=['CABJ/Paper2/Authors'],
            note=openreview.api.Note(
                content= {
                    'title': {'value': 'Paper title 2 Updated'},
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Paul Last']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Paul_Last1']},
                    'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'}                        
                }
            )
        )

        profile = paul_client.get_profile(email_or_id='~Paul_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert profile.content['names'][0]['username'] == '~Paul_Last1'

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Paul_Alternate_Last1'):
            openreview_client.get_group('~Paul_Alternate_Last1')

        assert openreview_client.get_group('~Paul_Last1').members == ['paul@profile.org']
        assert openreview_client.get_group('paul@profile.org').members == ['~Paul_Last1']

        messages = openreview_client.get_messages(to='paul@profile.org', subject='Profile name removal request has been accepted')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Paul Last,

We have received your request to remove the name "Paul Alternate Last" from your profile: https://openreview.net/profile?id=~Paul_Last1.

The name has been removed from your profile. Please check that the information listed in your profile is correct.

Thanks,

The OpenReview Team.
'''

        assert openreview_client.get_edges(invitation='CABJ/Reviewers/-/Assignment_Availability', tail='~Paul_Last1')[0].label == 'Unavailable'

        ## Case 1: the name behind tag.profile was removed, so the vouch tag profile was
        ## remapped to the vouchee's remaining profile id, in place (same id, original cdate)
        vouch_tags = openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Paul_Last1')
        assert len(vouch_tags) == 1
        assert vouch_tags[0].signature == '~Renamevoucher_Voucher1'
        assert vouch_tags[0].label == 'Colleague|Massachusetts Institute of Technology'
        assert vouch_tags[0].id == vouch_tag_id
        assert vouch_tags[0].cdate == vouch_tag_cdate

        ## Case 2: removing the name behind tag.signature must remap the vouch tag signature
        ## to the voucher's new profile id. Give the voucher a publication (so the name removal
        ## is not auto-accepted) and a second, preferred name, then remove the original one that
        ## the tag is signed with.
        rename_voucher_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Renamevoucher_Voucher1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Voucher paper' },
                    'abstract': { 'value': 'Voucher abstract' },
                    'authors': { 'value': ['Renamevoucher Voucher'] },
                    'authorids': { 'value': ['~Renamevoucher_Voucher1'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))

        voucher_profile = rename_voucher_client.get_profile('~Renamevoucher_Voucher1')
        voucher_profile.content['names'].append({
            'first': 'Renamevoucher',
            'middle': 'Alternate',
            'last': 'Voucher',
            'preferred': True
        })
        rename_voucher_client.post_profile(voucher_profile)

        voucher_profile = rename_voucher_client.get_profile('~Renamevoucher_Voucher1')
        assert len(voucher_profile.content['names']) == 2
        assert voucher_profile.content['names'][1]['username'] == '~Renamevoucher_Alternate_Voucher1'

        ## Request removal of the original name (signed with the name being kept)
        request_note = rename_voucher_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Renamevoucher_Alternate_Voucher1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Renamevoucher Voucher' },
                    'usernames': { 'value': ['~Renamevoucher_Voucher1'] },
                    'comment': { 'value': 'remove the original name' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, request_note['id'])

        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={ 'status': { 'value': 'Accepted' } }
            )
        )
        helpers.await_queue_edit(openreview_client, decision_note['id'])

        ## the original voucher name is gone and the profile id is now the alternate
        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Renamevoucher_Voucher1'):
            openreview_client.get_group('~Renamevoucher_Voucher1')

        ## the vouch tag signature was remapped to the voucher's new profile id, in place:
        ## the same tag (same id) keeps its original creation date and label
        vouch_tags = openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Paul_Last1')
        assert len(vouch_tags) == 1
        assert vouch_tags[0].signature == '~Renamevoucher_Alternate_Voucher1'
        assert vouch_tags[0].label == 'Colleague|Massachusetts Institute of Technology'
        assert vouch_tags[0].id == vouch_tag_id
        assert vouch_tags[0].cdate == vouch_tag_cdate

    def test_rename_unified_authors_submission(self, openreview_client, test_client, helpers, support_client):
        '''A profile listed as an author of a submission that uses the unified
        ``author{}`` schema should have its username (and display name) replaced in
        the authors object when one of its names is removed.'''

        ## Set up a venue whose submission uses the unified author object schema
        venue = Venue(openreview_client, 'UNAME.org/2026/Conference', 'openreview.net/Support')
        venue.submission_stage = openreview.stages.SubmissionStage(
            double_blind=False,
            unified_authors=True,
            due_date=datetime.datetime.now() + datetime.timedelta(minutes=30))
        venue.review_stage = openreview.stages.ReviewStage()
        venue.setup(program_chair_ids=['uname_pc@mail.com'])
        venue.create_submission_stage()

        submission_inv = openreview_client.get_invitation('UNAME.org/2026/Conference/-/Submission')
        assert submission_inv.edit['note']['content']['authors']['value']['param']['type'] == 'author{}'

        ## Create a profile with an alternate name
        marie_client = helpers.create_user('marie@profile.org', 'Marie', 'Last', alternates=[], institution='google.com')
        profile = marie_client.get_profile(marie_client.profile.id)
        profile.content['homepage'] = 'https://marie.google.com'
        profile.content['names'].append({
            'first': 'Marie',
            'middle': 'Alternate',
            'last': 'Last'
            })
        marie_client.post_profile(profile)
        profile = marie_client.get_profile(email_or_id='~Marie_Last1')
        assert len(profile.content['names']) == 2
        assert profile.content['names'][1]['username'] == '~Marie_Alternate_Last1'

        ## Marie submits a paper listing herself by the alternate username in the unified author object
        submission = marie_client.post_note_edit(
            invitation='UNAME.org/2026/Conference/-/Submission',
            signatures=['~Marie_Alternate_Last1'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'Unified Authors Name Removal' },
                    'abstract': { 'value': 'Testing username replacement in the unified author object.' },
                    'authors': {
                        'value': [
                            {
                                'fullname': 'SomeFirstName User',
                                'username': '~SomeFirstName_User1',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US', 'name': 'mail.com' }]
                            },
                            {
                                'fullname': 'Marie Alternate Last',
                                'username': '~Marie_Alternate_Last1',
                                'institutions': [{ 'domain': 'google.com', 'country': 'US', 'name': 'google.com' }]
                            }
                        ]
                    },
                    'keywords': { 'value': ['name', 'removal'] },
                    'pdf': { 'value': helpers.upload_file(marie_client, 'UNAME.org/2026/Conference/-/Submission', 'pdf') },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=submission['id'])
        note_id = submission['note']['id']

        note = openreview_client.get_note(note_id)
        assert note.content['authors']['value'][1]['username'] == '~Marie_Alternate_Last1'
        assert note.content['authors']['value'][1]['fullname'] == 'Marie Alternate Last'
        assert note.authorids == ['~SomeFirstName_User1', '~Marie_Alternate_Last1']

        group = openreview_client.get_group('UNAME.org/2026/Conference/Submission1/Authors')
        assert '~Marie_Alternate_Last1' in group.members

        ## A per-paper invitation that locks the authors with literal author objects
        ## (the literal analog of the ${...} author-lock reference). Its embedded
        ## username must also be rewritten when the name is removed.
        openreview_client.post_invitation_edit(
            invitations='UNAME.org/2026/Conference/-/Edit',
            readers=['UNAME.org/2026/Conference'],
            writers=['UNAME.org/2026/Conference'],
            signatures=['UNAME.org/2026/Conference'],
            replacement=False,
            invitation=openreview.api.Invitation(
                id='UNAME.org/2026/Conference/Submission1/-/Locked_Authors_Revision',
                invitees=['UNAME.org/2026/Conference'],
                readers=['everyone'],
                writers=['UNAME.org/2026/Conference'],
                signatures=['UNAME.org/2026/Conference'],
                edit={
                    'signatures': ['UNAME.org/2026/Conference/Submission1/Authors'],
                    'readers': ['UNAME.org/2026/Conference', 'UNAME.org/2026/Conference/Submission1/Authors'],
                    'writers': ['UNAME.org/2026/Conference'],
                    'note': {
                        'id': note_id,
                        'content': {
                            'authors': {
                                'value': [
                                    {
                                        'fullname': 'SomeFirstName User',
                                        'username': '~SomeFirstName_User1',
                                        'institutions': [{ 'domain': 'mail.com', 'country': 'US', 'name': 'mail.com' }]
                                    },
                                    {
                                        'fullname': 'Marie Alternate Last',
                                        'username': '~Marie_Alternate_Last1',
                                        'institutions': [{ 'domain': 'google.com', 'country': 'US', 'name': 'google.com' }]
                                    }
                                ]
                            }
                        }
                    }
                }
            ))

        locked_inv = openreview_client.get_invitation('UNAME.org/2026/Conference/Submission1/-/Locked_Authors_Revision')
        assert locked_inv.edit['note']['content']['authors']['value'][1]['username'] == '~Marie_Alternate_Last1'

        ## Request to remove the alternate name
        request_note = marie_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Marie_Last1'],
            note=openreview.api.Note(
                content={
                    'name': { 'value': 'Marie Alternate Last' },
                    'usernames': { 'value': ['~Marie_Alternate_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            ))

        helpers.await_queue_edit(openreview_client, request_note['id'])

        ## The name appears in a publication, so the request is sent for manual review
        messages = openreview_client.get_messages(to='marie@profile.org', subject='Profile name removal request has been received')
        assert len(messages) == 1

        ## Support accepts the request
        decision_note = support_client.post_note_edit(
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
        note = openreview_client.get_note(note_id)
        assert note.content['authors']['value'][1]['username'] == '~Marie_Last1'
        assert note.content['authors']['value'][1]['fullname'] == 'Marie Last'
        assert note.authorids == ['~SomeFirstName_User1', '~Marie_Last1']

        ## The per-paper Authors group membership is updated too
        group = openreview_client.get_group('UNAME.org/2026/Conference/Submission1/Authors')
        assert '~Marie_Alternate_Last1' not in group.members
        assert '~Marie_Last1' in group.members

        ## The literal author object embedded in the invitation is rewritten as well
        locked_inv = openreview_client.get_invitation('UNAME.org/2026/Conference/Submission1/-/Locked_Authors_Revision')
        assert locked_inv.edit['note']['content']['authors']['value'][1]['username'] == '~Marie_Last1'
        assert locked_inv.edit['note']['content']['authors']['value'][1]['fullname'] == 'Marie Last'
        assert locked_inv.edit['note']['content']['authors']['value'][0]['username'] == '~SomeFirstName_User1'

        ## The alternate profile group is gone
        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: ~Marie_Alternate_Last1'):
            openreview_client.get_group('~Marie_Alternate_Last1')

        profile = marie_client.get_profile(email_or_id='~Marie_Last1')
        assert len(profile.content['names']) == 1
        assert profile.content['names'][0]['username'] == '~Marie_Last1'

    def test_replace_email_unified_authors_submission(self, openreview_client, helpers, support_client):
        '''An author listed by email (no profile yet) in the unified ``author{}``
        schema should have its username (and the derived author group membership)
        replaced with the profile ID once a profile is created for that email.'''

        ## 1. Configure the Submission invitation to allow emails in the username field of the authors object
        openreview_client.post_invitation_edit(
            invitations='UNAME.org/2026/Conference/-/Edit',
            readers=['UNAME.org/2026/Conference'],
            writers=['UNAME.org/2026/Conference'],
            signatures=['UNAME.org/2026/Conference'],
            replacement=False,
            invitation=openreview.api.Invitation(
                id='UNAME.org/2026/Conference/-/Submission',
                edit={
                    'note': {
                        'content': {
                            'authors': {
                                'value': {
                                    'param': {
                                        'type': 'author{}',
                                        'properties': {
                                            'fullname': { 'param': { 'type': 'string' } },
                                            'username': {
                                                'param': {
                                                    'type': 'string',
                                                    'regex': r'^(~\S+|\S+@\S+\.\S+)$',
                                                    'mismatchError': 'must be a valid profile ID or email'
                                                }
                                            },
                                            'institutions': {
                                                'param': {
                                                    'type': 'object{}',
                                                    'properties': {
                                                        'name': { 'param': { 'type': 'string', 'optional': True } },
                                                        'domain': { 'param': { 'type': 'string' } },
                                                        'country': { 'param': { 'type': 'string', 'optional': True } },
                                                    },
                                                    'optional': True
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            ))

        submission_inv = openreview_client.get_invitation('UNAME.org/2026/Conference/-/Submission')
        username_param = submission_inv.edit['note']['content']['authors']['value']['param']['properties']['username']['param']
        assert username_param['regex'] == r'^(~\S+|\S+@\S+\.\S+)$'

        ## Marie submits a paper listing a co-author by an email that has no profile yet
        marie_client = helpers.get_user('marie@profile.org')
        submission = marie_client.post_note_edit(
            invitation='UNAME.org/2026/Conference/-/Submission',
            signatures=['~Marie_Last1'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'Unified Authors Email Replacement' },
                    'abstract': { 'value': 'Testing email replacement in the unified author object.' },
                    'authors': {
                        'value': [
                            {
                                'fullname': 'Marie Last',
                                'username': '~Marie_Last1',
                                'institutions': [{ 'domain': 'google.com', 'country': 'US', 'name': 'google.com' }]
                            },
                            {
                                'fullname': 'Sofia Author',
                                'username': 'sofia@profile.org',
                                'institutions': [{ 'domain': 'mail.com', 'country': 'US', 'name': 'mail.com' }]
                            }
                        ]
                    },
                    'keywords': { 'value': ['email', 'replacement'] },
                    'pdf': { 'value': helpers.upload_file(marie_client, 'UNAME.org/2026/Conference/-/Submission', 'pdf') },
                    'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                    'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' }
                }
            ))

        helpers.await_queue_edit(openreview_client, edit_id=submission['id'])
        note_id = submission['note']['id']
        paper_number = submission['note']['number']

        ## 2. The paper is submitted with the email in the username field of the author object
        note = openreview_client.get_note(note_id)
        assert note.content['authors']['value'][1]['username'] == 'sofia@profile.org'
        assert note.content['authors']['value'][1]['fullname'] == 'Sofia Author'
        assert note.authorids == ['~Marie_Last1', 'sofia@profile.org']

        authors_group_id = f'UNAME.org/2026/Conference/Submission{paper_number}/Authors'
        group = openreview_client.get_group(authors_group_id)
        assert 'sofia@profile.org' in group.members
        assert '~Sofia_Author1' not in group.members

        ## 3. Create a profile with that email; the API replaces the email with the profile ID
        helpers.create_user('sofia@profile.org', 'Sofia', 'Author', alternates=[], institution='mail.com')

        ## Wait for the internal process that replaces the email with the tilde id in submissions
        helpers.await_queue(openreview_client, queue_names=['internalQueueMQStatus'])

        note = openreview_client.get_note(note_id)
        assert note.content['authors']['value'][1]['username'] == '~Sofia_Author1'
        assert note.content['authors']['value'][1]['fullname'] == 'Sofia Author'
        assert note.content['authors']['value'][0]['username'] == '~Marie_Last1'
        assert note.authorids == ['~Marie_Last1', '~Sofia_Author1']

        ## The derived per-paper Authors group membership is updated too
        group = openreview_client.get_group(authors_group_id)
        assert 'sofia@profile.org' not in group.members
        assert '~Sofia_Author1' in group.members

    def test_remove_name_and_update_relations(self, openreview_client, helpers, support_client):

        juan_client = helpers.create_user('juan@profile.org', 'Juan', 'Last', alternates=[], institution='google.com')

        profile = juan_client.get_profile(juan_client.profile.id)

        profile.content['homepage'] = 'https://juan.google.com'
        profile.content['names'].append({
            'first': 'Juan',
            'middle': 'Alternate',
            'last': 'Last',
            'preferred': True
            })
        juan_client.post_profile(profile)
        profile = juan_client.get_profile(email_or_id='~Juan_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Juan_Alternate_Last1'
        assert profile.content['names'][1]['preferred'] == True

        juan_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Juan_Alternate_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['Juan Last', 'Test Client'] },
                    'authorids': { 'value': ['~Juan_Last1', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))                      

        john_client = openreview.api.OpenReviewClient(username='john@profile.org', password=helpers.strong_password)

        profile = john_client.get_profile(john_client.profile.id)

        profile.content['relations'].append({
            'relation': 'Advisor',
            'name': 'Juan Last',
            'username': '~Juan_Last1',
            'start': 2015,
            'end': None
        }) 
        john_client.post_profile(profile)

        profile = john_client.get_profile(email_or_id=profile.id)
        assert len(profile.content['relations']) == 2

        request_note = juan_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Juan_Alternate_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Juan Last' },
                    'usernames': { 'value': ['~Juan_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])         

        decision_note = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id = request_note['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, decision_note['id'])

        juan_client = openreview.api.OpenReviewClient(username='juan@profile.org', password=helpers.strong_password)
        note = juan_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted' 

        profile = juan_client.get_profile(email_or_id='~Juan_Alternate_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert profile.content['names'][0]['username'] == '~Juan_Alternate_Last1' 

        john_client = openreview.api.OpenReviewClient(username='john@profile.org', password=helpers.strong_password)
        profile = john_client.get_profile(john_client.profile.id)
        assert len(profile.content['relations']) == 2
        assert profile.content['relations'][1]['username'] == '~Juan_Alternate_Last1'                                             
        assert profile.content['relations'][1]['name'] == 'Juan Alternate Last'

        ## update profile with no changes and make sure the relations are all the same
        profile.content['history'][0] = {
            "position": "PhD Student",
            "start": 2017,
            "end": None,
            "institution": {
                "country": "US",
                "domain": "google.com",
                "name": "Google"
            }
        }
        john_client.post_profile(profile) 
        profile = john_client.get_profile(john_client.profile.id)                                      
        assert len(profile.content['relations']) == 2
        assert profile.content['relations'][1]['username'] == '~Juan_Alternate_Last1'                                             
        assert profile.content['relations'][1]['name'] == 'Juan Alternate Last'


    def test_remove_name_and_accept_automatically(self, openreview_client, helpers, support_client):

        nara_client = helpers.create_user('nara@profile.org', 'Nara', 'Last', alternates=[], institution='google.com')

        profile = nara_client.get_profile(nara_client.profile.id)

        profile.content['homepage'] = 'https://nara.google.com'
        profile.content['names'].append({
            'first': 'Nara',
            'middle': 'Alternate',
            'last': 'Last',
            'preferred': True
            })
        nara_client.post_profile(profile)
        profile = nara_client.get_profile(email_or_id='~Nara_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Nara_Alternate_Last1'
        assert profile.content['names'][1]['preferred'] == True

        request_note = nara_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Nara_Alternate_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Nara Last' },
                    'usernames': { 'value': ['~Nara_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])              

        nara_client = openreview.api.OpenReviewClient(username='nara@profile.org', password=helpers.strong_password)
        note = nara_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Accepted'

    def test_remove_name_and_do_not_accept_automatically(self, openreview_client, helpers, support_client):

        mara_client = helpers.create_user('mara@profile.org', 'Mara', 'Last', alternates=[], institution='google.com')

        profile = mara_client.get_profile(mara_client.profile.id)

        profile.content['homepage'] = 'https://mara.google.com'
        profile.content['names'].append({
            'first': 'Mara',
            'middle': 'Alternate',
            'last': 'Last',
            'preferred': True
            })
        mara_client.post_profile(profile)
        profile = mara_client.get_profile(email_or_id='~Mara_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Mara_Alternate_Last1'
        assert profile.content['names'][1]['preferred'] == True

        mara_client_v2 = openreview.api.OpenReviewClient(username='mara@profile.org', password=helpers.strong_password)
        submission_note_1 = mara_client_v2.post_note_edit(invitation='CABJ/-/Submission',
            signatures=['~Mara_Last1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Mara Last']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Mara_Last1']},
                    'pdf': {'value': helpers.upload_file(mara_client_v2, 'CABJ/-/Submission', 'pdf') },
                    'competing_interests': { 'value': 'None beyond the authors normal conflict of interests'},
                    'human_subjects_reporting': { 'value': 'Not applicable'}
                }
            ))
        
        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])        

        request_note = mara_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Name_Removal',
            signatures=['~Mara_Alternate_Last1'],
            note = openreview.api.Note(
                content={
                    'name': { 'value': 'Mara Last' },
                    'usernames': { 'value': ['~Mara_Last1'] },
                    'comment': { 'value': 'typo in my name' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, request_note['id'])               

        note = mara_client.get_note(request_note['note']['id'])
        assert note.content['status']['value'] == 'Pending'        


    def test_merge_profiles(self, openreview_client, helpers, support_client):

        rachel_client = helpers.create_user('rachel@profile.org', 'Rachel', 'Last', alternates=[], institution='google.com')
        profile = rachel_client.get_profile(rachel_client.profile.id)

        profile.content['homepage'] = 'https://rachel.google.com'
        profile.content['names'].append({
            'first': 'Rachel',
            'middle': 'Alternate',
            'last': 'Last'
            })
        rachel_client.post_profile(profile)
        profile = rachel_client.get_profile(email_or_id='~Rachel_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Rachel_Alternate_Last1'

        helpers.create_user('rachel@gmail.com', 'Rachel', 'First', alternates=[], institution='google.com')

        edit = rachel_client.post_note_edit(
            invitation = 'openreview.net/Support/-/Profile_Merge',
            signatures=['~Rachel_Last1'],
            note = openreview.api.Note(
                content={
                    'left': { 'value': '~Rachel_Last1' },
                    'right': { 'value': '~Rachel_First1' },
                    'comment': { 'value': 'please merge my profiles' }
                }
        ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='rachel@profile.org', subject='Profile merge request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Rachel Last,

We have received your request to merge the following profiles: ~Rachel_Last1, ~Rachel_First1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        edit = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Merge_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id=edit['note']['id'],
                content={
                    'status': { 'value': 'Accepted' }
                }
        ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='rachel@profile.org', subject='Profile merge request has been accepted')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Rachel Last,

We have received your request to merge the following profiles: ~Rachel_Last1, ~Rachel_First1.

The profiles have been merged. Please check that the information listed in your profile is correct.

Thanks,

The OpenReview Team.
'''

    def test_merge_profiles_validation(self, openreview_client, helpers, support_client):

        marina_client = helpers.create_user('marina@profile.org', 'Marina', 'Last', alternates=[], institution='google.com')
        helpers.create_user('marina@gmail.com', 'Marina', 'Last', alternates=[], institution='google.com')

        invitation = openreview_client.get_invitation('openreview.net/Support/-/Profile_Merge')
        assert invitation.invitees == ['~']
        assert invitation.humanVerificationRequired == openreview.tools.DEFAULT_HUMAN_VERIFICATION

        guest_client = openreview.api.OpenReviewClient()
        with pytest.raises(openreview.OpenReviewException, match=r'NotInviteeError'):
            guest_client.post_note_edit(
                invitation = 'openreview.net/Support/-/Profile_Merge',
                signatures=['(guest)'],
                note = openreview.api.Note(
                    content={
                        'email': { 'value': 'marina@hotmail.com' },
                        'left': { 'value': 'marina@profile.org' },
                        'right': { 'value': 'marina@gmail.com' },
                        'comment': { 'value': 'please merge my profiles' }
                    }
            ))

        with pytest.raises(openreview.OpenReviewException, match=r'Profile not found for ~Marina_Unknown1'):
            marina_client.post_note_edit(
                invitation = 'openreview.net/Support/-/Profile_Merge',
                signatures=['~Marina_Last1'],
                note = openreview.api.Note(
                    content={
                        'left': { 'value': '~Marina_Unknown1' },
                        'right': { 'value': '~Marina_Last2' },
                        'comment': { 'value': 'please merge my profiles' }
                    }
            ))

        with pytest.raises(openreview.OpenReviewException, match=r'Profile not found for ~Marina_Unknown1'):
            marina_client.post_note_edit(
                invitation = 'openreview.net/Support/-/Profile_Merge',
                signatures=['~Marina_Last1'],
                note = openreview.api.Note(
                    content={
                        'left': { 'value': '~Marina_Last1' },
                        'right': { 'value': '~Marina_Unknown1' },
                        'comment': { 'value': 'please merge my profiles' }
                    }
            ))

        edit = marina_client.post_note_edit(
            invitation = 'openreview.net/Support/-/Profile_Merge',
            signatures=['~Marina_Last1'],
            note = openreview.api.Note(
                content={
                    'left': { 'value': 'marina@profile.org' },
                    'right': { 'value': 'marina_unknown@hotmail.com' },
                    'comment': { 'value': 'please merge my profiles' }
                }
        ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='marina@profile.org', subject='Profile merge request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Marina Last,

We have received your request to merge the following profiles: marina@profile.org, marina_unknown@hotmail.com.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Reject the request
        edit = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Merge_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id=edit['note']['id'],
                content={
                    'status': { 'value': 'Rejected' },
                    'support_comment': { 'value': 'not real profiles' }
                }
        ))        

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='marina@profile.org', subject='Profile merge request has been rejected')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Marina Last,

We have received your request to merge the following profiles: marina@profile.org, marina_unknown@hotmail.com.

We can not merge your profiles for the following reason:

not real profiles

Regards,

The OpenReview Team.
'''


    def test_merge_profiles_ignore_request(self, openreview_client, helpers, support_client):

        melisa_client = helpers.create_user('melisa@profile.org', 'Melisa', 'Last', alternates=[], institution='google.com')
        profile = melisa_client.get_profile(melisa_client.profile.id)

        profile.content['homepage'] = 'https://melisa.google.com'
        profile.content['names'].append({
            'first': 'Melisa',
            'middle': 'Alternate',
            'last': 'Last'
            })
        melisa_client.post_profile(profile)
        profile = melisa_client.get_profile(email_or_id='~Melisa_Last1')
        assert len(profile.content['names']) == 2
        assert 'username' in profile.content['names'][1]
        assert profile.content['names'][1]['username'] == '~Melisa_Alternate_Last1'

        helpers.create_user('melisa@gmail.com', 'Melisa', 'First', alternates=[], institution='google.com')

        edit = melisa_client.post_note_edit(
            invitation = 'openreview.net/Support/-/Profile_Merge',
            signatures=['~Melisa_Last1'],
            note = openreview.api.Note(
                content={
                    'left': { 'value': '~Melisa_Last1' },
                    'right': { 'value': '~Melisa_First1' },
                    'comment': { 'value': 'please merge my profiles' }
                }
        ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])        

        messages = openreview_client.get_messages(to='melisa@profile.org', subject='Profile merge request has been received')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == '''Hi Melisa Last,

We have received your request to merge the following profiles: ~Melisa_Last1, ~Melisa_First1.

We will evaluate your request and you will receive another email with the request status.

Thanks,

The OpenReview Team.
'''

        ## Accept the request
        edit = support_client.post_note_edit(
            invitation='openreview.net/Support/-/Profile_Merge_Decision',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                id=edit['note']['id'],
                content={
                    'status': { 'value': 'Ignored' }
                }
        ))

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])        

        messages = openreview_client.get_messages(to='melisa@profile.org', subject='Profile merge request has been accepted')
        assert len(messages) == 0

    def test_remove_email_address(self, openreview_client, helpers, support_client):

        harold_client = helpers.create_user('harold@profile.org', 'Harold', 'Last', alternates=[], institution='google.com')
        profile = harold_client.get_profile(harold_client.profile.id)

        profile.content['homepage'] = 'https://harold.google.com'
        profile.content['emails'].append('alternate_harold@profile.org')
        harold_client.post_profile(profile)
        profile = harold_client.get_profile(email_or_id='~Harold_Last1')
        assert len(profile.content['emails']) == 2
        assert profile.content['emails'][0] == 'harold@profile.org'
        assert profile.content['emails'][1] == 'alternate_harold@profile.org'

        assert openreview_client.get_group('~Harold_Last1').members == ['harold@profile.org']
        assert openreview_client.get_group('harold@profile.org').members == ['~Harold_Last1']
        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: alternate_harold@profile.org'):
            assert openreview_client.get_group('alternate_harold@profile.org').members == []

        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit', 
            signatures = ['~Super_User1'], 
            group = openreview.api.Group(
                id = '~Harold_Last1', 
                members = {
                    'add': ['alternate_harold@profile.org']
                },
                signatures = ['~Super_User1']
            )
        )

        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit', 
            signatures = ['~Super_User1'], 
            group = openreview.api.Group(
                id = 'alternate_harold@profile.org', 
                members = {
                    'add': ['~Harold_Last1']
                },
                signatures = ['~Super_User1']
            )
        )

        ## Try to remove the unexisting name and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Profile not found for ~Harold_Lastt1'):
            support_client.post_note_edit(
                invitation = 'openreview.net/Support/-/Profile_Email_Removal',
                signatures=['openreview.net/Support'],
                note = openreview.api.Note(
                    content={
                        'email': { 'value': 'harold@profile.org' },
                        'profile_id': { 'value':'~Harold_Lastt1' },
                        'comment': { 'value': 'email is wrong' }
                    }
                )
            )

        ## Try to remove the name that is marked as preferred and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Email haroldd@profile.org not found in profile ~Harold_Last1'):
            support_client.post_note_edit(
                invitation = 'openreview.net/Support/-/Profile_Email_Removal',
                signatures=['openreview.net/Support'],
                note = openreview.api.Note(
                    content={
                        'email': { 'value': 'haroldd@profile.org' },
                        'profile_id': { 'value':'~Harold_Last1' },
                        'comment': { 'value': 'email is wrong' }
                    }
                )
            ) 

        ## Try to remove the name that doesn't match with the username and get an error
        with pytest.raises(openreview.OpenReviewException, match=r'Email harold@profile.org is already the preferred email in profile ~Harold_Last1'):
            support_client.post_note_edit(
                invitation = 'openreview.net/Support/-/Profile_Email_Removal',
                signatures=['openreview.net/Support'],
                note = openreview.api.Note(
                    content={
                        'email': { 'value': 'harold@profile.org' },
                        'profile_id': { 'value':'~Harold_Last1' },
                        'comment': { 'value': 'email is wrong' }
                    }
                )
            )                  


        ## Add publications
        openreview_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Harold_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['Harold Last', 'Test Client'] },
                    'authorids': { 'value': ['alternate_harold@profile.org', 'test@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))        

        openreview_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Harold_Last1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Harold Last', 'Test Client', 'Another Author'] },
                    'authorids': { 'value': ['alternate_harold@profile.org', 'test@mail.com', 'another@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        )) 

        ## Add v2 submission
        harold_client_v2 = openreview.api.OpenReviewClient(username='alternate_harold@profile.org', password=helpers.strong_password)
        submission_note_1 = harold_client_v2.post_note_edit(invitation='ACMM.org/2023/Conference/-/Submission',
            signatures=['~Harold_Last1'],
            note=Note(
                content={
                    'title': { 'value': 'Paper title' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['SomeFirstName User', 'Paul Last', 'Harold Last']},
                    'authorids': { 'value': ['~SomeFirstName_User1', '~Paul_Last1', 'alternate_harold@profile.org']},
                    'keywords': { 'value': ['data', 'mining']},
                    'pdf': {'value': helpers.upload_file(harold_client_v2, 'ACMM.org/2023/Conference/-/Submission', 'pdf') }                    
                }
            ))
        
        helpers.await_queue_edit(openreview_client, edit_id=submission_note_1['id'])

        ## Add a DBLP publication and claim authorship as Harold
        dblp_xml = '''<article key="journals/corr/abs-9999-12345" publtype="informal" mdate="2024-01-10">
<author>Harold Last</author>
<author>Test Client</author>
<title>A DBLP Paper.</title>
<year>2024</year>
<journal>CoRR</journal>
<url>db/journals/corr/corr9999.html#abs-9999-12345</url>
</article>
'''

        dblp_edit = harold_client_v2.post_note_edit(
            invitation = 'openreview.net/Public_Article/DBLP.org/-/Record',
            signatures = ['~Harold_Last1'],
            content = {
                'xml': { 'value': dblp_xml }
            },
            note = openreview.api.Note(
                external_id = 'dblp:journals/corr/abs-9999-12345',
                content={
                    'title': { 'value': 'A DBLP Paper' },
                    'authors': {
                        'value': [
                            {'fullname': 'Harold Last', 'username': ''},
                            {'fullname': 'Test Client', 'username': ''},
                        ],
                    },
                    'venue': { 'value': 'CoRR' },
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=dblp_edit['id'], process_index=0)
        helpers.await_queue_edit(openreview_client, edit_id=dblp_edit['id'], process_index=1)

        harold_client_v2.post_note_edit(
            invitation = 'openreview.net/Public_Article/-/Authorship_Claim',
            signatures = ['~Harold_Last1'],
            content = {
                'author_index': { 'value': 0 },
                'author_id': { 'value': '~Harold_Last1' },
                'author_name': { 'value': 'Harold Last' },
            },
            note = openreview.api.Note(
                id = dblp_edit['note']['id']
            )
        )

        ## Create committee groups
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['openreview.net'],
            group = openreview.api.Group(
                id='ICMLR.cc',
                readers=['everyone'],
                writers=['ICMLR.cc'],
                signatures=['~Super_User1'],
                signatories=[],
                members=[]
        ))

        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['openreview.net'],
            group = openreview.api.Group(
                id='ICMLR.cc/Reviewers',
                readers=['everyone'],
                writers=['ICMLR.cc'],
                signatures=['~Super_User1'],
                signatories=[],
                members=['alternate_harold@profile.org'],
                anonids=True
        ))

        anon_groups = openreview_client.get_groups(prefix='ICMLR.cc/Reviewer_')
        assert len(anon_groups) == 1
        assert 'alternate_harold@profile.org' in anon_groups[0].members
        first_anon_group_id = anon_groups[0].id                

        publications = openreview_client.get_notes(content={ 'authorids': '~Harold_Last1'})
        assert len(publications) == 4

        edit = support_client.post_note_edit(
            invitation = 'openreview.net/Support/-/Profile_Email_Removal',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                content={
                    'email': { 'value': 'alternate_harold@profile.org' },
                    'profile_id': { 'value':'~Harold_Last1' },
                    'comment': { 'value': 'email is wrong' }
                }
            )
        )        

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        publications = openreview_client.get_notes(content={ 'authorids': '~Harold_Last1'})
        assert len(publications) == 4
        publications_by_title = { p.content['title']['value']: p for p in publications }

        submission = publications_by_title['Paper title']
        assert ['~SomeFirstName_User1', '~Paul_Last1', '~Harold_Last1'] == submission.content['authorids']['value']

        paper_2 = publications_by_title['Paper title 2']
        assert '~Harold_Last1' in paper_2.writers
        assert '~Harold_Last1' in paper_2.signatures
        assert ['Harold Last', 'Test Client', 'Another Author'] == paper_2.content['authors']['value']
        assert ['~Harold_Last1', 'test@mail.com', 'another@mail.com'] == paper_2.content['authorids']['value']

        paper_1 = publications_by_title['Paper title 1']
        assert ['Harold Last', 'Test Client'] == paper_1.content['authors']['value']
        assert ['~Harold_Last1', 'test@mail.com'] == paper_1.content['authorids']['value']
        assert '~Harold_Last1' in paper_1.writers
        assert '~Harold_Last1' in paper_1.signatures

        ## The DBLP publication stores authors as dicts with the tilde id as username,
        ## so it has no top-level authorids field and is left untouched by the email removal.
        dblp_publication = publications_by_title['A DBLP Paper']
        assert 'authorids' not in dblp_publication.content
        assert dblp_publication.content['authors']['value'] == [
            {'fullname': 'Harold Last', 'username': '~Harold_Last1'},
            {'fullname': 'Test Client', 'username': ''},
        ]

        publication_edits = openreview_client.get_note_edits(note_id=submission.id)
        assert publication_edits[0].readers == [submission.domain]
        assert publication_edits[0].content['origin']['value'] == 'remove email process function'

        group = openreview_client.get_group('ICMLR.cc/Reviewers')
        assert 'alternate_harold@profile.org' not in group.members
        assert '~Harold_Last1' in group.members

        anon_groups = openreview_client.get_groups(prefix='ICMLR.cc/Reviewer_')
        assert len(anon_groups) == 1
        assert 'alternate_harold@profile.org' not in anon_groups[0].members
        assert '~Harold_Last1' in anon_groups[0].members
        assert anon_groups[0].id == first_anon_group_id

        profile = openreview_client.get_profile(email_or_id='~Harold_Last1')
        assert len(profile.content['emails']) == 1
        assert profile.content['emails'] == ['harold@profile.org']

        found_profiles = openreview_client.search_profiles(fullname='Harold Last', use_ES=True)
        assert len(found_profiles) == 1
        assert len(found_profiles[0].content['emails']) == 1
        assert found_profiles[0].content['emails'] == ['harold@profile.org']        

        with pytest.raises(openreview.OpenReviewException, match=r'Group Not Found: alternate_harold@profile.org'):
            openreview_client.get_group('alternate_harold@profile.org')

        assert openreview_client.get_group('~Harold_Last1').members == ['harold@profile.org']
        assert openreview_client.get_group('harold@profile.org').members == ['~Harold_Last1']

    def test_remove_email_from_merged_profile(self, openreview_client, helpers, support_client):

        tidus_client = helpers.create_user('tidus@profile.org', 'Tidus', 'Mondragon', alternates=[], institution='google.com')

        profile = tidus_client.get_profile(tidus_client.profile.id)
        profile.content['homepage'] = 'https://carlos.google.com'

        tidus_client.post_profile(profile)

        helpers.create_user('tidus_two@profile.org', 'Tidus', 'Chapa', alternates=[], institution='deepmind.com')

        tidus_assertion = support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Passport' } },
            profile={
                'id': '~Tidus_Chapa1',
                'content': {
                    'names': { 'value': { 'add': [{ 'fullname': 'Tidus Chapa' }] } }
                }
            }
        )

        support_client.merge_profiles('~Tidus_Mondragon1', '~Tidus_Chapa1')

        edit = support_client.post_note_edit(
            invitation = 'openreview.net/Support/-/Profile_Email_Removal',
            signatures=['openreview.net/Support'],
            note = openreview.api.Note(
                content={
                    'email': { 'value': 'tidus_two@profile.org' },
                    'profile_id': { 'value':'~Tidus_Mondragon1' },
                    'comment': { 'value': 'email is silly' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        profile = tidus_client.get_profile(tidus_client.profile.id)

        tidus_client.post_profile(profile)

        assertions = support_client.get_profile_assertions(profile_id='~Tidus_Mondragon1', invitation='openreview.net/Support/-/Identity_Verification')
        assert len(assertions) == 1
        assert assertions[0].id == tidus_assertion['id']
        assert assertions[0].profile['id'] == '~Tidus_Mondragon1'

        support_client.post_profile_assertion(
            id=tidus_assertion['id'],
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            ddate=openreview.tools.datetime_millis(datetime.datetime.now()),
            content={ 'source': { 'value': 'Passport' } },
            profile={ 'id': '~Tidus_Mondragon1' }
        )
        assert len(support_client.get_profile_assertions(profile_id='~Tidus_Mondragon1', invitation='openreview.net/Support/-/Identity_Verification')) == 0

    def test_update_relation_after_signup(self, helpers, support_client):

        carlos_client = helpers.create_user('carlos@profile.org', 'Carlos', 'Last', alternates=[], institution='google.com')

        profile = carlos_client.get_profile(carlos_client.profile.id)

        profile.content['homepage'] = 'https://carlos.google.com'
        profile.content['relations'].append({
            'relation': 'Advisor',
            'name': 'Zoey User',
            'email': 'zoey@mail.com',
            'start': 2015,
            'end': None
        })
        carlos_client.post_profile(profile)
        profile = carlos_client.get_profile(email_or_id='~Carlos_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert 'username' not in profile.content['relations'][0]
        assert profile.content['relations'][0]['email'] == 'zoey@mail.com'
        
        client = openreview.Client(baseurl = 'http://localhost:3001')
        client.register_user(email = 'zoey@mail.com', fullname = 'Zoey User', password = helpers.strong_password, dob = helpers.default_dob())

        profile = carlos_client.get_profile(email_or_id='~Carlos_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert 'username' not in profile.content['relations'][0]
        assert profile.content['relations'][0]['email'] == 'zoey@mail.com'

        profile_content={
            'names': [
                    {
                        'fullname': 'Zoey User',
                        'username': '~Zoey_User1',
                        'preferred': True
                    }
                ],
            'emails': ['zoey@mail.com'],
            'preferredEmail': 'zoey@mail.com',
            'homepage': f"https://zoeyuser{int(time.time())}.openreview.net",
            'dob': helpers.default_dob(),
            'history': [
                {
                    'position': 'PhD Student',
                    'start': 2015,
                    'end': None,
                    'institution': {
                        'country': 'US',
                        'domain': 'google.com',
                        'name': 'Google'
                    }
                }
            ],
        }
        client.activate_user('zoey@mail.com', profile_content)

        time.sleep(2)

        profile = carlos_client.get_profile(email_or_id='~Carlos_Last1')
        assert len(profile.content['names']) == 1
        assert 'username' in profile.content['names'][0]
        assert 'username' in profile.content['relations'][0]
        assert profile.content['relations'][0]['username'] == '~Zoey_User1'
        assert 'email' not in profile.content['relations'][0]

    def test_anonymous_preprint_server(self, openreview_client, helpers):

        clara_client = helpers.create_user('clara@profile.org', 'Clara', 'Last', alternates=[], institution='google.com')

        assert openreview_client.get_invitation('openreview.net/Anonymous_Preprint/-/Submission').humanVerificationRequired == openreview.tools.DEFAULT_HUMAN_VERIFICATION

        edit = clara_client.post_note_edit(
            invitation='openreview.net/Anonymous_Preprint/-/Submission',
            signatures=['~Clara_Last1'],
            note = openreview.api.Note(
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'authors': { 'value': ['Clara Last', 'Test Client'] },
                    'authorids': { 'value': ['~Clara_Last1', 'test@mail.com'] },
                    'keywords': { 'value': ['data', 'mining']},
                    'TLDR': { 'value': 'TL;DR'},
                    'pdf': {'value': helpers.upload_file(clara_client, 'openreview.net/Anonymous_Preprint/-/Submission', 'pdf') },
                    'abstract': { 'value': 'Paper abstract' },
                },
                license = 'CC BY-SA 4.0'   
            )                         
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='clara@profile.org', subject='Anonymous Preprint Server has received your submission titled Paper title 1')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Your submission to the Anonymous Preprint Server has been posted.\n\nSubmission Number: 1\n\nTitle: Paper title 1 \n\nAbstract: Paper abstract\n\nTo view your submission, click here: https://openreview.net/forum?id={edit['note']['id']}'''        

        messages = openreview_client.get_messages(to='test@mail.com', subject='Anonymous Preprint Server has received your submission titled Paper title 1')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''Your submission to the Anonymous Preprint Server has been posted.\n\nSubmission Number: 1\n\nTitle: Paper title 1 \n\nAbstract: Paper abstract\n\nTo view your submission, click here: https://openreview.net/forum?id={edit['note']['id']}\n\nIf you are not an author of this submission and would like to be removed, please contact the author who added you at clara@profile.org'''        

        ## Enable comment invitation
        openreview_client.post_invitation_edit(
            invitations='openreview.net/Anonymous_Preprint/-/Comment',
            signatures=['openreview.net/Anonymous_Preprint'],
            content={
                'noteNumber': { 'value': 1 },
                'noteId': { 'value': edit['note']['id'] }
            }
        )

        comment_invitation = openreview_client.get_invitation('openreview.net/Anonymous_Preprint/Submission1/-/Comment')
        assert comment_invitation.invitees == ['~']
        assert comment_invitation.humanVerificationRequired == openreview.tools.DEFAULT_HUMAN_VERIFICATION


        edit = clara_client.post_note_edit(
            invitation='openreview.net/Anonymous_Preprint/Submission1/-/Comment',
            signatures=['openreview.net/Anonymous_Preprint/Submission1/Authors'],
            note = openreview.api.Note(
                replyto = edit['note']['id'],
                content = {
                    'comment': { 'value': 'more details about our submission' },
                }   
            )                         
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(to='test@mail.com', subject='[Anonymous Preprint Server] An author commented on your submission. Paper Title: "Paper title 1"')
        assert len(messages) == 1
        assert messages[0]['content']['text'] == f'''An author commented on your submission.\n    \nPaper number: 1\n\nPaper title: Paper title 1\n\nComment: more details about our submission\n\nTo view the comment, click here: https://openreview.net/forum?id={edit['note']['forum']}&noteId={edit['note']['id']}'''        


        carlos_client = openreview.api.OpenReviewClient(username='carlos@profile.org', password=helpers.strong_password)

        edit = carlos_client.post_note_edit(
            invitation='openreview.net/Anonymous_Preprint/Submission1/-/Comment',
            signatures=['~Carlos_Last1'],
            note = openreview.api.Note(
                replyto = edit['note']['id'],
                content = {
                    'comment': { 'value': 'could you clarify more?' },
                }   
            )                         
        )

        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        messages = openreview_client.get_messages(subject='[Anonymous Preprint Server] Carlos Last commented on your submission. Paper Title: "Paper title 1"')
        assert len(messages) == 2


    def test_confirm_alternate_email(self, openreview_client, helpers, request_page, selenium):

        xukun_client = helpers.create_user('xukun@profile.org', 'Xukun', 'First', alternates=[], institution='google.com')

        profile = xukun_client.get_profile(xukun_client.profile.id)
        profile.content['homepage'] = 'https://xukun.com'
        profile.content['emails'].append('xukun@gmail.com')
        xukun_client.post_profile(profile)

        response = xukun_client.confirm_alternate_email('~Xukun_First1', 'xukun@gmail.com')

        ## As guest user
        guest_client = openreview.api.OpenReviewClient(baseurl = 'http://localhost:3001')
        with pytest.raises(openreview.OpenReviewException, match=r'Guest user must pass activation token'):
            guest_client.activate_email_with_token('xukun@gmail.com', '000000')

        ## As super user
        with pytest.raises(openreview.OpenReviewException, match=r'Token is not valid'):
            openreview_client.activate_email_with_token('xukun@gmail.com', '000000')            
    
        ## As owner of the profile
        xukun_client.activate_email_with_token('xukun@gmail.com', '000000')
        
        profile = xukun_client.get_profile(xukun_client.profile.id)
        assert profile.content['emailsConfirmed'] == ['xukun@profile.org', 'xukun@gmail.com']

        ## create a group and try to confirm
        openreview_client.add_members_to_group('ICMLR.cc/Reviewers', 'xukun@yahoo.com')

        response = xukun_client.confirm_alternate_email('~Xukun_First1', 'xukun@yahoo.com')

        xukun_client.activate_email_with_token('xukun@yahoo.com', '000000')       
    
    def test_merge_profiles_automatically(self, openreview_client, helpers, request_page, selenium):

        akshat_client_1 = helpers.create_user('akshat_1@profile.org', 'Akshat', 'First', alternates=[], institution='google.com')
        akshat_client_2 = helpers.create_user('akshat_2@profile.org', 'Akshat', 'Last', alternates=[], institution='google.com')

        profile = akshat_client_1.get_profile(akshat_client_1.profile.id)
        profile.content['homepage'] = 'https://akshat.google.com'
        profile.content['emails'].append('akshat_2@profile.org')
        akshat_client_1.post_profile(profile)
    
        akshat_client_1.post_profile(profile)
        
        response = akshat_client_1.confirm_alternate_email('~Akshat_First1', 'akshat_2@profile.org')

        messages = openreview_client.get_messages(subject='OpenReview Account Linking - Duplicate Profile Found', to='akshat_2@profile.org')
        assert len(messages) == 1

        ## As guest user
        guest_client = openreview.api.OpenReviewClient(baseurl = 'http://localhost:3001')
        with pytest.raises(openreview.OpenReviewException, match=r'Guest user must pass activation token'):
            guest_client.activate_email_with_token('akshat_2@profile.org', '000000')

        ## As super user
        with pytest.raises(openreview.OpenReviewException, match=r'Make sure you are logged in as Akshat First to confirm akshat_2@profile.org and finish the merge process'):
            openreview_client.activate_email_with_token('akshat_2@profile.org', '000000')

        ## As the other user        
        with pytest.raises(openreview.OpenReviewException, match=r'Make sure you are logged in as Akshat First to confirm akshat_2@profile.org and finish the merge process'):
            akshat_client_2.activate_email_with_token('akshat_2@profile.org', '000000')

        ## As the owner of the profile
        akshat_client_1.activate_email_with_token('akshat_2@profile.org', '000000')

        profile = akshat_client_1.get_profile(akshat_client_1.profile.id)
        assert profile.content['emailsConfirmed'] == ['akshat_1@profile.org', 'akshat_2@profile.org']
        assert len(profile.content['names']) == 2
        assert profile.content['names'][0]['username'] == '~Akshat_First1'
        assert profile.content['names'][1]['username'] == '~Akshat_Last1'

        ## As the owner of the profile again
        with pytest.raises(openreview.OpenReviewException, match=r'Token is not valid'):
            akshat_client_1.activate_email_with_token('akshat_2@profile.org', '000000')

    def test_confirm_email_for_inactive_profile(self, openreview_client, helpers, request_page, selenium):
        
        guest = openreview.api.OpenReviewClient()
        res = guest.register_user(email = 'confirm_alternate@mail.com', fullname= 'Lionel Messi', password = helpers.strong_password, dob = helpers.default_dob())

        guest.confirm_alternate_email(profile_id='~Lionel_Messi1', alternate_email='messi@mail.com', activation_token='confirm_alternate@mail.com')

        messages = openreview_client.get_messages(subject='OpenReview Email Confirmation', to='messi@mail.com')
        assert len(messages) == 1

        guest.activate_email_with_token(email='messi@mail.com', token='000000', activation_token='confirm_alternate@mail.com')

        profile = openreview_client.get_profile(email_or_id='~Lionel_Messi1')
        assert len(profile.content['emails']) == 2
        assert len(profile.content['emailsConfirmed']) == 1

        profile_content={
            'names': [
                    {
                        'fullname': 'Lionel Messi',
                        'username': '~Lionel_Messi1',
                        'preferred': True
                    }
                ],
            'emails': ['confirm_alternate@mail.com', 'messi@mail.com'],
            'preferredEmail': 'messi@mail.com',
            'homepage': f"https://lionelmessi{int(time.time())}.openreview.net",
            'dob': helpers.default_dob(),
        }
        profile_content['history'] = [{
            'position': 'PhD Student',
            'start': 2017,
            'end': None,
            'institution': {
                'country': 'US',
                'domain': 'google.com',
                'name': 'Google'
            }
        }]
        res = guest.activate_user('confirm_alternate@mail.com', profile_content)

        profile = openreview_client.get_profile(email_or_id='~Lionel_Messi1')
        assert len(profile.content['emails']) == 2
        assert len(profile.content['emailsConfirmed']) == 2
        assert profile.state == 'Active Automatic'        


    def test_post_tag_for_blocked_profile(self, openreview_client, support_client, helpers):
        
        helpers.create_user('lina@profile.org', 'Lina', 'First', alternates=[], institution='google.com')

        support_client.moderate_profile('~Lina_First1', 'block', labels=['Suspicious Activity'])

        tag = support_client.post_tag(
            openreview.api.Tag(
                invitation='openreview.net/Support/-/Profile_Blocked_Status',
                signature='openreview.net/Support',
                profile='~Lina_First1',
                label='Impersonating Paul MacCartney',
                readers=['openreview.net/Support'],
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=tag.id)

    def test_blocked_status_visible_to_active_venues(self, openreview_client, support_client, helpers):

        ## The Profile_Blocked_Status invitation should be readable by members of active_venues,
        ## so program chairs of active venues can see which profiles have been blocked.

        pc_client = helpers.create_user('pc_blocked@venue.org', 'ProgramChair', 'Blocked', alternates=[], institution='google.com')

        venue_id = 'BlockedStatus.cc/2025/Conference'
        pc_group_id = f'{venue_id}/Program_Chairs'

        ## Set up the venue group and its Program Chairs group, mirroring how a real venue is wired:
        ## PC user -> Program_Chairs -> venue group -> active_venues
        openreview_client.post_group_edit(
            invitation='openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group=openreview.api.Group(
                id=venue_id,
                readers=['everyone'],
                writers=[venue_id],
                signatories=[venue_id],
                members=[],
                signatures=['~Super_User1']
            )
        )

        openreview_client.post_group_edit(
            invitation='openreview.net/-/Edit',
            signatures=['~Super_User1'],
            group=openreview.api.Group(
                id=pc_group_id,
                readers=['everyone'],
                writers=[venue_id],
                signatories=[venue_id, pc_group_id],
                members=['~ProgramChair_Blocked1'],
                signatures=['~Super_User1']
            )
        )

        openreview_client.add_members_to_group(venue_id, pc_group_id)
        openreview_client.add_members_to_group('active_venues', venue_id)

        ## A program chair of an active venue can read the invitation
        invitation = pc_client.get_invitation('openreview.net/Support/-/Profile_Blocked_Status')
        assert invitation
        assert 'active_venues' in invitation.readers

        ## A user who does not belong to any active venue cannot read it
        random_client = helpers.create_user('random_blocked@venue.org', 'Random', 'Blocked', alternates=[], institution='google.com')
        with pytest.raises(openreview.OpenReviewException):
            random_client.get_invitation('openreview.net/Support/-/Profile_Blocked_Status')

    def test_vouch_for_profile(self, openreview_client, support_client, helpers):

        def register_unmoderated_user(email, first, last):
            ## Creates a profile without logging the user in (it may be pending moderation)
            guest = openreview.api.OpenReviewClient(baseurl='http://localhost:3001')
            res = guest.register_user(email=email, fullname=f'{first} {last}', password=helpers.strong_password, dob = helpers.default_dob())
            username = res.get('id')
            domain = email.split('@')[1]
            profile_content = {
                'names': [{ 'fullname': f'{first} {last}', 'username': username, 'preferred': True }],
                'emails': [email],
                'preferredEmail': email,
                'homepage': f"https://{first}{last}{int(time.time())}.openreview.net",
                'dob': helpers.default_dob(),
                'history': [{
                    'position': 'PhD Student',
                    'start': 2017,
                    'end': None,
                    'institution': { 'country': 'US', 'domain': domain, 'name': domain }
                }]
            }
            guest.activate_user(email, profile_content)
            return username

        ## The vouching quotas are stored on the invitation so the UI can show users their limits
        vouch_invitation = openreview_client.get_invitation('openreview.net/Support/-/Vouch')
        assert vouch_invitation.content['lifetimeLimit']['value'] == 20
        assert vouch_invitation.content['monthLimit']['value'] == 5

        ## Voucher: established user with an institutional email -> activated automatically as institutional
        voucher_client = helpers.create_user('voucher@umass.edu', 'Voucher', 'User', institution='umass.edu')
        assert openreview_client.get_profile('~Voucher_User1').state == 'Active Institutional'

        moderated_voucher_client = helpers.create_user('moderatedvoucher@asu.edu', 'Moderatedvoucher', 'User', institution='asu.edu')
        assert openreview_client.get_profile('~Moderatedvoucher_User1').state == 'Active Institutional'

        disallowed_voucher_client = helpers.create_user('disallowedvoucher@umbc.edu', 'Disallowedvoucher', 'User', institution='umbc.edu')
        assert openreview_client.get_profile('~Disallowedvoucher_User1').state == 'Active Institutional'

        def add_voucher_relation(username, name):
            ## The voucher must declare a relation to the user they vouch for
            profile = voucher_client.get_profile(voucher_client.profile.id)
            profile.content.setdefault('relations', []).append({
                'relation': 'Colleague',
                'name': name,
                'username': username,
                'start': 2020,
                'end': None
            })
            voucher_client.post_profile(profile)

        ## A user activated automatically without an institutional email is not allowed to vouch
        helpers.create_user('autovoucher@gmail.com', 'Autovoucher', 'User')
        assert openreview_client.get_profile('~Autovoucher_User1').state == 'Active Automatic'

        ## Enable moderation so newly created profiles without an institutional email need moderation
        config_note = openreview_client.get_notes(invitation='openreview.net/-/OpenReview_Config')[0]
        support_client.post_note_edit(
            invitation='openreview.net/-/OpenReview_Config',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                id=config_note.id,
                content={
                    'moderate': { 'value': 'Yes' },
                    'weekend_moderation': { 'value': 'Yes' }
                }
            )
        )

        try:
            ## New user without an institutional email -> pending moderation, then rejected
            ## by the moderation team. A profile must be under moderation or rejected before
            ## it can be vouched for.
            register_unmoderated_user('vouchee@gmail.com', 'Vouchee', 'User')
            assert openreview_client.get_profile('~Vouchee_User1').state == 'Needs Moderation'

            support_client.moderate_profile('~Vouchee_User1', 'reject', 'Please ask an OpenReview user to vouch for you.', labels=['Request supervisor or coauthor to vouch'])
            assert openreview_client.get_profile('~Vouchee_User1').state == 'Rejected'

            ## A non-institutional (Active Automatic) user cannot vouch: their profile is active
            ## but has no institutional email, so the preprocess rejects them at the email check.
            ## We attempt it twice in a row: the preprocess rejection must release the in-process
            ## lock so the immediate retry is processed again (and rejected for the same reason)
            ## instead of failing with an "already in process" error.
            autovoucher_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001', username='autovoucher@gmail.com', password=helpers.strong_password)
            for _ in range(2):
                with pytest.raises(openreview.OpenReviewException, match=r'you must have an institutional email in your profile'):
                    autovoucher_client.post_tag(
                        openreview.api.Tag(
                            invitation='openreview.net/Support/-/Vouch',
                            signature='~Autovoucher_User1',
                            profile='~Vouchee_User1'
                        )
                    )

            ## The profile is still rejected
            assert openreview_client.get_profile('~Vouchee_User1').state == 'Rejected'

            moderated_voucher_profile = moderated_voucher_client.get_profile('~Moderatedvoucher_User1')
            moderated_voucher_profile.content.setdefault('relations', []).append({
                'relation': 'Colleague',
                'name': 'Vouchee User',
                'username': '~Vouchee_User1',
                'start': 2020,
                'end': None
            })
            moderated_voucher_client.post_profile(moderated_voucher_profile)

            domains_to_moderate = support_client.update_domains_to_moderate(add=['asu.edu'])
            assert 'asu.edu' in domains_to_moderate
            assert 'asu.edu' in support_client.get_domains_to_moderate()

            with pytest.raises(openreview.OpenReviewException, match=r'you must have an institutional email in your profile'):
                moderated_voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Moderatedvoucher_User1',
                        profile='~Vouchee_User1'
                    )
                )

            assert openreview_client.get_profile('~Vouchee_User1').state == 'Rejected'
            assert len(openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Vouchee_User1')) == 0

            with pytest.raises(openreview.OpenReviewException, match=r'does not have permission'):
                moderated_voucher_client.get_domains_to_moderate()

            disallowed_voucher_profile = disallowed_voucher_client.get_profile('~Disallowedvoucher_User1')
            disallowed_voucher_profile.content.setdefault('relations', []).append({
                'relation': 'Colleague',
                'name': 'Vouchee User',
                'username': '~Vouchee_User1',
                'start': 2020,
                'end': None
            })
            disallowed_voucher_client.post_profile(disallowed_voucher_profile)

            disallowed_domains = support_client.update_disallowed_domains(add=['umbc.edu'])
            assert 'umbc.edu' in disallowed_domains
            assert 'umbc.edu' in support_client.get_disallowed_domains()

            with pytest.raises(openreview.OpenReviewException, match=r'you must have an institutional email in your profile'):
                disallowed_voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Disallowedvoucher_User1',
                        profile='~Vouchee_User1'
                    )
                )

            assert openreview_client.get_profile('~Vouchee_User1').state == 'Rejected'
            assert len(openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Vouchee_User1')) == 0

            with pytest.raises(openreview.OpenReviewException, match=r'does not have permission'):
                disallowed_voucher_client.get_disallowed_domains()

            ## The target profile must exist. Vouching for a non-existent profile is rejected
            ## so it does not pollute the "Vouched Profiles" list or consume the voucher's quota.
            with pytest.raises(openreview.OpenReviewException, match=r'(?i)profile not found'):
                voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Voucher_User1',
                        profile='~Nonexistent_User1'
                    )
                )

            ## The target profile must be under moderation or rejected. An already-active profile cannot be vouched for.
            with pytest.raises(openreview.OpenReviewException, match=r'only vouch for a profile that is under moderation or has been rejected'):
                voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Voucher_User1',
                        profile='~Autovoucher_User1'
                    )
                )

            ## No vouch tag was created for either invalid target
            assert len(openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Autovoucher_User1')) == 0

            ## The voucher must have a relation to the vouched user in their profile. The voucher
            ## has not declared ~Vouchee_User1 as a relation yet, so the vouch is rejected.
            with pytest.raises(openreview.OpenReviewException, match=r'you must have a relation to them in your profile'):
                voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Voucher_User1',
                        profile='~Vouchee_User1'
                    )
                )

            assert len(openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Vouchee_User1')) == 0

            ## A qualified voucher with a declared relation vouches for the rejected user -> the profile gets activated
            add_voucher_relation('~Vouchee_User1', 'Vouchee User')
            vouch_tag = voucher_client.post_tag(
                openreview.api.Tag(
                    invitation='openreview.net/Support/-/Vouch',
                    signature='~Voucher_User1',
                    profile='~Vouchee_User1',
                    label='Colleague|Massachusetts Institute of Technology'
                )
            )

            helpers.await_queue_edit(openreview_client, edit_id=vouch_tag.id)

            assert openreview_client.get_profile('~Vouchee_User1').state == 'Active'

            tags = openreview_client.get_tags(invitation='openreview.net/Support/-/Vouch', profile='~Vouchee_User1')
            assert len(tags) == 1
            assert tags[0].signature == '~Voucher_User1'
            assert tags[0].label == 'Colleague|Massachusetts Institute of Technology'

            ## A user that was activated through a vouch cannot vouch for others
            register_unmoderated_user('vouchee2@gmail.com', 'Voucheetwo', 'User')
            support_client.moderate_profile('~Voucheetwo_User1', 'reject', 'Please ask an OpenReview user to vouch for you.', labels=['Request supervisor or coauthor to vouch'])
            assert openreview_client.get_profile('~Voucheetwo_User1').state == 'Rejected'

            vouchee_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001', username='vouchee@gmail.com', password=helpers.strong_password)
            with pytest.raises(openreview.OpenReviewException, match=r'your profile was activated by a vouch'):
                vouchee_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Vouchee_User1',
                        profile='~Voucheetwo_User1'
                    )
                )

            assert openreview_client.get_profile('~Voucheetwo_User1').state == 'Rejected'

            ## A user with an active profile but no institutional email cannot vouch.
            ## This profile is accepted manually by support (not through a vouch) so it
            ## passes the active-state and not-vouched checks and reaches the email check.
            register_unmoderated_user('manualaccept@gmail.com', 'Manualaccept', 'User')
            support_client.moderate_profile('~Manualaccept_User1', 'accept')
            assert openreview_client.get_profile('~Manualaccept_User1').state == 'Active'

            manualaccept_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001', username='manualaccept@gmail.com', password=helpers.strong_password)
            with pytest.raises(openreview.OpenReviewException, match=r'you must have an institutional email in your profile'):
                manualaccept_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Manualaccept_User1',
                        profile='~Voucheetwo_User1'
                    )
                )

            assert openreview_client.get_profile('~Voucheetwo_User1').state == 'Rejected'

            ## The voucher can vouch for at most 5 users per month. They already vouched for
            ## ~Vouchee_User1 above, so 4 more vouches bring them to the limit of 5.
            ## A profile does not need to be rejected first: one that is still waiting for the
            ## moderation team (Needs Moderation) can be vouched for as well, so leave
            ## ~Voucheeb_User1 unmoderated and vouch for it directly.
            for name in ['Voucheea', 'Voucheeb', 'Voucheec', 'Voucheed']:
                register_unmoderated_user(f'{name.lower()}@gmail.com', name, 'User')
                if name == 'Voucheeb':
                    assert openreview_client.get_profile('~Voucheeb_User1').state == 'Needs Moderation'
                else:
                    support_client.moderate_profile(f'~{name}_User1', 'reject', 'Please ask an OpenReview user to vouch for you.', labels=['Request supervisor or coauthor to vouch'])
                    assert openreview_client.get_profile(f'~{name}_User1').state == 'Rejected'
                add_voucher_relation(f'~{name}_User1', f'{name} User')
                limit_tag = voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Voucher_User1',
                        profile=f'~{name}_User1',
                        label='Colleague|Massachusetts Institute of Technology'
                    )
                )
                helpers.await_queue_edit(openreview_client, edit_id=limit_tag.id)
                assert openreview_client.get_profile(f'~{name}_User1').state == 'Active'

            ## The voucher now has 5 vouches in the last month, so the 6th one is rejected
            register_unmoderated_user('voucheee@gmail.com', 'Voucheee', 'User')
            support_client.moderate_profile('~Voucheee_User1', 'reject', 'Please ask an OpenReview user to vouch for you.', labels=['Request supervisor or coauthor to vouch'])
            add_voucher_relation('~Voucheee_User1', 'Voucheee User')
            with pytest.raises(openreview.OpenReviewException, match=r'more than 5 users per month'):
                voucher_client.post_tag(
                    openreview.api.Tag(
                        invitation='openreview.net/Support/-/Vouch',
                        signature='~Voucher_User1',
                        profile='~Voucheee_User1'
                    )
                )

            assert openreview_client.get_profile('~Voucheee_User1').state == 'Rejected'

        finally:
            support_client.update_domains_to_moderate(remove=['asu.edu'])
            support_client.update_disallowed_domains(remove=['umbc.edu'])

            ## Restore moderation to its disabled state so the rest of the suite keeps auto-activating users
            config_note = openreview_client.get_notes(invitation='openreview.net/-/OpenReview_Config')[0]
            support_client.post_note_edit(
                invitation='openreview.net/-/OpenReview_Config',
                signatures=['openreview.net/Support'],
                note=openreview.api.Note(
                    id=config_note.id,
                    content={
                        'moderate': { 'value': 'No' },
                        'weekend_moderation': { 'value': 'Yes' }
                    }
                )
            )

    def test_profile_identity_document_verification(self, openreview_client, support_client, helpers):

        pdf_path = os.path.join(os.path.dirname(__file__), 'data/paper.pdf')

        helpers.create_user('rita@idcheck.org', 'Rita', 'Identity', alternates=[], institution='google.com')
        rita_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001', username='rita@idcheck.org', password=helpers.strong_password)

        ## Only support members can mint upload links
        with pytest.raises(openreview.OpenReviewException, match=r'does not have permission'):
            rita_client.create_profile_document_upload_link('~Rita_Identity1', 'identity')

        link = support_client.create_profile_document_upload_link('~Rita_Identity1', 'identity')
        assert link['token']
        assert link['expiresAt'] > openreview.tools.datetime_millis(datetime.datetime.utcnow())
        assert f"/profile-documents/identity/{link['token']}" in link['url']

        ## Reject the profile asking for an identity document; the reason, including the
        ## upload link, is emailed to the user
        support_client.moderate_profile('~Rita_Identity1', 'reject', f"Please upload a copy of your ID document using this link: {link['url']}", labels=['Documentation / ID requests'])
        assert openreview_client.get_profile('~Rita_Identity1').state == 'Rejected'

        messages = openreview_client.get_messages(to='rita@idcheck.org', subject='OpenReview profile activation status')
        assert len(messages) == 1
        assert link['url'] in messages[0]['content']['text']

        ## The user uploads the document as a guest: the tokenized link is the only credential
        guest_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001')
        document = guest_client.post_profile_document(pdf_path, link['token'], 'identity')
        assert document['id']
        assert document['type'] == 'identity'
        assert document['filename'] == 'paper.pdf'
        assert document['size'] > 0

        ## An invalid token is rejected
        with pytest.raises(openreview.OpenReviewException, match=r'Invalid or expired upload link'):
            guest_client.post_profile_document(pdf_path, 'invalid.token.value', 'identity')

        ## Support can list the documents. The owner cannot: rejecting the profile
        ## invalidated her session and a rejected profile cannot log back in, so the
        ## tokenized link is her only way to interact with her documents.
        documents = support_client.get_profile_documents('~Rita_Identity1')
        assert len(documents) == 1
        assert documents[0]['id'] == document['id']
        with pytest.raises(openreview.OpenReviewException, match=r'TokenExpiredError'):
            rita_client.get_profile_documents('~Rita_Identity1', document_type='identity')

        ## The document shows up in the support review queue
        worklist = support_client.get_identity_documents()
        assert worklist['count'] >= 1
        assert document['id'] in [d['id'] for d in worklist['documents']]
        assert '~Rita_Identity1' in [d['profileId'] for d in worklist['documents']]

        ## Support downloads the document and verifies its content
        content = support_client.get_profile_document(document['id'])
        with open(pdf_path, 'rb') as f:
            assert content == f.read()

        ## Support deletes the document after reviewing it; the owner is notified.
        ## The deletion is soft: the file is gone but the metadata is kept in the
        ## trash for an audit trail.
        support_client.delete_profile_document(document['id'])
        assert support_client.get_profile_documents('~Rita_Identity1') == []
        with pytest.raises(openreview.OpenReviewException, match=r'was not found'):
            support_client.get_profile_document(document['id'])

        trashed = support_client.get_profile_documents('~Rita_Identity1', trash=True)
        assert [d['id'] for d in trashed] == [document['id']]
        assert trashed[0]['ddate']

        messages = openreview_client.get_messages(to='rita@idcheck.org', subject='Documents removed from the OpenReview system')
        assert len(messages) == 1
        assert 'permanently removed from the OpenReview system' in messages[0]['content']['text']
        assert 'paper.pdf' in messages[0]['content']['text']

        ## The link can be reused while it is valid; support can also bulk delete
        ## every identity document of a profile
        guest_client.post_profile_document(pdf_path, link['token'], 'identity')
        result = support_client.delete_identity_documents('~Rita_Identity1')
        assert result['deletedCount'] == 1
        assert support_client.get_profile_documents('~Rita_Identity1') == []

        messages = openreview_client.get_messages(to='rita@idcheck.org', subject='Documents removed from the OpenReview system')
        assert len(messages) == 2

        ## Support approves the profile and records the ID check with a profile edit
        support_client.moderate_profile('~Rita_Identity1', 'accept')
        assert openreview_client.get_profile('~Rita_Identity1').state == 'Active'

        ## Document reads are support-only, even for the profile owner: once
        ## reactivated she can log in again but still cannot list her documents
        rita_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001', username='rita@idcheck.org', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException, match=r'does not have permission'):
            rita_client.get_profile_documents('~Rita_Identity1')

        support_client.post_profile_assertion(
            invitation='openreview.net/Support/-/Identity_Verification',
            signatures=['openreview.net/Support'],
            content={ 'source': { 'value': 'Government ID' } },
            profile={
                'id': '~Rita_Identity1',
                'content': {
                    'names': { 'value': { 'add': [{ 'fullname': 'Rita Identity' }] } }
                }
            }
        )

        assertions = support_client.get_profile_assertions(profile_id='~Rita_Identity1', invitation='openreview.net/Support/-/Identity_Verification')
        assert len(assertions) == 1
        assert assertions[0].content['source']['value'] == 'Government ID'
        assert assertions[0].profile['content']['names']['value']['add'][0]['fullname'] == 'Rita Identity'

        ## The verification record and the state history recorded by moderate_profile
        ## are visible to support only
        assertions = support_client.get_profile_assertions(profile_id='~Rita_Identity1', invitation='openreview.net/Support/-/Profile_State', sort='tcdate:asc')
        assert len(assertions) == 2
        assert assertions[0].profile['state'] == 'Rejected'
        assert assertions[0].content['labels']['value'] == ['Documentation / ID requests']
        assert link['url'] in assertions[0].content['reason']['value']
        assert assertions[1].profile['state'] == 'Active'

        assert len(rita_client.get_profile_assertions(profile_id='~Rita_Identity1')) == 0

    def test_profile_identity_documents_kept_for_review(self, openreview_client, support_client, helpers, tmp_path):

        ## Same flow as above, but the documents are intentionally left in place and the
        ## profile is left rejected, so the pending review can be inspected in the UI
        ## (moderation queue -> profile preview modal -> identity documents section).
        pdf_path = os.path.join(os.path.dirname(__file__), 'data/paper.pdf')

        helpers.create_user('diego@idcheck.org', 'Diego', 'Identity', alternates=[], institution='google.com')

        link = support_client.create_profile_document_upload_link('~Diego_Identity1', 'identity')
        support_client.moderate_profile('~Diego_Identity1', 'reject', f"Please upload a copy of your ID document using this link: {link['url']}", labels=['Documentation / ID requests'])
        assert openreview_client.get_profile('~Diego_Identity1').state == 'Rejected'

        front_path = tmp_path / 'id_front.pdf'
        back_path = tmp_path / 'id_back.pdf'
        shutil.copyfile(pdf_path, front_path)
        with open(pdf_path, 'rb') as f:
            back_path.write_bytes(f.read() + b'\n%id-back\n')

        guest_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001')
        guest_client.post_profile_document(str(front_path), link['token'], 'identity')
        guest_client.post_profile_document(str(back_path), link['token'], 'identity')

        documents = support_client.get_profile_documents('~Diego_Identity1')
        assert sorted(d['filename'] for d in documents) == ['id_back.pdf', 'id_front.pdf']

        worklist = support_client.get_identity_documents()
        assert sorted(d['filename'] for d in worklist['documents'] if d['profileId'] == '~Diego_Identity1') == ['id_back.pdf', 'id_front.pdf']

    def test_profile_owner_cannot_see_deleted_documents(self, openreview_client, support_client, helpers):

        ## Rita was re-activated at the end of the identity verification test and has two
        ## soft-deleted identity documents. Document reads are support-only: the profile
        ## owner cannot list documents at all, deleted or not.
        trashed = support_client.get_profile_documents('~Rita_Identity1', trash=True)
        assert len(trashed) == 2
        assert all(d['ddate'] for d in trashed)

        rita_client = openreview.api.OpenReviewClient(baseurl='http://localhost:3001', username='rita@idcheck.org', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException, match=r'does not have permission'):
            rita_client.get_profile_documents('~Rita_Identity1')

        with pytest.raises(openreview.OpenReviewException, match=r'does not have permission'):
            rita_client.get_profile_documents('~Rita_Identity1', trash=True)

    def test_age_flags_visibility(self, openreview_client, support_client, helpers):

        dob = helpers.dob_for_age(30)
        owner_client = helpers.create_user('ageflags@profile.org', 'Ageflags', 'User', dob=dob)
        other_client = helpers.create_user('ageflagsother@profile.org', 'Ageflagsother', 'User', dob=helpers.dob_for_age(30))

        ## Both flags are derived from the date of birth on every read and never stored
        profile = openreview_client.get_profile('~Ageflags_User1')
        assert profile.content['isMinor'] == False
        assert profile.content['isOver18'] == True

        ## Support acts on isMinor so it sees that one, but isOver18 is not offered to it
        profile = support_client.get_profile('~Ageflags_User1')
        assert profile.content['isMinor'] == False
        assert 'isOver18' not in profile.content

        ## The owner gets their own date of birth back but neither derived flag
        profile = owner_client.get_profile('~Ageflags_User1')
        assert profile.content['dob'] == dob
        assert 'isMinor' not in profile.content
        assert 'isOver18' not in profile.content

        ## Everybody else sees none of the three
        profile = other_client.get_profile('~Ageflags_User1')
        assert 'dob' not in profile.content
        assert 'isMinor' not in profile.content
        assert 'isOver18' not in profile.content

    def test_disable_direct_upload(self, openreview_client, helpers, request_page, selenium):

        uploader_client = helpers.create_user('uploader@profile.org', 'Uploader', 'Archive')

        remote_client = openreview.api.OpenReviewClient(baseurl='http://127.0.0.1:3001', token=openreview_client.token)
        openreview.profile.ProfileManagement(remote_client, 'openreview.net').set_archive_invitations()

        assert openreview_client.get_group('openreview.net/Archive').content['direct_upload_enabled']['value'] == False
        assert openreview.tools.get_invitation(uploader_client, 'openreview.net/Archive/-/Direct_Upload') is None
        invitation = openreview_client.get_invitations(id='openreview.net/Archive/-/Direct_Upload', expired=True)[0]
        assert invitation.expdate <= openreview.tools.datetime_millis(datetime.datetime.now())

        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation openreview.net/Archive/-/Direct_Upload has expired'):
            uploader_client.post_note_edit(
                invitation='openreview.net/Archive/-/Direct_Upload',
                signatures=['~Uploader_Archive1'],
                note=openreview.api.Note(
                    pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                    content = {
                        'title': { 'value': 'Paper uploaded to the archive' },
                        'abstract': { 'value': 'Paper abstract' },
                        'authors': { 'value': ['Uploader Archive'] },
                        'authorids': { 'value': ['~Uploader_Archive1'] }
                    },
                    license = 'CC BY-SA 4.0'
                )
            )

        request_page(selenium, 'http://localhost:3030/group?id=openreview.net/Archive', uploader_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        alert = header.find_element(By.CSS_SELECTOR, '.alert.alert-warning')
        assert 'Direct upload of publications to the OpenReview Archive is currently disabled.' in alert.text
        assert 'import papers that are representative of your work from DBLP or ORCID' in alert.text
        assert alert.find_element(By.LINK_TEXT, 'profile').get_attribute('href') == 'http://localhost:3030/profile'
        assert alert.find_element(By.LINK_TEXT, 'edit your profile').get_attribute('href') == 'http://localhost:3030/profile/edit'
        assert 'Updating your Expertise' not in header.text
        assert 'OpenReview Archive Direct Upload" button below' not in header.text
        assert 'info@openreview.net' not in header.text
        assert header.find_element(By.LINK_TEXT, 'contact us').get_attribute('href') == 'http://localhost:3030/contact'
        assert selenium.find_elements(By.ID, 'invitation') == []
        assert selenium.find_element(By.CLASS_NAME, 'nav-tabs').find_elements(By.TAG_NAME, 'li') == []

        openreview.profile.ProfileManagement(openreview_client, 'openreview.net').set_archive_invitations()

        assert openreview_client.get_group('openreview.net/Archive').content['direct_upload_enabled']['value'] == True
        assert openreview_client.get_invitation('openreview.net/Archive/-/Direct_Upload').expdate is None

        edit = uploader_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Uploader_Archive1'],
            note=openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper uploaded to the archive' },
                    'abstract': { 'value': 'Paper abstract' },
                    'authors': { 'value': ['Uploader Archive'] },
                    'authorids': { 'value': ['~Uploader_Archive1'] }
                },
                license = 'CC BY-SA 4.0'
            )
        )
        assert openreview_client.get_note(edit['note']['id']).content['title']['value'] == 'Paper uploaded to the archive'

        request_page(selenium, 'http://localhost:3030/group?id=openreview.net/Archive', uploader_client, wait_for_element='header')
        header = selenium.find_element(By.ID, 'header')
        assert header.find_elements(By.CLASS_NAME, 'alert') == []
        assert 'currently disabled' not in header.text
        assert 'OpenReview Archive Direct Upload" button below' in header.text
        assert 'info@openreview.net' not in header.text
        assert header.find_element(By.LINK_TEXT, 'contact us').get_attribute('href') == 'http://localhost:3030/contact'
        assert len(selenium.find_elements(By.ID, 'invitation')) == 1
        tabs = selenium.find_element(By.CLASS_NAME, 'nav-tabs').find_elements(By.TAG_NAME, 'li')
        assert len(tabs) == 2
        assert tabs[0].text == 'Publications'
        assert tabs[1].text == 'Previous Publications'
        notes = selenium.find_element(By.ID, 'publications').find_elements(By.CLASS_NAME, 'note')
        assert len(notes) == 1
        assert notes[0].find_element(By.TAG_NAME, 'h4').text == 'Paper uploaded to the archive'
