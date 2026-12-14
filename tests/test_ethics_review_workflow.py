import datetime
import openreview
import pytest


class TestEthicsReviewWorkflow():
    ''' Ethics review of a Conference Review Workflow venue whose submissions stay private,
    so the readers the ethics releases add can be checked. '''

    def test_setup_venue(self, openreview_client, helpers):

        helpers.create_user('programchair@eth.cc', 'ProgramChair', 'ETH')
        helpers.create_user('ethicschair@eth.cc', 'EthicsChair', 'ETH')
        helpers.create_user('ethicsreviewer@eth.cc', 'EthicsReviewer', 'ETH')

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

        now = datetime.datetime.now()

        request = pc_client.post_note_edit(
            invitation='openreview.net/Support/Venue_Request/-/Conference_Review_Workflow',
            signatures=['~ProgramChair_ETH1'],
            note=openreview.api.Note(
                content={
                    'official_venue_name': { 'value': 'The ETH Conference' },
                    'abbreviated_venue_name': { 'value': 'ETH 2026' },
                    'venue_website_url': { 'value': 'https://eth.cc/Conferences/2026' },
                    'location': { 'value': 'Amherst, Massachusetts' },
                    'venue_start_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(weeks=52)) },
                    'program_chair_emails': { 'value': ['~ProgramChair_ETH1'] },
                    'contact_email': { 'value': 'eth2026.programchairs@gmail.com' },
                    'submission_start_date': { 'value': openreview.tools.datetime_millis(now) },
                    'submission_deadline': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=2)) },
                    'area_chairs_support': { 'value': True },
                    'ethics_review_support': { 'value': True },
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
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=request['id'])

        edit = openreview_client.post_note_edit(
            invitation='openreview.net/Support/Venue_Request/Conference_Review_Workflow/-/Deployment',
            signatures=['openreview.net/Support'],
            note=openreview.api.Note(
                id=request['note']['id'],
                content={ 'venue_id': { 'value': 'ETH.cc/2026/Conference' } }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=edit['id'])

        assert openreview.tools.get_group(openreview_client, 'ETH.cc/2026/Conference')
        assert openreview_client.get_invitation('ETH.cc/2026/Conference/-/Ethics_Review_Flag')

        # the submission release starts with the ethics review, which is not active yet
        release_inv = openreview_client.get_invitation('ETH.cc/2026/Conference/-/Submission_Ethics_Release')
        assert release_inv.cdate == openreview_client.get_invitation('ETH.cc/2026/Conference/-/Ethics_Review').cdate
        assert release_inv.cdate > openreview.tools.datetime_millis(now)

        # the reviews are released at the same time as the submissions by default
        review_release_inv = openreview_client.get_invitation('ETH.cc/2026/Conference/-/Official_Review_Ethics_Release')
        assert review_release_inv.cdate == release_inv.cdate
        assert review_release_inv.edit['note']['readers'] == { 'const': { 'add': [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission${4/content/noteNumber/value}/Ethics_Reviewers'
        ] } }

        openreview_client.add_members_to_group('ETH.cc/2026/Conference/Ethics_Chairs', '~EthicsChair_ETH1')
        openreview_client.add_members_to_group('ETH.cc/2026/Conference/Ethics_Reviewers', '~EthicsReviewer_ETH1')

    def test_post_submissions(self, openreview_client, test_client, helpers):

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        for i in range(1, 4):
            submission_edit = test_client.post_note_edit(
                invitation='ETH.cc/2026/Conference/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                    license='CC BY 4.0',
                    content={
                        'title': { 'value': f'ETH Paper title {i}' },
                        'abstract': { 'value': f'ETH abstract {i}' },
                        'authors': {
                            'value': [
                                {
                                    'fullname': 'SomeFirstName User',
                                    'username': '~SomeFirstName_User1'
                                }
                            ]
                        },
                        'keywords': { 'value': ['key'] },
                        'pdf': { 'value': '/pdf/' + 'p' * 40 + '.pdf' },
                        'email_sharing': { 'value': 'We authorize the sharing of all author emails with Program Chairs.' },
                        'data_release': { 'value': 'We authorize the release of our submission and author names to the public in the event of acceptance.' },
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=submission_edit['id'])

        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        assert len(submissions) == 3
        for submission in submissions:
            assert 'everyone' not in submission.readers
            assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in submission.readers

    def test_release_to_assigned_committee(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        # create the per paper committee groups
        for committee_name in ['Reviewers', 'Area_Chairs']:
            pc_client.post_invitation_edit(
                invitations=f'ETH.cc/2026/Conference/{committee_name}/-/Submission_Group/Dates',
                content={
                    'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
                }
            )
            helpers.await_queue_edit(openreview_client, edit_id=f'ETH.cc/2026/Conference/{committee_name}/-/Submission_Group-0-1', count=2)

        # release the submissions to their assigned committee, they stay private
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Submission_Change_Before_Reviewing/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now - datetime.timedelta(minutes=30)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Submission_Change_Before_Reviewing-0-1', count=2)

        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        for submission in submissions:
            assert f'ETH.cc/2026/Conference/Submission{submission.number}/Reviewers' in submission.readers
            assert f'ETH.cc/2026/Conference/Submission{submission.number}/Area_Chairs' in submission.readers
            assert 'everyone' not in submission.readers
            assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in submission.readers

    def test_flag_before_release(self, openreview_client, helpers):

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[1])[0]
        readers = submission.readers

        flag_submission(openreview_client, helpers, submission, True)

        assert openreview_client.get_group('ETH.cc/2026/Conference/Submission1/Ethics_Reviewers')
        assert openreview_client.get_invitation('ETH.cc/2026/Conference/Submission1/-/Ethics_Review')

        # the submission is not released to the ethics committee before the activation date of the release
        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[1])[0].readers == readers

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            ethics_chair_client.get_note(submission.id)

    def test_release_submissions(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        readers = { submission.number: submission.readers for submission in submissions }

        # the first release is only to the ethics reviewers assigned to the flagged submissions;
        # editing the release runs its date process, which does nothing while the release is not active
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Submission_Ethics_Release/Readers',
            content={
                'readers': { 'value': ['ETH.cc/2026/Conference/Submission${{3/id}/number}/Ethics_Reviewers'] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Submission_Ethics_Release-0-1', count=2)

        release_inv = openreview_client.get_invitation('ETH.cc/2026/Conference/-/Submission_Ethics_Release')
        assert release_inv.edit['note']['readers'] == { 'const': { 'add': ['ETH.cc/2026/Conference/Submission${{3/id}/number}/Ethics_Reviewers'] } }
        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[1])[0].readers == readers[1]

        # the program chairs release the flagged submissions now
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Submission_Ethics_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Submission_Ethics_Release-0-1', count=3)

        # the assigned ethics reviewers are added to the readers of the flagged submission only
        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == readers[1] + ['ETH.cc/2026/Conference/Submission1/Ethics_Reviewers']
        assert 'ETH.cc/2026/Conference/-/Submission_Ethics_Release' in submissions[0].invitations
        assert submissions[1].readers == readers[2]
        assert submissions[2].readers == readers[3]

        # the ethics chairs can't read the flagged submission yet
        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            ethics_chair_client.get_note(submissions[0].id)

        # the ethics reviewers assigned to the flagged submission can read it
        ethics_reviewer_client = openreview.api.OpenReviewClient(username='ethicsreviewer@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            ethics_reviewer_client.get_note(submissions[0].id)

        openreview_client.add_members_to_group('ETH.cc/2026/Conference/Submission1/Ethics_Reviewers', '~EthicsReviewer_ETH1')
        assert ethics_reviewer_client.get_note(submissions[0].id)
        with pytest.raises(openreview.OpenReviewException):
            ethics_reviewer_client.get_note(submissions[1].id)

    def test_flag_after_release(self, openreview_client, helpers):

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        readers = submission.readers

        # a submission flagged after the activation date is released, to the current release readers, when it is flagged
        flag_submission(openreview_client, helpers, submission, True)

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        assert submission.readers == readers + ['ETH.cc/2026/Conference/Submission2/Ethics_Reviewers']

        # unflagging the submission removes the ethics committee and deletes its ethics review form;
        # getting a deleted invitation by id still returns it, with its ddate set
        flag_submission(openreview_client, helpers, submission, False)

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        assert submission.readers == readers
        assert openreview_client.get_invitation('ETH.cc/2026/Conference/Submission2/-/Ethics_Review').ddate

    def test_rerun_release(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        readers = { submission.number: submission.readers for submission in submissions }

        # the program chairs release the flagged submissions to the ethics chairs as well;
        # the release is active, so editing its readers releases the flagged submissions again
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Submission_Ethics_Release/Readers',
            content={
                'readers': { 'value': [
                    'ETH.cc/2026/Conference/Ethics_Chairs',
                    'ETH.cc/2026/Conference/Submission${{3/id}/number}/Ethics_Reviewers'
                ] }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Submission_Ethics_Release-0-1', count=4)

        release_inv = openreview_client.get_invitation('ETH.cc/2026/Conference/-/Submission_Ethics_Release')
        assert release_inv.edit['note']['readers'] == { 'const': { 'add': [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission${{3/id}/number}/Ethics_Reviewers'
        ] } }

        # the ethics chairs are added to the flagged submission, its ethics reviewers are not added twice,
        # and the unflagged submission is skipped
        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        assert submissions[0].readers == readers[1] + ['ETH.cc/2026/Conference/Ethics_Chairs']
        assert submissions[1].readers == readers[2]
        assert submissions[2].readers == readers[3]

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        assert ethics_chair_client.get_note(submissions[0].id)
        with pytest.raises(openreview.OpenReviewException):
            ethics_chair_client.get_note(submissions[1].id)

        # a submission flagged now is released to the ethics chairs and its ethics reviewers
        submission = submissions[2]
        flag_submission(openreview_client, helpers, submission, True)

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[3])[0]
        assert submission.readers == readers[3] + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission3/Ethics_Reviewers'
        ]
        assert ethics_chair_client.get_note(submission.id)

    def test_post_review_before_review_release(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        # assign a reviewer to every submission, the assignment creates its anonymous reviewer group
        helpers.create_user('reviewer@eth.cc', 'Reviewer', 'ETH')
        openreview_client.add_members_to_group('ETH.cc/2026/Conference/Reviewers', '~Reviewer_ETH1')

        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        for submission in submissions:
            edge = pc_client.post_edge(openreview.api.Edge(
                invitation='ETH.cc/2026/Conference/Reviewers/-/Assignment',
                head=submission.id,
                tail='~Reviewer_ETH1',
                signatures=['ETH.cc/2026/Conference/Program_Chairs'],
                weight=1
            ))
            helpers.await_queue_edit(openreview_client, edit_id=edge.id)

        due_date = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Official_Review/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': due_date },
                'expiration_date': { 'value': due_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Official_Review-0-1', count=2)

        # the review release is not active yet, so the review of the flagged submission keeps its readers
        review, anon_group_id = post_review(openreview_client, helpers, 1)
        assert review.readers == [
            'ETH.cc/2026/Conference/Program_Chairs',
            'ETH.cc/2026/Conference/Submission1/Area_Chairs',
            anon_group_id
        ]

        # the ethics chairs can read the flagged submission but not its review yet
        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            ethics_chair_client.get_note(review.id)

    def test_release_reviews(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

        review = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission1/-/Official_Review')[0]
        readers = review.readers

        # the program chairs release the reviews of the flagged submissions now
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Official_Review_Ethics_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Official_Review_Ethics_Release-0-1', count=2)

        # the ethics committee is added to the readers the review already has
        review = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission1/-/Official_Review')[0]
        assert review.readers == readers + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission1/Ethics_Reviewers'
        ]
        assert 'ETH.cc/2026/Conference/-/Official_Review_Ethics_Release' in review.invitations

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        assert ethics_chair_client.get_note(review.id)
        ethics_reviewer_client = openreview.api.OpenReviewClient(username='ethicsreviewer@eth.cc', password=helpers.strong_password)
        assert ethics_reviewer_client.get_note(review.id)

    def test_post_review_after_review_release(self, openreview_client, helpers):

        # a review posted to a flagged submission is released when it is posted
        review, anon_group_id = post_review(openreview_client, helpers, 3)
        assert review.readers == [
            'ETH.cc/2026/Conference/Program_Chairs',
            'ETH.cc/2026/Conference/Submission3/Area_Chairs',
            anon_group_id,
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission3/Ethics_Reviewers'
        ]

        # a review posted to a submission that is not flagged is not released
        review, anon_group_id = post_review(openreview_client, helpers, 2)
        assert review.readers == [
            'ETH.cc/2026/Conference/Program_Chairs',
            'ETH.cc/2026/Conference/Submission2/Area_Chairs',
            anon_group_id
        ]

    def test_flag_and_unflag_reviews(self, openreview_client, helpers):

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        submission_readers = submission.readers
        review_readers = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Review')[0].readers

        # the ethics review invitation was deleted when the submission was unflagged in test_flag_after_release
        assert openreview_client.get_invitation('ETH.cc/2026/Conference/Submission2/-/Ethics_Review').ddate

        # the reviews of a submission flagged after the review release activates are released when it is flagged
        flag_submission(openreview_client, helpers, submission, True)

        # flagging the submission again restores its ethics review invitation
        assert not openreview_client.get_invitation('ETH.cc/2026/Conference/Submission2/-/Ethics_Review').ddate

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        assert submission.readers == submission_readers + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission2/Ethics_Reviewers'
        ]
        review = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Review')[0]
        assert review.readers == review_readers + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission2/Ethics_Reviewers'
        ]

        # unflagging the submission removes the ethics committee from the submission and its reviews
        flag_submission(openreview_client, helpers, submission, False)

        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0].readers == submission_readers
        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Review')[0].readers == review_readers

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            ethics_chair_client.get_note(review.id)

    def test_revise_review_after_review_release(self, openreview_client, helpers):

        review = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission1/-/Official_Review')[0]
        readers = review.readers
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' in readers

        # each edit of the review sets the readers of the review invitation, the review process releases it again
        review, anon_group_id = post_review(openreview_client, helpers, 1, review_id=review.id)
        assert review.readers == readers

    def test_update_review_invitations_after_review_release(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        reviews = { number: openreview_client.get_notes(invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Official_Review')[0] for number in [1, 2, 3] }
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' in reviews[1].readers
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' in reviews[3].readers
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in reviews[2].readers

        # changing the official review invitations reposts the review invitations of the submissions, and sets the
        # readers of the reviews to the readers of their invitation; the reviews of the flagged submissions keep the
        # ethics committee
        due_date = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Official_Review/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': due_date },
                'expiration_date': { 'value': due_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Official_Review-0-1', count=3)

        assert openreview_client.get_invitation('ETH.cc/2026/Conference/Submission1/-/Official_Review').duedate == due_date
        for number in [1, 2, 3]:
            review = openreview_client.get_notes(invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Official_Review')[0]
            assert review.readers == reviews[number].readers

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        assert ethics_chair_client.get_note(reviews[1].id)

    def test_post_meta_review_before_meta_review_release(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        # the meta reviews are released at the same time as the submissions by default
        meta_review_release_inv = openreview_client.get_invitation('ETH.cc/2026/Conference/-/Meta_Review_Ethics_Release')
        assert meta_review_release_inv.cdate > openreview.tools.datetime_millis(now)
        assert meta_review_release_inv.edit['note']['id'] == { 'param': { 'withInvitation': 'ETH.cc/2026/Conference/Submission${2/content/noteNumber/value}/-/Meta_Review' } }

        # assign an area chair to every submission, the assignment creates its anonymous area chair group
        helpers.create_user('areachair@eth.cc', 'AreaChair', 'ETH')
        openreview_client.add_members_to_group('ETH.cc/2026/Conference/Area_Chairs', '~AreaChair_ETH1')

        submissions = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', sort='number:asc')
        for submission in submissions:
            edge = pc_client.post_edge(openreview.api.Edge(
                invitation='ETH.cc/2026/Conference/Area_Chairs/-/Assignment',
                head=submission.id,
                tail='~AreaChair_ETH1',
                signatures=['ETH.cc/2026/Conference/Program_Chairs'],
                weight=1
            ))
            helpers.await_queue_edit(openreview_client, edit_id=edge.id)

        due_date = openreview.tools.datetime_millis(now + datetime.timedelta(days=3))
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Meta_Review/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': due_date },
                'expiration_date': { 'value': due_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Meta_Review-0-1', count=2)

        # the meta review release is not active yet, so the meta review of the flagged submission keeps its readers
        meta_review = post_meta_review(openreview_client, helpers, 1)
        assert meta_review.readers == openreview_client.get_invitation('ETH.cc/2026/Conference/Submission1/-/Meta_Review').edit['note']['readers']
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in meta_review.readers

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            ethics_chair_client.get_note(meta_review.id)

    def test_release_meta_reviews(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

        meta_review = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission1/-/Meta_Review')[0]
        readers = meta_review.readers

        # the program chairs release the meta reviews of the flagged submissions now
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Meta_Review_Ethics_Release/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Meta_Review_Ethics_Release-0-1', count=2)

        # the ethics committee is added to the readers the meta review already has
        meta_review = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission1/-/Meta_Review')[0]
        assert meta_review.readers == readers + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission1/Ethics_Reviewers'
        ]
        assert 'ETH.cc/2026/Conference/-/Meta_Review_Ethics_Release' in meta_review.invitations

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        assert ethics_chair_client.get_note(meta_review.id)
        ethics_reviewer_client = openreview.api.OpenReviewClient(username='ethicsreviewer@eth.cc', password=helpers.strong_password)
        assert ethics_reviewer_client.get_note(meta_review.id)

        # each edit of the meta review sets the readers of the meta review invitation, the meta review process releases it again
        meta_review = post_meta_review(openreview_client, helpers, 1, meta_review_id=meta_review.id)
        assert meta_review.readers == readers + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission1/Ethics_Reviewers'
        ]

    def test_post_meta_review_after_meta_review_release(self, openreview_client, helpers):

        # a meta review posted to a flagged submission is released when it is posted
        meta_review = post_meta_review(openreview_client, helpers, 3)
        assert meta_review.readers == openreview_client.get_invitation('ETH.cc/2026/Conference/Submission3/-/Meta_Review').edit['note']['readers'] + [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission3/Ethics_Reviewers'
        ]

        # a meta review posted to a submission that is not flagged is not released
        meta_review = post_meta_review(openreview_client, helpers, 2)
        assert meta_review.readers == openreview_client.get_invitation('ETH.cc/2026/Conference/Submission2/-/Meta_Review').edit['note']['readers']

    def test_flag_and_unflag_meta_reviews(self, openreview_client, helpers):

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        review_readers = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Review')[0].readers
        meta_review_readers = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Meta_Review')[0].readers

        # flagging the submission releases its reviews and meta reviews
        flag_submission(openreview_client, helpers, submission, True)

        ethics_readers = ['ETH.cc/2026/Conference/Ethics_Chairs', 'ETH.cc/2026/Conference/Submission2/Ethics_Reviewers']
        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Review')[0].readers == review_readers + ethics_readers
        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Meta_Review')[0].readers == meta_review_readers + ethics_readers

        # unflagging the submission removes the ethics committee from both
        flag_submission(openreview_client, helpers, submission, False)

        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Review')[0].readers == review_readers
        assert openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Meta_Review')[0].readers == meta_review_readers

    def test_update_meta_review_invitations_after_meta_review_release(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        meta_reviews = { number: openreview_client.get_notes(invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Meta_Review')[0] for number in [1, 2, 3] }
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' in meta_reviews[1].readers
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' in meta_reviews[3].readers
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in meta_reviews[2].readers

        # same for the meta reviews: changing the meta review invitations sets the readers of the meta reviews to the
        # readers of their invitation, the meta reviews of the flagged submissions keep the ethics committee
        due_date = openreview.tools.datetime_millis(now + datetime.timedelta(days=4))
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Meta_Review/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'due_date': { 'value': due_date },
                'expiration_date': { 'value': due_date }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Meta_Review-0-1', count=3)

        assert openreview_client.get_invitation('ETH.cc/2026/Conference/Submission1/-/Meta_Review').duedate == due_date
        for number in [1, 2, 3]:
            meta_review = openreview_client.get_notes(invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Meta_Review')[0]
            assert meta_review.readers == meta_reviews[number].readers

        ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
        assert ethics_chair_client.get_note(meta_reviews[1].id)

    def test_post_comment_before_ethics_participation(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        # the ethics committee can participate in the comments at the same time as the submissions are released by default
        comment_participation_inv = openreview_client.get_invitation('ETH.cc/2026/Conference/-/Official_Comment_Ethics_Participation')
        assert comment_participation_inv.cdate > openreview.tools.datetime_millis(now)
        assert comment_participation_inv.edit['invitation']['id'] == 'ETH.cc/2026/Conference/Submission${2/content/noteNumber/value}/-/Official_Comment'
        assert comment_participation_inv.edit['invitation']['invitees'] == { 'param': { 'const': { 'add': [
            'ETH.cc/2026/Conference/Ethics_Chairs',
            'ETH.cc/2026/Conference/Submission${4/content/noteNumber/value}/Ethics_Reviewers'
        ] } } }
        # the program chairs can only change when the ethics committee can participate
        assert openreview_client.get_invitation('ETH.cc/2026/Conference/-/Official_Comment_Ethics_Participation/Dates')
        assert not openreview.tools.get_invitation(openreview_client, 'ETH.cc/2026/Conference/-/Official_Comment_Ethics_Participation/Readers')

        # create the comment invitations of the submissions
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Official_Comment/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=4)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Official_Comment-0-1', count=2)

        # the ethics participation step is not active yet, so the ethics committee is not a participant of the flagged submission
        invitation = openreview_client.get_invitation('ETH.cc/2026/Conference/Submission1/-/Official_Comment')
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in invitation.invitees
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' not in invitation.readers
        assert { 'value': 'ETH.cc/2026/Conference/Ethics_Chairs', 'optional': True } not in invitation.edit['note']['readers']['param']['items']

        with pytest.raises(openreview.OpenReviewException):
            post_ethics_chair_comment(openreview_client, helpers, 1)

    def test_ethics_participation_in_comments(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

        invitations = { number: openreview_client.get_invitation(f'ETH.cc/2026/Conference/Submission{number}/-/Official_Comment') for number in [1, 2, 3] }

        # the program chairs let the ethics committee participate in the comments of the flagged submissions now
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Official_Comment_Ethics_Participation/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(datetime.datetime.now()) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Official_Comment_Ethics_Participation-0-1', count=2)

        # the comment invitations of the flagged submissions keep what they had, with the ethics committee added
        for number in [1, 3]:
            assert_ethics_committee_participates(openreview_client, invitations[number], number)

        # the comment invitation of the submission that is not flagged is not changed
        assert_ethics_committee_does_not_participate(openreview_client, invitations[2])

        # the ethics chairs post a comment to the ethics committee of the flagged submission
        comment = post_ethics_chair_comment(openreview_client, helpers, 1)
        assert comment.signatures == ['ETH.cc/2026/Conference/Ethics_Chairs']

        ethics_reviewer_client = openreview.api.OpenReviewClient(username='ethicsreviewer@eth.cc', password=helpers.strong_password)
        assert ethics_reviewer_client.get_note(comment.id)
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer@eth.cc', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException):
            reviewer_client.get_note(comment.id)

        # the ethics chairs can't participate in the comments of the submission that is not flagged
        with pytest.raises(openreview.OpenReviewException):
            post_ethics_chair_comment(openreview_client, helpers, 2)

    def test_update_comment_invitations_after_ethics_participation(self, openreview_client, helpers):

        pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)
        now = datetime.datetime.now()

        # changing the official comment invitations replaces the comment invitations of the submissions, the ethics
        # committee is added again to the ones of the flagged submissions
        pc_client.post_invitation_edit(
            invitations='ETH.cc/2026/Conference/-/Official_Comment/Dates',
            content={
                'activation_date': { 'value': openreview.tools.datetime_millis(now) },
                'expiration_date': { 'value': openreview.tools.datetime_millis(now + datetime.timedelta(days=5)) }
            }
        )
        helpers.await_queue_edit(openreview_client, edit_id='ETH.cc/2026/Conference/-/Official_Comment-0-1', count=3)

        for number in [1, 3]:
            invitation = openreview_client.get_invitation(f'ETH.cc/2026/Conference/Submission{number}/-/Official_Comment')
            assert invitation.expdate == openreview.tools.datetime_millis(now + datetime.timedelta(days=5))
            assert 'ETH.cc/2026/Conference/Ethics_Chairs' in invitation.invitees
            assert f'ETH.cc/2026/Conference/Submission{number}/Ethics_Reviewers' in invitation.invitees
            assert 'ETH.cc/2026/Conference/Ethics_Chairs' in invitation.readers
            assert { 'value': 'ETH.cc/2026/Conference/Ethics_Chairs', 'optional': True } in invitation.edit['note']['readers']['param']['items']

        assert_ethics_committee_does_not_participate(openreview_client, openreview_client.get_invitation('ETH.cc/2026/Conference/Submission2/-/Official_Comment'))

        # the ethics chairs can still comment on the flagged submission
        post_ethics_chair_comment(openreview_client, helpers, 3)

    def test_flag_and_unflag_comments(self, openreview_client, helpers):

        submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[2])[0]
        invitation = openreview_client.get_invitation('ETH.cc/2026/Conference/Submission2/-/Official_Comment')

        # flagging the submission lets the ethics committee participate in its comments
        flag_submission(openreview_client, helpers, submission, True)
        assert_ethics_committee_participates(openreview_client, invitation, 2)
        post_ethics_chair_comment(openreview_client, helpers, 2)

        # unflagging the submission restores its comment invitation, the comments already posted keep their readers
        flag_submission(openreview_client, helpers, submission, False)
        assert_ethics_committee_does_not_participate(openreview_client, invitation)
        comments = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/Submission2/-/Official_Comment')
        assert len(comments) == 1
        assert 'ETH.cc/2026/Conference/Ethics_Chairs' in comments[0].readers

        with pytest.raises(openreview.OpenReviewException):
            post_ethics_chair_comment(openreview_client, helpers, 2)

def assert_ethics_committee_participates(openreview_client, invitation, number):

    ethics_reviewers_id = f'ETH.cc/2026/Conference/Submission{number}/Ethics_Reviewers'
    current_invitation = openreview_client.get_invitation(invitation.id)
    assert current_invitation.invitees == invitation.invitees + ['ETH.cc/2026/Conference/Ethics_Chairs', ethics_reviewers_id]
    assert current_invitation.readers == invitation.readers + ['ETH.cc/2026/Conference/Ethics_Chairs', ethics_reviewers_id]
    assert current_invitation.edit['signatures']['param']['items'] == invitation.edit['signatures']['param']['items'] + [
        { 'prefix': f'ETH.cc/2026/Conference/Submission{number}/Ethics_Reviewer_.*', 'optional': True },
        { 'value': 'ETH.cc/2026/Conference/Ethics_Chairs', 'optional': True }
    ]
    assert current_invitation.edit['note']['readers']['param']['items'] == invitation.edit['note']['readers']['param']['items'] + [
        { 'value': 'ETH.cc/2026/Conference/Ethics_Chairs', 'optional': True },
        { 'value': ethics_reviewers_id, 'optional': True }
    ]

def assert_ethics_committee_does_not_participate(openreview_client, invitation):

    current_invitation = openreview_client.get_invitation(invitation.id)
    assert current_invitation.invitees == invitation.invitees
    assert current_invitation.readers == invitation.readers
    assert current_invitation.edit['signatures'] == invitation.edit['signatures']
    assert current_invitation.edit['note']['readers'] == invitation.edit['note']['readers']

def post_ethics_chair_comment(openreview_client, helpers, number):

    ethics_chair_client = openreview.api.OpenReviewClient(username='ethicschair@eth.cc', password=helpers.strong_password)
    submission = openreview_client.get_notes(invitation='ETH.cc/2026/Conference/-/Submission', number=[number])[0]

    comment_edit = ethics_chair_client.post_note_edit(
        invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Official_Comment',
        signatures=['ETH.cc/2026/Conference/Ethics_Chairs'],
        note=openreview.api.Note(
            replyto=submission.id,
            readers=[
                'ETH.cc/2026/Conference/Program_Chairs',
                'ETH.cc/2026/Conference/Ethics_Chairs',
                f'ETH.cc/2026/Conference/Submission{number}/Ethics_Reviewers'
            ],
            content={
                'comment': { 'value': f'The ethics reviewers of paper {number} should check the consent for the collected data.' }
            }
        )
    )
    helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

    return openreview_client.get_note(comment_edit['note']['id'])

def post_meta_review(openreview_client, helpers, number, meta_review_id=None):

    ac_client = openreview.api.OpenReviewClient(username='areachair@eth.cc', password=helpers.strong_password)
    anon_group_id = ac_client.get_groups(prefix=f'ETH.cc/2026/Conference/Submission{number}/Area_Chair_', signatory='~AreaChair_ETH1')[0].id

    meta_review_edit = ac_client.post_note_edit(
        invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Meta_Review',
        signatures=[anon_group_id],
        note=openreview.api.Note(
            id=meta_review_id,
            content={
                'metareview': { 'value': f'Meta review of paper {number}, the consent for the collected data needs an ethics review.' },
                'recommendation': { 'value': 'Accept (Poster)' },
                'confidence': { 'value': 4 }
            }
        )
    )
    helpers.await_queue_edit(openreview_client, edit_id=meta_review_edit['id'])

    return openreview_client.get_notes(invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Meta_Review')[0]

def post_review(openreview_client, helpers, number, review_id=None):

    reviewer_client = openreview.api.OpenReviewClient(username='reviewer@eth.cc', password=helpers.strong_password)
    anon_group_id = reviewer_client.get_groups(prefix=f'ETH.cc/2026/Conference/Submission{number}/Reviewer_', signatory='~Reviewer_ETH1')[0].id

    review_edit = reviewer_client.post_note_edit(
        invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Official_Review',
        signatures=[anon_group_id],
        note=openreview.api.Note(
            id=review_id,
            content={
                'title': { 'value': f'Review of paper {number}' },
                'review': { 'value': 'Good paper, but the consent for the collected data is not clear.' },
                'rating': { 'value': 8 },
                'confidence': { 'value': 4 },
            }
        )
    )
    helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

    return openreview_client.get_notes(invitation=f'ETH.cc/2026/Conference/Submission{number}/-/Official_Review')[0], anon_group_id

def flag_submission(openreview_client, helpers, submission, flagged):

    pc_client = openreview.api.OpenReviewClient(username='programchair@eth.cc', password=helpers.strong_password)

    flag_edit = pc_client.post_note_edit(
        invitation='ETH.cc/2026/Conference/-/Ethics_Review_Flag',
        signatures=['ETH.cc/2026/Conference'],
        note=openreview.api.Note(
            id=submission.id,
            content={
                'flagged_for_ethics_review': { 'value': flagged },
                'ethics_comments': { 'value': 'Please check the consent for the collected data.' }
            }
        )
    )
    helpers.await_queue_edit(openreview_client, edit_id=flag_edit['id'])
