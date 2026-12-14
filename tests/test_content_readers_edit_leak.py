import openreview


class TestContentReadersEditLeak():
    '''A content field whose readers are a param const list operation, { 'param': { 'const': { 'add': [...] } } }, is
    hidden on the note from users who aren't its readers. Each note edit stores the list operation { 'add': [...] }
    as the field readers instead of the resulting list, and the API shows a content field whose readers aren't a list
    to everyone who can read the edit, so the restricted value can be read through the note edits.'''

    invitation_id = 'openreview.net/-/Content_Readers_Leak'
    secret_readers_id = 'openreview.net/Content_Readers_Leak/Secret_Readers'

    def test_setup(self, openreview_client, helpers):

        helpers.create_user('content_leak_reader@mail.com', 'Content Leak', 'Reader')

        ## the notes and their edits are public, the secret field is restricted to the secret readers group
        openreview_client.post_invitation_edit(
            invitations='openreview.net/-/Edit',
            readers=['openreview.net'],
            writers=['openreview.net'],
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id=self.invitation_id,
                readers=['everyone'],
                writers=['openreview.net'],
                signatures=['~Super_User1'],
                invitees=['openreview.net'],
                edit={
                    'readers': ['everyone'],
                    'signatures': { 'param': { 'regex': '.+' } },
                    'writers': ['openreview.net'],
                    'note': {
                        'readers': ['everyone'],
                        'signatures': ['${3/signatures}'],
                        'writers': ['openreview.net'],
                        'content': {
                            'title': { 'value': { 'param': { 'type': 'string', 'regex': '.*' } } },
                            'secret': {
                                'value': { 'param': { 'type': 'string', 'regex': '.*' } },
                                'readers': { 'param': { 'const': { 'add': [self.secret_readers_id] } } }
                            }
                        }
                    }
                }
            )
        )

        invitation = openreview_client.get_invitation(self.invitation_id)
        assert invitation.edit['note']['content']['secret']['readers'] == { 'param': { 'const': { 'add': [self.secret_readers_id] } } }

    def test_secret_field_is_hidden_on_the_note(self, openreview_client, helpers):

        edit = openreview_client.post_note_edit(
            invitation=self.invitation_id,
            signatures=['~Super_User1'],
            note=openreview.api.Note(
                content={
                    'title': { 'value': 'Paper with a secret' },
                    'secret': { 'value': 'SECRET VALUE' }
                }
            )
        )
        note_id = edit['note']['id']

        ## the note stores the field readers as a list, so the note is filtered correctly
        note = openreview_client.get_note(note_id)
        assert note.content['secret']['readers'] == [self.secret_readers_id]

        reader_client = helpers.get_user('content_leak_reader@mail.com')
        note = reader_client.get_note(note_id)
        assert note.content['title']['value'] == 'Paper with a secret'
        assert 'secret' not in note.content

    def test_secret_field_is_hidden_on_the_note_edits(self, openreview_client, helpers):

        note_id = openreview_client.get_notes(invitation=self.invitation_id)[0].id

        ## the edit stores the list operation, not the resulting list
        edits = openreview_client.get_note_edits(note_id=note_id)
        assert len(edits) == 1
        assert edits[0].note.content['secret']['readers'] == { 'add': [self.secret_readers_id] }

        ## the reader can read the edit, but isn't a reader of the secret field, so the field must be filtered out
        ## like it is on the note. This fails while the API shows content fields whose readers aren't a list
        reader_client = helpers.get_user('content_leak_reader@mail.com')
        edits = reader_client.get_note_edits(note_id=note_id)
        assert len(edits) == 1
        assert edits[0].note.content['title']['value'] == 'Paper with a secret'
        assert 'secret' not in edits[0].note.content, f'the secret field leaks through the note edit: {edits[0].note.content["secret"]}'
