from unittest.mock import Mock

import pytest

import openreview


@pytest.fixture
def arr():
    client = Mock(baseurl='https://api.example.org', token='test-token')
    venue = openreview.venue.Venue(client, 'example.org/ARR', 'Support')
    arr = openreview.arr.ARR(client, venue.id, venue.support_user, venue)
    venue.submission_stage = arr.submission_stage = openreview.stages.SubmissionStage()
    arr.submission_stage.get_content = Mock(return_value={'title': {'order': 1}})
    return arr


def test_arr_pc_revision_preserves_post_processes(arr):
    hooks = [{'script': 'first'}, {'script': 'second', 'delay': 1000}]
    arr.client.get_invitation.return_value = openreview.api.Invitation(
        id=arr.get_pc_submission_revision_id(), post_processes=hooks, process='old', readers=['everyone']
    )

    arr.invitation_builder.set_pc_submission_revision_invitation()

    arr.client.post_invitation_edit.assert_called_once()
    edit = arr.client.post_invitation_edit.call_args.kwargs
    assert edit['replacement'] is True
    invitation = edit['invitation'].to_json()
    assert invitation['id'] == arr.get_pc_submission_revision_id()
    assert invitation['postprocesses'] == hooks
    assert invitation['process'] == arr.venue.invitation_builder.get_process_content(
        'process/pc_submission_revision_process.py'
    )
    assert invitation['readers'] == [arr.id]
    assert invitation['edit']['note']['content'] == {'title': {'order': 1}}


def test_arr_pc_revision_first_creation(arr):
    def get_invitation(id):
        assert id == arr.get_pc_submission_revision_id()
        if not arr.client.post_invitation_edit.called:
            raise openreview.OpenReviewException({'name': 'NotFoundError'})
        return arr.client.post_invitation_edit.call_args.kwargs['invitation']

    arr.client.get_invitation.side_effect = get_invitation

    arr.invitation_builder.set_pc_submission_revision_invitation()

    assert 'postprocesses' not in arr.client.post_invitation_edit.call_args.kwargs['invitation'].to_json()


def test_arr_pc_revision_read_failure(arr):
    arr.client.get_invitation.side_effect = openreview.OpenReviewException({'name': 'ForbiddenError'})

    with pytest.raises(openreview.OpenReviewException):
        arr.invitation_builder.set_pc_submission_revision_invitation()
    arr.client.post_invitation_edit.assert_not_called()
