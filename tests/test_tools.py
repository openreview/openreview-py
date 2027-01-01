import openreview
import pytest
import datetime
import random
import types
import sys
import os

from openreview import OpenReviewException
from openreview.tools import concurrent_requests
from unittest.mock import MagicMock

class TestTools():
    def test_concurrent_requests(self, openreview_client):
        def post_random_group(number):
            return openreview_client.post_group_edit(
                invitation = 'openreview.net/-/Edit',
                signatures = ['~Super_User1'],
                group = openreview.api.Group(
                    id = f'NewGroup{number}',
                    members = [],
                    signatures = ['~Super_User1'],
                    signatories = ['NewGroup'],
                    readers = ['everyone'],
                    writers =['NewGroup']
                ))

        params = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
        results = openreview.tools.concurrent_requests(post_random_group, params)
        assert len(results) == len(params)

        def get_random_group(number):
            return openreview_client.get_group(f'NewGroup{number}')

        groups = openreview.tools.concurrent_requests(get_random_group, params)
        assert len(groups) == len(params)

        for number, group in enumerate(groups):
            assert group.id == f'NewGroup{number}'

    def test_add_members_to_group(self, openreview_client):
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = 'NewGroup',
                members = [],
                signatures = ['~Super_User1'],
                signatories = ['NewGroup'],
                readers = ['everyone'],
                writers =['NewGroup']
            ))
        new_group = openreview_client.get_group('NewGroup')
        assert new_group

        # Test that add_members_to_group works while passing it a Group object and one member of type string
        posted_group = openreview_client.add_members_to_group(new_group, 'test_subject_x@mail.com')
        assert posted_group
        assert len(posted_group.members) == 1
        assert 'test_subject_x@mail.com' in posted_group.members

        # Test that add_members_to_group works while passing it a Group object and a list of members each of type string
        posted_group = openreview_client.add_members_to_group(posted_group, ['test_subject_y1@mail.com', 'test_subject_y2@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 3
        assert 'test_subject_x@mail.com' in posted_group.members
        assert 'test_subject_y1@mail.com' in posted_group.members
        assert 'test_subject_y2@mail.com' in posted_group.members

        # Test that add_members_to_group works while passing it a Group id string and one member of type string
        posted_group = openreview_client.add_members_to_group(posted_group.id, 'test_subject_x2@mail.com')
        assert posted_group
        assert len(posted_group.members) == 4
        assert 'test_subject_x@mail.com' in posted_group.members
        assert 'test_subject_y1@mail.com' in posted_group.members
        assert 'test_subject_y2@mail.com' in posted_group.members
        assert 'test_subject_x2@mail.com' in posted_group.members

        # Test that add_members_to_group works while passing it a Group id string and a list of members each of type string
        posted_group = openreview_client.add_members_to_group(posted_group, ['test_subject_y2_1@mail.com', 'test_subject_y2_2@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 6
        assert 'test_subject_x@mail.com' in posted_group.members
        assert 'test_subject_y1@mail.com' in posted_group.members
        assert 'test_subject_y2@mail.com' in posted_group.members
        assert 'test_subject_x2@mail.com' in posted_group.members
        assert 'test_subject_y2_1@mail.com' in posted_group.members
        assert 'test_subject_y2_2@mail.com' in posted_group.members

        # Test that adding an existing member should not have any effect
        posted_group = openreview_client.add_members_to_group(posted_group, ['test_subject_y2_1@mail.com', 'test_subject_y2_2@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 6

    def test_remove_members_from_group(self, openreview_client):
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = 'NewGroup',
                members = [],
                signatures = ['~Super_User1'],
                signatories = ['NewGroup'],
                readers = ['everyone'],
                writers =['NewGroup']
            ))
        new_group = openreview_client.get_group('NewGroup')
        assert new_group
        assert len(new_group.members) == 0

        posted_group = openreview_client.add_members_to_group(new_group.id, ['test_subject_x@mail.com', 'test_subject_y@mail.com', 'test_subject_z@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 3

        # Test that remove_members_from_group works while passing it a Group object and one member of type string
        posted_group = openreview_client.remove_members_from_group(posted_group, 'test_subject_x@mail.com')
        assert posted_group
        assert len(posted_group.members) == 2
        assert 'test_subject_x@mail.com' not in posted_group.members

        # Test that remove_members_from_group works while passing it a Group object and and a list of members each of type string
        posted_group = openreview_client.remove_members_from_group(posted_group, ['test_subject_x@mail.com', 'test_subject_y@mail.com', 'test_subject_z@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 0

        posted_group = openreview_client.add_members_to_group(posted_group.id, ['test_subject_a@mail.com', 'test_subject_b@mail.com', 'test_subject_x@mail.com', 'test_subject_y@mail.com', 'test_subject_z@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 5

        # Test that remove_members_from_group works while passing it a Group id string and one member of type string
        posted_group = openreview_client.remove_members_from_group(posted_group.id, 'test_subject_x@mail.com')
        assert posted_group
        assert len(posted_group.members) == 4
        assert 'test_subject_x@mail.com' not in posted_group.members
        assert 'test_subject_a@mail.com' in posted_group.members
        assert 'test_subject_b@mail.com' in posted_group.members
        assert 'test_subject_y@mail.com' in posted_group.members
        assert 'test_subject_z@mail.com' in posted_group.members

        # Test that remove_members_from_group works while passing it a Group id string and a list of members each of type string
        posted_group = openreview_client.remove_members_from_group(posted_group.id, ['test_subject_y@mail.com', 'test_subject_z@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 2
        assert 'test_subject_a@mail.com' in posted_group.members
        assert 'test_subject_b@mail.com' in posted_group.members

        # Test that remove_members_from_group does not affect the group if the input member/members are already not in group.members
        posted_group = openreview_client.remove_members_from_group(posted_group.id, ['test_subject_y@mail.com', 'test_subject_z@mail.com'])
        assert posted_group
        assert len(posted_group.members) == 2
        assert 'test_subject_a@mail.com' in posted_group.members
        assert 'test_subject_b@mail.com' in posted_group.members

    def test_remove_members_from_anonids_group(self, openreview_client):
        group_id = 'AnonTest/Submission1/Area_Chairs'
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = 'AnonTest/Submission1/Secondary_Area_Chairs',
                members = [],
                signatures = ['~Super_User1'],
                signatories = ['AnonTest/Submission1/Secondary_Area_Chairs'],
                readers = ['everyone'],
                writers = ['AnonTest/Submission1/Secondary_Area_Chairs']
            ))
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = group_id,
                members = ['AnonTest/Submission1/Secondary_Area_Chairs'],
                signatures = ['~Super_User1'],
                signatories = [group_id],
                readers = ['everyone'],
                writers = [group_id],
                anonids = True
            ))

        posted_group = openreview_client.add_members_to_group(group_id, 'old_chair@mail.com')
        posted_group = openreview_client.add_members_to_group(group_id, 'new_chair@mail.com')
        assert posted_group.members == ['AnonTest/Submission1/Secondary_Area_Chairs', 'old_chair@mail.com', 'new_chair@mail.com']
        assert len(posted_group.anon_members) == 2

        old_chair_anon_id = posted_group.anon_ids_by_member['old_chair@mail.com']
        new_chair_anon_id = posted_group.anon_ids_by_member['new_chair@mail.com']

        # Removing a member must remove its own anonymous id even if a non-anonymous member precedes it
        posted_group = openreview_client.remove_members_from_group(group_id, 'old_chair@mail.com')
        assert posted_group.members == ['AnonTest/Submission1/Secondary_Area_Chairs', 'new_chair@mail.com']
        assert posted_group.anon_members == [new_chair_anon_id]

        raw_group = openreview_client.get_groups(id=group_id)[0]
        assert old_chair_anon_id not in raw_group.members
        assert new_chair_anon_id in raw_group.members

    # def test_get_all_venues(self, openreview_client):
    #     venues = openreview.tools.get_all_venues(openreview_client)
    #     assert venues, "Venues could not be retrieved"

    def test_iterget_notes(self, openreview_client):
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = 'IterGroup',
                members = [],
                signatures = ['~Super_User1'],
                signatories = ['IterGroup'],
                readers = ['everyone'],
                writers = ['IterGroup']
            ))

        openreview_client.post_invitation_edit(
            invitations = 'openreview.net/-/Edit',
            readers = ['everyone'],
            writers = ['~Super_User1'],
            signatures = ['~Super_User1'],
            invitation = openreview.api.Invitation(
                id = 'IterGroup/-/Submission',
                readers = ['everyone'],
                writers = ['~Super_User1'],
                signatures = ['~Super_User1'],
                invitees = ['everyone'],
                edit = {
                    'readers': ['everyone'],
                    'writers': ['~Super_User1'],
                    'signatures': { 'param': { 'regex': '~.*' } },
                    'note': {
                        'readers': ['everyone'],
                        'writers': ['~Super_User1'],
                        'signatures': ['~Super_User1'],
                        'content': {
                            'title': {
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'regex': '.*'
                                    }
                                }
                            }
                        }
                    }
                }
            )
        )

        note_edit = openreview_client.post_note_edit(
            invitation = 'IterGroup/-/Submission',
            signatures = ['~Super_User1'],
            note = openreview.api.Note(
                content = {
                    'title': { 'value': 'Test Note' }
                }
            )
        )
        assert note_edit

        notes_iterator = openreview.tools.iterget_notes(openreview_client, invitation='IterGroup/-/Submission')
        assert notes_iterator

    def test_get_all_notes(self, openreview_client):
        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = 'GetAllNotes',
                members = [],
                signatures = ['~Super_User1'],
                signatories = ['GetAllNotes'],
                readers = ['everyone'],
                writers = ['GetAllNotes']
            ))

        openreview_client.post_invitation_edit(
            invitations = 'openreview.net/-/Edit',
            readers = ['everyone'],
            writers = ['~Super_User1'],
            signatures = ['~Super_User1'],
            invitation = openreview.api.Invitation(
                id = 'GetAllNotes/-/Submission',
                readers = ['everyone'],
                writers = ['~Super_User1'],
                signatures = ['~Super_User1'],
                invitees = ['everyone'],
                edit = {
                    'readers': ['everyone'],
                    'writers': ['~Super_User1'],
                    'signatures': { 'param': { 'regex': '~.*' } },
                    'note': {
                        'readers': ['everyone'],
                        'writers': ['~Super_User1'],
                        'signatures': ['~Super_User1'],
                        'content': {
                            'title': {
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'regex': '.*'
                                    }
                                }
                            }
                        }
                    }
                }
            )
        )

        def post_note(number):
            openreview_client.post_note_edit(
                invitation = 'GetAllNotes/-/Submission',
                signatures = ['~Super_User1'],
                note = openreview.api.Note(
                    content = {
                        'title': { 'value': 'Test Note ' + str(number) }
                    }
                )
            )

        num_array = range(1, 1334)
        openreview.tools.concurrent_requests(post_note, num_array)

        notes = openreview_client.get_all_notes(invitation='GetAllNotes/-/Submission')
        assert notes
        assert len(notes) == 1333

        selected_notes = openreview_client.get_all_notes(invitation='GetAllNotes/-/Submission', select='content.title')
        assert len(selected_notes) == 1333
        assert { note.id for note in selected_notes } == { note.id for note in notes }
        assert { note.content['title']['value'] for note in selected_notes } == { 'Test Note ' + str(number) for number in num_array }
        assert all(note.cdate is None for note in selected_notes)

    def test_get_preferred_name(self, openreview_client, test_client):
        superuser_profile = openreview_client.get_profile('test@mail.com')
        preferred_name = openreview.tools.get_preferred_name(superuser_profile)
        assert preferred_name, "preferred name not found"
        assert preferred_name == 'SomeFirstName User'

    def test_create_authorid_profiles(self, openreview_client):
        authors = [
            'Ada Lovelace',
            'Alan Turing',
            'Edsger W. Dijkstra',
            'Grace Hopper',
        ]

        authorids = [
            'ada@lovelacemanor.org',
            'turing@princeton.edu',
            'ed.dijkstra@uva.nl',
            'ghopper@yale.edu',
        ]

        note = openreview.api.Note.from_json({
            'id': 'MOCK_NOTE',
            'content': {
                'authors': {'value': authors},
                'authorids': {'value': authorids},
            }
        })

        openreview.tools.create_authorid_profiles(openreview_client, note)

        for author, email in zip(authors, authorids):
            result = openreview_client.search_profiles(term=author)
            assert any([email in p.content['emails'] for p in result])

    def test_subdomains(self):
        # ensure that two part top-level domains are handled appropriately
        # e.g. "edu.cn", "ac.uk"
        assert openreview.tools.subdomains('mails.tsinghua.edu.cn') == ['mails.tsinghua.edu.cn', 'tsinghua.edu']
        assert openreview.tools.subdomains('robots.ox.ac.uk') == ['oxford.ac.uk', 'robots.ox.ac.uk']
        assert openreview.tools.subdomains('eng.ox.ac.uk') == ['eng.ox.ac.uk', 'oxford.ac.uk']
        assert openreview.tools.subdomains('ground.ai') == ['ground.ai']
        assert openreview.tools.subdomains('cs.umass.edu') == ['cs.umass.edu', 'umass.edu']
        assert openreview.tools.subdomains('   ') == []

    def test_post_bulk_edges_from_iterator(self):
        client = MagicMock()
        openreview.tools.post_bulk_edges_from_iterator(client, iter([]), batch_size=3)
        client.post_edges.assert_not_called()

        client = MagicMock()
        openreview.tools.post_bulk_edges_from_iterator(client, (edge for edge in range(6)), batch_size=3)
        assert [call.args[0] for call in client.post_edges.call_args_list] == [[0, 1, 2], [3, 4, 5]]

        client = MagicMock()
        openreview.tools.post_bulk_edges_from_iterator(client, (edge for edge in range(7)), batch_size=3)
        assert [call.args[0] for call in client.post_edges.call_args_list] == [[0, 1, 2], [3, 4, 5], [6]]

        client = MagicMock()
        openreview.tools.post_bulk_edges_from_iterator(client, [0, 1], batch_size=3)
        assert [call.args[0] for call in client.post_edges.call_args_list] == [[0, 1]]

    def test_progress_bar(self, monkeypatch, capsys):
        progress = openreview.tools.progress_bar(total=4, desc='Loading', mininterval=0, miniters=1)
        assert type(progress) is openreview.tools.PercentageProgress
        for _ in range(4):
            progress.update(1)
        progress.close()
        output = capsys.readouterr().out
        assert '\r' not in output
        lines = output.splitlines()
        assert all(line.startswith('Loading: ') for line in lines)
        assert [line.split()[1:3] for line in lines] == [['0%', '0/4'], ['25%', '1/4'], ['50%', '2/4'], ['75%', '3/4'], ['100%', '4/4']]

        master, slave = os.openpty()
        with open(slave, 'w') as terminal, monkeypatch.context() as patch:
            patch.setattr(sys, 'stderr', terminal)
            progress = openreview.tools.progress_bar(total=4, desc='Loading')
            assert type(progress) is openreview.tools.tqdm
            progress.close()
        os.close(master)

        with monkeypatch.context() as patch:
            patch.setitem(sys.modules, 'ipykernel', types.ModuleType('ipykernel'))
            progress = openreview.tools.progress_bar(total=4, desc='Loading')
            assert type(progress) is openreview.tools.tqdm
            progress.close()
        capsys.readouterr()

        for value in openreview.tools.PercentageProgress(range(10), desc='Stopping', step=25, mininterval=0, miniters=1):
            if value == 4:
                break
        lines = capsys.readouterr().out.splitlines()
        assert [line.split()[1:3] for line in lines] == [['0%', '0/10'], ['30%', '3/10'], ['40%', '4/10']]

        progress = openreview.tools.progress_bar(desc='Counting', unit='edges', mininterval=0, miniters=1)
        progress.update(5)
        progress.update(5)
        progress.close()
        lines = capsys.readouterr().out.splitlines()
        assert [line.split()[1] for line in lines] == ['0', '10']

        client = MagicMock()
        openreview.tools.post_bulk_edges_from_iterator(client, (edge for edge in range(6)), batch_size=3, total=6)
        assert [call.args[0] for call in client.post_edges.call_args_list] == [[0, 1, 2], [3, 4, 5]]
        lines = capsys.readouterr().out.splitlines()
        assert lines[0].split()[2:4] == ['0%', '0/6']
        assert lines[-1].split()[2:4] == ['100%', '6/6']

    def test_replace_members_with_ids(self, openreview_client, test_client):
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        test_client.post_profile(openreview.Profile(
            referent='~SomeFirstName_User1',
            signatures = ['~SomeFirstName_User1'],
            content={
                'names': [
                    {
                    'first': 'Another',
                    'last': 'Name'
                    }
                ],
                'emails': ['alternate@mail.com']
            }
        ))

        profile = openreview_client.get_profile('~SomeFirstName_User1')
        assert len(profile.content['names']) == 2
        assert profile.content['names'][1]['first'] == 'Another'
        assert profile.content['names'][1]['last'] == 'Name'
        assert profile.content['names'][1]['username'] == '~Another_Name1'

        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(id='test.org',
            readers=['everyone'],
            writers=['~Super_User1'],
            signatures=['~Super_User1'],
            signatories=['~Super_User1'],
            members=['test@mail.com', '~SomeFirstName_User1', '~Another_Name1', 'NewGroup']
        ))
        posted_group = openreview_client.get_group('test.org')
        assert posted_group

        ## replace_members_with_ids dedupes through a set on the V2 path, so member order is not preserved
        replaced_group = openreview.tools.replace_members_with_ids(openreview_client, posted_group)
        assert replaced_group
        assert sorted(replaced_group.members) == sorted(['~SomeFirstName_User1', 'NewGroup'])

        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(id='test.org',
            readers=['everyone'],
            writers=['~Super_User1'],
            signatures=['~Super_User1'],
            signatories=['~Super_User1'],
            members=['~Super_User1', '~Another_Name1', 'noprofile@mail.com']
        ))
        posted_group = openreview_client.get_group('test.org')
        replaced_group = openreview.tools.replace_members_with_ids(openreview_client, posted_group)
        assert replaced_group
        assert sorted(replaced_group.members) == sorted(['~Super_User1', '~SomeFirstName_User1', 'noprofile@mail.com'])

        # Test to assert that an exception is raised while running replace members on a group has a member that is an invalid profile
        ## The V2 API refuses to add a member whose group does not exist, so the invalid member is set
        ## on the in-memory group. replace_members_with_ids raises before it would post anything.
        invalid_member_group = openreview_client.get_group('test.org')
        invalid_member_group.members = invalid_member_group.members + ['~Invalid_Profile1']
        assert len(invalid_member_group.members) == 4
        assert '~Invalid_Profile1' in invalid_member_group.members

        with pytest.raises(OpenReviewException) as ex:
            replaced_group = openreview.tools.replace_members_with_ids(openreview_client, invalid_member_group)

        assert 'Profile Not Found' in ex.value.args[0]

        ## Replace emails with only profile with confirmed emails
        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(id='test.org',
            readers=['everyone'],
            writers=['~Super_User1'],
            signatures=['~Super_User1'],
            signatories=['~Super_User1'],
            members=['~Super_User1', 'alternate@mail.com', 'noprofile@mail.com']
        ))
        posted_group = openreview_client.get_group('test.org')
        replaced_group = openreview.tools.replace_members_with_ids(openreview_client, posted_group)
        assert replaced_group
        assert sorted(replaced_group.members) == sorted(['~Super_User1', 'alternate@mail.com', 'noprofile@mail.com'])

    def test_get_profile_info(self, helpers):

        profile1 = openreview.Profile(
            id = '~Test_Conflict1',
            content = {
                'emails': ['user@cmu.edu', 'wrong_email'],
                'history': [{
                    'institution': {
                        'domain': '126.com'
                    }
                }]
            }
        )

        ## Domains come from the institution history only, the email domains are ignored
        info = openreview.tools.get_profile_info(profile1)
        assert 'emails' not in info
        assert info['domains'] == set(['126.com'])
        assert info['id'] == '~Test_Conflict1'
        assert info['relations'] == set([])
        assert info['publications'] == set([])

        profile1 = openreview.Profile(
            id = '~Test_Conflict1',
            content = {
                'emails': ['user@cmu.edu', 'wrong_email'],
                'history': [{
                    'institution': {
                        'domain': '126.com'
                    }
                }],
                'publications': [openreview.Note(
                    id='1234',
                    invitation='',
                    readers=[],
                    writers=[],
                    signatures=[],
                    cdate=999999999999999,
                    content={
                        'year': '12023'
                    }
                )],
            }
        )

        info = openreview.tools.get_profile_info(profile1)
        assert 'emails' not in info
        assert info['domains'] == set(['126.com'])
        assert info['id'] == '~Test_Conflict1'
        assert info['relations'] == set([])
        assert info['publications'] == set([])

        ## No policy reads the profile emails, not even when the institution history is empty
        no_history_profile = openreview.Profile(
            id = '~Test_Conflict4',
            content = {
                'emails': ['user4@cmu.edu']
            }
        )
        assert openreview.tools.get_profile_info(no_history_profile)['domains'] == set()
        assert openreview.tools.get_neurips_profile_info(no_history_profile)['domains'] == set()
        assert openreview.tools.get_comprehensive_profile_info(no_history_profile)['domains'] == set()

        no_history_coauthor = openreview.Profile(
            id = '~Test_Conflict5',
            content = {
                'emails': ['user5@cmu.edu']
            }
        )
        assert openreview.tools.get_conflicts([no_history_coauthor], no_history_profile) == []
        assert openreview.tools.get_conflicts([no_history_coauthor], no_history_profile, policy='NeurIPS') == []
        assert openreview.tools.get_conflicts([no_history_coauthor], no_history_profile, policy='Comprehensive') == []

        ## A member without a profile is identified by an email, every policy uses the domain of that email id
        email_only_profile = openreview.Profile(
            id = 'user6@cmu.edu',
            content = {
                'emails': ['user6@cmu.edu'],
                'preferredEmail': 'user6@cmu.edu',
                'emailsConfirmed': ['user6@cmu.edu'],
                'names': []
            }
        )
        assert openreview.tools.get_profile_info(email_only_profile)['domains'] == set(['cmu.edu'])
        assert openreview.tools.get_neurips_profile_info(email_only_profile)['domains'] == set(['cmu.edu'])
        assert openreview.tools.get_comprehensive_profile_info(email_only_profile)['domains'] == set(['cmu.edu'])

        cmu_profile = openreview.Profile(
            id = '~Test_Conflict6',
            content = {
                'history': [{
                    'position': 'Professor',
                    'institution': { 'domain': 'cmu.edu' },
                    'start': 2015,
                    'end': None
                }]
            }
        )
        assert openreview.tools.get_conflicts([cmu_profile], email_only_profile) == ['cmu.edu']
        assert openreview.tools.get_conflicts([cmu_profile], email_only_profile, policy='NeurIPS') == ['cmu.edu']
        assert openreview.tools.get_conflicts([cmu_profile], email_only_profile, policy='Comprehensive') == ['cmu.edu']
        assert openreview.tools.get_conflicts([email_only_profile], cmu_profile) == ['cmu.edu']


    def test_get_conflicts(self, openreview_client, helpers):

        helpers.create_user('user@gmail.com', 'First', 'Last')
        user_profile = openreview_client.get_profile(email_or_id='user@gmail.com')

        conflicts = openreview.tools.get_conflicts([user_profile], user_profile)
        assert conflicts
        assert conflicts[0] == '~First_Last1'

        helpers.create_user('user@qq.com', 'First', 'Last')
        user_profile = openreview_client.get_profile(email_or_id='user@qq.com')

        conflicts = openreview.tools.get_conflicts([user_profile], user_profile)
        assert conflicts
        assert conflicts[0] == '~First_Last2'

        helpers.create_user('user2@qq.com', 'First', 'Last')
        user2_profile = openreview_client.get_profile(email_or_id='user2@qq.com')

        conflicts = openreview.tools.get_conflicts([user2_profile], user_profile)
        assert len(conflicts) == 0

        user2_profile.content['relations'] = [{
            'relation': 'Advisor',
            'name': 'First Last',
            'username': '~First_Last2',
            'start': 2015,
            'end': None
        },
        {
            'relation': 'Coauthor',
            'name': 'Some NAme',
            'email': 'test@mail.com',
            'start': 2015,
            'end': None
        }]
        user2_profile.content['dblp'] = 'https://dblp.org/pid/l/Last:First'
        user2_profile.content['history'] = [{
            'position': 'Professor',
            'institution': {
                'country': 'US',
                'domain': 'cmu.edu',
                'name': 'Carnegie Mellon University'
            },
            'start': 2015,
            'end': None
        }]
        user2_profile = openreview_client.post_profile(user2_profile)

        conflicts = openreview.tools.get_conflicts([user2_profile], user_profile)
        
        assert len(conflicts) == 1
        assert conflicts[0] == '~First_Last2'

        conflicts = openreview.tools.get_conflicts([user_profile], user2_profile)

        assert len(conflicts) == 1
        assert conflicts[0] == '~First_Last2'

        test_profile = openreview.tools.get_profiles(openreview_client, ['test@mail.com'], with_relations=True)[0]
        user_profiles = openreview.tools.get_profiles(openreview_client, ['user2@qq.com'], with_relations=True)
        conflicts = openreview.tools.get_conflicts(user_profiles, test_profile, policy='NeurIPS', n_years=5)

        assert len(conflicts) == 1
        assert conflicts[0] == '~SomeFirstName_User1'

        user_profile = openreview_client.get_profile(email_or_id='user@qq.com')
        user2_profile = openreview_client.get_profile(email_or_id='user2@qq.com')

        openreview.tools.get_conflicts([user2_profile], user_profile)

        profile1 = openreview.Profile(
            id = '~Test_Conflict1',
            content = {
                'emails': ['user@cmu.edu'],
                'history': [{
                    'institution': {
                        'domain': '126.com'
                    }
                }]
            }
        )

        profile2 = openreview.Profile(
            id = '~Test_Conflict2',
            content = {
                'emails': ['user2@126.com', 'wrong_email'],
                'history': [
                    {
                        'institution': {
                            'domain': 'cmu.edu'
                        }
                    },
                    {
                        'institution': {
                            'domain': 'umass.edu'
                        }
                    }
                ]
            }
        )

        intern_profile = openreview.Profile(
            id='~Test_Conflict3',
            content={
                'emails': ['user3@345.com', 'wrong_email'],
                'history': [{
                    'position': 'Intern',
                    'institution': {
                        'domain': 'umass.edu'
                    }
                },
                {
                    'position': None,
                    'institution': {
                        'domain': 'cmu.edu'
                    }
                }
                ]
            }
        )

        coworker_profile = openreview.Profile(
            id='~Test_Coworker1',
            content={
                'emails': ['user3@345.com', 'wrong_email'],
                'history': [{
                    'position': 'Intern',
                    'institution': {
                        'domain': 'mit.edu'
                    }
                }
                ],
                'relations': [{
                    'relation': 'Advisor',
                    'name': 'First Last',
                    'username': '~Test_Conflict3',
                    'start': 2015,
                    'end': 2017
                },
                {
                    'relation': 'Coworker',
                    'name': 'Some NAme',
                    'username': '~Test_Conflict2',
                    'start': 2015,
                    'end': 2016                    
                }]
            }
        )        

        conflicts = openreview.tools.get_conflicts([profile1, intern_profile], profile2)
        assert len(conflicts) == 2
        assert 'cmu.edu' in conflicts
        assert 'umass.edu' in conflicts

        neurips_conflicts = openreview.tools.get_conflicts([intern_profile], profile2, policy='NeurIPS')
        assert len(neurips_conflicts) == 1
        assert 'cmu.edu' in neurips_conflicts

        neurips_conflicts = openreview.tools.get_conflicts([coworker_profile], profile2, policy='NeurIPS')
        assert len(neurips_conflicts) == 1
        assert '~Test_Conflict2' in neurips_conflicts 

        neurips_conflicts = openreview.tools.get_conflicts([coworker_profile], profile2, policy='NeurIPS', n_years=5)
        assert len(neurips_conflicts) == 0

        neurips_conflicts = openreview.tools.get_conflicts([coworker_profile], intern_profile, policy='NeurIPS')
        assert len(neurips_conflicts) == 1
        assert '~Test_Conflict3' in neurips_conflicts 

        neurips_conflicts = openreview.tools.get_conflicts([coworker_profile], intern_profile, policy='NeurIPS', n_years=5)
        assert len(neurips_conflicts) == 1
        assert '~Test_Conflict3' in neurips_conflicts                        

        conflicts = openreview.tools.get_conflicts([intern_profile], profile2, policy='Comprehensive')
        assert len(conflicts) == 2
        assert 'cmu.edu' in conflicts
        assert 'umass.edu' in conflicts

        conflicts = openreview.tools.get_conflicts([coworker_profile], profile2, policy='Comprehensive')
        assert len(conflicts) == 1
        assert '~Test_Conflict2' in conflicts 

        conflicts = openreview.tools.get_conflicts([coworker_profile], profile2, policy='Comprehensive', n_years=5)
        assert len(conflicts) == 0

        conflicts = openreview.tools.get_conflicts([coworker_profile], intern_profile, policy='Comprehensive')
        assert len(conflicts) == 1
        assert '~Test_Conflict3' in conflicts 

        conflicts = openreview.tools.get_conflicts([coworker_profile], intern_profile, policy='Comprehensive', n_years=5)
        assert len(conflicts) == 1
        assert '~Test_Conflict3' in conflicts 

        conflicts = openreview.tools.get_conflicts([profile1, intern_profile], profile2, policy=openreview.tools.get_profile_info)
        assert len(conflicts) == 2
        assert 'cmu.edu' in conflicts
        assert 'umass.edu' in conflicts

        neurips_conflicts = openreview.tools.get_conflicts([intern_profile], profile2, policy=openreview.tools.get_neurips_profile_info)
        assert len(neurips_conflicts) == 1
        assert 'cmu.edu' in conflicts

        conflicts = openreview.tools.get_conflicts([profile1, intern_profile], profile2, policy=openreview.tools.get_comprehensive_profile_info)
        assert len(conflicts) == 2
        assert 'cmu.edu' in conflicts
        assert 'umass.edu' in conflicts

        def cmu_is_a_never_conflict(profile, n_years=None):
            domains = set()
            relations = set()
            publications = set()

            ## Institution section
            for history in profile.content.get('history', []):
                try:
                    end = int(history.get('end', 0) or 0)
                except:
                    end = 0
                if not end:
                    domain = history.get('institution', {}).get('domain', '')
                    if domain != 'cmu.edu':
                        domains.add(domain)

            return {
                'id': profile.id,
                'domains': domains,
                'relations': relations,
                'publications': publications
            }

        conflicts = openreview.tools.get_conflicts([profile1, intern_profile], profile2, policy=cmu_is_a_never_conflict)
        assert len(conflicts) == 1
        assert 'umass.edu' in conflicts

    def test_independent_researcher_conflicts(self):

        ## Two profiles that both declare to be independent researchers should not
        ## conflict with each other through the independent-researcher.org domain
        independent1 = openreview.Profile(
            id='~Independent_One1',
            content={
                'emails': ['independent_one@gmail.com'],
                'history': [{
                    'institution': {
                        'domain': 'independent-researcher.org'
                    }
                }]
            }
        )

        independent2 = openreview.Profile(
            id='~Independent_Two1',
            content={
                'emails': ['independent_two@gmail.com'],
                'history': [{
                    'institution': {
                        'domain': 'independent-researcher.org'
                    }
                }]
            }
        )

        conflicts = openreview.tools.get_conflicts([independent1], independent2)
        assert len(conflicts) == 0

        conflicts = openreview.tools.get_conflicts([independent1], independent2, policy='NeurIPS')
        assert len(conflicts) == 0

        conflicts = openreview.tools.get_conflicts([independent1], independent2, policy='Comprehensive')
        assert len(conflicts) == 0

        ## A real shared institution domain should still be detected as a conflict
        independent_and_affiliated = openreview.Profile(
            id='~Independent_Three1',
            content={
                'emails': ['independent_three@gmail.com'],
                'history': [
                    {
                        'institution': {
                            'domain': 'independent-researcher.org'
                        }
                    },
                    {
                        'institution': {
                            'domain': 'cmu.edu'
                        }
                    }
                ]
            }
        )

        affiliated = openreview.Profile(
            id='~Affiliated_One1',
            content={
                'emails': ['affiliated_one@gmail.com'],
                'history': [{
                    'institution': {
                        'domain': 'cmu.edu'
                    }
                }]
            }
        )

        conflicts = openreview.tools.get_conflicts([independent_and_affiliated], affiliated)
        assert len(conflicts) == 1
        assert 'cmu.edu' in conflicts

        ## The independent researcher domain should still be ignored even when another
        ## institution is shared
        conflicts = openreview.tools.get_conflicts([independent_and_affiliated], independent1)
        assert len(conflicts) == 0

    def test_group(self, openreview_client):

        assert openreview.tools.get_group(openreview_client, '~Super_User1')
        assert openreview.tools.get_group(openreview_client, '~Super_User2') == None

        guest_client = openreview.api.OpenReviewClient()

        assert openreview.tools.get_group(guest_client, '~Super_User1') is None

    def test_get_profiles_as_dict(self, openreview_client, test_client):
        
        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit', 
            signatures = ['~Super_User1'], 
            group = openreview.api.Group(
                id = '~SomeFirstName_User1', 
                members = {
                    'add': ['alternate@mail.com']
                },
                signatures = ['~Super_User1']
            )
        )

        openreview_client.post_group_edit(invitation = 'openreview.net/-/Edit', 
            signatures = ['~Super_User1'], 
            group = openreview.api.Group(
                id = 'alternate@mail.com', 
                members = {
                    'add': ['~SomeFirstName_User1']
                },
                signatures = ['~Super_User1']
            )
        )        
        
        
        profiles = openreview.tools.get_profiles(
            openreview_client, ids_or_emails=['~SomeFirstName_User1', '~Another_Name1', 'user@gmail.com', 'test_user@mail.com', 'test@mail.com', 'alternate@mail.com', '~Test_Name1'], as_dict=True
        )

        assert isinstance(profiles, dict)
        assert profiles['~SomeFirstName_User1']
        assert profiles['~Another_Name1']
        assert profiles['~SomeFirstName_User1'].id == profiles['~Another_Name1'].id
        assert profiles['user@gmail.com']
        assert profiles['test@mail.com'].id == '~SomeFirstName_User1'
        assert profiles['alternate@mail.com'].id == '~SomeFirstName_User1'
        assert profiles['test_user@mail.com'].id == 'test_user@mail.com'
        assert profiles['~Test_Name1'] is None

    def test_get_profiles_aliases_share_publications_and_relations(self, openreview_client):

        openreview_client.post_group_edit(
            invitation = 'openreview.net/-/Edit',
            signatures = ['~Super_User1'],
            group = openreview.api.Group(
                id = 'ProfileAliases',
                members = [],
                signatures = ['~Super_User1'],
                signatories = ['ProfileAliases'],
                readers = ['everyone'],
                writers = ['ProfileAliases']
            ))

        openreview_client.post_invitation_edit(
            invitations = 'openreview.net/-/Edit',
            readers = ['everyone'],
            writers = ['~Super_User1'],
            signatures = ['~Super_User1'],
            invitation = openreview.api.Invitation(
                id = 'ProfileAliases/-/Submission',
                readers = ['everyone'],
                writers = ['~Super_User1'],
                signatures = ['~Super_User1'],
                invitees = ['everyone'],
                edit = {
                    'readers': ['everyone'],
                    'writers': ['~Super_User1'],
                    'signatures': { 'param': { 'regex': '~.*' } },
                    'note': {
                        'readers': ['everyone'],
                        'writers': ['~Super_User1'],
                        'signatures': ['~Super_User1'],
                        'content': {
                            'title': {
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'regex': '.*'
                                    }
                                }
                            },
                            'authorids': {
                                'value': {
                                    'param': {
                                        'type': 'string[]',
                                        'regex': '~.*'
                                    }
                                }
                            }
                        }
                    }
                }
            )
        )

        note_edit = openreview_client.post_note_edit(
            invitation = 'ProfileAliases/-/Submission',
            signatures = ['~Super_User1'],
            note = openreview.api.Note(
                content = {
                    'title': { 'value': 'Paper by a profile with two confirmed emails' },
                    'authorids': { 'value': ['~SomeFirstName_User1', '~First_Last1'] }
                }
            )
        )
        publication_id = note_edit['note']['id']

        profile = openreview_client.get_profile('~SomeFirstName_User1')
        profile.content['relations'] = profile.content.get('relations', []) + [{
            'relation': 'Coauthor',
            'name': 'First Last',
            'email': 'user@gmail.com',
            'start': 2020,
            'end': None
        }]
        openreview_client.post_profile(profile)

        profiles = openreview.tools.get_profiles(
            openreview_client,
            ['test@mail.com', 'alternate@mail.com', '~Another_Name1'],
            with_publications=True,
            with_relations=True,
            as_dict=True,
            publications_select=openreview.tools.CONFLICT_PUBLICATION_FIELDS
        )
        profile = profiles['~Another_Name1']
        assert profile.id == '~SomeFirstName_User1'
        assert profiles['test@mail.com'] is profile
        assert profiles['alternate@mail.com'] is profile
        assert publication_id in [publication.id for publication in profile.content['publications']]
        coauthor_relation = [relation for relation in profile.content['relations'] if relation.get('email') == 'user@gmail.com'][0]
        assert coauthor_relation['profile_id'] == '~First_Last1'

        for ids_or_emails in [['test@mail.com'], ['alternate@mail.com'], ['~Another_Name1'], ['~SomeFirstName_User1'], ['alternate@mail.com', 'test@mail.com', '~SomeFirstName_User1']]:
            profiles = openreview.tools.get_profiles(
                openreview_client,
                ids_or_emails,
                with_publications=True,
                with_relations=True,
                as_dict=True,
                publications_select=openreview.tools.CONFLICT_PUBLICATION_FIELDS
            )
            for id_or_email in ids_or_emails:
                profile = profiles[id_or_email]
                assert profile.id == '~SomeFirstName_User1'
                assert publication_id in [publication.id for publication in profile.content['publications']]
                assert '~First_Last1' in [relation.get('profile_id') for relation in profile.content['relations']]
                profile_info = openreview.tools.info_function_builder(openreview.tools.get_profile_info)(profile)
                assert publication_id in profile_info['publications']
                assert '~First_Last1' in profile_info['relations']

        for emails in [['test@mail.com', 'alternate@mail.com'], ['alternate@mail.com', 'test@mail.com']]:
            profiles_info = openreview.tools.get_profiles_info(openreview_client, emails + ['~SomeFirstName_User1', '~Another_Name1'], batch_size=2)
            info = profiles_info['~SomeFirstName_User1']
            assert info['id'] == '~SomeFirstName_User1'
            assert publication_id in info['publications']
            assert '~First_Last1' in info['relations']
            assert profiles_info['test@mail.com'] is info
            assert profiles_info['alternate@mail.com'] is info
            assert profiles_info['~Another_Name1'] is info

        profile = openreview.tools.get_profiles(openreview_client, ['~SomeFirstName_User1'], with_publications=True, publications_select='cdate,content.year')[0]
        publication_ids = [publication.id for publication in profile.content['publications']]
        assert publication_ids.count(publication_id) == 1
        assert len(publication_ids) == len(set(publication_ids))
        assert all(publication.cdate for publication in profile.content['publications'])

    def test_filter_by_publications(self, test_client):
        
        publications = [
            openreview.Note(
                id = '1',
                pdate = openreview.tools.datetime_millis(datetime.datetime(2014, 4, 30)),
                content = {
                    'year': '2017'
                },
                invitation = 'test/-/Submission',
                readers=[],
                writers=[],
                signatures=[]
            ),
            openreview.Note(
                id = '2',
                tcdate = openreview.tools.datetime_millis(datetime.datetime(2015, 4, 30)),
                content = {

                },
                invitation = 'test/-/Submission',
                readers=[],
                writers=[],
                signatures=[]
            ),
            openreview.Note(
                id = '3',
                cdate = openreview.tools.datetime_millis(datetime.datetime(2016, 4, 30)),
                content = {

                },
                invitation = 'test/-/Submission',
                readers=[],
                writers=[],
                signatures=[]
            ),
            openreview.Note(
                id = '4',
                content = {
                    'year': '2017'
                },
                invitation = 'test/-/Submission',
                readers=[],
                writers=[],
                signatures=[]
            ),
            openreview.api.Note(
                id = '5',
                content = {
                    'year': { 'value': 2017 }
                }
            ),
            openreview.api.Note(
                id = '6',
                pdate = 111111111111111111111,
                content = {
                    'year': { 'value': 2018 }
                }
            )
        ]

        filtered_publications = openreview.tools.filter_publications_by_year(publications, 2013)
        assert len(filtered_publications) == 6
        
        filtered_publications = openreview.tools.filter_publications_by_year(publications, 2014)
        assert len(filtered_publications) == 5
        
        filtered_publications = openreview.tools.filter_publications_by_year(publications, 2015)
        assert len(filtered_publications) == 4

        filtered_publications = openreview.tools.filter_publications_by_year(publications, 2016)
        assert len(filtered_publications) == 3

        filtered_publications = openreview.tools.filter_publications_by_year(publications, 2017)
        assert len(filtered_publications) == 1

        filtered_publications = openreview.tools.filter_publications_by_year(publications, 2018)
        assert len(filtered_publications) == 0

        publications_without_content = [
            openreview.api.Note(
                id = '7',
                cdate = openreview.tools.datetime_millis(datetime.datetime(2016, 4, 30))
            )
        ]
        assert openreview.tools.filter_publications_by_year(publications_without_content, 2015) == {'7'}
        assert openreview.tools.filter_publications_by_year(publications_without_content, 2016) == set()

    def test_percentile_empty_data_raises(self):
        with pytest.raises(ValueError, match="data must be non-empty"):
            openreview.tools.percentile([], 50)

    def test_percentile_single_element(self):
        assert openreview.tools.percentile([42], 0) == 42
        assert openreview.tools.percentile([42], 50) == 42
        assert openreview.tools.percentile([42], 100) == 42

    def test_percentile_two_elements_boundaries(self):
        assert openreview.tools.percentile([10, 20], 0) == 10
        assert openreview.tools.percentile([10, 20], 100) == 20

    def test_percentile_two_elements_interpolation(self):
        assert openreview.tools.percentile([10, 20], 50) == 15.0
        assert openreview.tools.percentile([10, 20], 25) == 12.5
        assert openreview.tools.percentile([10, 20], 75) == 17.5

    def test_percentile_linear_interpolation(self):
        # For [0, 1, 2, 3, 4], percentile 10 => index 0.4 => 0 + 0.4*(1-0) = 0.4
        data = [0, 1, 2, 3, 4]
        assert openreview.tools.percentile(data, 10) == pytest.approx(0.4)
        assert openreview.tools.percentile(data, 50) == pytest.approx(2.0)
        assert openreview.tools.percentile(data, 90) == pytest.approx(3.6)

    def test_percentile_unsorted_input(self):
        assert openreview.tools.percentile([4, 2, 0, 3, 1], 50) == pytest.approx(2.0)

    def test_percentile_duplicates(self):
        assert openreview.tools.percentile([5, 5, 5, 5], 50) == 5
        assert openreview.tools.percentile([5, 5, 5, 5], 0) == 5
        assert openreview.tools.percentile([5, 5, 5, 5], 100) == 5

    def test_percentile_float_percent(self):
        data = [10, 20, 30, 40, 50]
        result = openreview.tools.percentile(data, 33.3)
        # index = 0.333 * 4 = 1.332 => 20 + 0.332 * (30-20) = 23.32
        assert result == pytest.approx(23.32)

    def test_percentile_matches_numpy(self):
        """Verify against known numpy.percentile results for a representative dataset."""
        data = [14, 27, 3, 88, 45, 62, 9, 71, 33, 56]
        # sorted: [3, 9, 14, 27, 33, 45, 56, 62, 71, 88]
        expected = {
            0: 3.0,
            10: 8.4,       # idx=0.9 => 3 + 0.9*(9-3) = 8.4
            25: 17.25,     # idx=2.25 => 14 + 0.25*(27-14) = 17.25
            50: 39.0,      # idx=4.5 => 33 + 0.5*(45-33) = 39.0
            75: 60.5,      # idx=6.75 => 56 + 0.75*(62-56) = 60.5
            90: 72.7,      # idx=8.1 => 71 + 0.1*(88-71) = 72.7
            100: 88.0,
        }
        for p, exp in expected.items():
            assert openreview.tools.percentile(data, p) == pytest.approx(exp, abs=1e-9), (
                f"percentile({data}, {p}) expected {exp}, got {openreview.tools.percentile(data, p)}"
            )

    def test_percentile_large_dataset(self):
        data = list(range(101))  # 0..100
        # For [0..100], percentile p should equal p (since index = p/100 * 100 = p)
        assert openreview.tools.percentile(data, 0) == 0
        assert openreview.tools.percentile(data, 50) == 50
        assert openreview.tools.percentile(data, 99) == 99
        assert openreview.tools.percentile(data, 100) == 100

    def test_percentile_negative_values(self):
        data = [-10, -5, 0, 5, 10]
        assert openreview.tools.percentile(data, 50) == pytest.approx(0.0)
        assert openreview.tools.percentile(data, 0) == -10
        assert openreview.tools.percentile(data, 100) == 10

    def test_percentile_float_data(self):
        data = [0.1, 0.2, 0.3, 0.4, 0.5]
        assert openreview.tools.percentile(data, 50) == pytest.approx(0.3)

    @pytest.mark.parametrize('start_date, expected', [
        (1830215870754, 1830215870754),
        ('Dec 01 2023', datetime.datetime(2023, 12, 1)),
        ('TBD', None),
        ('', None),
        (None, None),
    ])
    def test_get_venue_start_date_millis(self, start_date, expected):
        assert openreview.tools.get_venue_start_date_millis(start_date) == openreview.tools.datetime_millis(expected)
