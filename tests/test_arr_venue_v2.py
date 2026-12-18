import time
import openreview
import pytest
import datetime
import re
import random
import os
import csv
import sys
from copy import deepcopy
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from openreview.venue import matching
from openreview.stages.arr_content import (
    arr_submission_content,
    arr_withdrawal_content,
    hide_fields,
    hide_fields_from_public,
    arr_registration_task_forum,
    arr_registration_task,
    arr_content_license_task_forum,
    arr_content_license_task,
    arr_max_load_task_forum,
    arr_voluntary_reviewing_task_forum,
    arr_voluntary_meta_reviewing_task_forum,
    arr_reviewer_max_load_task,
    arr_ac_max_load_task,
    arr_sac_max_load_task
)
# API2 template from ICML
class TestARRVenueV2():

    def test_august_cycle(self, client, openreview_client, helpers, test_client, request_page, selenium):

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        # Post the request form note
        helpers.create_user('pc@aclrollingreview.org', 'Program', 'ARRChair')
        pc_client = openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2 = openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)

        sac_client = helpers.create_user('sac1@aclrollingreview.com', 'SAC', 'ARROne')
        helpers.create_user('sac2@aclrollingreview.com', 'SAC', 'ARRTwo')
        helpers.create_user('sac3@aclrollingreview.com', 'SAC', 'ARRThree')
        helpers.create_user('ec1@aclrollingreview.com', 'EthicsChair', 'ARROne')
        helpers.create_user('ac1@aclrollingreview.com', 'AC', 'ARROne')
        helpers.create_user('ac2@aclrollingreview.com', 'AC', 'ARRTwo')
        helpers.create_user('ac3@aclrollingreview.com', 'AC', 'ARRThree')
        #helpers.create_user('reviewer2@aclrollingreview.com', 'Reviewer', 'ARRTwo')
        helpers.create_user('reviewer2-1@aclrollingreview.com', 'Reviewer', 'ARRTwoMerge')
        helpers.create_user('reviewer3@aclrollingreview.com', 'Reviewer', 'ARRThree')
        helpers.create_user('reviewer4@aclrollingreview.com', 'Reviewer', 'ARRFour')
        helpers.create_user('reviewer5@aclrollingreview.com', 'Reviewer', 'ARRFive')
        helpers.create_user('reviewer6@aclrollingreview.com', 'Reviewer', 'ARRSix')
        helpers.create_user('reviewer7@aclrollingreview.com', 'Reviewer', 'ARRSeven') # User with conflict
        helpers.create_user('reviewerna@aclrollingreview.com', 'Reviewer', 'ARRNA') ## User for unavailability with N/A
        helpers.create_user('reviewerethics@aclrollingreview.com', 'EthicsReviewer', 'ARROne')

        # Manually create Reviewer ARROne as having more than 5 *CL main publications and full professor
        fullname = f'Reviewer ARROne'
        res = openreview_client.register_user(email = 'reviewer1@aclrollingreview.com', fullname = fullname, password = helpers.strong_password, dob = helpers.default_dob())
        username = res.get('id')
        profile_content={
            'names': [
                    {
                        'fullname': fullname,
                        'username': username,
                        'preferred': False
                    },
                    {
                        'fullname': 'Reviewer Alternate ARROne',
                        'preferred': True
                    }
                ],
            'emails': ['reviewer1@aclrollingreview.com'],
            'preferredEmail': 'reviewer1@aclrollingreview.com',
            'homepage': f"https://{fullname.replace(' ', '')}{int(time.time())}.openreview.net",
            'dob': helpers.default_dob(),
        }
        profile_content['history'] = [{
            'position': 'Full Professor',
            'start': 2017,
            'end': None,
            'institution': {
                'country': 'US',
                'domain': 'aclrollingreview.com',
                'name': 'ACL Rolling Review'
            }
        }]
        rev_client = openreview.api.OpenReviewClient(baseurl = 'http://localhost:3001')
        rev_client.activate_user('reviewer1@aclrollingreview.com', profile_content)

        profile = rev_client.get_profile('~Reviewer_ARROne1')
        assert profile.content['names'][0]['username'] == '~Reviewer_ARROne1'
        assert profile.content['names'][1]['username'] == '~Reviewer_Alternate_ARROne1'

        for i in range(1, 9):
            edit = rev_client.post_note_edit(
                invitation='openreview.net/Archive/-/Direct_Upload',
                signatures=['~Reviewer_ARROne1'],
                note = openreview.api.Note(
                    pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                    content = {
                        'title': { 'value': f'Paper title {i}' },
                        'abstract': { 'value': f'Paper abstract {i}' },
                        'authors': { 'value': ['Reviewer ARROne', 'Test2 Client'] },
                        'authorids': { 'value': ['~Reviewer_ARROne1', 'test2@mail.com'] },
                        'venue': { 'value': 'EMNLP 2024 Main' }
                    },
                    license = 'CC BY-SA 4.0'
            ))
            openreview_client.post_note_edit(
                invitation='openreview.net/-/Edit',
                readers=['openreview.net'],
                writers=['openreview.net'],
                signatures=['openreview.net'],
                note=openreview.api.Note(
                    id = edit['note']['id'],
                    content = {
                        'venueid': { 'value': 'EMNLP/2024/Conference' }
                    }
                )
            )

        # Manually create Reviewer ARRTwo as having more than 5 non-*CL main publications
        fullname = f'Reviewer ARRTwo'
        res = openreview_client.register_user(email = 'reviewer2@aclrollingreview.com', fullname = fullname, password = helpers.strong_password, dob = helpers.default_dob())
        username = res.get('id')
        profile_content={
            'names': [
                    {
                        'fullname': fullname,
                        'username': username,
                        'preferred': False
                    },
                    {
                        'fullname': 'Reviewer Alternate ARRTwo',
                        'preferred': True
                    }
                ],
            'emails': ['reviewer2@aclrollingreview.com'],
            'preferredEmail': 'reviewer2@aclrollingreview.com',
            'homepage': f"https://{fullname.replace(' ', '')}{int(time.time())}.openreview.net",
            'dob': helpers.default_dob(),
        }
        profile_content['history'] = [{
            'position': 'Full Professor',
            'start': 2017,
            'end': None,
            'institution': {
                'country': 'US',
                'domain': 'aclrollingreview.com',
                'name': 'ACL Rolling Review'
            }
        }]
        rev_client = openreview.api.OpenReviewClient(baseurl = 'http://localhost:3001')
        rev_client.activate_user('reviewer2@aclrollingreview.com', profile_content)

        profile = rev_client.get_profile('~Reviewer_ARRTwo1')
        assert profile.content['names'][0]['username'] == '~Reviewer_ARRTwo1'
        assert profile.content['names'][1]['username'] == '~Reviewer_Alternate_ARRTwo1'

        for i in range(1, 9):
            rev_client.post_note_edit(
                invitation='openreview.net/Archive/-/Direct_Upload',
                signatures=['~Reviewer_ARRTwo1'],
                note = openreview.api.Note(
                    pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                    content = {
                        'title': { 'value': f'Paper title {i}' },
                        'abstract': { 'value': f'Paper abstract {i}' },
                        'authors': { 'value': ['Reviewer ARRTwo', 'Test2 Client'] },
                        'authorids': { 'value': ['~Reviewer_ARRTwo1', 'test2@mail.com'] },
                        'venue': { 'value': 'Arxiv' }
                    },
                    license = 'CC BY-SA 4.0'
            ))

        request_form_note = pc_client.post_note(openreview.Note(
            invitation='openreview.net/Support/-/Request_Form',
            signatures=['~Program_ARRChair1'],
            readers=[
                'openreview.net/Support',
                '~Program_ARRChair1'
            ],
            writers=[],
            content={
                'title': 'ACL Rolling Review 2023 - August',
                'Official Venue Name': 'ACL Rolling Review 2023 - August',
                'Abbreviated Venue Name': 'ARR - August 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Area Chairs (Metareviewers)': 'Yes, our venue has Area Chairs',
                'senior_area_chairs': 'Yes, our venue has Senior Area Chairs',
                'senior_area_chairs_assignment': 'Submissions',
                'ethics_chairs_and_reviewers': 'Yes, our venue has Ethics Chairs and Reviewers',
                'publication_chairs':'No, our venue does not have Publication Chairs',
                'Venue Start Date': '2023/08/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'Author and Reviewer Anonymity': 'Double-blind',
                'reviewer_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'area_chair_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'senior_area_chair_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'Open Reviewing Policy': 'Submissions and reviews should both be private.',
                'submission_readers': 'Assigned program committee (assigned reviewers, assigned area chairs, assigned senior area chairs if applicable)',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'api_version': '2',
                'submission_license': ['CC BY-SA 4.0'],
                'comment_notification_threshold': '3',
                'venue_organizer_agreement': [
                    'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.',
                    'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.',
                    'When assembling our group of reviewers and meta-reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)',
                    'We acknowledge that, if our venue\'s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.',
                    'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.',
                    'We will treat the OpenReview staff with kindness and consideration.'
                ],
                'senior_area_chair_roles': ['Senior_Area_Chairs'],
                'area_chair_roles': ['Area_Chairs'],
                'reviewer_roles': ['Reviewers'],
            }))

        helpers.await_queue()

        stale_arr_venues = [
            'aclweb.org/ACL/ARR/2022/December',
            'aclweb.org/ACL/ARR/2023/April'
        ]
        for venue_id in stale_arr_venues:
            client.post_group(openreview.Group(
                id=venue_id,
                readers=['everyone'],
                writers=[venue_id],
                signatures=['~Super_User1'],
                signatories=[venue_id],
                members=[]
            ))
            openreview_client.add_members_to_group('active_venues', venue_id)

        # Post a deploy note
        august_deploy_edit = client.post_note(openreview.Note(
            content={'venue_id': 'aclweb.org/ACL/ARR/2023/August'},
            forum=request_form_note.forum,
            invitation='openreview.net/Support/-/Request{}/Deploy'.format(request_form_note.number),
            readers=['openreview.net/Support'],
            referent=request_form_note.forum,
            replyto=request_form_note.forum,
            signatures=['openreview.net/Support'],
            writers=['openreview.net/Support']
        ))

        helpers.await_queue_edit(client, invitation='openreview.net/Support/-/Request{}/Deploy'.format(request_form_note.number))

        active_venues = openreview_client.get_group('active_venues')
        arr_active_venues = {
            venue_id for venue_id in active_venues.members
            if venue_id.startswith('aclweb.org/ACL/ARR')
        }
        assert arr_active_venues == {
            'aclweb.org/ACL/ARR/2023/August',
            'aclweb.org/ACL/ARR/2023/April'
        }
        assert 'aclweb.org/ACL/ARR/2023/August' in active_venues.members
        assert 'aclweb.org/ACL/ARR/2023/April' in active_venues.members
        assert 'aclweb.org/ACL/ARR/2022/December' not in active_venues.members

        group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August')
        assert group
        assert 'submission_assignment_max_reviewers' not in group.content
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Authors')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Preferred_Emails_Readers')

        assert 'Emergency_Score' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Program_Chairs').web
        assert 'reviewers_invite_assignment_id' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Program_Chairs').web
        assert 'Emergency_Score' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs').web
        ac_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs')
        assert 'Emergency_Score' in ac_group.web

        openreview_client.post_group_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Edit',
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            group=openreview.api.Group(
                id='aclweb.org/ACL/ARR/2023/August/Area_Chairs',
                web=ac_group.web + '\n//This is an additional change to the web field that should not be overwritten by future edits'
            )
        )
        ac_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs')
        assert 'Emergency_Score' in ac_group.web
        assert '//This is an additional change to the web field that should not be overwritten by future edits' in ac_group.web        

        assert '~Program_ARRChair1' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August').impersonators

        submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Submission')
        assert submission_invitation
        assert submission_invitation.duedate

        withdrawal_invitation = pc_client_v2.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Withdrawal')
        assert withdrawal_invitation.edit['invitation']['edit']['note']['content'] == arr_withdrawal_content
        assert 'policy_confirmation' in withdrawal_invitation.edit['invitation']['edit']['note']['content']
        assert 'withdrawal_confirmation' in withdrawal_invitation.edit['invitation']['edit']['note']['content']

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Expertise_Selection')

        post_submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Post_Submission')
        preprint_post_submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Preprint_Post_Submission')
        assert 'TLDR' in post_submission_invitation.edit['note']['content']
        assert 'preprint' in post_submission_invitation.edit['note']['content']
        assert 'existing_preprints' in post_submission_invitation.edit['note']['content']
        assert 'consent_to_share_data' in post_submission_invitation.edit['note']['content']
        assert 'consent_to_share_submission_details' in post_submission_invitation.edit['note']['content']
        assert 'Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement' in post_submission_invitation.edit['note']['content']
        assert 'preprint_status' in post_submission_invitation.edit['note']['content']
        assert post_submission_invitation.content['source']['value'] == {'venueid': ['aclweb.org/ACL/ARR/2023/August/Submission'], 'content': {'preprint': 'no'}}
        assert preprint_post_submission_invitation.content['source']['value'] == {'venueid': ['aclweb.org/ACL/ARR/2023/August/Submission'], 'content': {'preprint': 'yes'}}

        request_page(selenium, 'http://localhost:3030/group?id=aclweb.org/ACL/ARR/2023/August', pc_client, wait_for_element='header')
        header_div = selenium.find_element(By.ID, 'header')
        assert header_div
        location_tag = header_div.find_element(By.CLASS_NAME, 'venue-location')
        assert location_tag and location_tag.text == 'Virtual'
        description = header_div.find_element(By.CLASS_NAME, 'description')
        assert description and 'Please see the venue website for more information.' in description.text        

        sac_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~SAC_ARROne1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 1' },
                    'abstract': { 'value': 'Paper abstract 1' },
                    'authors': { 'value': ['SAC ARR', 'Test2 Client'] },
                    'authorids': { 'value': ['~SAC_ARROne1', 'test2@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))

        archive_note = sac_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~SAC_ARROne1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['SAC ARR', 'Test2 Client'] },
                    'authorids': { 'value': ['~SAC_ARROne1', 'test2@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))

        # Update submission fields
        ## override file size for tests
        arr_submission_content['software']['value']['param']['maxSize'] = 50
        pc_client.post_note(openreview.Note(
            invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Revision',
            forum=request_form_note.id,
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            referent=request_form_note.id,
            replyto=request_form_note.id,
            signatures=['~Program_ARRChair1'],
            writers=[],
            content={
                'title': 'ACL Rolling Review 2023 - August',
                'Official Venue Name': 'ACL Rolling Review 2023 - August',
                'Abbreviated Venue Name': 'ARR - August 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Venue Start Date': '2023/08/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'publication_chairs':'No, our venue does not have Publication Chairs',  
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'Additional Submission Options': arr_submission_content,
                'remove_submission_options': ['keywords'],
                'homepage_override': { #TODO: Update
                    'location': 'Hawaii, USA',
                    'instructions': 'For author guidelines, please click [here](https://icml.cc/Conferences/2023/StyleAuthorInstructions)'
                },
                'submission_assignment_max_reviewers': '3'
            }
        ))
        helpers.await_queue_edit(client, invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Revision')

        post_submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Post_Submission')
        preprint_post_submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Preprint_Post_Submission')
        assert 'TLDR' in post_submission_invitation.edit['note']['content']
        assert 'preprint' in post_submission_invitation.edit['note']['content']
        assert 'existing_preprints' in post_submission_invitation.edit['note']['content']
        assert 'consent_to_share_data' in post_submission_invitation.edit['note']['content']
        assert 'consent_to_share_submission_details' in post_submission_invitation.edit['note']['content']
        assert 'Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement' in post_submission_invitation.edit['note']['content']
        assert 'preprint_status' in post_submission_invitation.edit['note']['content']
        assert post_submission_invitation.content['source']['value'] == {'venueid': ['aclweb.org/ACL/ARR/2023/August/Submission'], 'content': {'preprint': 'no'}}
        assert preprint_post_submission_invitation.content['source']['value'] == {'venueid': ['aclweb.org/ACL/ARR/2023/August/Submission'], 'content': {'preprint': 'yes'}}

        assert 'Emergency_Score' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Program_Chairs').web
        assert 'reviewers_invite_assignment_id' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Program_Chairs').web
        assert 'Emergency_Score' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs').web
        ac_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs')
        assert 'Emergency_Score' in ac_group.web
        assert '//This is an additional change to the web field that should not be overwritten by future edits' in ac_group.web

        request_page(selenium, 'http://localhost:3030/group?id=aclweb.org/ACL/ARR/2023/August', pc_client, wait_for_element='header')
        header_div = selenium.find_element(By.ID, 'header')
        assert header_div
        location_tag = header_div.find_element(By.CLASS_NAME, 'venue-location')
        assert location_tag and location_tag.text == 'Hawaii, USA'
        description = header_div.find_element(By.CLASS_NAME, 'description')
        assert description and 'For author guidelines, please click ' in description.text          

        submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Submission')
        assert submission_invitation
        assert 'existing_preprints' in submission_invitation.edit['note']['content']
        assert 'A1_potential_risks' not in submission_invitation.edit['note']['content']
        assert 'service_contributor' in submission_invitation.edit['note']['content']
        assert 'country_of_origin' in submission_invitation.edit['note']['content']
        assert 'paper_type' in submission_invitation.edit['note']['content']
        assert 'keywords' not in submission_invitation.edit['note']['content']
        language_options = submission_invitation.edit['note']['content']['languages_studied']['value']['param']['enum']
        assert 'English' in language_options
        assert 'Tagalog' in language_options
        assert 'Filipino' not in language_options
        assert 'en' not in language_options
        assert len(language_options) == 184
        assert submission_invitation.edit['note']['content']['languages_studied']['value']['param']['optional']
        assert 'other_languages' in submission_invitation.edit['note']['content']

        domain = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August')
        assert 'overall_assessment' == domain.content['meta_review_recommendation']['value']

        # Build current cycle invitations
        venue = openreview.helpers.get_conference(client, request_form_note.id, 'openreview.net/Support')
        invitation_builder = openreview.arr.InvitationBuilder(venue)

        domain = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August')
        assert domain.content['ethics_chairs_id']['value'] == venue.get_ethics_chairs_id()
        assert domain.content['ethics_chairs_name']['value'] == venue.ethics_chairs_name
        assert domain.content['ethics_reviewers_name']['value'] == venue.ethics_reviewers_name
        assert domain.content['ethics_reviewers_id']['value'] == venue.get_ethics_reviewers_id()
        assert domain.content['anon_ethics_reviewer_name']['value'] == venue.anon_ethics_reviewers_name()
        assert domain.content['submission_assignment_max_reviewers']['value'] == 3
        
        # Verify that ethics reviewers and ethics chairs are in the preferred_emails_groups
        preferred_emails_groups = domain.content['preferred_emails_groups']['value']
        assert venue.get_ethics_reviewers_id() in preferred_emails_groups
        assert venue.get_ethics_chairs_id() in preferred_emails_groups
        assert client.get_invitation(f'openreview.net/Support/-/Request{request_form_note.number}/ARR_Configuration')

        now = datetime.datetime.now()

        registration_name = 'Registration'
        max_load_name = 'Max_Load_And_Unavailability_Request'
        pc_client.post_note(
            openreview.Note(
                content={
                    'form_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'author_consent_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'author_consent_end_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'registration_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'maximum_load_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'maximum_load_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'recognition_form_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'license_agreement_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_deadline': (now + datetime.timedelta(minutes=10)).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_expiration_date': (now + datetime.timedelta(minutes=10)).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_start_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_metareviewing_start_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_metareviewing_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_metareviewing_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'commentary_start_date': (now - datetime.timedelta(days=2)).strftime('%Y/%m/%d %H:%M'),
                    'commentary_end_date': (now + datetime.timedelta(days=365)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form_note.number}/ARR_Configuration',
                forum=request_form_note.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form_note.id,
                replyto=request_form_note.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        # Check duedates and profile link validation for registration stages
        for registration_invitation_id in [
            'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Registration',
            'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Registration',
            'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Registration'
        ]:
            registration_invitation = openreview_client.get_invitation(registration_invitation_id)
            assert registration_invitation.duedate > 0
            assert 'has_valid_orcid_checksum' in registration_invitation.preprocess
        registration_fields = openreview_client.get_invitation(
            'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Registration'
        ).edit['note']['content']
        assert 'English' in registration_fields['indicate_your_languages']['value']['param']['enum']
        assert 'other_languages' in registration_fields
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Recognition_Request').duedate > 0
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Recognition_Request').duedate > 0
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/License_Agreement').duedate > 0
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Metareview_License_Agreement').duedate > 0

        # Pin 2023 and 2024 into next available year
        task_array = [
            arr_reviewer_max_load_task,
            arr_ac_max_load_task,
            arr_sac_max_load_task,
        ]
        venue_roles = [
            venue.get_reviewers_id(),
            venue.get_area_chairs_id(),
            venue.get_senior_area_chairs_id()
        ]

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Max_Load_And_Unavailability_Request')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Max_Load_And_Unavailability_Request')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Max_Load_And_Unavailability_Request')

        for role, task_field in zip(venue_roles, task_array):
            m = matching.Matching(venue, venue.client.get_group(role), None, None)
            m._create_edge_invitation(venue.get_custom_max_papers_id(m.match_group.id))

            openreview_client.post_invitation_edit(
                invitations=venue.get_meta_invitation_id(),
                readers=[venue.id],
                writers=[venue.id],
                signatures=[venue.id],
                invitation=openreview.api.Invitation(
                    id=f"{role}/-/{max_load_name}",
                    edit={
                        'note': {
                            'content':{
                                'next_available_year': {
                                    'value': {
                                        'param': {
                                            "input": "checkbox",
                                            "optional": True,
                                            "type": "integer",
                                            'enum' : list(set([2022, 2023, 2024] + task_field['next_available_year']['value']['param']['enum']))
                                        }
                                    }
                                }
                            }
                        }
                    }
                )
            )

    def test_june_cycle(self, client, openreview_client, helpers, test_client):
        # Build the previous cycle
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2 = openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        request_form_note = pc_client.post_note(openreview.Note(
            invitation='openreview.net/Support/-/Request_Form',
            signatures=['~Program_ARRChair1'],
            readers=[
                'openreview.net/Support',
                '~Program_ARRChair1'
            ],
            writers=[],
            content={
                'title': 'ACL Rolling Review 2023 - June',
                'Official Venue Name': 'ACL Rolling Review 2023 - June',
                'Abbreviated Venue Name': 'ARR - June 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Area Chairs (Metareviewers)': 'Yes, our venue has Area Chairs',
                'senior_area_chairs': 'Yes, our venue has Senior Area Chairs',
                'senior_area_chairs_assignment': 'Submissions',
                'ethics_chairs_and_reviewers': 'Yes, our venue has Ethics Chairs and Reviewers',
                'publication_chairs':'No, our venue does not have Publication Chairs',
                'Venue Start Date': '2023/06/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'Author and Reviewer Anonymity': 'Double-blind',
                'reviewer_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'area_chair_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'senior_area_chair_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'Open Reviewing Policy': 'Submissions and reviews should both be private.',
                'submission_readers': 'Assigned program committee (assigned reviewers, assigned area chairs, assigned senior area chairs if applicable)',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'api_version': '2',
                'submission_license': ['CC BY-SA 4.0'],
                'venue_organizer_agreement': [
                    'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.',
                    'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.',
                    'When assembling our group of reviewers and meta-reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)',
                    'We acknowledge that, if our venue\'s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.',
                    'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.',
                    'We will treat the OpenReview staff with kindness and consideration.'
                ]
            }))

        helpers.await_queue()

        # Post a deploy note
        june_deploy_edit = client.post_note(openreview.Note(
            content={'venue_id': 'aclweb.org/ACL/ARR/2023/June'},
            forum=request_form_note.forum,
            invitation='openreview.net/Support/-/Request{}/Deploy'.format(request_form_note.number),
            readers=['openreview.net/Support'],
            referent=request_form_note.forum,
            replyto=request_form_note.forum,
            signatures=['openreview.net/Support'],
            writers=['openreview.net/Support']
        ))

        helpers.await_queue_edit(client, invitation='openreview.net/Support/-/Request{}/Deploy'.format(request_form_note.number))

        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June')

        # June is the newest cycle by creation date, April is pruned
        active_venues = openreview_client.get_group('active_venues')
        arr_active_venues = {
            venue_id for venue_id in active_venues.members
            if venue_id.startswith('aclweb.org/ACL/ARR')
        }
        assert arr_active_venues == {
            'aclweb.org/ACL/ARR/2023/June',
            'aclweb.org/ACL/ARR/2023/August'
        }

        # Setup on an older cycle re-adds it to active_venues, pruning must remove it again and keep the newer cycles
        openreview_client.add_members_to_group('active_venues', 'aclweb.org/ACL/ARR/2023/April')
        april_venue = openreview.venue.Venue(openreview_client, 'aclweb.org/ACL/ARR/2023/April', 'openreview.net/Support')
        openreview.arr.ARR(openreview_client, 'aclweb.org/ACL/ARR/2023/April', 'openreview.net/Support', venue=april_venue).prune_active_arr_venues()

        active_venues = openreview_client.get_group('active_venues')
        arr_active_venues = {
            venue_id for venue_id in active_venues.members
            if venue_id.startswith('aclweb.org/ACL/ARR')
        }
        assert arr_active_venues == {
            'aclweb.org/ACL/ARR/2023/June',
            'aclweb.org/ACL/ARR/2023/August'
        }

        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Senior_Area_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Area_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Ethics_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Reviewers')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Ethics_Reviewers')
        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Authors')

        venue = openreview.helpers.get_conference(client, request_form_note.id, 'openreview.net/Support')

        # Populate past groups
        openreview_client.add_members_to_group(
            venue.get_reviewers_id(), [
                f"~Reviewer_ARR{num}1" for num in ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'NA']
            ]
        )
        openreview_client.add_members_to_group(
            venue.get_area_chairs_id(), [
                f"~AC_ARR{num}1" for num in ['One', 'Two', 'Three']
            ]
        )
        openreview_client.add_members_to_group(
            venue.get_senior_area_chairs_id(), [
                f"~SAC_ARR{num}1" for num in ['One', 'Two', 'Three']
            ]
        )
        openreview_client.add_members_to_group(
            venue.get_reviewers_id(), ["~Reviewer_ARRTwoMerge1"]
        )
        openreview_client.add_members_to_group(venue.get_ethics_chairs_id(), ['~EthicsChair_ARROne1'])
        openreview_client.add_members_to_group(venue.get_ethics_reviewers_id(), ['~EthicsReviewer_ARROne1'])

        ## Add overlap for deduplication test
        openreview_client.add_members_to_group(
            venue.get_reviewers_id(),
            ['~AC_ARROne1', '~SAC_ARROne1']
        )
        openreview_client.add_members_to_group(
            venue.get_area_chairs_id(),
            ['~SAC_ARROne1']
        )

        # Update submission fields
        ## override file size for tests
        arr_submission_content['software']['value']['param']['maxSize'] = 50
        pc_client.post_note(openreview.Note(
            invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Revision',
            forum=request_form_note.id,
            readers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'openreview.net/Support'],
            referent=request_form_note.id,
            replyto=request_form_note.id,
            signatures=['~Program_ARRChair1'],
            writers=[],
            content={
                'title': 'ACL Rolling Review 2023 - June',
                'Official Venue Name': 'ACL Rolling Review 2023 - June',
                'Abbreviated Venue Name': 'ARR - June 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Venue Start Date': '2023/08/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'publication_chairs':'No, our venue does not have Publication Chairs',  
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'Additional Submission Options': arr_submission_content,
                'remove_submission_options': ['keywords'],
                'homepage_override': { #TODO: Update
                    'location': 'Hawaii, USA',
                    'instructions': 'For author guidelines, please click [here](https://icml.cc/Conferences/2023/StyleAuthorInstructions)'
                }
            }
        ))

        helpers.await_queue()

        helpers.await_queue_edit(client, invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Revision')

        ## Post a submission to get Ethics Stage to work
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        note = openreview.api.Note(
            content = {
                'title': { 'value': 'Paper title '},
                'abstract': { 'value': 'This is an abstract ' },
                'authorids': { 'value': ['~SomeFirstName_User1', 'peter@mail.com', 'andrew@meta.com']},
                'authors': { 'value': ['SomeFirstName User', 'Peter SomeLastName', 'Andrew Mc'] },
                'TLDR': { 'value': 'This is a tldr '},
                'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                'paper_type': { 'value': 'Short' },
                'research_area': { 'value': 'NLP and Code Models' },
                'research_area_keywords': { 'value': 'A keyword' },
                'contribution_types': { 'value': 'NLP engineering experiment' },
                'other_languages': { 'value': 'Klingon' },
                'reassignment_request_area_chair': { 'value': 'This is not a resubmission' },
                'reassignment_request_reviewers': { 'value': 'This is not a resubmission' },
                'software': {'value': '/pdf/' + 'p' * 40 +'.zip' },
                'data': {'value': '/pdf/' + 'p' * 40 +'.zip' },
                'preprint': { 'value': 'no'},
                'preprint_status': { 'value': 'There is no non-anonymous preprint and we do not intend to release one. (this option is binding)'},
                'existing_preprints': { 'value': 'existing_preprints' },
                'preferred_venue': { 'value': 'ACL' },
                'visa_needs': { 'value': 'no' },
                'country_of_origin': {'value': 'US'},
                'service_contributor': {'value': ['~SomeFirstName_User1']},
                'consent_to_share_data': { 'value': 'yes' },
                'consent_to_share_submission_details': { 'value': 'On behalf of all authors, we agree to the terms above to share our submission details.' },
                "author_submission_checklist": { 'value': 'yes' },
                "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": { 'value': "On behalf of all authors, I do not agree" }
            }
        )

        test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=note)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/June/-/Submission', count=1)

        # Create ethics review stage to add values into domain
        now = datetime.datetime.now()
        start_date = now - datetime.timedelta(days=2)
        due_date = now + datetime.timedelta(days=3)
        stage_note = pc_client.post_note(openreview.Note(
            content={
                'ethics_review_start_date': start_date.strftime('%Y/%m/%d'),
                'ethics_review_deadline': (start_date + datetime.timedelta(seconds=3)).strftime('%Y/%m/%d'),
                'make_ethics_reviews_public': 'No, ethics reviews should NOT be revealed publicly when they are posted',
                'release_ethics_reviews_to_authors': "No, ethics reviews should NOT be revealed when they are posted to the paper\'s authors",
                'release_ethics_reviews_to_reviewers': 'Ethics Review should not be revealed to any reviewer, except to the author of the ethics review',
                'remove_ethics_review_form_options': 'ethics_review',
                'additional_ethics_review_form_options': {
                    "ethics_concerns": {
                        'order': 1,
                        'description': 'Briefly summarize the ethics concerns.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'maxLength': 200000,
                                'markdown': True,
                                'input': 'textarea'
                            }
                        }
                    }
                },
                'release_submissions_to_ethics_reviewers': 'We confirm we want to release the submissions and reviews to the ethics reviewers',
                'release_submissions_to_ethics_chairs': 'Yes, release flagged submissions to the ethics chairs.',
                'compute_affinity_scores': 'No'
            },
            forum=request_form_note.forum,
            referent=request_form_note.forum,
            invitation='openreview.net/Support/-/Request{}/Ethics_Review_Stage'.format(request_form_note.number),
            readers=[venue.get_program_chairs_id(), 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))

        helpers.await_queue()
        
        helpers.await_queue_edit(client, invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Ethics_Review_Stage')

        helpers.await_queue_edit(openreview_client, edit_id='aclweb.org/ACL/ARR/2023/June/Ethics_Reviewers/-/Submission_Group-0-1', count=1)

        ethics_review_invitations = openreview_client.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Ethics_Review')
        assert len(ethics_review_invitations) == 0

        flag_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Ethics_Review_Flag')
        assert flag_invitation.process
        assert 'for invitation_name in [review_name, meta_review_name, ae_checklist_name, reviewer_checklist_name]:' in flag_invitation.process
        assert 'ae_checklist_name' in flag_invitation.content
        assert 'reviewer_checklist_name' in flag_invitation.content

        venue = openreview.helpers.get_conference(client, request_form_note.id, 'openreview.net/Support')
        venue.create_ethics_review_stage()

        # Create past registration stages

        # Pin 2023 and 2024 into next available year
        for content in [
            arr_reviewer_max_load_task,
            arr_ac_max_load_task,
            arr_sac_max_load_task,
        ]:
            content['next_available_year']['value']['param']['enum'] = list(set([2022, 2023, 2024] + content['next_available_year']['value']['param']['enum']))
        
        registration_name = 'Registration'
        max_load_name = 'Max_Load_And_Unavailability_Request'
        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_reviewers_id(),
            name = registration_name,
            start_date = None,
            due_date = due_date,
            instructions = arr_registration_task_forum['instructions'],
            title = venue.get_reviewers_name() + ' ' + arr_registration_task_forum['title'],
            additional_fields=arr_registration_task)
        )
        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_reviewers_id(),
            name = max_load_name,
            start_date = None,
            due_date = due_date,
            instructions = arr_voluntary_reviewing_task_forum['instructions'],
            title = venue.get_reviewers_name() + ' ' + arr_voluntary_reviewing_task_forum['title'],
            additional_fields=arr_reviewer_max_load_task,
            remove_fields=['profile_confirmed', 'expertise_confirmed'])
        )
        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_reviewers_id(),
            name = 'License_Agreement',
            start_date = None,
            due_date = due_date,
            instructions = arr_content_license_task_forum['instructions'],
            title = arr_content_license_task_forum['title'],
            additional_fields=arr_content_license_task,
            remove_fields=['profile_confirmed', 'expertise_confirmed'])
        )

        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_area_chairs_id(),
            name = registration_name,
            start_date = None,
            due_date = due_date,
            instructions = arr_registration_task_forum['instructions'],
            title = venue.get_area_chairs_name() + ' ' + arr_registration_task_forum['title'],
            additional_fields=arr_registration_task)
        )
        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_area_chairs_id(),
            name = max_load_name,
            start_date = None,
            due_date = due_date,
            instructions = arr_voluntary_meta_reviewing_task_forum['instructions'],
            title = venue.get_area_chairs_name() + ' ' + arr_voluntary_meta_reviewing_task_forum['title'],
            additional_fields=arr_ac_max_load_task,
            remove_fields=['profile_confirmed', 'expertise_confirmed'])
        )

        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_senior_area_chairs_id(),
            name = registration_name,
            start_date = None,
            due_date = due_date,
            instructions = arr_registration_task_forum['instructions'],
            title = venue.senior_area_chairs_name.replace('_', ' ') + ' ' + arr_registration_task_forum['title'],
            additional_fields=arr_registration_task)
        )
        venue.registration_stages.append(
            openreview.stages.RegistrationStage(committee_id = venue.get_senior_area_chairs_id(),
            name = max_load_name,
            start_date = None,
            due_date = due_date,
            instructions = arr_max_load_task_forum['instructions'],
            title = venue.senior_area_chairs_name.replace('_', ' ') + ' ' + arr_max_load_task_forum['title'],
            additional_fields=arr_sac_max_load_task,
            remove_fields=['profile_confirmed', 'expertise_confirmed'])
        )
        venue.create_registration_stages()

        note = openreview_client.get_notes(invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}_Form')[0]
        assert note.content['title']['value'] == 'Reviewer Voluntary Unavailability and Maximum Load Request'
        assert note.content['instructions']['value'] == '''Please complete this form to indicate your maximum load for voluntary reviewing for this cycle, or your (un)availability for voluntary reviewing. If you wish to change your maximum load, please delete your previous request using the trash icon, refresh the page and submit a new request.

**This will be overridden with the mandatory reviewing load if you submit at least one paper in this cycle and are qualified to review.**'''

        note = openreview_client.get_notes(invitation=f'{venue.get_area_chairs_id()}/-/{max_load_name}_Form')[0]
        assert note.content['title']['value'] == 'Area Chair Voluntary Unavailability and Maximum Load Request'
        assert note.content['instructions']['value'] == '''Please complete this form to indicate your maximum load for voluntary meta-reviewing for this cycle, or your (un)availability for voluntary meta-reviewing. If you wish to change your maximum load, please delete your previous request using the trash icon, refresh the page and submit a new request.

**This will be overridden with the mandatory meta-reviewing load if you submit at least one paper in this cycle and are qualified to meta-review.**'''
        # Restore preprocess validation after creating historical registration stages
        # Add max load preprocess validation
        invitation_builder = openreview.arr.InvitationBuilder(venue)
        venue_roles = [
            venue.get_reviewers_id(),
            venue.get_area_chairs_id(),
            venue.get_senior_area_chairs_id()
        ]
        for role in venue_roles:
            openreview_client.post_invitation_edit(
                invitations=venue.get_meta_invitation_id(),
                readers=[venue.id],
                writers=[venue.id],
                signatures=[venue.id],
                invitation=openreview.api.Invitation(
                    id=f"{role}/-/{registration_name}",
                    preprocess=invitation_builder.get_process_content('process/profile_link_preprocess.py')
                )
            )
            openreview_client.post_invitation_edit(
                invitations=venue.get_meta_invitation_id(),
                readers=[venue.id],
                writers=[venue.id],
                signatures=[venue.id],
                invitation=openreview.api.Invitation(
                    id=f"{role}/-/{max_load_name}",
                    preprocess=invitation_builder.get_process_content('process/max_load_preprocess.py')
                )
            )

        # Post some past registration notes
        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer1@aclrollingreview.com', password=helpers.strong_password)
        reviewer_two_client = openreview.api.OpenReviewClient(username = 'reviewer2@aclrollingreview.com', password=helpers.strong_password)
        reviewer_two_merge_client = openreview.api.OpenReviewClient(username = 'reviewer2-1@aclrollingreview.com', password=helpers.strong_password)
        reviewer_three_client = openreview.api.OpenReviewClient(username = 'reviewer3@aclrollingreview.com', password=helpers.strong_password)
        reviewer_four_client = openreview.api.OpenReviewClient(username = 'reviewer4@aclrollingreview.com', password=helpers.strong_password)
        reviewer_five_client = openreview.api.OpenReviewClient(username = 'reviewer5@aclrollingreview.com', password=helpers.strong_password)
        reviewer_na_client = openreview.api.OpenReviewClient(username = 'reviewerna@aclrollingreview.com', password=helpers.strong_password)
        ac_client = openreview.api.OpenReviewClient(username = 'ac1@aclrollingreview.com', password=helpers.strong_password)
        sac_client = openreview.api.OpenReviewClient(username = 'sac1@aclrollingreview.com', password=helpers.strong_password)
        sac_two_client = openreview.api.OpenReviewClient(username = 'sac2@aclrollingreview.com', password=helpers.strong_password)
        sac_three_client = openreview.api.OpenReviewClient(username = 'sac3@aclrollingreview.com', password=helpers.strong_password)

        registration_content = {
            'profile_confirmed': { 'value': 'Yes' },
            'expertise_confirmed': { 'value': 'Yes' },
            'are_you_a_student': { 'value': 'No, I am not a student.' },
            'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
            'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
            'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
            'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
            'indicate_your_research_areas': { 'value': ['NLP and Code Models'] },
            'contribution_types': { 'value': ['NLP engineering experiment'] },
            'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
            'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'N/A: I have no publications in ACL Anthology.' },
            'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'N/A: I do not have any publications or preprints.' },
            'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'N/A: I do not have any publications or preprints.' },
        }

        with pytest.raises(openreview.OpenReviewException, match=r'does not contain a DBLP link'):
            reviewer_three_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
                signatures=['~Reviewer_ARRThree1'],
                note=openreview.api.Note(content=deepcopy(registration_content))
            )

        reviewer_three_profile = reviewer_three_client.get_profile('~Reviewer_ARRThree1')
        reviewer_three_profile.content['dblp'] = 'https://dblp.org/pid/arr/reviewer-three'
        reviewer_three_client.post_profile(reviewer_three_profile)

        registration_content['confirm_your_openreview_profile_contains_an_ACL_anthology_URL']['value'] = 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.'
        with pytest.raises(openreview.OpenReviewException, match=r'does not contain an ACL Anthology link'):
            reviewer_three_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
                signatures=['~Reviewer_ARRThree1'],
                note=openreview.api.Note(content=deepcopy(registration_content))
            )

        reviewer_three_profile.content['aclanthology'] = 'https://aclanthology.org/people/r/reviewer-arr-three/'
        reviewer_three_client.post_profile(reviewer_three_profile)

        registration_content['confirm_your_openreview_profile_contains_your_ORCID_ID']['value'] = 'My OpenReview profile contains a valid ORCID ID.'
        with pytest.raises(openreview.OpenReviewException, match=r'does not contain an ORCID link'):
            reviewer_three_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
                signatures=['~Reviewer_ARRThree1'],
                note=openreview.api.Note(content=deepcopy(registration_content))
            )

        reviewer_three_profile.content['orcid'] = 'https://orcid.org/0000-0002-1825-0098'
        reviewer_three_client.post_profile(reviewer_three_profile)
        with pytest.raises(openreview.OpenReviewException, match=r'ORCID iD.*invalid checksum'):
            reviewer_three_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
                signatures=['~Reviewer_ARRThree1'],
                note=openreview.api.Note(content=deepcopy(registration_content))
            )

        reviewer_three_profile.content['orcid'] = 'https://orcid.org/0000-0000-0000-0036'
        reviewer_three_client.post_profile(reviewer_three_profile)

        profile_links = [
            (reviewer_client, '~Reviewer_ARROne1', 'reviewer-one', '0000-0000-0000-001X'),
            (reviewer_two_client, '~Reviewer_ARRTwo1', 'reviewer-two', '0000-0000-0000-0028'),
            (ac_client, '~AC_ARROne1', 'ac-one', '0000-0000-0000-0044'),
            (sac_client, '~SAC_ARROne1', 'sac-one', '0000-0000-0000-0052'),
            (sac_two_client, '~SAC_ARRTwo1', 'sac-two', '0000-0000-0000-0060'),
            (sac_three_client, '~SAC_ARRThree1', 'sac-three', '0000-0000-0000-0079')
        ]
        for profile_client, profile_id, link_id, orcid in profile_links:
            profile = profile_client.get_profile(profile_id)
            profile.content['dblp'] = f'https://dblp.org/pid/arr/{link_id}'
            profile.content['aclanthology'] = f'https://aclanthology.org/people/a/{link_id}/'
            profile.content['orcid'] = f'https://orcid.org/{orcid}'
            profile_client.post_profile(profile)

        reviewer_client.post_note_edit(
            invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['NLP and Code Models', 'Information Extraction'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'My OpenReview profile contains a valid ORCID ID.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'Yes, I maintain a full list of my publications in my OpenReview profile.' },
                }
            )
        )
        reviewer_two_client.post_note_edit(
            invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
            signatures=['~Reviewer_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['Human-Centered NLP and Human-AI Interaction', 'NLP and Code Models', 'Dialogue and Interactive Systems'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'My OpenReview profile contains a valid ORCID ID.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'Yes, I maintain a full list of my publications in my OpenReview profile.' },
                }
            )
        )

        # Post duplicate and merge profiles
        reviewer_two_merge_client.post_note_edit(
            invitation=f'{venue.get_reviewers_id()}/-/{registration_name}',
            signatures=['~Reviewer_ARRTwoMerge1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['Human-Centered NLP and Human-AI Interaction', 'NLP and Code Models'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'N/A: I have no publications listed in DBLP.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'N/A: I have no publications in ACL Anthology.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'N/A: I do not have any publications or preprints.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'N/A: I do not have any publications or preprints.' },
                }
            )
        )
        # Merge profiles
        openreview_client.merge_profiles('~Reviewer_ARRTwo1', '~Reviewer_ARRTwoMerge1')
        profile = openreview_client.get_profile('~Reviewer_ARRTwo1')
        assert len(profile.content['names']) == 3
        profile.content['names'][0]['username'] == '~Reviewer_ARRTwo1'
        profile.content['names'][1]['preferred'] == True
        profile.content['names'][1]['username'] == '~Reviewer_Alternate_ARRTwo1'
        profile.content['names'][2]['username'] == '~Reviewer_ARRTwoMerge1'

        ac_client.post_note_edit(
            invitation=f'{venue.get_area_chairs_id()}/-/{registration_name}',
            signatures=['~AC_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['NLP and Code Models', 'NLP Applications'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'My OpenReview profile contains a valid ORCID ID.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'Yes, I maintain a full list of my publications in my OpenReview profile.' },
                }
            )
        )
        sac_client.post_note_edit(
            invitation=f'{venue.get_senior_area_chairs_id()}/-/{registration_name}',
            signatures=['~SAC_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['NLP and Code Models', 'Human-Centered NLP and Human-AI Interaction', 'NLP Applications'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'My OpenReview profile contains a valid ORCID ID.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'Yes, I maintain a full list of my publications in my OpenReview profile.' },
                }
            )
        )
        sac_two_client.post_note_edit(
            invitation=f'{venue.get_senior_area_chairs_id()}/-/{registration_name}',
            signatures=['~SAC_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['NLP and Code Models', 'Human-Centered NLP and Human-AI Interaction', 'NLP Applications'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'My OpenReview profile contains a valid ORCID ID.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'Yes, I maintain a full list of my publications in my OpenReview profile.' },
                }
            )
        )
        sac_three_client.post_note_edit(
            invitation=f'{venue.get_senior_area_chairs_id()}/-/{registration_name}',
            signatures=['~SAC_ARRThree1'],
            note=openreview.api.Note(
                content = {
                    'profile_confirmed': { 'value': 'Yes' },
                    'expertise_confirmed': { 'value': 'Yes' },
                    'are_you_a_student': { 'value': 'No, I am not a student.' },
                    'what_is_your_highest_level_of_completed_education': { 'value': 'Doctorate' },
                    'confirm_you_are_qualified_to_review': { 'value': 'Yes, I meet the ARR requirements to be a reviewer.' },
                    'confirm_your_profile_has_past_domains': { 'value': 'Yes' },
                    'confirm_your_profile_has_all_email_addresses': { 'value': 'Yes' },
                    'indicate_your_research_areas': { 'value': ['NLP and Code Models', 'Human-Centered NLP and Human-AI Interaction', 'NLP Applications'] },
                    'contribution_types': { 'value': ['NLP engineering experiment'] },
                    'confirm_your_openreview_profile_contains_a_DBLP_link': { 'value': 'My OpenReview profile contains a link to my DBLP profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': { 'value': 'My OpenReview profile contains a link to an ACL Anthology profile with just my papers.' },
                    'confirm_your_openreview_profile_contains_your_ORCID_ID': { 'value': 'My OpenReview profile contains a valid ORCID ID.' },
                    'confirm_your_openreview_profile_contains_your_publication_record': { 'value': 'Yes, I maintain a full list of my publications in my OpenReview profile.' },
                }
            )
        )


        # Post past unavailability notes
        reviewer_client.post_note_edit( ## Reviewer should be available - next available date is now
            invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 0 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                    'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                    'next_available_month': { 'value': 'August'},
                    'next_available_year': { 'value': 2023}
                }
            )
        )
        with pytest.raises(openreview.OpenReviewException, match=r'Please provide both your next available year and month'):
            reviewer_two_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRTwo1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 0 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_month': { 'value': 'August'}
                    }
                )
            )
        with pytest.raises(openreview.OpenReviewException, match=r'Please provide both your next available year and month'):
            reviewer_two_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRTwo1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 0 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_year': { 'value': 2024}
                    }
                )
            )
        with pytest.raises(openreview.OpenReviewException, match="Please only provide your next available year and month if you are unavailable this cycle. Click Cancel to reset these fields and fill out the form again."):
            reviewer_two_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRTwo1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 4 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_year': { 'value': 2024}
                    }
                )
            )
        with pytest.raises(openreview.OpenReviewException, match="Please only provide your next available year and month if you are unavailable this cycle. Click Cancel to reset these fields and fill out the form again."):
            reviewer_two_client.post_note_edit(
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRTwo1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 4 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_month': { 'value': 'August'}
                    }
                )
            )
            
        reviewer_two_client.post_note_edit( ## Reviewer should not be available - 1 month past next cycle
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRTwo1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 0 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_month': { 'value': 'September'},
                        'next_available_year': { 'value': 2023}
                    }
                )
            )
        reviewer_three_client.post_note_edit( ## Reviewer should be available - 1 month in the past
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRThree1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 0 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'No, I do not consent to donating anonymous metadata of my review for research.' },
                        'next_available_month': { 'value': 'July'},
                        'next_available_year': { 'value': 2023}
                    }
                )
            )
        reviewer_four_client.post_note_edit( ## Reviewer should be available - 1 year in the past
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRFour1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 0 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_month': { 'value': 'August'},
                        'next_available_year': { 'value': 2022}
                    }
                )
            )
        reviewer_five_client.post_note_edit( ## Reviewer should be available - 1 year in the past + 1 month in the past
                invitation=f'{venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_ARRFive1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 0 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                        'next_available_month': { 'value': 'July'},
                        'next_available_year': { 'value': 2022}
                    }
                )
            ) 
        ac_client.post_note_edit( ## AC should not be available - 1 year into future
            invitation=f'{venue.get_area_chairs_id()}/-/{max_load_name}',
            signatures=['~AC_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 0 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                    'next_available_month': { 'value': 'August'},
                    'next_available_year': { 'value': 2024}
                }
            )
        )
        sac_client.post_note_edit( ## SAC should not be available - 1 month + 1 year into future
            invitation=f'{venue.get_senior_area_chairs_id()}/-/{max_load_name}',
            signatures=['~SAC_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'availability_this_cycle': { 'value': "I confirm that I will serve as SAC in this cycle, with the review load shared equally with other SACs (computed per track in conference-associated cycles)." },
                    'next_available_month': { 'value': 'September'},
                    'next_available_year': { 'value': 2024}
                }
            )
        )
        sac_two_client.post_note_edit( ## SAC should be available
            invitation=f'{venue.get_senior_area_chairs_id()}/-/{max_load_name}',
            signatures=['~SAC_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'availability_this_cycle': { 'value': "I confirm that I will serve as SAC in this cycle, with the review load shared equally with other SACs (computed per track in conference-associated cycles)." }
                }
            )
        )

        # Create past expertise edges
        user_client = openreview.api.OpenReviewClient(username='reviewer1@aclrollingreview.com', password=helpers.strong_password)
        archive_note = user_client.post_note_edit(
            invitation='openreview.net/Archive/-/Direct_Upload',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note = openreview.api.Note(
                pdate = openreview.tools.datetime_millis(datetime.datetime(2019, 4, 30)),
                content = {
                    'title': { 'value': 'Paper title 2' },
                    'abstract': { 'value': 'Paper abstract 2' },
                    'authors': { 'value': ['Reviewer ARR', 'Test2 Client'] },
                    'authorids': { 'value': ['~Reviewer_Alternate_ARROne1', 'test2@mail.com'] },
                    'venue': { 'value': 'Arxiv' }
                },
                license = 'CC BY-SA 4.0'
        ))
        user_client.post_edge(
            openreview.api.Edge(
                invitation = venue.get_expertise_selection_id(committee_id = venue.get_reviewers_id()),
                readers = [venue.id, '~Reviewer_ARROne1'],
                writers = [venue.id, '~Reviewer_ARROne1'],
                signatures = ['~Reviewer_ARROne1'],
                head = archive_note['note']['id'],
                tail = '~Reviewer_ARROne1',
                label = 'Exclude'
        ))
        user_client = openreview.api.OpenReviewClient(username='ac1@aclrollingreview.com', password=helpers.strong_password)
        user_client.post_edge(
            openreview.api.Edge(
                invitation = venue.get_expertise_selection_id(committee_id = venue.get_area_chairs_id()),
                readers = [venue.id, '~AC_ARROne1'],
                writers = [venue.id, '~AC_ARROne1'],
                signatures = ['~AC_ARROne1'],
                head = archive_note['note']['id'],
                tail = '~AC_ARROne1',
                label = 'Exclude'
        ))
        user_client = openreview.api.OpenReviewClient(username='sac1@aclrollingreview.com', password=helpers.strong_password)
        user_client.post_edge(
            openreview.api.Edge(
                invitation = venue.get_expertise_selection_id(committee_id = venue.get_senior_area_chairs_id()),
                readers = [venue.id, '~SAC_ARROne1'],
                writers = [venue.id, '~SAC_ARROne1'],
                signatures = ['~SAC_ARROne1'],
                head = archive_note['note']['id'],
                tail = '~SAC_ARROne1',
                label = 'Exclude'
        ))

        # Create past reviewer license
        license_edit = reviewer_four_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Reviewers/-/License_Agreement',
            signatures=['~Reviewer_ARRFour1'],
            note=openreview.api.Note(
                content = {
                    "attribution": { "value": "Yes, I wish to be attributed."},
                    "agreement": { "value": "I agree for this cycle and all future cycles until I explicitly revoke my decision"}
                }    
            )
        )

        assert reviewer_four_client.get_note(license_edit['note']['id'])

        license_edit = reviewer_five_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Reviewers/-/License_Agreement',
            signatures=['~Reviewer_ARRFive1'],
            note=openreview.api.Note(
                content = {
                    "agreement": { "value": "I do not agree"}
                }    
            )
        )

        assert reviewer_five_client.get_note(license_edit['note']['id'])

    def test_ac_recruitment(self, client, openreview_client, helpers, request_page, selenium):

        pc_client = openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]

        reviewer_details = '''acextra1@aclrollingreview.com, AC ARRExtraOne\nacextra2@aclrollingreview.com, AC ARRExtraOne'''
        pc_client.post_note(openreview.Note(
            content={
                'title': 'Recruitment',
                'invitee_role': 'Area_Chairs',
                'invitee_details': reviewer_details,
                'invitation_email_subject': '[ARR August 2023] Invitation to serve as {{invitee_role}}',
                'invitation_email_content': 'Dear {{fullname}},\n\nYou have been nominated by the program chair committee of ACL ARR 2023 August to serve as {{invitee_role}}.\n\n{{invitation_url}}\n\nCheers!\n\nProgram Chairs'
            },
            forum=request_form.forum,
            replyto=request_form.forum,
            invitation='openreview.net/Support/-/Request{}/Recruitment'.format(request_form.number),
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))

        helpers.await_queue()

        assert len(openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members) == 0
        assert len(openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs/Invited').members) == 2

        messages = openreview_client.get_messages(subject = '[ARR August 2023] Invitation to serve as Area Chair')
        assert len(messages) == 2

        for message in messages:
            text = message['content']['text']

            invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
            helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Recruitment', count=2)

        messages = openreview_client.get_messages(subject='[ARR - August 2023] Area Chair Invitation accepted')
        assert len(messages) == 2

        assert 'acextra1@aclrollingreview.com' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members
        assert 'acextra2@aclrollingreview.com' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members

        openreview_client.remove_members_from_group(
            'aclweb.org/ACL/ARR/2023/August/Area_Chairs',
            [
                'acextra1@aclrollingreview.com',
                'acextra2@aclrollingreview.com'
            ]
        )

    def test_reviewer_recruitment(self, client, openreview_client, helpers, request_page, selenium):

        pc_client = openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]

        reviewer_details = '''reviewerextra1@aclrollingreview.com, Reviewer ARRExtraOne
reviewerextra2@aclrollingreview.com, Reviewer ARRExtraTwo
'''
        pc_client.post_note(openreview.Note(
            content={
                'title': 'Recruitment',
                'invitee_role': 'Reviewers',
                'invitee_details': reviewer_details,
                'invitation_email_subject': '[ARR August 2023] Invitation to serve as {{invitee_role}}',
                'invitation_email_content': 'Dear {{fullname}},\n\nYou have been nominated by the program chair committee of ACL ARR 2023 August to serve as {{invitee_role}}.\n\n{{invitation_url}}\n\nCheers!\n\nProgram Chairs'
            },
            forum=request_form.forum,
            replyto=request_form.forum,
            invitation='openreview.net/Support/-/Request{}/Recruitment'.format(request_form.number),
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))

        helpers.await_queue()

        assert len(openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers/Invited').members) == 2
        assert len(openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers/Declined').members) == 0

        messages = openreview_client.get_messages(subject = '[ARR August 2023] Invitation to serve as Reviewer')
        assert len(messages) == 2

        for idx, message in enumerate(messages):
            text = message['content']['text']

            invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
            if idx == 0:
                helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)
            else:
                helpers.respond_invitation(selenium, request_page, invitation_url, accept=False)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Recruitment', count=2)

        messages = openreview_client.get_messages(subject='[ARR - August 2023] Reviewer Invitation accepted')
        assert len(messages) == 1
        messages = openreview_client.get_messages(subject='[ARR - August 2023] Reviewer Invitation declined')
        assert len(messages) == 1

        assert len(openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers/Invited').members) == 2
        assert len(openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers/Declined').members) == 1

        assert 'reviewerextra1@aclrollingreview.com' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers').members

        openreview_client.remove_members_from_group(
            'aclweb.org/ACL/ARR/2023/August/Reviewers',
            ['reviewerextra1@aclrollingreview.com']
        )

    
    def test_submission_preprocess(self, client, openreview_client, test_client, helpers):
        # Update the submission preprocess function and test validation for combinations
        # of previous_URL/reassignment_request_area_chair/reassignment_request_reviewers
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        june_request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[0]
        june_venue = openreview.helpers.get_conference(client, june_request_form.id, 'openreview.net/Support')
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')

        generic_note_content = {
            'title': { 'value': 'Paper title '},
            'abstract': { 'value': 'This is an abstract ' },
            'authorids': { 'value': ['~SomeFirstName_User1', 'peter@mail.com', 'andrew@meta.com']},
            'authors': { 'value': ['SomeFirstName User', 'Peter SomeLastName', 'Andrew Mc'] },
            'TLDR': { 'value': 'This is a tldr '},
            'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
            'paper_type': { 'value': 'Short' },
            'research_area': { 'value': 'NLP and Code Models' },
            'research_area_keywords': { 'value': 'A keyword' },
            'contribution_types': { 'value': 'NLP engineering experiment' },
            'languages_studied': { 'value': ['English'] },
            'reassignment_request_area_chair': { 'value': 'This is not a resubmission' },
            'reassignment_request_reviewers': { 'value': 'This is not a resubmission' },
            'software': {'value': '/pdf/' + 'p' * 40 +'.zip' },
            'data': {'value': '/pdf/' + 'p' * 40 +'.zip' },
            'preprint': { 'value': 'no'},
            'preprint_status': { 'value': 'There is no non-anonymous preprint and we do not intend to release one. (this option is binding)'},
            'existing_preprints': { 'value': 'existing_preprints' },
            'preferred_venue': { 'value': 'ACL' },
            'visa_needs': { 'value': 'no' },
            'country_of_origin': {'value': 'US'},
            'service_contributor': {'value': ['~SomeFirstName_User1']},
            'consent_to_share_data': { 'value': 'yes' },
            'consent_to_share_submission_details': { 'value': 'On behalf of all authors, we agree to the terms above to share our submission details.' },
            "author_submission_checklist": { 'value': 'yes' },
            "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": { 'value': "On behalf of all authors, I do not agree" }
        }

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        invitation_builder = openreview.arr.InvitationBuilder(june_venue)

        pc_client.post_note(
            openreview.Note(
                content={
                    'form_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'author_consent_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'author_consent_end_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'maximum_load_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'maximum_load_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f'openreview.net/Support/-/Request{june_request_form.number}/ARR_Configuration',
                forum=june_request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'openreview.net/Support'],
                referent=june_request_form.id,
                replyto=june_request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        # Allow: submission with no previous URL
        note = openreview.api.Note(
            content = generic_note_content
        )

        allowed_note = test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=note)
        
        helpers.await_queue_edit(openreview_client, edit_id=allowed_note['id'])

        # Allow: submission with valid previous URL
        note = openreview.api.Note(
            content = {
                    **generic_note_content,
                    'previous_URL': { 'value': f"https://openreview.net/forum?id={allowed_note['note']['id']}" },
                    'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                }
        )

        allowed_note_second = test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=openreview.api.Note(
                content = {**generic_note_content}
            )
        )
        
        helpers.await_queue_edit(openreview_client, edit_id=allowed_note_second['id'])

        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': f"https://openreview.net//forum?id={allowed_note['note']['id']}" },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))

        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': 'https://openreview.net/pdf?id=1234' },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))
        
        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': 'https://openreview.net/forum?id=1234&replyto=4567' },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))

        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': f'https://openreview.net/forum?id=1234&referrer=[Author%20Console](/group?id=aclweb.org/ACL/ARR/2023/June)' },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))
                
        # Test with comma-separated URLs
        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission with the exact format:'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': f'https://openreview.net/forum?id={allowed_note["note"]["id"]}, https://openreview.net/forum?id=1234' },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))
                
        # Test with URLs separated by "AND"
        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission with the exact format:'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': f'https://openreview.net/forum?id={allowed_note["note"]["id"]} AND https://openreview.net/forum?id=1234' },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))
                
        # Test with lowercase "and" separator
        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission with the exact format:'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        **generic_note_content,
                        'previous_URL': { 'value': f'https://openreview.net/forum?id={allowed_note["note"]["id"]} and https://openreview.net/forum?id=1234' },
                        'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                        'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' }
                    }
                ))

        # Not allowed: submission with invalid previous URL
        with pytest.raises(openreview.OpenReviewException, match=r'previous_URL value must be a valid link to an OpenReview submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'previous_URL': { 'value': 'https://arxiv.org/abs/1234.56789' },
                    'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )

        # Not allowed: submission with reassignment requests and no previous URL
        with pytest.raises(openreview.OpenReviewException, match=r'You have selected a reassignment request with no previous URL. Please enter a URL or close and re-open the submission form to clear your reassignment request'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )

        # Not allowed: submission with reviewer reassignment request and no previous URL
        with pytest.raises(openreview.OpenReviewException, match=r'You have selected a reassignment request with no previous URL. Please enter a URL or close and re-open the submission form to clear your reassignment request'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )

        # Not allowed: submission with AE reassignment request and no previous URL
        with pytest.raises(openreview.OpenReviewException, match=r'You have selected a reassignment request with no previous URL. Please enter a URL or close and re-open the submission form to clear your reassignment request'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )

        # Not allowed: submission with previous URL and no reassignment requests
        with pytest.raises(openreview.OpenReviewException, match=r'Since you are re-submitting, please indicate if you would like the same editors/reviewers as your indicated previous submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'previous_URL': { 'value': f"https://openreview.net/forum?id={allowed_note['note']['id']}" },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )

        # Not allowed: submission with previous URL and only reviewer reassignment request
        with pytest.raises(openreview.OpenReviewException, match=r'Since you are re-submitting, please indicate if you would like the same editors/reviewers as your indicated previous submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'previous_URL': { 'value': f"https://openreview.net/forum?id={allowed_note['note']['id']}" },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )

        # Not allowed: submission with previous URL and only AE reassignment request
        with pytest.raises(openreview.OpenReviewException, match=r'Since you are re-submitting, please indicate if you would like the same editors/reviewers as your indicated previous submission'):
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                content = {
                    **generic_note_content,
                    'previous_URL': { 'value': f"https://openreview.net/forum?id={allowed_note['note']['id']}" },
                    'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                    'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                }
            )
        )
        # Create a fresh June submission, delete it before deadline
        deleted_source_content = {
            'title': { 'value': 'Paper title '},
            'abstract': { 'value': 'This is an abstract ' },
            'authorids': { 'value': ['~SomeFirstName_User1', 'peter@mail.com', 'andrew@meta.com']},
            'authors': { 'value': ['SomeFirstName User', 'Peter SomeLastName', 'Andrew Mc'] },
            'TLDR': { 'value': 'This is a tldr '},
            'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
            'paper_type': { 'value': 'Short' },
            'research_area': { 'value': 'NLP and Code Models' },
            'research_area_keywords': { 'value': 'A keyword' },
            'contribution_types': { 'value': 'NLP engineering experiment' },
            'languages_studied': { 'value': ['English'] },
            'reassignment_request_area_chair': { 'value': 'This is not a resubmission' },
            'reassignment_request_reviewers': { 'value': 'This is not a resubmission' },
            'software': {'value': '/pdf/' + 'p' * 40 +'.zip' },
            'data': {'value': '/pdf/' + 'p' * 40 +'.zip' },
            'preprint': { 'value': 'yes'},
            'preprint_status': { 'value': 'There is no non-anonymous preprint and we do not intend to release one. (this option is binding)'},
            'existing_preprints': { 'value': 'existing_preprints' },
            'preferred_venue': { 'value': 'ACL' },
            'visa_needs': { 'value': 'no' },
            'country_of_origin': {'value': 'US'},
            'service_contributor': {'value': ['~SomeFirstName_User1']},
            'consent_to_share_data': { 'value': 'yes' },
            'consent_to_share_submission_details': { 'value': 'On behalf of all authors, we agree to the terms above to share our submission details.' },
            "author_submission_checklist": { 'value': 'yes' },
            "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": { 'value': "On behalf of all authors, I do not agree" }
        }

        deleted_source_content['title'] = { 'value': 'Desk rejected before deadline (resubmission test)' }
        deleted_source_content['reassignment_request_area_chair'] = { 'value': 'This is not a resubmission' }
        deleted_source_content['reassignment_request_reviewers'] = { 'value': 'This is not a resubmission' }
        deleted_source_content.pop('previous_URL', None)
        deleted_source_content.pop('explanation_of_revisions_PDF', None)
        deleted_source_content.pop('justification_for_not_keeping_action_editor_or_reviewers', None)

        deleted_submission_edit = test_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/-/Submission',
            signatures=['~SomeFirstName_User1'],
            note=openreview.api.Note(content=deleted_source_content)
        )
        # Finish creating the Authors group before deleting the submission.
        helpers.await_queue_edit(openreview_client, edit_id=deleted_submission_edit['id'])
        delete_edit = openreview_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs'],
            writers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs'],
            signatures=['aclweb.org/ACL/ARR/2023/June/Program_Chairs'],
            note=openreview.api.Note(
                id=deleted_submission_edit['note']['id'],
                ddate=openreview.tools.datetime_millis(datetime.datetime.now())
            )
        )

        # Call post submission to setup for reassignment tests
        pc_client.post_note(openreview.Note(
            invitation=f'openreview.net/Support/-/Request{june_request_form.number}/Revision',
            forum=june_request_form.id,
            readers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'openreview.net/Support'],
            referent=june_request_form.id,
            replyto=june_request_form.id,
            signatures=['~Program_ARRChair1'],
            writers=[],
            content={
                'title': 'ACL Rolling Review 2023 - June',
                'Official Venue Name': 'ACL Rolling Review 2023 - June',
                'Abbreviated Venue Name': 'ARR - June 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Venue Start Date': '2023/08/01',
                'Submission Start Date': (now - datetime.timedelta(days=10)).strftime('%Y/%m/%d'),
                'Submission Deadline': (now + datetime.timedelta(seconds=10)).strftime('%Y/%m/%d'),
                'publication_chairs':'No, our venue does not have Publication Chairs',  
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'Additional Submission Options': arr_submission_content,
                'remove_submission_options': ['keywords'],
                'homepage_override': { #TODO: Update
                    'location': 'Hawaii, USA',
                    'instructions': 'For author guidelines, please click [here](https://icml.cc/Conferences/2023/StyleAuthorInstructions)'
                }
            }
        ))

        helpers.await_queue()
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/June/Reviewers/-/Submission_Group-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/June/Area_Chairs/-/Submission_Group-0-1', count=2)

    def test_no_assignment_preprocess(self, client, openreview_client, test_client, helpers):
        # If reviewer assignment quota is not set, check that pre-processes don't fail
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[0]
        june_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        submissions = june_venue.get_submissions(sort='number:asc')
        assert len(submissions) == 3
        assert pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission1/Reviewers')
        assert pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Reviewers')
        assert pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Reviewers')

        assert pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission1/Area_Chairs')
        assert pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs')
        assert pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Area_Chairs')


        client.post_note(openreview.Note(
            content={
                'title': 'Paper Matching Setup',
                'matching_group': 'aclweb.org/ACL/ARR/2023/June/Reviewers',
                'compute_conflicts': 'NeurIPS',
                'compute_conflicts_N_years': '3',
                'compute_affinity_scores': 'No'
            },
            forum=request_form.id,
            replyto=request_form.id,
            invitation=f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup',
            readers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))
        helpers.await_queue()

        openreview_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Reviewers/-/Assignment_Configuration',
            readers=[june_venue.id],
            writers=[june_venue.id],
            signatures=[june_venue.id],
            note=openreview.api.Note(
                content={
                    "title": { "value": 'rev-matching'},
                    "user_demand": { "value": '3'},
                    "max_papers": { "value": '6'},
                    "min_papers": { "value": '0'},
                    "alternates": { "value": '10'},
                    "paper_invitation": { "value": 'aclweb.org/ACL/ARR/2023/June/-/Submission&content.venueid=aclweb.org/ACL/ARR/2023/June/Submission'},
                    "match_group": { "value": 'aclweb.org/ACL/ARR/2023/June/Reviewers'},
                    "aggregate_score_invitation": { "value": 'aclweb.org/ACL/ARR/2023/June/Reviewers/-/Aggregate_Score'},
                    "conflicts_invitation": { "value": 'aclweb.org/ACL/ARR/2023/June/Reviewers/-/Conflict'},
                    "solver": { "value": 'FairFlow'},
                    "status": { "value": 'Deployed'},
                }
            )
        )

        for reviewer_id in [
            '~Reviewer_ARROne1',
            '~Reviewer_ARRTwo1',
            '~Reviewer_ARRThree1',
            '~Reviewer_ARRFour1',
            '~Reviewer_ARRFive1',
        ]:
            assert openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/June/Reviewers/-/Proposed_Assignment',
                head = submissions[0].id,
                tail = reviewer_id,
                signatures = ['aclweb.org/ACL/ARR/2023/June/Program_Chairs'],
                weight = 1,
                label = 'rev-matching'
            ))
        assert len(openreview_client.get_all_edges(
            invitation='aclweb.org/ACL/ARR/2023/June/Reviewers/-/Proposed_Assignment',
            head=submissions[0].id
        )) == 5

        june_venue.set_assignments(assignment_title='rev-matching', committee_id='aclweb.org/ACL/ARR/2023/June/Reviewers', overwrite=True, enable_reviewer_reassignment=True)
        
        #Check that the right max papers is set
        max_load_name = june_venue.get_custom_max_papers_id('Reviewers')
        max_paper_invitation = openreview_client.get_invitation(id=f"{june_venue.id}/{max_load_name}")
        assert max_paper_invitation.edit['weight']['param']['default'] == 6

        ## Break quotas
        assert openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/June/Reviewers/-/Assignment',
            head = submissions[0].id,
            tail = '~Reviewer_ARRSix1',
            signatures = ['aclweb.org/ACL/ARR/2023/June/Program_Chairs'],
            weight = 1
        ))
        assert openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/June/Reviewers/-/Invite_Assignment',
            head = submissions[0].id,
            tail = 'invitereviewerjune@aclrollingreview.org',
            signatures = ['aclweb.org/ACL/ARR/2023/June/Program_Chairs'],
            weight = 0,
            label = "Invitation Sent"
        ))





    def test_copy_members(self, client, openreview_client, helpers):
        # Create a previous cycle (2023/June) and test the script that copies all roles
        # (reviewers/ACs/SACs/ethics reviewers/ethics chairs) into the current cycle (2023/August)

        # Create groups for previous cycle
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[0]
        june_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')

        now = datetime.datetime.now()

        pc_client.post_note(
            openreview.Note(
                content={
                    'previous_cycle': 'aclweb.org/ACL/ARR/2023/June',
                    'setup_shared_data_date': (openreview.tools.datetime.datetime.now() - datetime.timedelta(minutes=10)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Share_Data-0-1', count=1)

        # Call twice to ensure data only gets copied once
        pc_client.post_note(
            openreview.Note(
                content={
                    'previous_cycle': 'aclweb.org/ACL/ARR/2023/June',
                    'setup_shared_data_date': (openreview.tools.datetime.datetime.now() - datetime.timedelta(minutes=3)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Share_Data-0-1', count=2)

        # Find August in readers of groups and registration notes
        assert set(pc_client_v2.get_group(june_venue.get_reviewers_id()).members).difference({'~AC_ARROne1', '~SAC_ARROne1'}) == set(pc_client_v2.get_group(august_venue.get_reviewers_id()).members)
        assert set(pc_client_v2.get_group(june_venue.get_area_chairs_id()).members).difference({'~SAC_ARROne1'}) == set(pc_client_v2.get_group(august_venue.get_area_chairs_id()).members)
        assert set(pc_client_v2.get_group(june_venue.get_senior_area_chairs_id()).members) == set(pc_client_v2.get_group(august_venue.get_senior_area_chairs_id()).members)
        assert set(pc_client_v2.get_group(june_venue.get_ethics_reviewers_id()).members) == set(pc_client_v2.get_group(august_venue.get_ethics_reviewers_id()).members)
        assert set(pc_client_v2.get_group(june_venue.get_ethics_chairs_id()).members) == set(pc_client_v2.get_group(august_venue.get_ethics_chairs_id()).members)

        june_reviewer_registration_notes = pc_client_v2.get_all_notes(invitation=f"{june_venue.get_reviewers_id()}/-/Registration")
        august_reviewer_registration_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_reviewers_id()}/-/Registration")
        august_reviewer_signatures = [a.signatures[0] for a in august_reviewer_registration_notes]
        assert set(august_reviewer_signatures) == set([
          '~Reviewer_ARRTwo1',
          '~Reviewer_Alternate_ARROne1'
        ])

        ## Check that signatures only have 1 from Reviewer 2
        assert '~Reviewer_ARRTwoMerge1' not in august_reviewer_signatures

        june_ac_registration_notes = pc_client_v2.get_all_notes(invitation=f"{june_venue.get_area_chairs_id()}/-/Registration")
        august_ac_registration_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_area_chairs_id()}/-/Registration")
        august_ac_signatures = [a.signatures[0] for a in august_ac_registration_notes]
        assert all(j.signatures[0] in august_ac_signatures for j in june_ac_registration_notes)

        june_sac_registration_notes = pc_client_v2.get_all_notes(invitation=f"{june_venue.get_senior_area_chairs_id()}/-/Registration")
        august_sac_registration_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_senior_area_chairs_id()}/-/Registration")
        august_sac_signatures = [a.signatures[0] for a in august_sac_registration_notes]
        assert all(j.signatures[0] in august_sac_signatures for j in june_sac_registration_notes)

        # Load and check for August in readers of edges
        june_reviewers_with_edges = {o['id']['tail']: o['values'][0]['head'] for o in pc_client_v2.get_grouped_edges(invitation=f"{june_venue.get_reviewers_id()}/-/Expertise_Selection", groupby='tail', select='head')}
        june_acs_with_edges = {o['id']['tail']: o['values'][0]['head'] for o in pc_client_v2.get_grouped_edges(invitation=f"{june_venue.get_area_chairs_id()}/-/Expertise_Selection", groupby='tail', select='head')}
        june_sacs_with_edges = {o['id']['tail']: o['values'][0]['head'] for o in pc_client_v2.get_grouped_edges(invitation=f"{june_venue.get_senior_area_chairs_id()}/-/Expertise_Selection", groupby='tail', select='head')}

        august_reviewers_with_edges = {o['id']['tail']: o['values'][0]['head'] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_reviewers_id()}/-/Expertise_Selection", groupby='tail', select='head')}
        august_acs_with_edges = {o['id']['tail']: o['values'][0]['head'] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_area_chairs_id()}/-/Expertise_Selection", groupby='tail', select='head')}
        august_sacs_with_edges = {o['id']['tail']: o['values'][0]['head'] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_senior_area_chairs_id()}/-/Expertise_Selection", groupby='tail', select='head')}
    
        for reviewer, edges in june_reviewers_with_edges.items():
            assert reviewer in august_reviewers_with_edges
            assert set(edges) == set(august_reviewers_with_edges[reviewer])

        for ac, edges in june_acs_with_edges.items():
            assert ac in august_acs_with_edges
            assert set(edges) == set(august_acs_with_edges[ac])

        for sac, edges in june_sacs_with_edges.items():
            assert sac in august_sacs_with_edges
            assert set(edges) == set(august_sacs_with_edges[sac])

        ## Add overlap for deduplication test
        assert all(overlap not in openreview_client.get_group(august_venue.get_reviewers_id()).members for overlap in ['~AC_ARROne1', '~SAC_ARROne1'])
        assert all(overlap not in openreview_client.get_group(august_venue.get_area_chairs_id()).members for overlap in ['~SAC_ARROne1'])

        # Check reviewer license notes
        june_reviewer_license_notes = pc_client_v2.get_all_notes(invitation=f"{june_venue.get_reviewers_id()}/-/License_Agreement")
        august_reviewer_license_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_reviewers_id()}/-/License_Agreement")
        assert len(june_reviewer_license_notes) > len(august_reviewer_license_notes) ## One June reviewer did not agree
        assert '~Reviewer_ARRFour1' in [note.signatures[0] for note in august_reviewer_license_notes]
        assert '~Reviewer_ARRFive1' not in [note.signatures[0] for note in august_reviewer_license_notes]

        # Trigger preferred email computation by updating the invitation cdate
        openreview_client.post_invitation_edit(
            invitations='aclweb.org/ACL/ARR/2023/August/-/Edit',
            signatures=['~Super_User1'],
            invitation=openreview.api.Invitation(
                id='aclweb.org/ACL/ARR/2023/August/-/Preferred_Emails',
                cdate=openreview.tools.datetime_millis(datetime.datetime.now()) + 2000,
            )
        )
        
        helpers.await_queue_edit(openreview_client, edit_id='aclweb.org/ACL/ARR/2023/August/-/Preferred_Emails-0-0', count=2)
        
        # Verify that preferred email edges are created for ethics chair and ethics reviewer
        ethics_chair_edges = openreview_client.get_edges(head='~EthicsChair_ARROne1', invitation='aclweb.org/ACL/ARR/2023/August/-/Preferred_Emails')
        assert len(ethics_chair_edges) == 1
        assert ethics_chair_edges[0].tail == 'ec1@aclrollingreview.com'
        
        ethics_reviewer_edges = openreview_client.get_edges(head='~EthicsReviewer_ARROne1', invitation='aclweb.org/ACL/ARR/2023/August/-/Preferred_Emails')
        assert len(ethics_reviewer_edges) == 1
        assert ethics_reviewer_edges[0].tail == 'reviewerethics@aclrollingreview.com'
        
        # Verify that the Preferred_Emails_Readers group includes ethics chairs and publication chairs
        preferred_emails_readers_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Preferred_Emails_Readers')
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in preferred_emails_readers_group.members
        assert 'aclweb.org/ACL/ARR/2023/August/Publication_Chairs' not in preferred_emails_readers_group.members
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Reviewers' not in preferred_emails_readers_group.members


    def test_unavailability_process_functions(self, client, openreview_client, helpers):
        # Update the process functions for each of the unavailability forms, set up the custom max papers
        # invitations and test that each note posts an edge

        # Load the venues
        now = datetime.datetime.now()
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[0]
        june_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        
        registration_name = 'Registration'
        max_load_name = 'Max_Load_And_Unavailability_Request'
        # r1 r3 r4 r5 should have no notes + edges | r2 ac1 sac1 should have notes + edges (unavailable)
        migrated_reviewers = {'~Reviewer_ARRTwo1'}
        august_reviewer_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_reviewers_id()}/-/{max_load_name}")
        assert len(august_reviewer_notes) == len(migrated_reviewers)
        assert set([note.signatures[0] for note in august_reviewer_notes]) == migrated_reviewers
        assert all(note.content['maximum_load_this_cycle']['value'] == 0 for note in august_reviewer_notes)

        migrated_acs = {'~AC_ARROne1'}
        august_ac_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_area_chairs_id()}/-/{max_load_name}")
        assert len(august_ac_notes) == len(migrated_acs)
        assert set([note.signatures[0] for note in august_ac_notes]) == migrated_acs
        assert all(note.content['maximum_load_this_cycle']['value'] == 0 for note in august_ac_notes)

        migrated_sacs = {'~SAC_ARROne1'}
        august_sacs_notes = pc_client_v2.get_all_notes(invitation=f"{august_venue.get_senior_area_chairs_id()}/-/{max_load_name}")
        assert len(august_sacs_notes) == len(migrated_sacs)
        assert set([note.signatures[0] for note in august_sacs_notes]) == migrated_sacs
        assert all('will NOT be able to serve' in note.content['availability_this_cycle']['value'] for note in august_sacs_notes)

        august_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_ac_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_area_chairs_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_sac_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_senior_area_chairs_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}

        assert migrated_reviewers == set(august_reviewer_edges.keys())
        assert migrated_acs == set(august_ac_edges.keys())
        assert migrated_sacs == set(august_sac_edges.keys())
        assert all(len(weight_list) == 1 for weight_list in august_reviewer_edges.values())
        assert all(len(weight_list) == 1 for weight_list in august_ac_edges.values())
        assert all(len(weight_list) == 1 for weight_list in august_sac_edges.values())
        assert all(
            all(value == 0 for value in weight_list) 
            for weight_list in august_reviewer_edges.values()
        )
        assert all(
            all(value == 0 for value in weight_list)
            for weight_list in august_ac_edges.values()
        )
        assert all(
            all(value == 0 for value in weight_list)
            for weight_list in august_sac_edges.values()
        )

        # Test posting new notes and finding the edges
        ethics_reviewer_client = openreview.api.OpenReviewClient(username = 'reviewerethics@aclrollingreview.com', password=helpers.strong_password)
        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer1@aclrollingreview.com', password=helpers.strong_password)
        ac_client = openreview.api.OpenReviewClient(username = 'ac2@aclrollingreview.com', password=helpers.strong_password)
        sac_client = openreview.api.OpenReviewClient(username = 'sac2@aclrollingreview.com', password=helpers.strong_password)

        ethics_reviewer_note_edit = ethics_reviewer_client.post_note_edit(
                invitation=f'{august_venue.get_ethics_reviewers_id()}/-/{max_load_name}',
                signatures=['~EthicsReviewer_ARROne1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 2 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                    }
                )
            )
        reviewer_note_edit = reviewer_client.post_note_edit(
                invitation=f'{august_venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_Alternate_ARROne1'],
                note=openreview.api.Note(
                    content = {
                        'maximum_load_this_cycle': { 'value': 4 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                    }
                )
            ) 
        ac_note_edit = ac_client.post_note_edit(
            invitation=f'{august_venue.get_area_chairs_id()}/-/{max_load_name}',
            signatures=['~AC_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' },
                }
            )
        )
        sac_note_edit = sac_client.post_note_edit(
            invitation=f'{august_venue.get_senior_area_chairs_id()}/-/{max_load_name}',
            signatures=['~SAC_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'availability_this_cycle': { 'value': 'I confirm that I will serve as SAC in this cycle, with the review load shared equally with other SACs (computed per track in conference-associated cycles).' },
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=ethics_reviewer_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=ac_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=sac_note_edit['id'])

        august_ethics_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_ethics_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_ac_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_area_chairs_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        assert '~EthicsReviewer_ARROne1' in august_ethics_reviewer_edges
        assert len(august_ethics_reviewer_edges['~EthicsReviewer_ARROne1']) == 1 and set(august_ethics_reviewer_edges['~EthicsReviewer_ARROne1']) == {2}
        assert '~Reviewer_ARROne1' in august_reviewer_edges
        assert len(august_reviewer_edges['~Reviewer_ARROne1']) == 1 and set(august_reviewer_edges['~Reviewer_ARROne1']) == {4}
        assert '~AC_ARRTwo1' in august_ac_edges
        assert len(august_ac_edges['~AC_ARRTwo1']) == 1 and set(august_ac_edges['~AC_ARRTwo1']) == {6}

        # Test editing
        ethics_reviewer_note_edit = ethics_reviewer_client.post_note_edit(
                invitation=f'{august_venue.get_ethics_reviewers_id()}/-/{max_load_name}',
                signatures=['~EthicsReviewer_ARROne1'],
                note=openreview.api.Note(
                    id = ethics_reviewer_note_edit['note']['id'],
                    content = {
                        'maximum_load_this_cycle': { 'value': 3 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                    }
                )
            )
        reviewer_note_edit = reviewer_client.post_note_edit(
                invitation=f'{august_venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_Alternate_ARROne1'],
                note=openreview.api.Note(
                    id = reviewer_note_edit['note']['id'],
                    content = {
                        'maximum_load_this_cycle': { 'value': 5 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                    }
                )
            ) 
        ac_note_edit = ac_client.post_note_edit(
            invitation=f'{august_venue.get_area_chairs_id()}/-/{max_load_name}',
            signatures=['~AC_ARRTwo1'],
            note=openreview.api.Note(
                id = ac_note_edit['note']['id'],
                content = {
                    'maximum_load_this_cycle': { 'value': 7 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' }
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=ethics_reviewer_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=ac_note_edit['id'])

        august_ethics_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_ethics_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_ac_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_area_chairs_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        assert '~EthicsReviewer_ARROne1' in august_ethics_reviewer_edges
        assert len(august_ethics_reviewer_edges['~EthicsReviewer_ARROne1']) == 1 and set(august_ethics_reviewer_edges['~EthicsReviewer_ARROne1']) == {3}
        assert '~Reviewer_ARROne1' in august_reviewer_edges
        assert len(august_reviewer_edges['~Reviewer_ARROne1']) == 1 and set(august_reviewer_edges['~Reviewer_ARROne1']) == {5}
        assert '~AC_ARRTwo1' in august_ac_edges
        assert len(august_ac_edges['~AC_ARRTwo1']) == 1 and set(august_ac_edges['~AC_ARRTwo1']) == {7}

        # Test deleting
        ethics_reviewer_note_edit = ethics_reviewer_client.post_note_edit(
                invitation=f'{august_venue.get_ethics_reviewers_id()}/-/{max_load_name}',
                signatures=['~EthicsReviewer_ARROne1'],
                note=openreview.api.Note(
                    id = ethics_reviewer_note_edit['note']['id'],
                    ddate = openreview.tools.datetime_millis(now),
                    content = {
                        'maximum_load_this_cycle': { 'value': 3 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                    }
                )
            )
        reviewer_note_edit = reviewer_client.post_note_edit(
                invitation=f'{august_venue.get_reviewers_id()}/-/{max_load_name}',
                signatures=['~Reviewer_Alternate_ARROne1'],
                note=openreview.api.Note(
                    id = reviewer_note_edit['note']['id'],
                    ddate = openreview.tools.datetime_millis(now),
                    content = {
                        'maximum_load_this_cycle': { 'value': 5 },
                        'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                        'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                    }
                )
            ) 
        ac_note_edit = ac_client.post_note_edit(
            invitation=f'{august_venue.get_area_chairs_id()}/-/{max_load_name}',
            signatures=['~AC_ARRTwo1'],
            note=openreview.api.Note(
                id = ac_note_edit['note']['id'],
                ddate = openreview.tools.datetime_millis(now),
                content = {
                    'maximum_load_this_cycle': { 'value': 7 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=ethics_reviewer_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_note_edit['id'])
        helpers.await_queue_edit(openreview_client, edit_id=ac_note_edit['id'])

        august_ethics_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_ethics_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_reviewer_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_reviewers_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        august_ac_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{august_venue.get_area_chairs_id()}/-/Custom_Max_Papers", groupby='tail', select='weight')}
        assert '~EthicsReviewer_ARROne1' not in august_ethics_reviewer_edges
        assert '~Reviewer_ARROne1' not in august_reviewer_edges
        assert '~AC_ARRTwo1' not in august_ac_edges

        # Set data for resubmission unavailability
        reviewer_five_client = openreview.api.OpenReviewClient(username = 'reviewer5@aclrollingreview.com', password=helpers.strong_password)
        ac_three_client = openreview.api.OpenReviewClient(username = 'ac3@aclrollingreview.com', password=helpers.strong_password)

        reviewer_five_client.post_note_edit(
            invitation=f'{august_venue.get_reviewers_id()}/-/{max_load_name}',
            signatures=['~Reviewer_ARRFive1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 0 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' },
                    'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                }
            )
        ) 
        ac_three_client.post_note_edit(
            invitation=f'{august_venue.get_area_chairs_id()}/-/{max_load_name}',
            signatures=['~AC_ARRThree1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 0 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' }
                }
            )
        )

        # Increase load again for AC2
        ac_note_edit = ac_client.post_note_edit(
            invitation=f'{august_venue.get_area_chairs_id()}/-/{max_load_name}',
            signatures=['~AC_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' }
                }
            )
        )
        
    def test_reviewer_tasks(self, client, openreview_client, helpers):
        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer1@aclrollingreview.com', password=helpers.strong_password)
        ac_client = openreview.api.OpenReviewClient(username = 'ac1@aclrollingreview.com', password=helpers.strong_password)

        # Recognition tasks
        recognition_edit = reviewer_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Recognition_Request',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note=openreview.api.Note(
                content = {
                    "request_a_letter_of_recognition":{
                        "value": "Yes, please send me a letter of recognition for my service as a reviewer / AE"
                    }
                }    
            )
        )

        assert reviewer_client.get_note(recognition_edit['note']['id'])

        recognition_edit = ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Recognition_Request',
            signatures=['~AC_ARROne1'],
            note=openreview.api.Note(
                content = {
                    "request_a_letter_of_recognition":{
                        "value": "Yes, please send me a letter of recognition for my service as a reviewer / AE"
                    }
                }    
            )
        )

        assert ac_client.get_note(recognition_edit['note']['id'])

        # License task
        license_edit = reviewer_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/License_Agreement',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note=openreview.api.Note(
                content = {
                    "attribution": { "value": "Yes, I wish to be attributed."},
                    "agreement": { "value": "I agree"}
                }    
            )
        )

        assert reviewer_client.get_note(license_edit['note']['id'])

        reviewer_two_client = openreview.api.OpenReviewClient(username = 'reviewer2@aclrollingreview.com', password=helpers.strong_password)
        license_edit = reviewer_two_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/License_Agreement',
            signatures=['~Reviewer_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    "agreement": { "value": "I do not agree"}
                }    
            )
        )

        assert reviewer_two_client.get_note(license_edit['note']['id'])

        license_edit = ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Metareview_License_Agreement',
            signatures=['~AC_ARROne1'],
            note=openreview.api.Note(
                content = {
                    "agreement":{
                        "value": "I agree"
                    }
                }    
            )
        )

        assert ac_client.get_note(license_edit['note']['id'])

    def test_submissions(self, client, openreview_client, helpers, test_client):

        def _generate_valid_content(i, domains, submission):
            content =  {
                'title': { 'value': 'Paper title ' + str(i) },
                'abstract': { 'value': 'This is an abstract ' + str(i) },
                'authorids': { 'value': ['~SomeFirstName_User1', 'peter@mail.com', 'andrew@' + domains[i % 10]] },
                'authors': { 'value': ['SomeFirstName User', 'Peter SomeLastName', 'Andrew Mc'] },
                'TLDR': { 'value': 'This is a tldr ' + str(i) },
                'pdf': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                'paper_type': { 'value': 'Short' },
                'research_area': { 'value': 'NLP and Code Models' },
                'research_area_keywords': { 'value': 'A keyword' },
                'contribution_types': { 'value': 'NLP engineering experiment' },
                'languages_studied': { 'value': ['English'] },
                'reassignment_request_area_chair': { 'value': 'This is not a resubmission' },
                'reassignment_request_reviewers': { 'value': 'This is not a resubmission' },
                'previous_URL': { 'value': f'https://openreview.net/forum?id={submission.id}' },
                'explanation_of_revisions_PDF': {'value': '/pdf/' + 'p' * 40 +'.pdf' },
                'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                'justification_for_not_keeping_action_editor_or_reviewers': { 'value': 'We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission.' },
                'software': {'value': '/pdf/' + 'p' * 40 +'.zip' },
                'data': {'value': '/pdf/' + 'p' * 40 +'.zip' },
                'preprint': { 'value': 'yes' if i % 2 == 0 else 'no' },
                'preprint_status': { 'value': 'There is no non-anonymous preprint and we do not intend to release one. (this option is binding)'},
                'existing_preprints': { 'value': 'existing_preprints' },
                'preferred_venue': { 'value': 'ACL' },
                'visa_needs': { 'value': 'no' },
                'country_of_origin': {'value': 'US'},
                'service_contributor': {'value': ['~SomeFirstName_User1']},
                'consent_to_share_data': { 'value': 'yes' },
                'consent_to_share_submission_details': { 'value': 'On behalf of all authors, we agree to the terms above to share our submission details.' },
                "author_submission_checklist": { 'value': 'yes' },
                "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": { 'value': "On behalf of all authors, I agree" if i % 2 == 0 else 'On behalf of all authors, I do not agree' }
            }
            return content

        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form_note=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        june_submission = openreview_client.get_all_notes(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission')[0]

        pc_client.post_note(openreview.Note(
            invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Revision',
            forum=request_form_note.id,
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            referent=request_form_note.id,
            replyto=request_form_note.id,
            signatures=['~Program_ARRChair1'],
            writers=[],
            content={
                'title': 'ACL Rolling Review 2023 - August',
                'Official Venue Name': 'ACL Rolling Review 2023 - August',
                'Abbreviated Venue Name': 'ARR - August 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Venue Start Date': '2023/08/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'publication_chairs':'No, our venue does not have Publication Chairs',  
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'Additional Submission Options': arr_submission_content,
                'remove_submission_options': ['keywords'],
                'homepage_override': { #TODO: Update
                    'location': 'Hawaii, USA',
                    'instructions': 'For author guidelines, please click [here](https://icml.cc/Conferences/2023/StyleAuthorInstructions)'
                }
            }
        ))

        helpers.await_queue()

        domains = ['umass.edu', 'amazon.com', 'fb.com', 'cs.umass.edu', 'google.com', 'mit.edu', 'deepmind.com', 'co.ux', 'apple.com', 'nvidia.com']
        for i in range(1,102):
            note = openreview.api.Note(
                content = _generate_valid_content(i, domains, june_submission)
            )

            # Reduce SAC load
            if i % 3 == 0: ## Skip first one for testing track not posted to reassignment
                note.content['research_area']['value'] = 'Dialogue and Interactive Systems'

            if i == 1 or i == 101:
                note.content['authors']['value'].append('SAC ARROne')
                note.content['authorids']['value'].append('~SAC_ARROne1')

            if i == 4:
                note.content['reassignment_request_reviewers']['value'] = 'No, I want the same set of reviewers from our previous submission (subject to their availability)'

            if i == 6: ## Remove resubmission information from content
                del note.content['previous_URL']
                del note.content['explanation_of_revisions_PDF']
                note.content['reassignment_request_reviewers']['value'] = 'This is not a resubmission'
                note.content['reassignment_request_area_chair']['value'] = 'This is not a resubmission'
                del note.content['justification_for_not_keeping_action_editor_or_reviewers']

            openreview_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=note)

        # Reject: previous URL pointing to a submission the submitter is not an author of
        not_author_client = openreview.api.OpenReviewClient(username='reviewer3@aclrollingreview.com', password=helpers.strong_password)
        not_author_note = openreview.api.Note(
            content = _generate_valid_content(102, domains, june_submission)
        )
        not_author_note.content['authors']['value'] = ['Reviewer ARRThree']
        not_author_note.content['authorids']['value'] = ['~Reviewer_ARRThree1']
        with pytest.raises(openreview.OpenReviewException, match=r'.*does not correspond to an ARR submission you are an author of.*'):
            not_author_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~Reviewer_ARRThree1'],
                note=not_author_note)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', count=101)

        submissions = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc', details='replies')
        assert len(submissions) == 101
        assert ['aclweb.org/ACL/ARR/2023/August', '~SomeFirstName_User1', 'peter@mail.com', 'andrew@amazon.com', '~SAC_ARROne1'] == submissions[0].readers
        assert ['~SomeFirstName_User1', 'peter@mail.com', 'andrew@amazon.com', '~SAC_ARROne1'] == submissions[0].content['authorids']['value']

        # Check the list of authors is included in the submission email
        messages = openreview_client.get_messages(to='peter@mail.com', subject='ARR - August 2023 has received your submission titled Paper title 1')
        messages = [m for m in messages if f'Submission Number: {submissions[0].number}\n' in m['content']['text']]
        assert len(messages) == 1
        assert f'''Title: Paper title 1

Authors: SomeFirstName User, Peter SomeLastName, Andrew Mc, SAC ARROne 

Abstract: This is an abstract 1''' in messages[0]['content']['text']

        # Try additional submission posting with August paper
        note = openreview.api.Note(content = _generate_valid_content(0, domains, june_submission))
        with pytest.raises(openreview.OpenReviewException, match=r'The provided URL points to a submission in the current cycle. Please provide a link to a previous ARR submission.'):
            note.content['previous_URL']['value'] = f'https://openreview.net/forum?id={submissions[0].id}'
            test_client.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
                signatures=['~SomeFirstName_User1'],
                note=note
            )

        authors_group = openreview_client.get_group(id='aclweb.org/ACL/ARR/2023/August/Authors')

        for i in range(1,102):
            assert f'aclweb.org/ACL/ARR/2023/August/Submission{i}/Authors' in authors_group.members

        # Post comment as authors to chairs
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        comment_edit = test_client.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Author-Editor_Confidential_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August', f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'],
            signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'
                ],
                content={
                    "comment": { "value": "This is a comment"}
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        for submission in submissions:
            if submission.number % 2 == 0:# "On behalf of all authors, I agree"
                assert openreview_client.get_invitation(
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/-/Blind_Submission_License_Agreement'
                ).duedate == None

            # Add check for counters
            assert submission.content['number_of_reviewer_checklists']['value'] == 0
            assert submission.content['number_of_action_editor_checklists']['value'] == 0

    def test_submitted_contributor_form(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        # Create registration form
        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        pc_client.post_note(
            openreview.Note(
                content={
                    'reviewer_nomination_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_nomination_end_date': (due_date).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        submitted_author_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form')
        assert submitted_author_invitation
        assert 'has_valid_orcid_checksum' in submitted_author_invitation.preprocess
        submitted_author_fields = submitted_author_invitation.edit['note']['content']
        assert 'English' in submitted_author_fields['indicate_your_languages']['value']['param']['enum']
        assert 'other_languages' in submitted_author_fields

        notes = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form_Form')
        assert len(notes) == 1
        replyto_note = notes[0]
        assert replyto_note.content['title']['value'] == 'Submitted Service Contributor Form'

        submitted_author_content = {
            'confirm_you_are_willing_to_serve_as_a_reviewer_or_AC': {'value': "I will serve as a reviewer or area chair (AC) in this cycle if ARR considers me qualified."},
            'confirm_emergency_policy': {'value': 'I confirm that in case of unforeseen circumstances I will provide a replacement.'},
            'confirm_endorsement': {'value': 'I confirm that the submission(s) for which I serve meet the expected quality level: ready for consideration for acceptance at a top-tier conference.'},
            'serving_as_a_regular_or_emergency_reviewer_or_AC': {'value': "Yes, I am willing to serve as an emergency reviewer or AC."},
            'indicate_emergency_reviewer_load': {'value': "3"},
            'confirm_you_are_qualified_to_review': {'value': "Yes, I meet the ARR requirements to be a reviewer."},
            'are_you_a_student': {'value': "Yes, I am a Masters student."},
            'what_is_your_highest_level_of_completed_education': {'value': "Doctorate"},
            'confirm_your_profile_has_past_domains': {'value': "Yes"},
            'confirm_your_profile_has_all_email_addresses': {'value': "Yes"},
            'meta_data_donation': {'value': "Yes, If selected as a reviewer, I consent to donating anonymous metadata of my review for research."},
            'indicate_your_research_areas': {'value': ["NLP and Code Models"]},
            'contribution_types': {'value': ["NLP engineering experiment"]},
            'indicate_your_languages': {'value': ["English"]},
            'other_languages': {'value': "Klingon"},
            'confirm_your_openreview_profile_contains_a_DBLP_link': {'value': "My OpenReview profile contains a link to my DBLP profile with just my papers."},
            'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': {'value': "My OpenReview profile contains a link to an ACL Anthology profile with just my papers."},
            'confirm_your_openreview_profile_contains_your_ORCID_ID': {'value': "My OpenReview profile contains a valid ORCID ID."},
            'confirm_your_openreview_profile_contains_your_publication_record': {'value': "Yes, I maintain a full list of my publications in my OpenReview profile."},
            'attribution': {'value': "Yes, I wish to be attributed."},
            'agreement': {'value': "I agree"},
        }

        with pytest.raises(openreview.OpenReviewException, match=r'does not contain a DBLP link'):
            test_client.post_note_edit(
                invitation='aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form',
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(content=deepcopy(submitted_author_content))
            )

        author_profile = test_client.get_profile('~SomeFirstName_User1')
        author_profile.content['dblp'] = 'https://dblp.org/pid/arr/submitted-author'
        author_profile.content['aclanthology'] = 'https://aclanthology.org/people/s/submitted-author/'
        author_profile.content['orcid'] = 'https://orcid.org/0000-0002-1825-0097'
        test_client.post_profile(author_profile)

        test_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form',
            signatures=['~SomeFirstName_User1'],
            note=openreview.api.Note(content=deepcopy(submitted_author_content))
        )
        
        # Change dates
        updated_now = datetime.datetime.now()
        pc_client.post_note(
            openreview.Note(
                content={
                    'reviewer_nomination_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_nomination_end_date': (updated_now).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )
        helpers.await_queue()

        # Test that the form is closed "The Invitation aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form has expired"
        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form has expired'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form",
                signatures=['~SomeFirstName_User1'],
                note=openreview.api.Note(
                    content={
                        'confirm_you_are_willing_to_serve_as_a_reviewer_or_AC': {'value': "I will serve as a reviewer or area chair (AC) in this cycle if ARR considers me qualified."},
                        'confirm_emergency_policy': {'value': 'I confirm that in case of unforeseen circumstances I will provide a replacement.'},
                        'confirm_endorsement': {'value': 'I confirm that the submission(s) for which I serve meet the expected quality level: ready for consideration for acceptance at a top-tier conference.'},
                        'serving_as_a_regular_or_emergency_reviewer_or_AC': {'value': "Yes, I am willing to serve as an emergency reviewer or AC."},
                        'indicate_emergency_reviewer_load': {'value': '3'},
                        'confirm_you_are_qualified_to_review': {'value': "Yes, I meet the ARR requirements to be a reviewer."},
                        'are_you_a_student': {'value': "Yes, I am a Masters student."},
                        'what_is_your_highest_level_of_completed_education': {'value': "Doctorate"},
                        'confirm_your_profile_has_past_domains': {'value': "Yes"},
                        'confirm_your_profile_has_all_email_addresses': {'value': "Yes"},
                        'meta_data_donation': {'value': "Yes, If selected as a reviewer, I consent to donating anonymous metadata of my review for research."},
                        'indicate_your_research_areas': {'value': ["Generation"]},
                        'contribution_types': {'value': ["NLP engineering experiment"]},
                        'indicate_your_languages': {'value': ["English"]},
                        'confirm_your_openreview_profile_contains_a_DBLP_link': {'value': "My OpenReview profile contains a link to my DBLP profile with just my papers."},
                        'confirm_your_openreview_profile_contains_an_ACL_anthology_URL': {'value': "My OpenReview profile contains a link to an ACL Anthology profile with just my papers."},
                        'confirm_your_openreview_profile_contains_your_ORCID_ID': {'value': "My OpenReview profile contains a valid ORCID ID."},
                        'confirm_your_openreview_profile_contains_your_publication_record': {'value': "Yes, I maintain a full list of my publications in my OpenReview profile."},
                        'attribution': {'value': "Yes, I wish to be attributed."},
                        'agreement': {'value': "I agree"},
                    }
                )
            )
        
        # Manually add new field
        openreview_client.post_invitation_edit(
            invitations='aclweb.org/ACL/ARR/2023/August/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/August'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            invitation=openreview.api.Invitation(
                id = f"aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form",
                edit = {
                    'note': {
                        'content': {
                            "paper_type": {
                                "value": {
                                    "param": {
                                        "input": "radio",
                                        "enum": [
                                            "Long",
                                            "Short"
                                        ],
                                        "optional": False,
                                        "type": "string"
                                    }
                                },
                                "description": "Long or short. See the CFP for the requirements for long and short papers.",
                                "order": 11
                            }
                        }
                    }
                }
            )
        )
        # Change dates and check that field is in invitation
        pc_client.post_note(
            openreview.Note(
                content={
                    'reviewer_nomination_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_nomination_end_date': (due_date).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )
        helpers.await_queue()

        invitation = openreview_client.get_invitation(f"aclweb.org/ACL/ARR/2023/August/Contributors/-/Submitted_Contributor_Form")
        assert 'paper_type' in invitation.edit['note']['content']

    def test_post_submission(self, client, openreview_client, helpers, test_client, request_page, selenium):

        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]

        ## assert that no readers exist for any submission
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        for submission in submissions:
            assert 'readers' not in submission.content['authors']
            assert 'readers' not in submission.content['authorids']

        ## close the submissions
        now = datetime.datetime.now()
        due_date = now - datetime.timedelta(days=1)
        pc_client.post_note(openreview.Note(
            content={
                'title': 'ACL Rolling Review 2023 - August',
                'Official Venue Name': 'ACL Rolling Review 2023 - August',
                'Abbreviated Venue Name': 'ARR - August 2023',
                'Official Website URL': 'http://aclrollingreview.org',
                'program_chair_emails': ['editors@aclrollingreview.org', 'pc@aclrollingreview.org'],
                'contact_email': 'editors@aclrollingreview.org',
                'Venue Start Date': '2023/08/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'Submission Start Date': (now - datetime.timedelta(days=30)).strftime('%Y/%m/%d'),
                'publication_chairs':'No, our venue does not have Publication Chairs',  
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'Additional Submission Options': arr_submission_content,
                'remove_submission_options': ['keywords'],
                'homepage_override': { #TODO: Update
                    'location': 'Hawaii, USA',
                    'instructions': 'For author guidelines, please click [here](https://icml.cc/Conferences/2023/StyleAuthorInstructions)'
                }
            },
            forum=request_form.forum,
            invitation='openreview.net/Support/-/Request{}/Revision'.format(request_form.number),
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            referent=request_form.forum,
            replyto=request_form.forum,
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))

        helpers.await_queue()
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Post_Submission-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Preprint_Post_Submission-0-1', count=2)

        # Setup on an older cycle does not prune newer cycles
        active_venues = openreview_client.get_group('active_venues')
        arr_active_venues = {
            venue_id for venue_id in active_venues.members
            if venue_id.startswith('aclweb.org/ACL/ARR')
        }
        assert arr_active_venues == {
            'aclweb.org/ACL/ARR/2023/June',
            'aclweb.org/ACL/ARR/2023/August'
        }

        withdrawal_invitation = pc_client_v2.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Withdrawal')
        assert withdrawal_invitation.edit['invitation']['edit']['note']['content'] == arr_withdrawal_content
        assert 'policy_confirmation' in withdrawal_invitation.edit['invitation']['edit']['note']['content']
        assert 'withdrawal_confirmation' in withdrawal_invitation.edit['invitation']['edit']['note']['content']


        assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Withdrawal')) == 101
        assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Desk_Rejection')) == 101
        # Discuss with Harold
        #assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Reviewer_Checklist')) == 101
        #assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Action_Editor_Checklist')) == 101        
        #assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Desk_Reject_Verification')) == 101        

        # Open comments
        now = datetime.datetime.now()

        pc_client.post_note(
            openreview.Note(
                content={
                    'commentary_start_date': (now - datetime.timedelta(days=1)).strftime('%Y/%m/%d %H:%M'),
                    'commentary_end_date': (now + datetime.timedelta(days=365)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Official_Comment-0-1', count=3)

        submission_invitation = pc_client_v2.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Submission')
        assert submission_invitation.expdate < openreview.tools.datetime_millis(now)

        assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Withdrawal')) == 101
        assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Desk_Rejection')) == 101
        #assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Reviewer_Checklist')) == 101
        #assert len(pc_client_v2.get_all_invitations(invitation='aclweb.org/ACL/ARR/2023/August/-/Action_Editor_Checklist')) == 101
        assert pc_client_v2.get_invitation('aclweb.org/ACL/ARR/2023/August/-/PC_Revision')

        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')

        # Check that tasks do not have a duedate still
        for submission in submissions:
            if submission.number % 2 == 0:# "On behalf of all authors, I agree"
                assert openreview_client.get_invitation(
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/-/Blind_Submission_License_Agreement'
                ).duedate == None

        assert submissions[0].readers == ['aclweb.org/ACL/ARR/2023/August', 
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Senior_Area_Chairs',
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Area_Chairs',
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Reviewers',
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['TLDR']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['preprint']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['existing_preprints']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['preferred_venue']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['consent_to_share_data']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert 'readers' not in submissions[0].content['software']
        assert 'readers' not in submissions[0].content['previous_URL']
        assert 'readers' not in submissions[0].content['reassignment_request_area_chair']
        assert 'readers' not in submissions[0].content['reassignment_request_reviewers']
        assert 'readers' not in submissions[0].content['justification_for_not_keeping_action_editor_or_reviewers']

        ## Refresh submissions to see the preprint release changes
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')

        request_page(selenium, 'http://localhost:3030/group?id=aclweb.org/ACL/ARR/2023/August', None, wait_for_element='header')
        
        tabs = selenium.find_element(By.CLASS_NAME, 'nav-tabs').find_elements(By.TAG_NAME, 'li')
        assert len(tabs) == 2
        assert tabs[0].text == 'Anonymous Pre-prints'
        assert tabs[1].text == 'Recent Activity'

        notes = selenium.find_element(By.ID, 'anonymous-pre-prints').find_elements(By.CLASS_NAME, 'note')
        assert len(notes) == 50
        assert notes[0].find_element(By.TAG_NAME, 'h4').text == 'Paper title 100'

        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')       

        assert submissions[0].readers == ['aclweb.org/ACL/ARR/2023/August', 
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Senior_Area_Chairs',
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Area_Chairs',
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Reviewers',
                                          'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['TLDR']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['preprint']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['existing_preprints']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['preferred_venue']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['consent_to_share_data']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['consent_to_share_submission_details']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert submissions[0].content['preprint_status']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors']
        assert 'readers' not in submissions[0].content['software']
        assert 'readers' not in submissions[0].content['previous_URL']
        assert 'readers' not in submissions[0].content['reassignment_request_area_chair']
        assert 'readers' not in submissions[0].content['reassignment_request_reviewers']
        assert 'readers' not in submissions[0].content['justification_for_not_keeping_action_editor_or_reviewers']


        assert submissions[1].readers == ['everyone']
        public_field_readers = {
            number: [
                'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                f'aclweb.org/ACL/ARR/2023/August/Submission{number}/Senior_Area_Chairs',
                f'aclweb.org/ACL/ARR/2023/August/Submission{number}/Area_Chairs',
                f'aclweb.org/ACL/ARR/2023/August/Submission{number}/Reviewers',
                f'aclweb.org/ACL/ARR/2023/August/Submission{number}/Authors'
            ]
            for number in (2, 4, 6)
        }
        for index in (1, 3, 5):
            submission = submissions[index]
            assert submission.readers == ['everyone']
            assert 'service_contributor' in submission.content
            assert 'country_of_origin' in submission.content
            for field in hide_fields_from_public:
                if field in submission.content:
                    assert submission.content[field]['readers'] == public_field_readers[submission.number], field
        assert submissions[1].content['TLDR']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['service_contributor']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August',
            'aclweb.org/ACL/ARR/2023/August/Submission2/Authors'
        ]
        assert submissions[1].content['preprint']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['existing_preprints']['readers'] == public_field_readers[2]
        assert submissions[1].content['preferred_venue']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['visa_needs']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['country_of_origin']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['consent_to_share_data']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['consent_to_share_submission_details']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']
        assert submissions[1].content['preprint_status']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors']

        # Assert authors and authorids are only readable by authors
        assert set(submissions[1].content['authors']['readers']) == {
            'aclweb.org/ACL/ARR/2023/August',
            'aclweb.org/ACL/ARR/2023/August/Submission2/Authors'
        }
        assert set(submissions[1].content['authorids']['readers']) == {
            'aclweb.org/ACL/ARR/2023/August',
            'aclweb.org/ACL/ARR/2023/August/Submission2/Authors'
        }

        assert set(submissions[1].content['software']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }
        assert set(submissions[1].content['data']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }
        assert set(submissions[1].content['previous_URL']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }
        assert set(submissions[1].content['reassignment_request_area_chair']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }  
        assert set(submissions[1].content['reassignment_request_reviewers']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }  
        assert set(submissions[1].content['justification_for_not_keeping_action_editor_or_reviewers']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }

        assert submissions[3].readers == ['everyone']
        assert 'readers' in submissions[3].content['authors']
        assert 'readers' in submissions[3].content['authorids']
        assert submissions[3].content['authors']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August',
            f"aclweb.org/ACL/ARR/2023/August/Submission4/Authors"
        ]
        assert submissions[3].content['authorids']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August',
            f"aclweb.org/ACL/ARR/2023/August/Submission4/Authors"
        ]
        assert submissions[3].content['justification_for_author_changes']['readers'] == public_field_readers[4]
        assert submissions[3].content['preprint_status']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission4/Authors']
        assert submissions[3].content['preferred_venue']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission4/Authors']

        assert 'everyone' not in submissions[4].readers

        assert submissions[5].readers is not None
        assert submissions[5].readers == ['everyone']
        assert 'readers' in submissions[5].content['authors']
        assert 'readers' in submissions[5].content['authorids']
        assert submissions[5].content['authors']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August', 
            'aclweb.org/ACL/ARR/2023/August/Submission6/Authors'
        ]
        assert submissions[5].content['authorids']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August', 
            'aclweb.org/ACL/ARR/2023/August/Submission6/Authors'
        ]
        assert submissions[5].content['justification_for_author_changes']['readers'] == public_field_readers[6]
        assert submissions[5].content['preprint_status']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission6/Authors']
        assert submissions[5].content['preferred_venue']['readers'] == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Submission6/Authors']

        # Post comment as PCs for the first submission
        comment_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Official_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs'
                ],
                content={
                    "comment": { "value": "This is a comment"}
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        # Post comment as authors to chairs
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        comment_edit = test_client.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Author-Editor_Confidential_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August', f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'],
            signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'
                ],
                content={
                    "comment": { "value": "This is a comment"}
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        assert openreview_client.get_messages(subject=f'[ARR - August 2023] An author-editor confidential comment has been received on your Paper Number: {submissions[0].number}, Paper Title: "Paper title {submissions[0].number}"')
    
        comment_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Author-Editor_Confidential_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August', f'aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            signatures=[f'aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'
                ],
                content={
                    "comment": { "value": "This is a comment from the PCs"}
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        assert "This is a comment from the PCs" in openreview_client.get_note(comment_edit['note']['id']).content['comment']['value']

    def test_metadata_edit(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        # Create metadata edit stage
        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        pc_client.post_note(
            openreview.Note(
                content={
                    'metadata_edit_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'metadata_edit_end_date': (due_date).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/-/Submission_Metadata_Revision', count=1)

        metadata_super_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Submission_Metadata_Revision')
        assert '~Super_User1' in metadata_super_invitation.edit['invitation']['signatures']
        assert '~Super_User1' in metadata_super_invitation.edit['invitation']['writers']

        paper_metadata_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision')
        assert paper_metadata_invitation.preprocess
        # Round to the nearest minute
        rounded = datetime.datetime.strptime(due_date.strftime('%Y/%m/%d %H:%M'), '%Y/%m/%d %H:%M')
        assert paper_metadata_invitation.duedate is None
        assert paper_metadata_invitation.expdate == openreview.tools.datetime_millis(rounded)

        june_submission = openreview_client.get_all_notes(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission')[0]
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')

        metadata_revision_content = {
            "title": { "value": "Paper title 1" },
            "abstract": { "value": "This is an abstract 1" },
            "TLDR": { "value": "This is a tldr 1" },
            "paper_type": { "value": "Short" },
            "research_area": { "value": "NLP and Code Models" },
            "research_area_keywords": { "value": "A keyword" },
            "contribution_types": { "value": "NLP engineering experiment" },
            "languages_studied": { "value": ["English"] },
            "reassignment_request_area_chair": { "value": "No, I want the same area chair from our previous submission (subject to their availability)." },
            "reassignment_request_reviewers": { "value": "Yes, I want a different set of reviewers" },
            "previous_URL": { "value": f"https://openreview.net/forum?id={june_submission.id}" },
            "explanation_of_revisions_PDF": { "value": "/pdf/pppppppppppppppppppppppppppppppppppppppp.pdf" },
            "justification_for_not_keeping_action_editor_or_reviewers": { "value": "We would like to keep the same reviewers and area chair because they are experts in the field and have provided valuable feedback on our previous submission." },
            "software": { "value": "/pdf/pppppppppppppppppppppppppppppppppppppppp.zip" },
            "data": { "value": "/pdf/pppppppppppppppppppppppppppppppppppppppp.zip" },
            "preprint": { "value": "no" },
            "preprint_status": { "value": "There is no non-anonymous preprint and we do not intend to release one. (this option is binding)" },
            "existing_preprints": { "value": "existing_preprints" },
            "preferred_venue": { "value": "ACL" },
            "visa_needs": { "value": "no" },
            'country_of_origin': {'value': 'US'},
            'service_contributor': {'value': ['~SomeFirstName_User1']},
            "consent_to_share_data": { "value": "yes" },
            "consent_to_share_submission_details": { "value": "On behalf of all authors, we agree to the terms above to share our submission details." },
            "author_submission_checklist": { "value": "yes" },
            "Association_for_Computational_Linguistics_-_Blind_Submission_License_Agreement": { "value": "On behalf of all authors, I do not agree" }
        }

        # Cannot edit author lists
        current_content = deepcopy(metadata_revision_content)
        current_content['authorids'] = {'value': ['~Not_AnAuthor1']}
        current_content['authors'] = {'value': ['Not An Author']}
        with pytest.raises(openreview.OpenReviewException, match=r'property authorids must NOT be present'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision",
                signatures=['aclweb.org/ACL/ARR/2023/August/Submission1/Authors'],
                note=openreview.api.Note(
                    content=current_content
                )
            )
        with pytest.raises(openreview.OpenReviewException, match=r'property authors must NOT be present'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision",
                signatures=['aclweb.org/ACL/ARR/2023/August/Submission1/Authors'],
                note=openreview.api.Note(
                    content=current_content
                )
            )
        with pytest.raises(openreview.OpenReviewException, match=r'property pdf must NOT be present'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision",
                signatures=['aclweb.org/ACL/ARR/2023/August/Submission1/Authors'],
                note=openreview.api.Note(
                    content={
                        **current_content,
                        'pdf': {'value': '/pdf/' + 'p' * 40 + '.pdf'}
                    }
                )
            )

        # Change some fields
        current_content = deepcopy(metadata_revision_content)
        current_content.update({
            'title': { 'value': 'metadata edit title' },
            'abstract': { 'value': 'metadata edit abstract' },
            'paper_type': { 'value': 'Long' },
            'research_area_keywords': { 'value': 'A keyword, another keyword' }
        })
        test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision",
                signatures=['aclweb.org/ACL/ARR/2023/August/Submission1/Authors'],
                note=openreview.api.Note(
                    content=current_content
                )
        )

        # Reuse submission preprocess: current-cycle previous_URL should be rejected.
        current_cycle_link_content = deepcopy(current_content)
        current_cycle_link_content.update({
            'previous_URL': {'value': f"https://openreview.net/forum?id={submissions[1].id}"},
            'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).'},
            'reassignment_request_reviewers': {'value': 'Yes, I want a different set of reviewers'},
            'justification_for_not_keeping_action_editor_or_reviewers': {'value': 'metadata edit justification'}
        })
        with pytest.raises(openreview.OpenReviewException, match=r'The provided URL points to a submission in the current cycle. Please provide a link to a previous ARR submission.'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision",
                signatures=['aclweb.org/ACL/ARR/2023/August/Submission1/Authors'],
                note=openreview.api.Note(
                    content=current_cycle_link_content
                )
            )

        # A revision on an already public submission regenerates its BibTeX, which is the
        # only branch of the revision process that uses datetime. The process globals built
        # by the metadata revision invitation must provide it.
        public_submission = submissions[5]
        assert public_submission.readers == ['everyone']
        assert '_bibtex' in public_submission.content

        public_metadata_invitation = openreview_client.get_invitation(
            f"aclweb.org/ACL/ARR/2023/August/Submission{public_submission.number}/-/Submission_Metadata_Revision"
        )
        public_revision_content = {
            field: {'value': value['value']}
            for field, value in public_submission.content.items()
            if field in public_metadata_invitation.edit['note']['content'] and 'value' in value
        }
        public_revision_content['title'] = {'value': 'public metadata edit title'}

        public_revision_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{public_submission.number}/-/Submission_Metadata_Revision",
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                content=public_revision_content
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=public_revision_edit['id'])

        updated_public_submission = openreview_client.get_note(public_submission.id)
        assert updated_public_submission.content['title']['value'] == 'public metadata edit title'
        assert 'public metadata edit title' in updated_public_submission.content['_bibtex']['value']

        # Change dates
        past_start = now - datetime.timedelta(days=2)
        past_end = now - datetime.timedelta(days=1)
        pc_client.post_note(
            openreview.Note(
                content={
                    'metadata_edit_start_date': (past_start).strftime('%Y/%m/%d %H:%M'),
                    'metadata_edit_end_date': (past_end).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/-/Submission_Metadata_Revision', count=2)

        updated_metadata_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision')
        assert updated_metadata_invitation.duedate is None

        # Test that the form is closed "The Invitation aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision has expired"
        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision has expired'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission1/-/Submission_Metadata_Revision",
                signatures=['aclweb.org/ACL/ARR/2023/August/Submission1/Authors'],
                note=openreview.api.Note(
                    content=current_content
                )
            )

    def test_setup_matching(self, client, openreview_client, helpers, test_client, request_page, selenium):

        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        # Create review stages
        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        pc_client.post_note(
            openreview.Note(
                content={
                    'ae_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_due_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_due_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')

        checklist_start_dt = datetime.datetime.strptime(now.strftime('%Y/%m/%d %H:%M'), '%Y/%m/%d %H:%M')
        expected_checklist_cdate = openreview.tools.datetime_millis(checklist_start_dt)
        first_submission_number = submissions[0].number
        ae_checklist_invitation = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Submission{first_submission_number}/-/Action_Editor_Checklist')
        reviewer_checklist_invitation = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Submission{first_submission_number}/-/Reviewer_Checklist')
        assert ae_checklist_invitation.cdate == expected_checklist_cdate
        assert reviewer_checklist_invitation.cdate == expected_checklist_cdate

        with open(os.path.join(os.path.dirname(__file__), 'data/rev_scores_venue.csv'), 'w') as file_handle:
            writer = csv.writer(file_handle)
            for submission in submissions:
                for sac in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs').members:
                    writer.writerow([submission.id, sac, round(random.random(), 2)])

        affinity_scores_url = client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/rev_scores_venue.csv'), f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup', 'upload_affinity_scores')

        client.post_note(openreview.Note(
            content={
                'title': 'Paper Matching Setup',
                'matching_group': 'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs',
                'compute_conflicts': 'Default',
                'compute_affinity_scores': 'No',
                'upload_affinity_scores': affinity_scores_url
            },
            forum=request_form.id,
            replyto=request_form.id,
            invitation=f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup',
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))
        helpers.await_queue()

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Conflict')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Affinity_Score')
        proposed_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Proposed_Assignment')
        assert proposed_inv
        assert proposed_inv.edit['head']['param']['type'] == 'note'
        assert proposed_inv.edit['head']['param']['withVenueid'] == 'aclweb.org/ACL/ARR/2023/August/Submission'

        affinity_score_count =  openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Affinity_Score')
        assert affinity_score_count == 101 * 3 ## submissions * SACs

        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Conflict') == 105 # Share publication with co-author of test user + SAC2 shares institution with submission 1 and 101 via SAC1 (and SAC3)

        openreview.tools.replace_members_with_ids(openreview_client, openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs'))

        with open(os.path.join(os.path.dirname(__file__), 'data/rev_scores_venue.csv'), 'w') as file_handle:
            writer = csv.writer(file_handle)
            for submission in submissions:
                for ac in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members:
                    writer.writerow([submission.id, ac, round(random.random(), 2)])

        affinity_scores_url = client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/rev_scores_venue.csv'), f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup', 'upload_affinity_scores')

        client.post_note(openreview.Note(
            content={
                'title': 'Paper Matching Setup',
                'matching_group': 'aclweb.org/ACL/ARR/2023/August/Area_Chairs',
                'compute_conflicts': 'NeurIPS',
                'compute_conflicts_N_years': '3',
                'compute_affinity_scores': 'No',
                'upload_affinity_scores': affinity_scores_url
            },
            forum=request_form.id,
            replyto=request_form.id,
            invitation=f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup',
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))
        helpers.await_queue()

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Conflict')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Affinity_Score')

        affinity_score_count =  openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Affinity_Score')
        assert affinity_score_count == 101 * 3 ## submissions * ACs

        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Conflict') == 6

        openreview.tools.replace_members_with_ids(openreview_client, openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers'))

        with open(os.path.join(os.path.dirname(__file__), 'data/rev_scores_venue.csv'), 'w') as file_handle:
            writer = csv.writer(file_handle)
            for submission in submissions:
                for ac in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers').members:
                    writer.writerow([submission.id, ac, round(random.random(), 2)])

        affinity_scores_url = client.put_attachment(os.path.join(os.path.dirname(__file__), 'data/rev_scores_venue.csv'), f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup', 'upload_affinity_scores')

        client.post_note(openreview.Note(
            content={
                'title': 'Paper Matching Setup',
                'matching_group': 'aclweb.org/ACL/ARR/2023/August/Reviewers',
                'compute_conflicts': 'NeurIPS',
                'compute_conflicts_N_years': '3',
                'compute_affinity_scores': 'No',
                'upload_affinity_scores': affinity_scores_url
            },
            forum=request_form.id,
            replyto=request_form.id,
            invitation=f'openreview.net/Support/-/Request{request_form.number}/Paper_Matching_Setup',
            readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
            signatures=['~Program_ARRChair1'],
            writers=[]
        ))
        helpers.await_queue()

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Conflict')
        reviewer_assignment_configuration = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment_Configuration')
        assert 'FairIR' in reviewer_assignment_configuration.edit['note']['content']['solver']['value']['param']['enum']

        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Conflict') == 14 # All 7 reviewers will conflict with submissions 1/101 because of domain of SAC
        ## Extra 101 conflicts from new reviewer which is an author of all submissions

        affinity_scores =  openreview_client.get_grouped_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Affinity_Score', groupby='id')
        assert affinity_scores
        assert len(affinity_scores) == 101 * 7 ## submissions * reviewers

        pc_client.post_note(
            openreview.Note(
                content={
                    'emergency_reviewing_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_exp_date': (due_date + datetime.timedelta(days=1)).strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )
        helpers.await_queue()

        assert len(openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment_Configuration')) == 0

        reviewer_client = openreview.api.OpenReviewClient(username='reviewer1@aclrollingreview.com', password=helpers.strong_password)
        emergency_note_edit = reviewer_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Reviewer_Agreement',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note=openreview.api.Note(
                content={
                    'emergency_reviewing_agreement': { 'value': 'Yes' },
                    'emergency_load': { 'value': 2 },
                    'research_area': { 'value': ['NLP and Code Models'] }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=emergency_note_edit['id'])

        assert [edge.weight for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', tail='~Reviewer_ARROne1')] == [2]
        assert [edge.weight for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Registered_Load', tail='~Reviewer_ARROne1')] == [0]
        assert [edge.weight for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Load', tail='~Reviewer_ARROne1')] == [2]
        assert [edge.label for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Area', tail='~Reviewer_ARROne1')] == ['NLP and Code Models']
        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Score', tail='~Reviewer_ARROne1') == 0

        emergency_note_edit = reviewer_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Reviewer_Agreement',
            signatures=['~Reviewer_ARROne1'],
            note=openreview.api.Note(
                id=emergency_note_edit['note']['id'],
                ddate=openreview.tools.datetime_millis(datetime.datetime.now()),
                content={
                    'emergency_reviewing_agreement': { 'value': 'Yes' },
                    'emergency_load': { 'value': 2 },
                    'research_area': { 'value': ['NLP and Code Models'] }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=emergency_note_edit['id'])

        assert [edge.weight for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', tail='~Reviewer_ARROne1')] == [0]
        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Registered_Load', tail='~Reviewer_ARROne1') == 0
        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Load', tail='~Reviewer_ARROne1') == 0
        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Area', tail='~Reviewer_ARROne1') == 0

        # Post assignment configuration notes
        reviewer_assignment_config_edit = openreview_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment_Configuration',
            readers=[august_venue.id],
            writers=[august_venue.id],
            signatures=[august_venue.id],
            note=openreview.api.Note(
                content={
                    "title": { "value": 'reviewer-assignments'},
                    "user_demand": { "value": '3'},
                    "max_papers": { "value": '6'},
                    "min_papers": { "value": '0'},
                    "alternates": { "value": '10'},
                    "paper_invitation": { "value": 'aclweb.org/ACL/ARR/2023/August/-/Submission&content.venueid=aclweb.org/ACL/ARR/2023/August/Submission'},
                    "match_group": { "value": 'aclweb.org/ACL/ARR/2023/August/Reviewers'},
                    "aggregate_score_invitation": { "value": 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Aggregate_Score'},
                    "conflicts_invitation": { "value": 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Conflict'},
                    "solver": { "value": 'FairIR'},
                    "status": { "value": 'Deployed'},
                }
            )
        )
        assert reviewer_assignment_config_edit['note']['content']['solver']['value'] == 'FairIR'
        openreview_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment_Configuration',
            readers=[august_venue.id],
            writers=[august_venue.id],
            signatures=[august_venue.id],
            note=openreview.api.Note(
                content={
                    "title": { "value": 'ae-assignments'},
                    "user_demand": { "value": '3'},
                    "max_papers": { "value": '6'},
                    "min_papers": { "value": '0'},
                    "alternates": { "value": '10'},
                    "paper_invitation": { "value": 'aclweb.org/ACL/ARR/2023/August/-/Submission&content.venueid=aclweb.org/ACL/ARR/2023/August/Submission'},
                    "match_group": { "value": 'aclweb.org/ACL/ARR/2023/August/Area_Chairs'},
                    "aggregate_score_invitation": { "value": 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Aggregate_Score'},
                    "conflicts_invitation": { "value": 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Conflict'},
                    "solver": { "value": 'FairFlow'},
                    "status": { "value": 'Deployed'},
                }
            )
        )

        # Copy affinity scores into aggregate scores
        reviewer_edges_to_post = []
        reviewers = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers').members
        submissions_by_id = { submission.id: submission for submission in submissions }
        for reviewer in reviewers:
            for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Affinity_Score', tail=reviewer):
                submission = submissions_by_id[edge.head]
                reviewer_edges_to_post.append(
                    openreview.api.Edge(
                        invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Aggregate_Score',
                        readers=[
                            "aclweb.org/ACL/ARR/2023/August",
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Senior_Area_Chairs",
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Area_Chairs",
                            edge.tail
                        ],
                        writers=[
                            "aclweb.org/ACL/ARR/2023/August",
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Senior_Area_Chairs",
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Area_Chairs",
                        ],
                        signatures=edge.signatures,
                        nonreaders=[
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Authors",
                        ],
                        head=edge.head,
                        tail=edge.tail,
                        weight=edge.weight,
                        label='reviewer-assignments'
                    )
                )
        openreview.tools.post_bulk_edges(openreview_client, reviewer_edges_to_post)

        ac_edges_to_post = []
        acs = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members
        for ac in acs:
            for edge in openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Affinity_Score', tail=ac):
                submission = submissions_by_id[edge.head]
                ac_edges_to_post.append(
                    openreview.api.Edge(
                        invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Aggregate_Score',
                        readers=[
                            "aclweb.org/ACL/ARR/2023/August",
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Senior_Area_Chairs",
                            edge.tail
                        ],
                        writers=[
                            "aclweb.org/ACL/ARR/2023/August",
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Senior_Area_Chairs",
                        ],
                        signatures=edge.signatures,
                        nonreaders=[
                            f"aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Authors",
                        ],
                        head=edge.head,
                        tail=edge.tail,
                        weight=edge.weight,
                        label='ae-assignments'
                    )
                )
        openreview.tools.post_bulk_edges(openreview_client, ac_edges_to_post)

        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Aggregate_Score', label='ae-assignments') == 101 * 3
        assert openreview_client.get_edges_count(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Aggregate_Score', label='reviewer-assignments') == 101 * 7


    def test_resubmission_and_track_matching_data(self, client, openreview_client, helpers, test_client, request_page, selenium):
        # Create groups for previous cycle
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        test_client_v2 = openreview.api.OpenReviewClient(token=test_client.token)
        june_request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[0]
        june_venue = openreview.helpers.get_conference(client, june_request_form.id, 'openreview.net/Support')
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        june_submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission', sort='number:asc')
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')

        ## Create June review stages
        now = datetime.datetime.now()
        start_date = now - datetime.timedelta(days=2)
        due_date = now + datetime.timedelta(days=3)
        pc_client.post_note(
            openreview.Note(
                content={
                    'review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f"openreview.net/Support/-/Request{june_request_form.number}/ARR_Configuration",
                forum=june_request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'openreview.net/Support'],
                referent=june_request_form.id,
                replyto=june_request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        # Getting resubmissions should pass
        previous_url_field = 'previous_URL'
        resubmissions = openreview.arr.helpers.get_resubmissions(submissions, previous_url_field)
        assert 6 not in [submission.number for submission in resubmissions]

        # Remove resubmission information from all but submissions 2, 3, and 1
        for submission in submissions:
            if submission.number in [1, 2, 3]:
                continue
            openreview_client.post_note_edit(
                invitation=august_venue.get_meta_invitation_id(),
                readers=[august_venue.id],
                writers=[august_venue.id],
                signatures=[august_venue.id],
                note=openreview.api.Note(
                    id=submission.id,
                    content={
                        'previous_URL': { 'delete': True },
                        'reassignment_request_area_chair': { 'delete': True },
                        'reassignment_request_reviewers': { 'delete': True },
                        'justification_for_not_keeping_action_editor_or_reviewers': { 'delete': True },
                    }
                )
            )


        # Set up June reviewer and area chair groups (for simplicity, map idx 1-to-1 and 2-to-2)
        openreview_client.add_members_to_group(june_venue.get_reviewers_id(number=2), '~Reviewer_ARROne1')
        openreview_client.add_members_to_group(june_venue.get_reviewers_id(number=3), '~Reviewer_ARRTwo1')
        openreview_client.add_members_to_group(june_venue.get_reviewers_id(number=2), '~Reviewer_ARRFive1')
        openreview_client.add_members_to_group(june_venue.get_area_chairs_id(number=2), '~AC_ARROne1')
        openreview_client.add_members_to_group(june_venue.get_area_chairs_id(number=3), '~AC_ARRTwo1')
        openreview_client.add_members_to_group(june_venue.get_area_chairs_id(number=2), '~AC_ARRThree1')

        reviewer_client_1 = openreview.api.OpenReviewClient(username='reviewer1@aclrollingreview.com', password=helpers.strong_password)
        reviewer_client_2 = openreview.api.OpenReviewClient(username='reviewer2@aclrollingreview.com', password=helpers.strong_password)
        reviewer_client_5 = openreview.api.OpenReviewClient(username='reviewer5@aclrollingreview.com', password=helpers.strong_password)
        ac_client_3 = openreview.api.OpenReviewClient(username='ac3@aclrollingreview.com', password=helpers.strong_password)

        anon_groups = reviewer_client_1.get_groups(prefix='aclweb.org/ACL/ARR/2023/June/Submission2/Reviewer_', signatory='~Reviewer_ARROne1')
        anon_group_id_1 = anon_groups[0].id
        anon_groups = reviewer_client_2.get_groups(prefix='aclweb.org/ACL/ARR/2023/June/Submission3/Reviewer_', signatory='~Reviewer_ARRTwo1')
        anon_group_id_2 = anon_groups[0].id
        anon_groups = reviewer_client_5.get_groups(prefix='aclweb.org/ACL/ARR/2023/June/Submission2/Reviewer_', signatory='~Reviewer_ARRFive1')
        anon_group_id_5 = anon_groups[0].id
        anon_groups = ac_client_3.get_groups(prefix='aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chair_', signatory='~AC_ARRThree1')
        anon_group_id_ac = anon_groups[0].id

        review_edit = reviewer_client_1.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Official_Review',
            signatures=[anon_group_id_1],
            note=openreview.api.Note(
                content={
                    "confidence": { "value": 5 },
                    "paper_summary": { "value": 'some summary' },
                    "summary_of_strengths": { "value": 'some strengths' },
                    "summary_of_weaknesses": { "value": 'some weaknesses' },
                    "comments_suggestions_and_typos": { "value": 'some comments' },
                    "soundness": { "value": 1 },
                    "excitement": { "value": 1.5 },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "N/A" },
                    "reproducibility": { "value": 1 },
                    "datasets": { "value": 1 },
                    "software": { "value": 1 },
                    "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                    "secondary_reviewer": {"value": ["~Reviewer_ARRTwo1"]},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                }
            )
        )
        reviewer_client_1.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Official_Review',
            signatures=[anon_group_id_1],
            note=openreview.api.Note(
                id = review_edit['note']['id'],
                content={
                    "confidence": { "value": 5 },
                    "paper_summary": { "value": 'some summaryyyyyyyyy version 2' },
                    "summary_of_strengths": { "value": 'some strengths' },
                    "summary_of_weaknesses": { "value": 'some weaknesses' },
                    "comments_suggestions_and_typos": { "value": 'some comments' },
                    "soundness": { "value": 1 },
                    "excitement": { "value": 1.5 },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "N/A" },
                    "reproducibility": { "value": 1 },
                    "datasets": { "value": 1 },
                    "software": { "value": 1 },
                    "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                    "secondary_reviewer": {"value": ["~Reviewer_ARRTwo1"]},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                }
            )
        )        
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Official_Review', count=2)

        assert anon_group_id_1 in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Reviewers/Submitted').members

        messages = openreview_client.get_messages(to='reviewer1@aclrollingreview.com', subject='[ARR - June 2023] Your official review has been received on your assigned Paper number: 2, Paper title: "Paper title "')
        assert len(messages) == 1
        

        review_edit = reviewer_client_2.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Submission3/-/Official_Review',
            signatures=[anon_group_id_2],
            note=openreview.api.Note(
                content={
                    "confidence": { "value": 5 },
                    "paper_summary": { "value": 'some summary' },
                    "summary_of_strengths": { "value": 'some strengths' },
                    "summary_of_weaknesses": { "value": 'some weaknesses' },
                    "comments_suggestions_and_typos": { "value": 'some comments' },
                    "soundness": { "value": 1 },
                    "excitement": { "value": 1.5 },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "N/A" },
                    "reproducibility": { "value": 1 },
                    "datasets": { "value": 1 },
                    "software": { "value": 1 },
                    "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                    "secondary_reviewer": {"value": ["~Reviewer_ARRTwo1"]},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        assert anon_group_id_2 in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Reviewers/Submitted').members

        review_edit = reviewer_client_5.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Official_Review',
            signatures=[anon_group_id_5],
            note=openreview.api.Note(
                content={
                    "confidence": { "value": 5 },
                    "paper_summary": { "value": 'some summary' },
                    "summary_of_strengths": { "value": 'some strengths' },
                    "summary_of_weaknesses": { "value": 'some weaknesses' },
                    "comments_suggestions_and_typos": { "value": 'some comments' },
                    "soundness": { "value": 1 },
                    "excitement": { "value": 1.5 },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "N/A" },
                    "reproducibility": { "value": 1 },
                    "datasets": { "value": 1 },
                    "software": { "value": 1 },
                    "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                    "secondary_reviewer": {"value": ["~Reviewer_ARRTwo1"]},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=review_edit['id'])

        ac_edit = ac_client_3.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Meta_Review',
            signatures=[anon_group_id_ac],
            note=openreview.api.Note(
                content={
                    "metareview": { "value": 'a metareview' },
                    "summary_of_reasons_to_publish": { "value": 'some summary' },
                    "summary_of_suggested_revisions": { "value": 'some strengths' },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "There are no concerns with this submission" },
                    "author_identity_guess": { "value": 1 },
                    "needs_ethics_review": {'value': 'No'},
                    "reported_issues": {'value': ['No']},
                    "note_to_authors": {'value': 'No'},
                    "note_to_chairs": {'value': 'No'},
                    "great_reviews": {'value': 'ABCD'},
                    "poor_reviews": {'value': 'EFGH'},
                    "best_paper_ae_justification": {'value': 'Great and poor reviews'},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"},
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=ac_edit['id'])

        june_submissions = pc_client_v2.get_all_notes(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission', sort='number:asc', details='replies', trash=True)
        meta_review = [reply for reply in june_submissions[1].details['replies'] if reply['invitations'][0].endswith('/-/Meta_Review')][0]

        assert meta_review['content']['reported_issues']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Authors']
        assert meta_review['content']['note_to_authors']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Authors']
        assert meta_review['content']['note_to_chairs']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['best_paper_ae_justification']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['ethical_concerns']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['needs_ethics_review']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['author_identity_guess']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['great_reviews']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['poor_reviews']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']
        assert meta_review['content']['explanation']['readers'] == ['aclweb.org/ACL/ARR/2023/June/Program_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs']

        # Point August submissions to previous June papers.
        # Let 0 = same but no reviews, 1 = same, 2 = not same, and 3 = deleted before deadline.
        sub_edit_1 = openreview_client.post_note_edit(
            invitation=august_venue.get_meta_invitation_id(),
            readers=[august_venue.id],
            writers=[august_venue.id],
            signatures=[august_venue.id],
            note=openreview.api.Note(
                id=submissions[1].id,
                content={
                    'previous_URL': {'value': f'https://openreview.net/forum?id={june_submissions[1].id}'},
                    'reassignment_request_area_chair': {'value': 'No, I want the same area chair from our previous submission (subject to their availability).' },
                    'reassignment_request_reviewers': { 'value': 'No, I want the same set of reviewers from our previous submission (subject to their availability)' },
                }
            )
        )
        sub_edit_2 = openreview_client.post_note_edit(
            invitation=august_venue.get_meta_invitation_id(),
            readers=[august_venue.id],
            writers=[august_venue.id],
            signatures=[august_venue.id],
            note=openreview.api.Note(
                id=submissions[2].id,
                content={
                    'previous_URL': {'value': f'https://openreview.net/forum?id={june_submissions[2].id}'},
                    'reassignment_request_area_chair': {'value': 'Yes, I want a different area chair for our submission' },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                }
            )
        )
        sub_edit_0 = openreview_client.post_note_edit(
            invitation=august_venue.get_meta_invitation_id(),
            readers=[august_venue.id],
            writers=[august_venue.id],
            signatures=[august_venue.id],
            note=openreview.api.Note(
                id=submissions[0].id,
                content={
                    'previous_URL': {'value': f'https://openreview.net/forum?id={june_submissions[0].id}'},
                    'reassignment_request_area_chair': {'value': 'Yes, I want a different area chair for our submission' },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                }
            )
        )

        sub_edit_3 = openreview_client.post_note_edit(
            invitation=august_venue.get_meta_invitation_id(),
            readers=[august_venue.id],
            writers=[august_venue.id],
            signatures=[august_venue.id],
            note=openreview.api.Note(
                id=submissions[3].id,
                content={
                    'previous_URL': {'value': f'https://openreview.net/forum?id={june_submissions[3].id}'},
                    'reassignment_request_area_chair': {'value': 'Yes, I want a different area chair for our submission' },
                    'reassignment_request_reviewers': { 'value': 'Yes, I want a different set of reviewers' },
                }
            )
        )
        

        # Zero out affinity score for reviewer
        openreview_client.delete_edges(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Affinity_Score',
            head=submissions[1].id,
            tail='~Reviewer_ARROne1'
        )

        # Call the stage
        matching_invitations = ['Setup_SAE_Matching', 'Setup_AE_Matching', 'Setup_Reviewer_Matching']
        for matching_invitation in matching_invitations:
            openreview_client.post_invitation_edit(
                invitations='aclweb.org/ACL/ARR/2023/August/-/Edit',
                readers=['aclweb.org/ACL/ARR/2023/August'],
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=['aclweb.org/ACL/ARR/2023/August'],
                invitation=openreview.api.Invitation(
                    id = f"aclweb.org/ACL/ARR/2023/August/-/{matching_invitation}",
                    content = {
                        'count': {'value': 1}
                    }
                )
            )

            helpers.await_queue_edit(openreview_client, f'aclweb.org/ACL/ARR/2023/August/-/{matching_invitation}-0-1', count=2)

        cmp_edges_5 = openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', tail='~Reviewer_ARRFive1')
        assert len(cmp_edges_5) == 1
        assert cmp_edges_5[0].weight == 1
        time.sleep(5)  ## Give Mongo time to process edges

        # Call the stage a second time
        matching_invitations = ['Setup_SAE_Matching', 'Setup_AE_Matching', 'Setup_Reviewer_Matching']
        for matching_invitation in matching_invitations:
            openreview_client.post_invitation_edit(
                invitations='aclweb.org/ACL/ARR/2023/August/-/Edit',
                readers=['aclweb.org/ACL/ARR/2023/August'],
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=['aclweb.org/ACL/ARR/2023/August'],
                invitation=openreview.api.Invitation(
                    id = f"aclweb.org/ACL/ARR/2023/August/-/{matching_invitation}",
                    content = {
                        'count': {'value': 2}
                    }
                )
            )

            helpers.await_queue_edit(openreview_client, f'aclweb.org/ACL/ARR/2023/August/-/{matching_invitation}-0-1', count=3)

        cmp_edges_5 = openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', tail='~Reviewer_ARRFive1')
        assert len(cmp_edges_5) == 1
        assert cmp_edges_5[0].weight == 1
        time.sleep(5)  ## Give Mongo time to process edges

        # Check reviewers groups
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Reviewers').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Reviewers/Submitted').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers/Submitted' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Reviewers').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers/Submitted' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Reviewers/Submitted').members
        
        # For 1, assert that the affinity scores on June reviewers/aes is 3
        ac_scores = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Affinity_Score', head=submissions[1].id, select='tail,id,weight', groupby='tail')
        }
        rev_scores = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Affinity_Score', head=submissions[1].id, select='tail,id,weight', groupby='tail')
        }
        assert ac_scores['~AC_ARROne1']['weight'] == 3
        assert rev_scores['~Reviewer_ARROne1']['weight'] == 3
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs' in pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs' in pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Senior_Area_Chairs').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers' in pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Reviewers/Submitted').members

        # For 2, assert that the affinity scores on June reviewers/aes is 0
        ac_scores = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Affinity_Score', head=submissions[2].id, select='tail,id,weight', groupby='tail')
        }
        rev_scores = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Affinity_Score', head=submissions[2].id, select='tail,id,weight', groupby='tail')
        }
        assert ac_scores['~AC_ARRTwo1']['weight'] == 0
        assert rev_scores['~Reviewer_ARRTwo1']['weight'] == 0
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs' in pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Area_Chairs').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs' in pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Senior_Area_Chairs').members
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers/Submitted' in pc_client_v2.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Reviewers/Submitted').members

        # Check for existence of track information
        track_edges = {
            g['id']['tail'] : g['values']
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Research_Area', select='head,id,weight', groupby='tail')
        }
        assert len(track_edges.keys()) == 2
        assert '~Reviewer_ARROne1' in track_edges
        assert len(track_edges['~Reviewer_ARROne1']) == 68
        assert '~Reviewer_ARRTwo1' in track_edges
        r2_edges = track_edges['~Reviewer_ARRTwo1']
        assert len(r2_edges) == 100
        assert not any(edge['head'] == submissions[2].id for edge in r2_edges), f"{submissions[2].id} in {[e['head'] for e in r2_edges]}" # No track information for submission 2

        track_edges = {
            g['id']['tail'] : g['values']
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Research_Area', select='head,id,weight', groupby='tail')
        }
        assert len(track_edges.keys()) == 1
        assert '~AC_ARROne1' in track_edges
        assert len(track_edges['~AC_ARROne1']) == 68

        track_edges = {
            g['id']['tail'] : g['values']
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Research_Area', select='head,id,weight', groupby='tail')
        }
        assert len(track_edges.keys()) == 1
        # SAC with no response and SAC with available response should have edges
        assert '~SAC_ARROne1' not in track_edges
        assert '~SAC_ARRTwo1' in track_edges
        assert '~SAC_ARRThree1' not in track_edges
        assert len(track_edges['~SAC_ARRTwo1']) == 68

        # Check for status and available edges
        status_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Status', select='head,id,weight,label', groupby='tail')
        }
        assert set(status_edges.keys()) == {'~Reviewer_ARROne1', '~Reviewer_ARRTwo1', '~Reviewer_ARRFive1'}
        assert status_edges['~Reviewer_ARROne1']['label'] == 'Requested'
        assert status_edges['~Reviewer_ARRTwo1']['label'] == 'Reassigned'
        assert status_edges['~Reviewer_ARRFive1']['label'] == 'Requested'

        status_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Status', select='head,id,weight,label', groupby='tail')
        }
        assert set(status_edges.keys()) == {'~AC_ARROne1', '~AC_ARRTwo1', '~AC_ARRThree1'}
        assert status_edges['~AC_ARROne1']['label'] == 'Requested'
        assert status_edges['~AC_ARRTwo1']['label'] == 'Reassigned'
        assert status_edges['~AC_ARRThree1']['label'] == 'Requested'

        # deleted previous submission should not create reviewer/AE reassignment status edges.
        deleted_target = submissions[3]
        reviewer_status_edges = pc_client_v2.get_all_edges(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Status',
            head=deleted_target.id
        )
        ae_status_edges = pc_client_v2.get_all_edges(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Status',
            head=deleted_target.id
        )
        assert len(reviewer_status_edges) == 0
        assert len(ae_status_edges) == 0

        available_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Reviewing_Resubmissions', select='head,id,weight,label', groupby='tail')
        }
        assert set(available_edges.keys()) == {'~Reviewer_ARRTwo1', '~Reviewer_ARRFive1'}
        assert available_edges['~Reviewer_ARRTwo1']['label'] == 'No'
        assert available_edges['~Reviewer_ARRFive1']['label'] == 'Only Reviewing Resubmissions'

        available_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Reviewing_Resubmissions', select='head,id,weight,label', groupby='tail')
        }
        assert set(available_edges.keys()) == {'~AC_ARROne1','~AC_ARRThree1', '~AC_ARRTwo1'}
        assert available_edges['~AC_ARRThree1']['label'] == 'Only Reviewing Resubmissions'
        assert available_edges['~AC_ARRTwo1']['label'] == 'Yes'
        assert available_edges['~AC_ARROne1']['label'] == 'No'

        # Check integrity of custom max papers
        cmp_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', select='head,id,weight,label', groupby='tail')
        }
        load_notes = pc_client_v2.get_all_notes(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Max_Load_And_Unavailability_Request')
        for note in load_notes:
            if note.signatures[0] == '~Reviewer_ARRFive1':
                assert cmp_edges[note.signatures[0]]['weight'] == note.content['maximum_load_this_cycle']['value'] + 1
                continue
            assert cmp_edges[note.signatures[0]]['weight'] == note.content['maximum_load_this_cycle']['value']

        cmp_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Custom_Max_Papers', select='head,id,weight,label', groupby='tail')
        }
        load_notes = pc_client_v2.get_all_notes(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Max_Load_And_Unavailability_Request')
        for note in load_notes:
            if note.signatures[0] == '~AC_ARRThree1':
                assert cmp_edges[note.signatures[0]]['weight'] == note.content['maximum_load_this_cycle']['value'] + 1
                continue
            assert cmp_edges[note.signatures[0]]['weight'] == note.content['maximum_load_this_cycle']['value']

        # Check for seniority edges
        seniority_edges = {
            g['id']['tail'] : g['values'][0]
            for g in pc_client_v2.get_grouped_edges(invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Seniority', select='head,id,weight,label', groupby='tail')
        }
        assert set(seniority_edges.keys()) == {'~Reviewer_ARROne1'}
        assert seniority_edges['~Reviewer_ARROne1']['label'] == 'Senior'

        # Check that Reviewers/Previous groups are created for resubmissions

    def test_sae_ae_assignments(self, client, openreview_client, helpers, test_client, request_page, selenium):

        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        august_venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        june_submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission', sort='number:asc')

        # Post some proposed assignment edges and deploy
        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Proposed_Assignment',
            head = submissions[1].id,
            tail = '~SAC_ARRTwo1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'sac-matching'
        ))

        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/Proposed_Assignment',
            head = submissions[2].id,
            tail = '~SAC_ARRTwo1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'sac-matching'
        ))

        august_venue.set_assignments(assignment_title='sac-matching', committee_id='aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs')

        sac2_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs')
        assert sac2_group.members == ['~SAC_ARRTwo1']

        sac3_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs')
        assert sac3_group.members == ['~SAC_ARRTwo1']

        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Proposed_Assignment',
            head = submissions[1].id,
            tail = '~AC_ARRTwo1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'ac-matching'
        ))

        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Proposed_Assignment',
            head = submissions[2].id,
            tail = '~AC_ARRTwo1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'ac-matching'
        ))

        august_venue.set_assignments(assignment_title='ac-matching', committee_id='aclweb.org/ACL/ARR/2023/August/Area_Chairs')

        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers',
            head = 'aclweb.org/ACL/ARR/2023/August/Reviewers',
            tail = '~Reviewer_ARRFour1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
        ))

        openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Proposed_Assignment',
            head = submissions[0].id,
            tail = '~Reviewer_ARRFour1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'reviewer-assignments'
        ))

        rev_2_edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Proposed_Assignment',
            head = submissions[0].id,
            tail = '~Reviewer_ARRTwo1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'reviewer-assignments'
        ))

        rev_3_edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Proposed_Assignment',
            head = submissions[0].id,
            tail = '~Reviewer_ARRThree1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1,
            label = 'reviewer-assignments'
        ))

        with pytest.raises(openreview.OpenReviewException, match=r'You cannot assign more than 3 reviewers to this paper'):
            openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Proposed_Assignment',
                head = submissions[0].id,
                tail = '~Reviewer_ARRFive1',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 1,
                label = 'reviewer-assignments'
            ))

        # Revert the data to preserve the rest of the tests
        now = datetime.datetime.now()
        rev_2_edge.ddate = openreview.tools.datetime_millis(now)
        rev_3_edge.ddate = openreview.tools.datetime_millis(now)
        openreview_client.post_edge(
            rev_2_edge
        )
        openreview_client.post_edge(
            rev_3_edge
        )

        august_venue.set_assignments(assignment_title='reviewer-assignments', committee_id='aclweb.org/ACL/ARR/2023/August/Reviewers', overwrite=True, enable_reviewer_reassignment=True)

        submissions_after_reviewer_deployment = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        submission_2 = submissions_after_reviewer_deployment[1]
        submission_3 = submissions_after_reviewer_deployment[2]

        assert set(submission_2.content['explanation_of_revisions_PDF']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers",
            "aclweb.org/ACL/ARR/2023/August/Submission2/Authors"
        }

        assert set(submission_3.content['explanation_of_revisions_PDF']['readers']) == {
            "aclweb.org/ACL/ARR/2023/August/Program_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs",
            "aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers/Submitted",
            "aclweb.org/ACL/ARR/2023/August/Submission3/Authors"
        }

        pc_client.post_note(
            openreview.Note(
                content={
                    'setup_sae_ae_assignment_date': (openreview.tools.datetime.datetime.now() - datetime.timedelta(minutes=3)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Enable_SAE_AE_Assignments-0-1', count=1)

        assert openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Emergency_Area_Chairs')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Invite_Assignment')
        assignment_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment')
        assert 'sync_sac_id' not in assignment_invitation.content

        # Remove an AC and replace
        sac_client = openreview.api.OpenReviewClient(username = 'sac2@aclrollingreview.com', password=helpers.strong_password)
        assert len(sac_client.get_edges(invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment', head=submissions[1].id, tail='~AC_ARRTwo1')) == 1
        ac_edge = sac_client.get_edges(invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment', head=submissions[1].id, tail='~AC_ARRTwo1')[0]
        ac_edge.ddate = openreview.tools.datetime_millis(openreview.tools.datetime.datetime.now())
        openreview_client.post_edge(ac_edge)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment')

        # ~AC_ARROne1 has CMP=0 from June migration, update quota to allow assignment in August
        ac_cmp_edge = openreview_client.get_edges(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Custom_Max_Papers',
            tail='~AC_ARROne1'
        )[0]
        ac_cmp_edge.weight = 2
        openreview_client.post_edge(ac_cmp_edge)

        edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment',
            head = submissions[1].id,
            tail = '~AC_ARROne1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Submission2/Senior_Area_Chairs'],
            weight = 1
        ))

        helpers.await_queue_edit(openreview_client, edit_id=edge.id)

        assert len(sac_client.get_edges(invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment', head=submissions[1].id, tail='~AC_ARROne1')) == 1
        assert len(sac_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs').members) == 1
        assert sac_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs').members[0] == '~AC_ARROne1'

        pc_client.post_note(
            openreview.Note(
                content={
                    'setup_proposed_assignments_date': (openreview.tools.datetime.datetime.now() - datetime.timedelta(minutes=3)).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_assignments_title': 'reviewer-assignments'
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Share_Proposed_Assignments-0-1', count=1)

        # Test quota limits on reviewer assignments
        test_reviewers = [
            '~Reviewer_ARROne1',
            '~Reviewer_ARRTwo1'
        ]
        existing_edges = []
        for idx, reviewer_id in enumerate(test_reviewers):
            inv_ending = 'Invite_Assignment'
            label = 'Invitation Sent'
            existing_edges.append(
                openreview_client.post_edge(openreview.api.Edge(
                    invitation = f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/{inv_ending}',
                    head = submissions[1].id,
                    tail = reviewer_id,
                    signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                    weight = 1,
                    label = label
                ))
            )
            helpers.await_queue_edit(openreview_client, edit_id=existing_edges[-1].id)

        ## Temporarily increase quota
        ## breaking quota so doing it manually
        ## issue being reproduced: (both pre-processes only see 2 out of 3 edges)
        ## allowing both edges to be posted
        openreview_client.post_group_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/August'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            group=openreview.api.Group(
                id='aclweb.org/ACL/ARR/2023/August',
                content={
                    'submission_assignment_max_reviewers': {
                        'value': 4
                    }
                }
            )
        )

        existing_edges.append(
            openreview_client.post_edge(openreview.api.Edge(
                invitation = f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
                head = submissions[1].id,
                tail = '~Reviewer_ARRThree1',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 1,
                label = 'Invitation Sent'
            ))
        )

        existing_edges.append(
            openreview_client.post_edge(openreview.api.Edge(
                invitation = f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
                head = submissions[1].id,
                tail = '~Reviewer_ARRFour1',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 1,
                label = 'Invitation Sent'
            ))
        )

        ## Reset quota back down to 3 - there are 4 edges which will cause
        ## the post_edge() call in the process function to fail
        openreview_client.post_group_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/August'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            group=openreview.api.Group(
                id='aclweb.org/ACL/ARR/2023/August',
                content={
                    'submission_assignment_max_reviewers': {
                        'value': 3
                    }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=existing_edges[-1].id)

        all_edges = openreview_client.get_edges(
            invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
            head=submissions[1].id
        )

        print(f"Total edges in database: {len(all_edges)}")
        assert len(all_edges) == 4 ## Allows both edges to be posted

        ## Test errors - check that preprocess limits are still obeyed
        with pytest.raises(openreview.OpenReviewException, match=r'Can not make assignment, total assignments and invitations must not exceed 3'):
            openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment',
                head = submissions[1].id,
                tail = '~Reviewer_ARRFive1',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 1
            ))
        with pytest.raises(openreview.OpenReviewException, match=r'Can not invite assignment, total assignments and invitations must not exceed 3'):
            openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
                head = submissions[1].id,
                tail = 'invitereviewer@aclrollingreview.org',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 0,
                label = "Invitation Sent"
            ))

        # Decline as reviewer two with reason
        messages = openreview_client.get_messages(to='reviewer2@aclrollingreview.com', subject=f'''[ARR - August 2023] Invitation to review paper titled "{submissions[1].content['title']['value']}"''')
        assert len(messages) == 1

        for idx, message in enumerate(messages):
            text = message['content']['text']

            invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
            helpers.respond_invitation(selenium, request_page, invitation_url, accept=False, comment='I am busy')
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment_Recruitment', count=1)

        reviewer_two_edge = client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment', tail='~Reviewer_ARRTwo1', head=submissions[1].id)
        assert reviewer_two_edge[0].label == 'Declined: I am too busy.'

        # Update quota to allow assignment
        rev_cmp_edge = openreview_client.get_all_edges(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers',
            tail='~Reviewer_ARRFour1'
        )[0]
        rev_cmp_edge.weight = 2
        openreview_client.post_edge(rev_cmp_edge)
        
        # Assignment for reviewer 4 should post
        existing_edges.append(
            openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment',
                head = submissions[1].id,
                tail = '~Reviewer_ARRFour1',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 1
            ))
        )

        # Invitation for reviewer 5 should NOT post
        with pytest.raises(openreview.OpenReviewException, match=r'Can not make assignment, total assignments and invitations must not exceed 3'):
            openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment',
                head = submissions[1].id,
                tail = '~Reviewer_ARRFive1',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 1
            ))
        with pytest.raises(openreview.OpenReviewException, match=r'Can not invite assignment, total assignments and invitations must not exceed 3'):
            openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
                head = submissions[1].id,
                tail = 'invitereviewer@aclrollingreview.org',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 0,
                label = "Invitation Sent"
            ))
        # Add conflict to profile, invite user
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer7@aclrollingreview.com', password=helpers.strong_password)
        profile = reviewer_client.get_profile(reviewer_client.profile.id)
        profile.content['history'].append(
            {
                'position': 'Engineer', 
                'start': 2018, 
                'end': now.year-1, 
                'institution': {
                    'country': 'US',
                    'domain': 'cs.umass.edu',
                    'name': 'University of Massachusetts Amherst'
                }
            }
        )
        reviewer_client.post_profile(profile)

        with pytest.raises(openreview.OpenReviewException, match=r'Can not invite ~Reviewer_ARRSeven1, the user has a conflict'):
            edge = openreview_client.post_edge(openreview.api.Edge(
                invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
                head = submissions[2].id,
                tail = 'reviewer7@aclrollingreview.com',
                signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                weight = 0,
                label = "Invitation Sent"
            ))
        
        # Accept reviewer 3 invitation
        # Update year to outside range of conflict_N_years
        profile = reviewer_client.get_profile(reviewer_client.profile.id)
        profile.content['history'][1]['end'] = now.year-5
        reviewer_client.post_profile(profile)

        edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
            head = submissions[2].id,
            tail = 'reviewer7@aclrollingreview.com',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 0,
            label = "Invitation Sent"
        ))
        helpers.await_queue_edit(openreview_client, edge.id)

        all_edges = openreview_client.get_edges(
            invitation=f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
            head=submissions[2].id
        )

        print(f"Total edges in database to paper {submissions[2].id}: {len(all_edges)}")
        assert len(all_edges) == 1 ## Allows both edges to be posted

        ## Assert that recruitment process function works with broken quota
        messages = openreview_client.get_messages(to='reviewer3@aclrollingreview.com', subject=f'''[ARR - August 2023] Invitation to review paper titled "{submissions[1].content['title']['value']}"''')
        assert len(messages) == 1

        for idx, message in enumerate(messages):
            text = message['content']['text']

            invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
            helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment_Recruitment', count=1)

        edge = openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment', tail='~Reviewer_ARRThree1', head=submissions[1].id)
        assert len(edge) == 1

        helpers.await_queue_edit(openreview_client, edit_id=edge[0].id)        
        ## Current state: Reviewer 1 (invite), Reviewer 3 (accepted invite + assignment), Reviewer 4 (invite + assignment)
        ## Count should be: 1 invite (Reviewer 1) + 2 assignments (Reviewer 3, Reviewer 4) = 3 (at quota)

        ## Additional quota manipulation test
        ## Increase quota to 4 to allow testing edge manipulation
        openreview_client.post_group_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/August'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            group=openreview.api.Group(
                id='aclweb.org/ACL/ARR/2023/August',
                content={
                    'submission_assignment_max_reviewers': {
                        'value': 4
                    }
                }
            )
        )
        
        ## Post a new assignment edge (should succeed with quota = 4)
        test_assignment_edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment',
            head = submissions[1].id,
            tail = '~Reviewer_ARRFive1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1
        ))
        helpers.await_queue_edit(openreview_client, edit_id=test_assignment_edge.id)
        
        ## Delete that assignment edge
        test_assignment_edge.ddate = openreview.tools.datetime_millis(now)
        openreview_client.post_edge(test_assignment_edge)
        helpers.await_queue_edit(openreview_client, edit_id=test_assignment_edge.id)
        
        ## Post a new invite assignment edge (should succeed with quota = 4)
        test_invite_edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Invite_Assignment',
            head = submissions[1].id,
            tail = 'invitereviewer2@aclrollingreview.org',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 0,
            label = "Invitation Sent"
        ))
        helpers.await_queue_edit(openreview_client, edit_id=test_invite_edge.id)
        
        ## Delete that invite assignment edge
        test_invite_edge.ddate = openreview.tools.datetime_millis(now)
        openreview_client.post_edge(test_invite_edge)
        helpers.await_queue_edit(openreview_client, edit_id=test_invite_edge.id)
        
        ## Reset quota back to 3
        openreview_client.post_group_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/August'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            group=openreview.api.Group(
                id='aclweb.org/ACL/ARR/2023/August',
                content={
                    'submission_assignment_max_reviewers': {
                        'value': 3
                    }
                }
            )
        )

        openreview_client.remove_members_from_group(
            'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers',
            ['~Reviewer_ARRThree1']
        )

        ## Assert that recruitment process function works with > 3 reviewers (assignment can be broken by quota + 1)
        messages = openreview_client.get_messages(to='reviewer4@aclrollingreview.com', subject=f'''[ARR - August 2023] Invitation to review paper titled "{submissions[1].content['title']['value']}"''')
        assert len(messages) == 1

        for idx, message in enumerate(messages):
            text = message['content']['text']

            invitation_url = re.search('https://.*\n', text).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]
            helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        ## Assert that recruitment process function works with quota+1
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment_Recruitment', count=2)

        edge = openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment', tail='~Reviewer_ARRFour1', head=submissions[1].id)
        assert len(edge) == 1 

        helpers.await_queue_edit(openreview_client, edit_id=edge[0].id)       

        openreview_client.remove_members_from_group(
            'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers',
            ['~Reviewer_ARRThree1', '~Reviewer_ARRFour1']
        )

        ## Clean up data
        for edge in existing_edges:
            ## Cannot delete invites when already assigned
            if edge.tail == '~Reviewer_ARRThree1' or edge.tail == '~Reviewer_ARRFour1':
                continue
            edge.ddate = openreview.tools.datetime_millis(now)
            openreview_client.post_edge(edge)

        ## Can only delete assignments, invites are accepted
        edge = openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment', tail='~Reviewer_ARRThree1', head=submissions[1].id)
        assert len(edge) == 1
        edge = edge[0]
        edge.ddate = openreview.tools.datetime_millis(now)
        openreview_client.post_edge(edge)
        edge = openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment', tail='~Reviewer_ARRFour1', head=submissions[1].id)
        assert len(edge) == 1
        edge = edge[0]
        edge.ddate = openreview.tools.datetime_millis(now)
        openreview_client.post_edge(edge)

        # Test resubmission visiblity on new reviewers
        ## Post new edge from ~Reviewer_ARRSix1 to submissions 1 (same) and 2 (not same)
        existing_edges = []
        reviewer_six_client = openreview.api.OpenReviewClient(username='reviewer6@aclrollingreview.com', password=helpers.strong_password)
        existing_edges.append(openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment',
            head = submissions[1].id,
            tail = '~Reviewer_ARRSix1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1
        )))
        
        helpers.await_queue_edit(openreview_client, edit_id=existing_edges[-1].id)

        assert '~Reviewer_ARRSix1' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers').members
        reviewer_six_client.get_note(june_submissions[1].id, details='replies')

        existing_edges.append(openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Reviewers/-/Assignment',
            head = submissions[2].id,
            tail = '~Reviewer_ARRSix1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            weight = 1
        )))
        helpers.await_queue_edit(openreview_client, edit_id=existing_edges[-1].id)

        assert '~Reviewer_ARRSix1' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers').members
        with pytest.raises(openreview.OpenReviewException, match=r'User Reviewer ARRSix does not have permission to see Note ' + june_submissions[2].id):
            reviewer_six_client.get_note(june_submissions[2].id, details='replies')


        ## Clean up data
        for edge in existing_edges:
            edge.ddate = openreview.tools.datetime_millis(now)
            openreview_client.post_edge(edge)
            helpers.await_queue_edit(openreview_client, edit_id=edge.id, count=2)

    def test_checklists(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        violation_fields = ['appropriateness', 'formatting', 'length', 'anonymity', 'responsible_checklist', 'limitations'] # TODO: move to domain or somewhere?
        format_field = {
            'appropriateness': 'Appropriateness',
            'formatting': 'Formatting',
            'length': 'Length',
            'anonymity': 'Anonymity',
            'responsible_checklist': 'Responsible Checklist',
            'limitations': 'Limitations'
        }
        only_required_fields = ['number_of_assignments', 'diversity']

        default_fields = {field: True for field in violation_fields + only_required_fields}
        default_fields['overall_level'] = True
        default_fields['need_ethics_review'] = False
        checklist_default_justifications = {
            'appropriateness_justification': {'value': 'N/A - this paper makes a contribution to computational processing of natural language.'},
            'formatting_justification': {'value': 'N/A - this paper is properly formatted.'},
            'length_justification': {'value': 'N/A - this paper is within the page limits.'},
            'anonymity_justification': {'value': 'N/A - this paper is properly anonymized.'},
            'limitations_justification': {'value': "N/A - this paper has the 'Limitations' section."},
            'overall_level_justification': {'value': 'N/A - this seems like a good-faith submission worthy of full review.'},
            'potential_violation_justification': {'value': 'N/A - no potential responsible checklist violation was identified.'},
            'ethics_review_justification': {'value': 'N/A - this paper does not need an ethics review.'}
        }
        test_submission = submissions[1]

        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer1@aclrollingreview.com', password=helpers.strong_password)
        reviewer_two_client = openreview.api.OpenReviewClient(username = 'reviewer2@aclrollingreview.com', password=helpers.strong_password)
        ac_client = openreview.api.OpenReviewClient(username = 'ac1@aclrollingreview.com', password=helpers.strong_password)

        # Add reviewers to submission 2
        openreview_client.add_members_to_group(venue.get_reviewers_id(number=2), ['~Reviewer_ARROne1', '~Reviewer_ARRTwo1'])

        test_data_templates = {
            'aclweb.org/ACL/ARR/2023/August/Reviewers': {
                'checklist_invitation': 'aclweb.org/ACL/ARR/2023/August/Submission2/-/Reviewer_Checklist',
                'user': reviewer_client.get_groups(prefix='aclweb.org/ACL/ARR/2023/August/Submission2/Reviewer_', signatory='~Reviewer_ARROne1')[0].id,
                'client': reviewer_client
            },
            'aclweb.org/ACL/ARR/2023/August/Area_Chairs': {
                'checklist_invitation': 'aclweb.org/ACL/ARR/2023/August/Submission2/-/Action_Editor_Checklist',
                'user': ac_client.get_groups(prefix='aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chair_', signatory='~AC_ARROne1')[0].id,
                'client': ac_client
            }
        }

        def post_checklist(chk_client, chk_inv, user, tested_field=None, ddate=None, existing_note=None, override_fields=None):
            def generate_checklist_content(tested_field=None):
                ret_content = {field: {'value':'Yes'} if default_fields[field] else {'value':'No'} for field in default_fields}
                ret_content.update(deepcopy(checklist_default_justifications))

                if tested_field:
                    ret_content[tested_field] = {'value':'Yes'} if not default_fields[tested_field] else {'value':'No'}
                    ret_content['ethics_review_justification'] = {'value': 'There is an issue'}
                    if tested_field in violation_fields:
                        ret_content['potential_violation_justification'] = {'value': 'The submission may violate this requirement.'}

                if 'Reviewer' in chk_inv:
                    for field in only_required_fields:
                        del ret_content[field]

                return ret_content
            
            if not existing_note:
                content = generate_checklist_content(tested_field=tested_field)
            if existing_note:
                content = existing_note['content']
                if tested_field:
                    content[tested_field] = {'value':'Yes'} if not default_fields[tested_field] else {'value':'No'}
                    content['ethics_review_justification'] = {'value': 'There is an issue'}
                    if tested_field in violation_fields:
                        content['potential_violation_justification'] = {'value': 'The submission may violate this requirement.'}

            if override_fields:
                for field in override_fields.keys():
                    content[field] = override_fields[field]
            
            chk_edit = chk_client.post_note_edit(
                invitation=chk_inv,
                signatures=[user],
                note=openreview.api.Note(
                    id=None if not existing_note else existing_note['id'],
                    content = content,
                    ddate=ddate
                )
            )

            helpers.await_queue_edit(openreview_client, edit_id=chk_edit['id'])

            time.sleep(2) ## Wait for flag process functions

            return chk_edit, pc_client_v2.get_note(test_submission.id)
        
        def now():
            return openreview.tools.datetime_millis(datetime.datetime.now())

        checklist_inv = test_data_templates[venue.get_reviewers_id()]['checklist_invitation']
        user = test_data_templates[venue.get_reviewers_id()]['user']
        user_client = test_data_templates[venue.get_reviewers_id()]['client']

        # Test checklist pre-process
        force_justifications = {
                'potential_violation_justification': {'value': 'N/A - no potential responsible checklist violation was identified.'},
                'ethics_review_justification': {'value': 'N/A - this paper does not need an ethics review.'}
        }
        with pytest.raises(openreview.OpenReviewException, match=r'You have indicated that this submission needs an ethics review. Please enter a brief justification for your flagging.'):
            post_checklist(user_client, checklist_inv, user, tested_field='need_ethics_review', override_fields=force_justifications)
        for field in violation_fields:
            with pytest.raises(openreview.OpenReviewException, match=rf'You have indicated a potential violation with the following fields: {format_field[field]}. Please enter a brief explanation under \"Potential Violation Justification\"'):
                post_checklist(user_client, checklist_inv, user, tested_field=field, override_fields=force_justifications)
        # Post checklist with no ethics flag or potential violation - check that flags are not there
        edit, test_submission = post_checklist(user_client, checklist_inv, user)
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' not in test_submission.content
        assert test_submission.content['number_of_reviewer_checklists']['value'] == 1

        # Assert that the checklist is visible to the user
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers' in edit['note']['readers']
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers/Submitted' not in edit['note']['readers']

        _, test_submission = post_checklist(user_client, checklist_inv, user, ddate=now(), existing_note=edit['note'])
        assert test_submission.content['number_of_reviewer_checklists']['value'] == 0
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Post checklist with no ethics flag and a violation field - check for DSV flag
        edit, test_submission = post_checklist(user_client, checklist_inv, user, tested_field=violation_fields[0])
        assert test_submission.content['number_of_reviewer_checklists']['value'] == 1
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate > now()
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Delete checklist - check DSV flag is False, invitation is expired
        _, test_submission = post_checklist(user_client, checklist_inv, user, ddate=now(), existing_note=edit['note'])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Re-post with no ethics flag and a violation field - check DSV flag is True
        violation_edit, test_submission = post_checklist(user_client, checklist_inv, user, tested_field=violation_fields[1])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate > now()
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Edit with no ethics flag and no violation field - check DSV flag is False
        violation_edit['note']['content'][violation_fields[1]]['value'] = 'Yes'
        _, test_submission = post_checklist(user_client, checklist_inv, user, existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Edit with ethics flag and no violation field - check DSV flag is false and ethics flag exists and is True
        _, test_submission = post_checklist(user_client, checklist_inv, user, tested_field='need_ethics_review', existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()
        assert test_submission.readers == ['everyone']
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')) == 1

        # Delete checklist - check both flags False
        _, test_submission = post_checklist(user_client, checklist_inv, user, ddate=now(), existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')) == 1

        # Re-post with no flag - check both flags false
        reviewer_edit, test_submission = post_checklist(user_client, checklist_inv, user)
        assert 'flagged_for_ethics_review' in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Test checklists for AEs
        checklist_inv = test_data_templates[venue.get_area_chairs_id()]['checklist_invitation']
        user = test_data_templates[venue.get_area_chairs_id()]['user']
        user_client = test_data_templates[venue.get_area_chairs_id()]['client']

        assert user_client.get_invitation(
            'aclweb.org/ACL/ARR/2023/August/Submission2/-/Action_Editor_Checklist'
        ).edit['note']['content']['resubmission_reassignments']['description'] == "If this is a resubmission, has the authors' request regarding keeping or changing reviewers been respected? If not, answer 'No' and please modify the assignments"

        # Post checklist with no ethics flag and no violation field - check that flags are not there
        edit, test_submission = post_checklist(user_client, checklist_inv, user)
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert test_submission.content['number_of_action_editor_checklists']['value'] == 1
        _, test_submission = post_checklist(user_client, checklist_inv, user, ddate=now(), existing_note=edit['note'])
        assert test_submission.content['number_of_action_editor_checklists']['value'] == 0

        # Post checklist with no ethics flag and a violation field - check for DSV flag
        edit, test_submission = post_checklist(user_client, checklist_inv, user, tested_field=violation_fields[2])
        assert test_submission.content['number_of_action_editor_checklists']['value'] == 1
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate > now()

        # Delete checklist - check DSV flag is False, invitation is expired
        _, test_submission = post_checklist(user_client, checklist_inv, user, ddate=now(), existing_note=edit['note'])
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()

        # Re-post with no ethics flag and a violation field - check DSV flag is True
        violation_edit, test_submission = post_checklist(user_client, checklist_inv, user, tested_field=violation_fields[3])
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate > now()

        # Edit with no ethics flag and no violation field - check DSV flag is False
        violation_edit['note']['content'][violation_fields[3]]['value'] = 'Yes'
        _, test_submission = post_checklist(user_client, checklist_inv, user, existing_note=violation_edit['note'])
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()

        # Edit with ethics flag and no violation field - check DSV flag is false and ethics flag exists and is True
        _, test_submission = post_checklist(user_client, checklist_inv, user, tested_field='need_ethics_review', existing_note=violation_edit['note'])
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')) == 2

        # Delete checklist - check both flags False
        _, test_submission = post_checklist(user_client, checklist_inv, user, ddate=now(), existing_note=violation_edit['note'])
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')) == 2

        # Re-post with no flag - check both flags false
        ae_edit, test_submission = post_checklist(user_client, checklist_inv, user)
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Desk_Reject_Verification').expdate < now()

        # Test un_flagged consensus
        reviewer_inv = test_data_templates[venue.get_reviewers_id()]['checklist_invitation']
        reviewer = test_data_templates[venue.get_reviewers_id()]['user']
        reviewer_client = test_data_templates[venue.get_reviewers_id()]['client']

        # First set both flags, then unflag 1, then unflag both
        ae_edit, test_submission = post_checklist(user_client, checklist_inv, user, tested_field='need_ethics_review', existing_note=ae_edit['note'])
        reviewer_edit, test_submission = post_checklist(reviewer_client, reviewer_inv, reviewer, tested_field='need_ethics_review', existing_note=reviewer_edit['note'])
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert test_submission.content['flagged_for_ethics_review']['value']
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')) == 3

        reviewer_edit, test_submission = post_checklist(reviewer_client, reviewer_inv, reviewer, existing_note=reviewer_edit['note'], override_fields={'need_ethics_review': {'value': 'No'}})
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert test_submission.content['flagged_for_ethics_review']['value']

        ae_edit, test_submission = post_checklist(user_client, checklist_inv, user, existing_note=ae_edit['note'], override_fields={'need_ethics_review': {'value': 'No'}})
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')) == 3

        # Repeat for desk reject verification
        ae_edit, test_submission = post_checklist(user_client, checklist_inv, user, tested_field=violation_fields[4], existing_note=ae_edit['note'])
        reviewer_edit, test_submission = post_checklist(reviewer_client, reviewer_inv, reviewer, tested_field=violation_fields[4], existing_note=reviewer_edit['note'])
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']

        reviewer_edit, test_submission = post_checklist(reviewer_client, reviewer_inv, reviewer, existing_note=reviewer_edit['note'], override_fields={violation_fields[4]: {'value': 'Yes'}})
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']

        ae_edit, test_submission = post_checklist(user_client, checklist_inv, user, existing_note=ae_edit['note'], override_fields={violation_fields[4]: {'value': 'Yes'}})
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert not test_submission.content['flagged_for_ethics_review']['value']

        # Check readers
        ae_chk = openreview_client.get_note(ae_edit['note']['id'])
        ae_chk_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Action_Editor_Checklist')
        rev_chk = openreview_client.get_note(reviewer_edit['note']['id'])
        rev_chk_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Reviewer_Checklist')

        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Ethics_Reviewers' in ae_chk.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Ethics_Reviewers' in rev_chk.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Ethics_Reviewers' in ae_chk_inv.edit['readers']
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Ethics_Reviewers' in ae_chk_inv.edit['note']['readers']
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Ethics_Reviewers' in rev_chk_inv.edit['readers']
        assert 'aclweb.org/ACL/ARR/2023/August/Submission2/Ethics_Reviewers' in rev_chk_inv.edit['note']['readers']

    def test_official_review_flagging(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        ethics_client = openreview.api.OpenReviewClient(username = 'reviewerethics@aclrollingreview.com', password=helpers.strong_password)
        test_submission = submissions[2]

        review_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Review')
        assert review_invitation.preprocess
        assert review_invitation.process
        super_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Official_Review')
        assert 'You have indicated that this submission needs an ethics review. Please enter a brief justification for your flagging' in super_invitation.content['review_preprocess_script']['value']

        openreview_client.add_members_to_group(venue.get_reviewers_id(number=3), ['~Reviewer_ARROne1'])

        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer1@aclrollingreview.com', password=helpers.strong_password)

        test_data_templates = {
            'aclweb.org/ACL/ARR/2023/August/Reviewers': {
                'review_invitation': 'aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Review',
                'user': reviewer_client.get_groups(prefix='aclweb.org/ACL/ARR/2023/August/Submission3/Reviewer_', signatory='~Reviewer_ARROne1')[0].id,
                'client': reviewer_client
            }
        }

        def post_official_review(rev_client, rev_inv, user, tested_field=None, ddate=None, existing_note=None, override_fields=None):
            def generate_official_review_content(tested_field=None):
                ret_content = {
                    "confidence": { "value": 5 },
                    "paper_summary": { "value": 'some summary' },
                    "summary_of_strengths": { "value": 'some strengths' },
                    "summary_of_weaknesses": { "value": 'some weaknesses' },
                    "comments_suggestions_and_typos": { "value": 'some comments' },
                    "soundness": { "value": 1 },
                    "excitement": { "value": 1.5 },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "N/A" },
                    "reproducibility": { "value": 1 },
                    "datasets": { "value": 1 },
                    "software": { "value": 1 },
                    "needs_ethics_review": {'value': 'No'},
                    "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                    "secondary_reviewer": {"value": ["~Reviewer_ARRTwo1"]},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"},
                    "paper_matching_feedback": {"value": "This work aligns well with both my expertise and interests"}
                }
                ret_content['ethical_concerns'] = {'value': 'There are no concerns with this submission'}

                if tested_field:
                    ret_content[tested_field] = {'value':'Yes'}
                    ret_content['ethical_concerns'] = {'value': 'There are concerns with this submission'}

                return ret_content
            
            if not existing_note:
                content = generate_official_review_content(tested_field=tested_field)
            if existing_note:
                content = {}
                for key, value in existing_note['content'].items():
                    content[key] = { 'value': value['value'] }
                if tested_field:
                    content[tested_field] = {'value':'Yes'}
                    content['ethical_concerns'] = {'value': 'There are concerns with this submission'}

            if override_fields:
                for field in override_fields.keys():
                    content[field] = override_fields[field]
            
            rev_edit = rev_client.post_note_edit(
                invitation=rev_inv,
                signatures=[user],
                note=openreview.api.Note(
                    id=None if not existing_note else existing_note['id'],
                    content = content,
                    ddate=ddate
                )
            )

            helpers.await_queue_edit(openreview_client, edit_id=rev_edit['id'])

            time.sleep(2) ## Wait for flag process functions

            review = pc_client_v2.get_note(id=rev_edit['note']['id'])
            assert 'readers' not in review.content['publication_ethics_policy_compliance']
            assert 'readers' in review.content['secondary_reviewer']
            assert review.content['secondary_reviewer']['readers'] == [
                'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                'aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs',
                'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs',
                user
            ]
            assert review.content['paper_matching_feedback']['readers'] == [
                'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                'aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs',
                'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs',
                user
            ]

            return rev_edit, pc_client_v2.get_note(test_submission.id)
        
        def now():
            return openreview.tools.datetime_millis(datetime.datetime.now())

        review_inv = test_data_templates[venue.get_reviewers_id()]['review_invitation']
        user = test_data_templates[venue.get_reviewers_id()]['user']
        user_client = test_data_templates[venue.get_reviewers_id()]['client']

        # Test checklist pre-process
        force_justifications = {
                'ethical_concerns': {'value': 'There are no concerns with this submission'}
        }
        with pytest.raises(openreview.OpenReviewException, match=r'You have indicated that this submission needs an ethics review. Please enter a brief justification for your flagging.'):
            post_official_review(user_client, review_inv, user, tested_field='needs_ethics_review', override_fields=force_justifications)
                
        # Post review with no ethics flag - check that flags are not there
        edit, test_submission = post_official_review(user_client, review_inv, user)
        assert 'flagged_for_ethics_review' not in test_submission.content
        _, test_submission = post_official_review(user_client, review_inv, user, ddate=now(), existing_note=edit['note'])

        # Post review with ethics flag - check ethics flag exists and is True
        violation_edit, test_submission = post_official_review(user_client, review_inv, user, tested_field='needs_ethics_review')
        assert 'flagged_for_ethics_review' in test_submission.content
        assert test_submission.content['flagged_for_ethics_review']['value']
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' in test_submission.readers
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')) == 4

        comment_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Comment')
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in comment_inv.invitees
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Ethics_Reviewers' in comment_inv.invitees

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/-/Ethics_Review_Flag', count=7)

        openreview_client.add_members_to_group(venue.get_ethics_reviewers_id(number=3), ['~EthicsReviewer_ARROne1'])

        # Post an ethics review
        ethics_anon_id = ethics_client.get_groups(prefix='aclweb.org/ACL/ARR/2023/August/Submission3/Ethics_Reviewer_', signatory='~EthicsReviewer_ARROne1')[0].id
        assert ethics_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Ethics_Review')
        ethics_review_edit = ethics_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Ethics_Review',
            signatures=[ethics_anon_id],
            note=openreview.api.Note(
                content={
                    'recommendation': {'value': 'a recommendation'},
                    'issues': {'value': ['1.2 Avoid harm']},
                    'explanation': {'value': 'an explanation'}
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=ethics_review_edit['id'])
        messages = openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] Ethics Review posted to your assigned Paper number: 3, Paper title: "Paper title 3"')
        assert messages and len(messages) == 1

        messages = openreview_client.get_messages(to='reviewerethics@aclrollingreview.com', subject='[ARR - August 2023] Your ethics review has been received on your assigned Paper number: 3, Paper title: "Paper title 3"')
        assert messages and len(messages) == 1

        # Ethics invite-assignment and emergency groups should be available after ethics stage setup.
        group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Emergency_Ethics_Reviewers')
        assert group
        assert group.readers == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs', 'aclweb.org/ACL/ARR/2023/August/Emergency_Ethics_Reviewers']
        assert group.writers == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs']

        group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Emergency_Ethics_Reviewers/Invited')
        assert group
        assert group.readers == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs']
        assert group.writers == ['aclweb.org/ACL/ARR/2023/August', 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs']


        invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Ethics_Reviewers/-/Invite_Assignment')
        assert invitation
        assert 'is_ethics_reviewer' in invitation.content and invitation.content['is_ethics_reviewer']['value'] == True

        ethics_chair_client = openreview.api.OpenReviewClient(username='ec1@aclrollingreview.com', password=helpers.strong_password)
        edge = ethics_chair_client.post_edge(
            openreview.api.Edge(invitation=invitation.id,
                signatures=['aclweb.org/ACL/ARR/2023/August/Ethics_Chairs'],
                head=test_submission.id,
                tail='celeste@arrethics.cc',
                label='Invitation Sent',
                weight=1
        ))
        helpers.await_queue_edit(openreview_client, edge.id)

        messages = openreview_client.get_messages(to='celeste@arrethics.cc', subject=f'''[ARR - August 2023] Invitation to serve as ethics reviewer for paper titled "{test_submission.content['title']['value']}"''')
        assert messages and len(messages) == 1
        invitation_url = re.search('https://.*\n', messages[0]['content']['text']).group(0).replace('https://openreview.net', 'http://localhost:3030').replace('&amp;', '&')[:-1]

        helpers.respond_invitation(selenium, request_page, invitation_url, accept=True)

        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Ethics_Reviewers/-/Assignment_Recruitment', count=1)

        messages = openreview_client.get_messages(to='celeste@arrethics.cc', subject='[ARR - August 2023] Ethics Reviewer Invitation accepted for paper 3, assignment pending')
        assert len(messages) == 1

        # desk-reject paper
        desk_reject_edit = pc_client_v2.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Desk_Rejection',
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                content={
                    'desk_reject_comments': { 'value': 'No pdf.' },
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=desk_reject_edit['id'])
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/-/Desk_Rejected_Submission')

        checklist_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Reviewer_Checklist')
        assert checklist_invitation.ddate < now()
        checklist_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Action_Editor_Checklist')
        assert checklist_invitation.ddate < now()
        comment_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Author-Editor_Confidential_Comment')
        assert comment_invitation.ddate < now()

        submission = openreview_client.get_note(desk_reject_edit['note']['forum'])
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Ethics_Reviewers' not in submission.readers

        assert openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023]: Paper #3 desk-rejected by Program Chairs')

        desk_rejection_reversion_note = pc_client_v2.post_note_edit(invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Desk_Rejection_Reversion',
                                    signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
                                    note=openreview.api.Note(
                                        content={
                                            'revert_desk_rejection_confirmation': { 'value': 'We approve the reversion of desk-rejected submission.' },
                                        }
                                    ))

        helpers.await_queue_edit(openreview_client, edit_id=desk_rejection_reversion_note['id'])
        helpers.await_queue_edit(openreview_client, invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Desk_Rejection_Reversion')

        # Invitations with noteReaders must be restored, not deleted, and keep the flagged readers after the reversion
        review_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Review')
        assert not review_invitation.ddate
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Ethics_Reviewers' in review_invitation.edit['note']['readers']

        rev_chk_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Reviewer_Checklist')
        assert not rev_chk_inv.ddate
        assert rev_chk_inv.edit['note']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Ethics_Reviewers',
            'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs'
        ]

        ae_chk_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Action_Editor_Checklist')
        assert not ae_chk_inv.ddate
        assert ae_chk_inv.edit['note']['readers'] == [
            'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Senior_Area_Chairs',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers',
            'aclweb.org/ACL/ARR/2023/August/Submission3/Ethics_Reviewers',
            'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs'
        ]

        comment_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Comment')
        assert not comment_invitation.ddate
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in comment_invitation.invitees

        # Delete review - check ethics flag is False
        _, test_submission = post_official_review(user_client, review_inv, user, ddate=now(), existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' in test_submission.content
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')) == 4
        assert openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')

        # Re-post with no flag - check ethics flag is false
        reviewer_edit, test_submission = post_official_review(user_client, review_inv, user)
        assert 'flagged_for_ethics_review' in test_submission.content
        assert not test_submission.content['flagged_for_ethics_review']['value']
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' not in test_submission.readers
        assert f'aclweb.org/ACL/ARR/2023/August/Submission{test_submission.number}/Ethics_Reviewers' not in test_submission.readers

        # Check mixed AE Checklist and Official Review flagging
        _, test_submission = post_official_review(user_client, review_inv, user, tested_field='needs_ethics_review', existing_note=reviewer_edit['note'])
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')) == 5

        ac_client = openreview.api.OpenReviewClient(username = 'ac2@aclrollingreview.com', password=helpers.strong_password)
        ac_sig = openreview_client.get_groups(
            prefix=f'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chair_',
            signatory='~AC_ARRTwo1'
        )[0]
        chk_content = {
            "appropriateness" : { "value" : "Yes" },
            "appropriateness_justification" : { "value" : "N/A - this paper makes a contribution to computational processing of natural language." },
            "formatting" : { "value" : "Yes" },
            "formatting_justification" : { "value" : "N/A - this paper is properly formatted." },
            "length" : { "value" : "Yes" },
            "length_justification" : { "value" : "N/A - this paper is within the page limits." },
            "anonymity" : { "value" : "Yes" },
            "anonymity_justification" : { "value" : "N/A - this paper is properly anonymized." },
            "responsible_checklist" : { "value" : "Yes" },
            "potential_violation_justification" : { "value" : "N/A - no potential responsible checklist violation was identified." },
            "limitations" : { "value" : "Yes" },
            "limitations_justification" : { "value" : "N/A - this paper has the 'Limitations' section." },
            "overall_level" : { "value" : "Yes" },
            "overall_level_justification" : { "value" : "N/A - this seems like a good-faith submission worthy of full review." },
            "number_of_assignments" : { "value" : "Yes" },
            "diversity" : { "value" : "Yes" },
            "need_ethics_review" : { "value" : "Yes" },
            "ethics_review_justification" : { "value" : "There is an issue" }
        }
        chk_edit = ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Action_Editor_Checklist',
            signatures=[ac_sig.id],
            note=openreview.api.Note(
                content = chk_content
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=chk_edit['id'])
        ## No change
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')) == 5

        chk_content['need_ethics_review'] = { "value" : "No"}
        chk_content['ethics_review_justification'] = { "value" : "There is no issue" }
        chk_edit = ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Action_Editor_Checklist',
            signatures=[ac_sig.id],
            note=openreview.api.Note(
                id = chk_edit['note']['id'],
                content = chk_content
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=chk_edit['id'])

        ## Unflagging only AE should not affect ethics review flag and should not send an email
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')) == 4
        _, test_submission = post_official_review(user_client, review_inv, user, existing_note=reviewer_edit['note'])
        ## Unflagging official review + AE checklist will unflag and send an email
        assert len(openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')) == 5

        ## Delete checklist to keep email option data consistent
        chk_edit = ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Action_Editor_Checklist',
            signatures=[ac_sig.id],
            note=openreview.api.Note(
                id = chk_edit['note']['id'],
                content = chk_content,
                ddate = now()
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=chk_edit['id'])

        # Edit with ethics flag to double check that authors are present
        _, test_submission = post_official_review(user_client, review_inv, user, tested_field='needs_ethics_review', existing_note=reviewer_edit['note'])
        assert 'flagged_for_ethics_review' in test_submission.content

        # Make reviews public
        pc_client.post_note(
            openreview.Note(
                content={
                    'setup_review_release_date': (openreview.tools.datetime.datetime.now() - datetime.timedelta(minutes=3)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Release_Official_Reviews-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Official_Review-0-1', count=2)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Ethics_Review-0-1', count=3)

        review = openreview_client.get_note(reviewer_edit['note']['id'])
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Authors' in review.readers
        assert 'readers' not in review.content['publication_ethics_policy_compliance']
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Authors' not in review.content['paper_matching_feedback']['readers']
        author_client = openreview.api.OpenReviewClient(token=test_client.token)
        assert 'paper_matching_feedback' not in author_client.get_note(reviewer_edit['note']['id']).content

        ethics_review = openreview_client.get_note(ethics_review_edit['note']['id'])
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Authors' in ethics_review.readers

    def test_author_response(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        submissions = venue.get_submissions(sort='tmdate')

        # Open author response
        pc_client.post_note(
            openreview.Note(
                content={
                    'setup_author_response_date': (datetime.datetime.now() - datetime.timedelta(minutes=3)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        time.sleep(3)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Enable_Author_Response-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Official_Comment-0-1', count=5)

        for s in submissions:
            comment_invitees = openreview_client.get_invitation(f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/-/Official_Comment").invitees
            comment_readers = openreview_client.get_invitation(f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/-/Official_Comment").edit['note']['readers']['param']['enum']
            comment_signatures = [o['value'] for o in openreview_client.get_invitation(f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/-/Official_Comment").edit['signatures']['param']['items'] if 'value' in o]

            assert f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/Authors" in comment_invitees
            assert f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/Authors" in comment_readers
            assert f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/Authors" in comment_signatures

        comment_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Official_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs'
                ],
                content={
                    "comment": { "value": "This is a comment"}
                }
            )
        )

        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        # Test author response threshold
        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer2@aclrollingreview.com', password=helpers.strong_password)
        anon_id = reviewer_client.get_groups(prefix=f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewer_', signatory='~Reviewer_ARRTwo1')[0].id
        ac_client = openreview.api.OpenReviewClient(username = 'ac1@aclrollingreview.com', password=helpers.strong_password)

        with pytest.raises(openreview.OpenReviewException, match=r'Links are not allowed in official comments that are visible to authors.'):
            reviewer_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[anon_id],
                note=openreview.api.Note(
                    replyto=submissions[1].id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "Please see https://example.com/details for more information."}
                    }
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'Links are not allowed in official comments that are visible to authors.'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'],
                note=openreview.api.Note(
                    replyto=submissions[1].id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "Please see [this note](https://example.com/details)." }
                    }
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'Links are not allowed in official comments that are visible to authors.'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'],
                note=openreview.api.Note(
                    replyto=submissions[1].id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "Please see www.example.com for more information." }
                    }
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'Links are not allowed in official comments that are visible to authors.'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'],
                note=openreview.api.Note(
                    replyto=submissions[1].id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "Please see example.com for more information." }
                    }
                )
            )

        with pytest.raises(openreview.OpenReviewException, match=r'Links are not allowed in official comments that are visible to authors.'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'],
                note=openreview.api.Note(
                    replyto=submissions[1].id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "Please see example.co.uk for more information." }
                    }
                )
            )

        comment_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Official_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'
                ],
                content={
                    "comment": { "value": "Please email pc@example.com for more information." }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        comment_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Official_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Authors'
                ],
                content={
                    "comment": { "value": "Please see example.museum for more information." }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        with pytest.raises(openreview.OpenReviewException, match=r'Links are not allowed in official comments that are visible to authors.'):
            test_client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'],
                note=openreview.api.Note(
                    replyto=submissions[1].id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "Please see example.io for more information." }
                    }
                )
            )

        comment_edit = pc_client_v2.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/-/Official_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August/Program_Chairs'],
            note=openreview.api.Note(
                replyto=submissions[0].id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[0].number}/Area_Chairs'
                ],
                content={
                    "comment": { "value": "Internal discussion: https://example.com/internal-doc" }
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        clients = [reviewer_client, test_client]
        signatures = [anon_id, f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors']
        root_note_id = None
        all_comment_ids = []

        for i in range(1, 5):
            client = clients[i % 2]
            signature = signatures[i % 2]
            comment_edit = client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[signature],
                note=openreview.api.Note(
                    replyto=submissions[1].id if i == 1 else root_note_id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "This is a comment"}
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])
            all_comment_ids.append(comment_edit['note']['id'])
            if i == 1:
                root_note_id = comment_edit['note']['id']

        assert len(
            openreview_client.get_messages(
                to='ac1@aclrollingreview.com',
                subject=f'[ARR - August 2023] Reviewer {anon_id.split("_")[-1]} commented on a paper in your area. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 1
        assert len(
            openreview_client.get_messages(
                to='ac1@aclrollingreview.com',
                subject=f'[ARR - August 2023] An author commented on a paper in your area. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 2
        assert len(
            openreview_client.get_messages(
                to='reviewer2@aclrollingreview.com',
                subject=f'[ARR - August 2023] An author commented on a paper you are reviewing. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 2
        assert len(
            openreview_client.get_messages(
                to='reviewer2@aclrollingreview.com',
                subject=f'[ARR - August 2023] Your comment was received on Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 2
        assert len(
            openreview_client.get_messages(
                to='test@mail.com',
                subject=f'[ARR - August 2023] Reviewer {anon_id.split("_")[-1]} commented on your submission. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 2
        assert len(
            openreview_client.get_messages(
                to='test@mail.com',
                subject=f'[ARR - August 2023] Your comment was received on Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 2

        # Create an orphan comment
        parent_comment_id = all_comment_ids[-2]
        parent_comment = openreview_client.get_note(parent_comment_id)
        now_millis = openreview.tools.datetime_millis(datetime.datetime.now() - datetime.timedelta(minutes=3))
        delete_comment_edit = openreview_client.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/-/Edit",
            readers=['aclweb.org/ACL/ARR/2023/August/'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            note=openreview.api.Note(
                id=parent_comment_id,
                ddate=now_millis
            )
        )

        # Reply to orphan comment
        comment_edit = test_client.post_note_edit(
            invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=[f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'],
            note=openreview.api.Note(
                replyto=parent_comment_id,
                readers=[
                    'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                    f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                ],
                content={
                    "comment": { "value": "This is a comment by the authors"}
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])

        # Test new thread
        for i in range(1, 5):
            client = clients[i % 2]
            signature = signatures[i % 2]
            comment_edit = client.post_note_edit(
                invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/-/Official_Comment",
                writers=['aclweb.org/ACL/ARR/2023/August'],
                signatures=[signature],
                note=openreview.api.Note(
                    replyto=submissions[1].id if i == 1 else root_note_id,
                    readers=[
                        'aclweb.org/ACL/ARR/2023/August/Program_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Senior_Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Area_Chairs',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Reviewers',
                        f'aclweb.org/ACL/ARR/2023/August/Submission{submissions[1].number}/Authors'
                    ],
                    content={
                        "comment": { "value": "This is a comment, thread2"}
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=comment_edit['id'])
            if i == 1:
                root_note_id = comment_edit['note']['id']

        assert len(
            openreview_client.get_messages(
                to='ac1@aclrollingreview.com',
                subject=f'[ARR - August 2023] Reviewer {anon_id.split("_")[-1]} commented on a paper in your area. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 2
        assert len(
            openreview_client.get_messages(
                to='ac1@aclrollingreview.com',
                subject=f'[ARR - August 2023] An author commented on a paper in your area. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 5
        assert len(
            openreview_client.get_messages(
                to='reviewer2@aclrollingreview.com',
                subject=f'[ARR - August 2023] An author commented on a paper you are reviewing. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 5
        assert len(
            openreview_client.get_messages(
                to='reviewer2@aclrollingreview.com',
                subject=f'[ARR - August 2023] Your comment was received on Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 4
        assert len(
            openreview_client.get_messages(
                to='test@mail.com',
                subject=f'[ARR - August 2023] Reviewer {anon_id.split("_")[-1]} commented on your submission. Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 4
        assert len(
            openreview_client.get_messages(
                to='test@mail.com',
                subject=f'[ARR - August 2023] Your comment was received on Paper Number: 2, Paper Title: "Paper title 2"'
            )
        ) == 5


        assert openreview_client.get_messages(to='sac2@aclrollingreview.com', subject='[ARR - August 2023] Program Chairs commented on a paper in your area. Paper Number: 3, Paper Title: "Paper title 3"')   

        # Close author response
        pc_client.post_note(
            openreview.Note(
                content={
                    'close_author_response_date': (datetime.datetime.now() - datetime.timedelta(minutes=6)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        time.sleep(6)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Close_Author_Response-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Official_Comment-0-1', count=6)

        for s in submissions:
            comment_invitees = openreview_client.get_invitation(f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/-/Official_Comment").invitees
            comment_readers = openreview_client.get_invitation(f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/-/Official_Comment").edit['note']['readers']['param']['enum']

            assert f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/Authors" not in comment_invitees
            assert f"aclweb.org/ACL/ARR/2023/August/Submission{s.number}/Authors" not in comment_readers

    def test_changing_deadlines(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form_note=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form_note.id, 'openreview.net/Support')
        registration_name = 'Registration'
        max_load_name = 'Max_Load_And_Unavailability_Request'

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=5)

        # Original due dates were at +3, now at +5
        reviewer_max_load_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/{max_load_name}').duedate
        ac_max_load_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/{max_load_name}').duedate
        sac_max_load_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/{max_load_name}').duedate

        reviewer_max_load_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/{max_load_name}').expdate
        ac_max_load_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/{max_load_name}').expdate
        sac_max_load_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/{max_load_name}').expdate

        reviewer_checklist_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Reviewer_Checklist').edit['invitation']['duedate']
        reviewer_checklist_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Reviewer_Checklist').edit['invitation']['expdate']

        ae_checklist_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Action_Editor_Checklist').edit['invitation']['duedate']
        ae_checklist_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Action_Editor_Checklist').edit['invitation']['expdate']

        reviewing_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Official_Review').edit['invitation']['duedate']
        reviewing_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Official_Review').edit['invitation']['expdate']

        meta_reviewing_due_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Meta_Review').edit['invitation']['duedate']
        meta_reviewing_exp_date = openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Meta_Review').edit['invitation']['expdate']

        pc_client.post_note(
            openreview.Note(
                content={
                    'form_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'maximum_load_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'maximum_load_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'ae_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'reviewer_checklist_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_deadline': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'meta_review_expiration_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f'openreview.net/Support/-/Request{request_form_note.number}/ARR_Configuration',
                forum=request_form_note.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form_note.id,
                replyto=request_form_note.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/{max_load_name}').duedate > reviewer_max_load_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Reviewers/-/{max_load_name}').expdate > reviewer_max_load_exp_date
        
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/{max_load_name}').duedate > ac_max_load_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/{max_load_name}').expdate > ac_max_load_exp_date

        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/{max_load_name}').duedate > sac_max_load_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/Senior_Area_Chairs/-/{max_load_name}').expdate > sac_max_load_exp_date

        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Reviewer_Checklist').edit['invitation']['duedate'] > reviewer_checklist_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Reviewer_Checklist').edit['invitation']['expdate'] > reviewer_checklist_exp_date

        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Action_Editor_Checklist').edit['invitation']['duedate'] > ae_checklist_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Action_Editor_Checklist').edit['invitation']['expdate'] > ae_checklist_exp_date
        
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Official_Review').edit['invitation']['duedate'] > reviewing_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Official_Review').edit['invitation']['expdate'] > reviewing_exp_date

        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Meta_Review').edit['invitation']['duedate'] > meta_reviewing_due_date
        assert openreview_client.get_invitation(f'aclweb.org/ACL/ARR/2023/August/-/Meta_Review').edit['invitation']['expdate'] > meta_reviewing_exp_date

    def test_meta_review_flagging_and_ethics_review(self, client, openreview_client, helpers, test_client, request_page, selenium):
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        submissions = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        violation_fields = ['author_identity_guess']

        messages = openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')
        flagged_messages = len(messages)
        messages = openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')
        unflagged_messages = len(messages)

        default_fields = {}
        default_fields['author_identity_guess'] = 1
        default_fields['needs_ethics_review'] = False
        test_submission = submissions[3]

        review_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Meta_Review')
        assert review_invitation.preprocess
        assert review_invitation.process
        super_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Meta_Review')
        assert 'violation_fields' in super_invitation.content['metareview_process_script']['value']
        assert 'You have indicated that this submission needs an ethics review. Please enter a brief justification for your flagging' in super_invitation.content['metareview_preprocess_script']['value']

        edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment',
            head = test_submission.id,
            tail = '~AC_ARROne1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Submission4/Senior_Area_Chairs'],
            weight = 1
        ))
        helpers.await_queue_edit(openreview_client, edit_id=edge.id)

        ac_client = openreview.api.OpenReviewClient(username = 'ac1@aclrollingreview.com', password=helpers.strong_password)
        ethics_client = openreview.api.OpenReviewClient(username = 'reviewerethics@aclrollingreview.com', password=helpers.strong_password)

        test_data_templates = {
            'aclweb.org/ACL/ARR/2023/August/Area_Chairs': {
                'review_invitation': 'aclweb.org/ACL/ARR/2023/August/Submission4/-/Meta_Review',
                'user': ac_client.get_groups(prefix='aclweb.org/ACL/ARR/2023/August/Submission4/Area_Chair_', signatory='~AC_ARROne1')[0].id,
                'client': ac_client
            }
        }

        def post_meta_review(rev_client, rev_inv, user, tested_field=None, ddate=None, existing_note=None, override_fields=None):
            def generate_official_review_content(tested_field=None):
                ret_content = {
                    "metareview": { "value": 'a metareview' },
                    "summary_of_reasons_to_publish": { "value": 'some summary' },
                    "summary_of_suggested_revisions": { "value": 'some strengths' },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "There are no concerns with this submission" },
                    "author_identity_guess": { "value": 1 },
                    "needs_ethics_review": {'value': 'No'},
                    "reported_issues": {'value': ['No']},
                    "note_to_chairs": {'value': 'No'},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                }
                ret_content['ethical_concerns'] = {'value': 'There are no concerns with this submission'}

                if tested_field:
                    ret_content[tested_field] = {'value':'Yes'}
                    ret_content['ethical_concerns'] = {'value': 'There are concerns with this submission'}

                return ret_content
            
            if not existing_note:
                content = generate_official_review_content(tested_field=tested_field)
            if existing_note:
                content = existing_note['content']
                if tested_field:
                    content[tested_field] = {'value':'Yes'}
                    content['ethical_concerns'] = {'value': 'There are concerns with this submission'}

            if override_fields:
                for field in override_fields.keys():
                    content[field] = override_fields[field]
            
            #review_edits = openreview_client.get_process_logs(invitation=rev_inv)

            rev_edit = rev_client.post_note_edit(
                invitation=rev_inv,
                signatures=[user],
                note=openreview.api.Note(
                    id=None if not existing_note else existing_note['id'],
                    content = content,
                    ddate=ddate
                )
            )

            helpers.await_queue_edit(openreview_client, edit_id=rev_edit['id'])

            time.sleep(2) ## Wait for flag process functions

            return rev_edit, pc_client_v2.get_note(test_submission.id)
        
        def now():
            return openreview.tools.datetime_millis(datetime.datetime.now())

        review_inv = test_data_templates[venue.get_area_chairs_id()]['review_invitation']
        user = test_data_templates[venue.get_area_chairs_id()]['user']
        user_client = test_data_templates[venue.get_area_chairs_id()]['client']

        # Test checklist pre-process
        force_justifications = {
                'ethical_concerns': {'value': 'There are no concerns with this submission'}
        }
        with pytest.raises(openreview.OpenReviewException, match=r'You have indicated that this submission needs an ethics review. Please enter a brief justification for your flagging.'):
            post_meta_review(user_client, review_inv, user, tested_field='needs_ethics_review', override_fields=force_justifications)
                
        # Post checklist with no ethics flag and no violation field - check that flags are not there
        edit, test_submission = post_meta_review(user_client, review_inv, user)
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' not in test_submission.content
        _, test_submission = post_meta_review(user_client, review_inv, user, ddate=now(), existing_note=edit['note'])

        # Post checklist with no ethics flag and a violation field - check for DSV flag
        edit, test_submission = post_meta_review(user_client, review_inv, user, override_fields={'author_identity_guess': {'value': 5}})
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Desk_Reject_Verification').expdate > now()

        # Delete checklist - check DSV flag is False, invitation is expired
        _, test_submission = post_meta_review(user_client, review_inv, user, ddate=now(), existing_note=edit['note'])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Desk_Reject_Verification').expdate < now()

        # Re-post with no ethics flag and a violation field - check DSV flag is True
        violation_edit, test_submission = post_meta_review(user_client, review_inv, user, override_fields={'author_identity_guess': {'value': 5}})
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Desk_Reject_Verification').expdate > now()

        # Edit with no ethics flag and no violation field - check DSV flag is False
        violation_edit['note']['content'][violation_fields[0]]['value'] = 1
        _, test_submission = post_meta_review(user_client, review_inv, user, existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Desk_Reject_Verification').expdate < now()

        # Check that ethics reviewing is not available
        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation aclweb.org/ACL/ARR/2023/August/Submission4/-/Ethics_Review was not found'):
            ethics_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Ethics_Review')

        # Edit with ethics flag and no violation field - check DSV flag is false and ethics flag exists and is True
        _, test_submission = post_meta_review(user_client, review_inv, user, tested_field='needs_ethics_review', existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Desk_Reject_Verification').expdate < now()

        # Delete checklist - check both flags False
        _, test_submission = post_meta_review(user_client, review_inv, user, ddate=now(), existing_note=violation_edit['note'])
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']

        # Ethics reviewing disabled
        with pytest.raises(openreview.OpenReviewException, match=r'The Invitation aclweb.org/ACL/ARR/2023/August/Submission4/-/Ethics_Review was not found'):
            ethics_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Ethics_Review')

        # Re-post with no flag - check both flags false
        reviewer_edit, test_submission = post_meta_review(user_client, review_inv, user)
        assert 'flagged_for_ethics_review' not in test_submission.content
        assert 'flagged_for_desk_reject_verification' in test_submission.content
        assert not test_submission.content['flagged_for_desk_reject_verification']['value']
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Desk_Reject_Verification').expdate < now()

        # Re-run ethics stage
        ethics_start_date = datetime.datetime.now()
        ethics_due_date = ethics_start_date + datetime.timedelta(days=3)
        ethics_stage_log_count = len(openreview_client.get_process_logs(invitation='aclweb.org/ACL/ARR/2023/August/-/Ethics_Review'))
        pc_client.post_note(
            openreview.Note(
                content={
                    'ethics_review_start_date': ethics_start_date.strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_deadline': ethics_due_date.strftime('%Y/%m/%d %H:%M'),
                    'ethics_review_expiration_date': ethics_due_date.strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )
        helpers.await_queue_edit(
            openreview_client,
            invitation='aclweb.org/ACL/ARR/2023/August/-/Ethics_Review',
            count=ethics_stage_log_count + 1
        )

        # Explicitly flag this submission for ethics review via an official review,
        # then verify the meta review readership adds ethics chairs
        openreview_client.add_members_to_group(venue.get_reviewers_id(number=4), ['~Reviewer_ARROne1'])
        reviewer_client = openreview.api.OpenReviewClient(username='reviewer1@aclrollingreview.com', password=helpers.strong_password)
        reviewer_signature = reviewer_client.get_groups(prefix='aclweb.org/ACL/ARR/2023/August/Submission4/Reviewer_', signatory='~Reviewer_ARROne1')[0].id
        ethics_flag_review_edit = reviewer_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission4/-/Official_Review',
            signatures=[reviewer_signature],
            note=openreview.api.Note(
                content={
                    "confidence": { "value": 5 },
                    "paper_summary": { "value": 'some summary' },
                    "summary_of_strengths": { "value": 'some strengths' },
                    "summary_of_weaknesses": { "value": 'some weaknesses' },
                    "comments_suggestions_and_typos": { "value": 'some comments' },
                    "soundness": { "value": 1 },
                    "excitement": { "value": 1.5 },
                    "overall_assessment": { "value": 1 },
                    "ethical_concerns": { "value": "There are concerns with this submission" },
                    "reproducibility": { "value": 1 },
                    "datasets": { "value": 1 },
                    "software": { "value": 1 },
                    "needs_ethics_review": {'value': 'Yes'},
                    "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                    "secondary_reviewer": {"value": ["~Reviewer_ARRTwo1"]},
                    "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=ethics_flag_review_edit['id'])
        helpers.await_queue_edit(
            openreview_client,
            invitation='aclweb.org/ACL/ARR/2023/August/-/Ethics_Review_Flag',
            count=12
        )

        test_submission = pc_client_v2.get_note(test_submission.id, details='directReplies')
        meta_review = openreview_client.get_all_notes(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission4/-/Meta_Review',
        )[0]
        assert 'flagged_for_ethics_review' in test_submission.content
        assert test_submission.content['flagged_for_ethics_review']['value']

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/-/Ethics_Review')
        assert meta_review.content['note_to_chairs']['readers'] == ['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'aclweb.org/ACL/ARR/2023/August/Submission4/Senior_Area_Chairs', 'aclweb.org/ACL/ARR/2023/August/Submission4/Area_Chairs']
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in meta_review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Ethics_Reviewers' not in meta_review.readers
        request_page(
            selenium,
            'http://localhost:3030/group?id=aclweb.org/ACL/ARR/2023/August/Area_Chairs#assigned-submissions',
            ac_client,
            wait_for_element='assigned-submissions'
        )
        note_row_4 = selenium.find_element(
            By.XPATH,
            '//div[@id="assigned-submissions"]//table[contains(@class, "areachair-console-table")]'
            '//tr[.//a[normalize-space()="Paper title 4"]]'
        )
        assert note_row_4
        assert '4' == note_row_4.find_element(By.CLASS_NAME, 'note-number').text
        assert 'Paper title 4' == note_row_4.find_element(By.LINK_TEXT, 'Paper title 4').text
        meta_review_status = note_row_4.find_element(By.CLASS_NAME, 'areachair-console-meta-review')
        assert meta_review_status
        assert 'Overall Assessment:' in meta_review_status.text

        # Make reviews public
        pc_client.post_note(
            openreview.Note(
                content={
                    'setup_meta_review_release_date': (openreview.tools.datetime.datetime.now() - datetime.timedelta(minutes=6)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Release_Meta_Reviews-0-1', count=1)
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Meta_Review-0-1', count=3)

        # After the meta review invitation is regenerated, ethics reviewers
        # should still not be added back to the meta review readers.
        meta_review = openreview_client.get_all_notes(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission4/-/Meta_Review',
        )[0]
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in meta_review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Ethics_Reviewers' not in meta_review.readers

        review = openreview_client.get_note(reviewer_edit['note']['id'])
        assert len(review.readers) - len(reviewer_edit['note']['readers']) == 2
        assert 'aclweb.org/ACL/ARR/2023/August/Program_Chairs' in review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Ethics_Chairs' in review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Senior_Area_Chairs' in review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Area_Chairs' in review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Reviewers/Submitted' in review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Authors' in review.readers
        assert 'aclweb.org/ACL/ARR/2023/August/Submission4/Ethics_Reviewers' not in review.readers

        # Check to make sure no emails were sent
        messages = openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been flagged for ethics reviewing')
        assert len(messages) == flagged_messages + 1
        messages = openreview_client.get_messages(to='ec1@aclrollingreview.com', subject='[ARR - August 2023] A submission has been unflagged for ethics reviewing')
        assert len(messages) == unflagged_messages

    def test_emergency_reviewing_forms(self, client, openreview_client, helpers):
        # Update the process functions for each of the unavailability forms, set up the custom max papers
        # invitations and test that each note posts an edge

        # Load the venues
        now = datetime.datetime.now()
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        invitation_builder = openreview.arr.InvitationBuilder(venue)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        exp_date = due_date + datetime.timedelta(days=1)

        pc_client.post_note(
            openreview.Note(
                content={
                    'emergency_reviewing_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_reviewing_exp_date': (exp_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_metareviewing_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'emergency_metareviewing_due_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'emergency_metareviewing_exp_date': (exp_date).strftime('%Y/%m/%d %H:%M'),
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Registered_Load')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Load')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Area')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Registered_Load')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Emergency_Load')
        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Emergency_Area')

        rounded_due_date = datetime.datetime.strptime(due_date.strftime('%Y/%m/%d %H:%M'), '%Y/%m/%d %H:%M')
        rounded_exp_date = datetime.datetime.strptime(exp_date.strftime('%Y/%m/%d %H:%M'), '%Y/%m/%d %H:%M')
        expected_due_millis = openreview.tools.datetime_millis(rounded_due_date)
        expected_exp_millis = openreview.tools.datetime_millis(rounded_exp_date)
        reviewer_emergency_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Reviewer_Agreement')
        metareviewer_emergency_invitation = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Emergency_Metareviewer_Agreement')
        assert reviewer_emergency_invitation.duedate == expected_due_millis
        assert reviewer_emergency_invitation.expdate == expected_exp_millis
        assert metareviewer_emergency_invitation.duedate == expected_due_millis
        assert metareviewer_emergency_invitation.expdate == expected_exp_millis
        
        # Test posting new notes and finding the edges
        reviewer_client = openreview.api.OpenReviewClient(username = 'reviewer1@aclrollingreview.com', password=helpers.strong_password)
        ac_client = openreview.api.OpenReviewClient(username = 'ac2@aclrollingreview.com', password=helpers.strong_password)

        reviewer_note_edit = reviewer_client.post_note_edit( ## Reviewer 1 will have an original load
            invitation=f'{venue.get_reviewers_id()}/-/{invitation_builder.MAX_LOAD_AND_UNAVAILABILITY_NAME}',
            signatures=['~Reviewer_Alternate_ARROne1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 4 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'No' },
                    'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' },
                }
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_note_edit['id'])
        assert len(openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', tail='~Reviewer_ARROne1')) == 1
        assert openreview_client.get_all_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Custom_Max_Papers', tail='~Reviewer_ARROne1')[0].weight == 4

        test_cases = [
            {   
                'role': venue.get_reviewers_id(),
                'invitation_name': invitation_builder.EMERGENCY_REVIEWING_NAME,
                'client': reviewer_client,
                'user': '~Reviewer_ARROne1',
                'signature': '~Reviewer_Alternate_ARROne1'
            },
            {   
                'role': venue.get_area_chairs_id(),
                'invitation_name': invitation_builder.EMERGENCY_METAREVIEWING_NAME,
                'client': ac_client,
                'user': '~AC_ARRTwo1',
                'signature': '~AC_ARRTwo1'
            }
        ]

        assert len(pc_client_v2.get_edges(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Score', tail='~Reviewer_ARROne1')) == 0
        assert len(pc_client_v2.get_edges(invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Emergency_Score', tail='~Reviewer_ARROne1')) == 0

        submissions = pc_client_v2.get_all_notes(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Submission',
            sort='number:asc'
        )
        included_submission = submissions[99]
        excluded_submission = submissions[100]

        reviewer_two_client = openreview.api.OpenReviewClient(username='reviewer2@aclrollingreview.com', password=helpers.strong_password)
        reviewer_three_client = openreview.api.OpenReviewClient(username='reviewer3@aclrollingreview.com', password=helpers.strong_password)

        openreview_client.add_members_to_group(
            'aclweb.org/ACL/ARR/2023/August/Submission101/Reviewers',
            ['~Reviewer_ARROne1', '~Reviewer_ARRTwo1', '~Reviewer_ARRThree1']
        )

        reviewer_one_anon_id = reviewer_client.get_groups(
            prefix='aclweb.org/ACL/ARR/2023/August/Submission101/Reviewer_',
            signatory='~Reviewer_ARROne1'
        )[0].id
        reviewer_two_anon_id = reviewer_two_client.get_groups(
            prefix='aclweb.org/ACL/ARR/2023/August/Submission101/Reviewer_',
            signatory='~Reviewer_ARRTwo1'
        )[0].id
        reviewer_three_anon_id = reviewer_three_client.get_groups(
            prefix='aclweb.org/ACL/ARR/2023/August/Submission101/Reviewer_',
            signatory='~Reviewer_ARRThree1'
        )[0].id

        official_review_invitation = 'aclweb.org/ACL/ARR/2023/August/Submission101/-/Official_Review'
        official_review_content = {
            "confidence": {"value": 5},
            "paper_summary": {"value": 'some summary'},
            "summary_of_strengths": {"value": 'some strengths'},
            "summary_of_weaknesses": {"value": 'some weaknesses'},
            "comments_suggestions_and_typos": {"value": 'some comments'},
            "soundness": {"value": 1},
            "excitement": {"value": 1.5},
            "overall_assessment": {"value": 1},
            "ethical_concerns": {"value": 'There are no concerns with this submission'},
            "reproducibility": {"value": 1},
            "datasets": {"value": 1},
            "software": {"value": 1},
            "needs_ethics_review": {"value": 'No'},
            "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
            "secondary_reviewer": {"value": ["~Reviewer_ARRFour1"]},
            "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
        }

        reviewer_one_review_edit = reviewer_client.post_note_edit(
            invitation=official_review_invitation,
            signatures=[reviewer_one_anon_id],
            note=openreview.api.Note(
                content=deepcopy(official_review_content)
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_one_review_edit['id'])

        reviewer_two_review_edit = reviewer_two_client.post_note_edit(
            invitation=official_review_invitation,
            signatures=[reviewer_two_anon_id],
            note=openreview.api.Note(
                content=deepcopy(official_review_content)
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_two_review_edit['id'])

        reviewer_three_review_edit = reviewer_three_client.post_note_edit(
            invitation=official_review_invitation,
            signatures=[reviewer_three_anon_id],
            note=openreview.api.Note(
                content=deepcopy(official_review_content)
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_three_review_edit['id'])

        assert len(pc_client_v2.get_notes(invitation=official_review_invitation)) == 3

        for case in test_cases:
            role, inv_name, user_client, user, signature = case['role'], case['invitation_name'], case['client'], case['user'], case['signature']

            # Test preprocess
            with pytest.raises(openreview.OpenReviewException, match=r'You have agreed to emergency reviewing, please enter the additional load that you want to be assigned.'):
                user_note_edit = user_client.post_note_edit(
                    invitation=f'{role}/-/{inv_name}',
                    signatures=[signature],
                    note=openreview.api.Note(
                        content = {
                            'emergency_load': { 'value': 0 },
                            'emergency_reviewing_agreement': { 'value': 'Yes' },
                            'research_area': { 'value': ['NLP and Code Models'] }
                        }
                    )
                )
            with pytest.raises(openreview.OpenReviewException, match=r'You have agreed to emergency reviewing, please enter your closest relevant research areas.'):
                user_note_edit = user_client.post_note_edit(
                    invitation=f'{role}/-/{inv_name}',
                    signatures=[signature],
                    note=openreview.api.Note(
                        content = {
                            'emergency_reviewing_agreement': { 'value': 'Yes' },
                            'emergency_load': { 'value': 2 },
                        }
                    )
                )

            # Test valid note and check for edges
            user_note_edit = user_client.post_note_edit(
                invitation=f'{role}/-/{inv_name}',
                signatures=[signature],
                note=openreview.api.Note(
                    content = {
                        'emergency_reviewing_agreement': { 'value': 'Yes' },
                        'emergency_load': { 'value': 2 },
                        'research_area': { 'value': ['NLP and Code Models'] }
                    }
                )
            )
            
            helpers.await_queue_edit(openreview_client, edit_id=user_note_edit['id'])

            cmp_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Custom_Max_Papers", groupby='tail', select='weight')}
            reg_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Registered_Load", groupby='tail', select='weight')}
            emg_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Load", groupby='tail', select='weight')}
            area_edges = {o['id']['tail']: [j['label'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Area", groupby='tail', select='label')}

            assert all(user in edges for edges in [cmp_edges, reg_edges, emg_edges, area_edges])
            assert all(len(edges[user]) == 1 for edges in [cmp_edges, reg_edges, emg_edges, area_edges])
            cmp_original, reg_original, emg_original = cmp_edges[user][0], reg_edges[user][0], emg_edges[user][0]
    
            if 'Reviewer' in user:
                assert cmp_edges[user][0] == 6
            assert cmp_original == reg_original + emg_original
            assert len(area_edges[user]) == 1
            assert area_edges[user][0] == 'NLP and Code Models'

            aggregate_score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Aggregate_Score", groupby='tail', select='weight')}
            score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Score", groupby='tail', select='weight')}
            score_edge_heads = {edge.head for edge in pc_client_v2.get_edges(invitation=f"{role}/-/Emergency_Score", tail=user)}
            assert all(weight < 10 for weight in score_edges[user])
            assert all(weight < 10 for weight in aggregate_score_edges[user])
            assert len(score_edges[user]) == 100
            assert included_submission.id in score_edge_heads
            assert excluded_submission.id not in score_edge_heads

            # Test editing note
            user_note_edit = user_client.post_note_edit(
                invitation=f'{role}/-/{inv_name}',
                signatures=[user],
                note=openreview.api.Note(
                    id=user_note_edit['note']['id'],
                    content = {
                        'emergency_reviewing_agreement': { 'value': 'Yes' },
                        'emergency_load': { 'value': 4 },
                        'research_area': { 'value': ['NLP and Code Models', 'Machine Translation'] }
                    }
                )
            )
            
            helpers.await_queue_edit(openreview_client, edit_id=user_note_edit['id'])

            cmp_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Custom_Max_Papers", groupby='tail', select='weight')}
            reg_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Registered_Load", groupby='tail', select='weight')}
            emg_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Load", groupby='tail', select='weight')}
            area_edges = {o['id']['tail']: [j['label'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Area", groupby='tail', select='label')}

            assert all(user in edges for edges in [cmp_edges, reg_edges, emg_edges, area_edges])
            assert all(len(edges[user]) == 1 for edges in [cmp_edges, reg_edges, emg_edges])
            if 'Reviewer' in user:
                assert cmp_edges[user][0] == 8
            assert cmp_edges[user][0] != cmp_original
            assert reg_edges[user][0] == reg_original
            assert emg_edges[user][0] != emg_original
            assert cmp_edges[user][0] == reg_edges[user][0] + emg_edges[user][0]
            assert len(area_edges[user]) == 2
            assert area_edges[user][0] == 'NLP and Code Models'
            assert area_edges[user][1] == 'Machine Translation'

            aggregate_score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Aggregate_Score", groupby='tail', select='weight')}
            score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Score", groupby='tail', select='weight')}
            score_edge_heads = {edge.head for edge in pc_client_v2.get_edges(invitation=f"{role}/-/Emergency_Score", tail=user)}
            assert all(weight < 10 for weight in score_edges[user])
            assert all(weight < 10 for weight in aggregate_score_edges[user])
            assert len(score_edges[user]) == 100
            assert included_submission.id in score_edge_heads
            assert excluded_submission.id not in score_edge_heads

            # Test set agreement to no
            user_note_edit = user_client.post_note_edit(
                invitation=f'{role}/-/{inv_name}',
                signatures=[user],
                note=openreview.api.Note(
                    id=user_note_edit['note']['id'],
                    content = {
                        'emergency_load': { 'value': 0 },
                        'emergency_reviewing_agreement': { 'value': 'No' }
                    }
                )
            )
            
            helpers.await_queue_edit(openreview_client, edit_id=user_note_edit['id'])

            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Custom_Max_Papers", tail=user) == 1
            cmp_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Custom_Max_Papers", groupby='tail', select='weight')}
            assert cmp_edges[user][0] == reg_edges[user][0] ## New custom max papers should just be what was registered with
            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Registered_Load", tail=user) == 0
            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Emergency_Load", tail=user) == 0
            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Emergency_Area", tail=user) == 0

            aggregate_score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Aggregate_Score", groupby='tail', select='weight')}
            score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Score", groupby='tail', select='weight')}
            assert user not in score_edges
            assert all(weight < 10 for weight in aggregate_score_edges[user])
            
            # Test deleting note
            user_note_edit = user_client.post_note_edit(
                invitation=f'{role}/-/{inv_name}',
                signatures=[user],
                note=openreview.api.Note(
                    id=user_note_edit['note']['id'],
                    ddate=openreview.tools.datetime_millis(now),
                    content = {
                        'emergency_reviewing_agreement': { 'value': 'Yes' },
                        'emergency_load': { 'value': 4 },
                        'research_area': { 'value': ['NLP and Code Models', 'Machine Translation'] }
                    }
                )
            )
            
            helpers.await_queue_edit(openreview_client, edit_id=user_note_edit['id'])

            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Custom_Max_Papers", tail=user) == 1
            cmp_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Custom_Max_Papers", groupby='tail', select='weight')}
            assert cmp_edges[user][0] == reg_edges[user][0] ## New custom max papers should just be what was registered with
            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Registered_Load", tail=user) == 0
            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Emergency_Load", tail=user) == 0
            assert pc_client_v2.get_edges_count(invitation=f"{role}/-/Emergency_Area", tail=user) == 0

            aggregate_score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Aggregate_Score", groupby='tail', select='weight')}
            score_edges = {o['id']['tail']: [j['weight'] for j in o['values']] for o in pc_client_v2.get_grouped_edges(invitation=f"{role}/-/Emergency_Score", groupby='tail', select='weight')}
            assert user not in score_edges
            assert all(weight < 10 for weight in aggregate_score_edges[user])

        reviewer_one_delete_edit = reviewer_client.post_note_edit(
            invitation=official_review_invitation,
            signatures=[reviewer_one_anon_id],
            note=openreview.api.Note(
                id=reviewer_one_review_edit['note']['id'],
                content=deepcopy(official_review_content),
                ddate=openreview.tools.datetime_millis(datetime.datetime.now())
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_one_delete_edit['id'])

        reviewer_two_delete_edit = reviewer_two_client.post_note_edit(
            invitation=official_review_invitation,
            signatures=[reviewer_two_anon_id],
            note=openreview.api.Note(
                id=reviewer_two_review_edit['note']['id'],
                content=deepcopy(official_review_content),
                ddate=openreview.tools.datetime_millis(datetime.datetime.now())
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_two_delete_edit['id'])

        reviewer_three_delete_edit = reviewer_three_client.post_note_edit(
            invitation=official_review_invitation,
            signatures=[reviewer_three_anon_id],
            note=openreview.api.Note(
                id=reviewer_three_review_edit['note']['id'],
                content=deepcopy(official_review_content),
                ddate=openreview.tools.datetime_millis(datetime.datetime.now())
            )
        )
        helpers.await_queue_edit(openreview_client, edit_id=reviewer_three_delete_edit['id'])

        openreview_client.remove_members_from_group(
            'aclweb.org/ACL/ARR/2023/August/Submission101/Reviewers',
            ['~Reviewer_ARROne1', '~Reviewer_ARRTwo1', '~Reviewer_ARRThree1']
        )

        assert len(pc_client_v2.get_notes(invitation=official_review_invitation)) == 0

    def test_review_issue_forms(self, client, openreview_client, helpers, test_client):
        now = datetime.datetime.now()
        pc_client=openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2=openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form=pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        invitation_builder = openreview.arr.InvitationBuilder(venue)
        test_client = openreview.api.OpenReviewClient(token=test_client.token)

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        pc_client.post_note(
            openreview.Note(
                content={
                    'review_issue_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'review_issue_exp_date': (due_date).strftime('%Y/%m/%d %H:%M'),
                    'metareview_issue_start_date': (now).strftime('%Y/%m/%d %H:%M'),
                    'metareview_issue_exp_date': (due_date).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Review_Issue_Report')

        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Review_Issue_Report-0-1')

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission3/Official_Review3/-/Review_Issue_Report')

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/-/Meta-Review_Issue_Report')
        
        helpers.await_queue_edit(openreview_client, 'aclweb.org/ACL/ARR/2023/August/-/Meta-Review_Issue_Report-0-1')

        assert openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission4/Meta_Review4/-/Meta-Review_Issue_Report')

        rating_edit = test_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission3/Official_Review3/-/Review_Issue_Report',
            signatures=['aclweb.org/ACL/ARR/2023/August/Submission3/Authors'],
            note=openreview.api.Note(
                content = {
                    "I1_not_specific": {"value": 'The review is not specific enough.'},
                    "I2_reviewer_heuristics": {"value": 'The review exhibits one or more of the reviewer heuristics discussed in the ARR reviewer guidelines: https://aclrollingreview.org/reviewertutorial'},
                    "I3_score_mismatch": {"value": 'The review score(s) do not match the text of the review.'},
                    "I4_unprofessional_tone": {"value": 'The tone of the review does not conform to professional conduct standards.'},
                    "I5_expertise": {"value": 'The review does not evince expertise.'},
                    "I6_type_mismatch": {"value": "The review does not match the type of paper."},
                    "I7_contribution_mismatch": {"value": "The review does not match the type of contribution."},
                    "I8_missing_review": {"value": "The review is missing or is uninformative."},
                    "I9_late_review": {"value": "The review was late."},
                    "I10_unreasonable_requests": {"value": "The reviewer requests experiments that are not needed to demonstrate the stated claim."},
                    "I11_non_response": {"value": "The review does not acknowledge critical evidence in the author response."},
                    "I12_revisions_unacknowledged": {"value": "The review does not acknowledge the revisions"},
                    "I13_other": {"value": "Some other technical violation of the peer review process."},
                    "justification": {"value": "required justification"},
                }
            )
        )

        assert test_client.get_note(rating_edit['note']['id'])

        meta_review_rating_edit = test_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission4/Meta_Review4/-/Meta-Review_Issue_Report',
            signatures=['aclweb.org/ACL/ARR/2023/August/Submission4/Authors'],
            note=openreview.api.Note(
                content = {
                    "MI1_not_specific": {"value": 'The meta-review is not specific enough.'},
                    "MI2_technical_problem": {"value": 'The meta-review has a technical issue'},
                    "MI3_guidelines_violation": {"value": 'The meta-review has a serious procedural violation of AC guidelines.'},
                    "MI4_unprofessional_tone": {"value": 'The tone of the meta-review does not conform to professional conduct standards.'},
                    "MI5_author_response": {"value": 'The meta-review does not acknowledge a key aspect of author response.'},
                    "MI6_review_issue_ignored": {"value": "The meta-review fails to take into account a serious review issue."},
                    "MI7_score_mismatch": {"value": "The meta-review score does not match the text."},
                    "MI8_revisions_unacknowledged": {"value": "The meta-review does not acknowledge the revisions."},
                    "MI9_other": {"value": "Some other technical violation of the meta review process."},
                    "metareview_rating_justification": {"value": "required justification"},
                }
            )
        )

        assert test_client.get_note(meta_review_rating_edit['note']['id'])

    def test_author_response_extension(self, client, openreview_client, helpers, test_client):

        pc_client = openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_client_v2 = openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        request_form = pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        venue = openreview.helpers.get_conference(client, request_form.id, 'openreview.net/Support')
        venue_id = 'aclweb.org/ACL/ARR/2023/August'
        submissions = pc_client_v2.get_all_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc', details='replies')
        now = datetime.datetime.now()
        config_invitation = pc_client.get_invitation(f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration')
        assert 'author_response_extension_start_date' in config_invitation.reply['content']
        assert 'author_response_extension_end_date' in config_invitation.reply['content']
        assert 'author_response_extension_cron' in config_invitation.reply['content']
        assert config_invitation.reply['content']['author_response_extension_cron']['default'] == '0 */12 * * *'

        ## Step 1: Enable author response extension and verify invitation structure/default cron
        pc_client.post_note(
            openreview.Note(
                content={
                    'author_response_extension_start_date': (now - datetime.timedelta(minutes=1)).strftime('%Y/%m/%d %H:%M'),
                    'author_response_extension_end_date': (now + datetime.timedelta(days=14)).strftime('%Y/%m/%d %H:%M')
                },
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                forum=request_form.id,
                readers=[f'{venue_id}/Program_Chairs', 'openreview.net/Support'],
                referent=request_form.id,
                replyto=request_form.id,
                signatures=['~Program_ARRChair1'],
                writers=[],
            )
        )

        helpers.await_queue()
        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=1
        )

        process_inv = openreview_client.get_invitation(f'{venue_id}/-/Author_Response_Extension_Manager')
        assert process_inv.date_processes
        assert process_inv.expdate
        assert process_inv.date_processes[1]['cron'] == '0 */12 * * *'
        assert process_inv.content['author_response_delay_ms']['value'] == 259200000
        assert process_inv.content['reviewer_response_delay_ms']['value'] == 345600000
        assert process_inv.content['review_issue_report_delay_ms']['value'] == 432000000

        ## Step 2: Test < 3 reviews case — process should re-open Official_Comment for papers with < 3 reviews
        ## Pick a submission with < 3 reviews
        few_reviews_submission = submissions[1]
        assert len([
            reply for reply in few_reviews_submission.details['replies']
            if any('Official_Review' in i for i in reply.get('invitations', []))
        ]) < 3

        authors_group = 'aclweb.org/ACL/ARR/2023/August/Submission2/Authors'
        comment_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Official_Comment')
        assert authors_group in comment_inv.invitees
        assert authors_group in comment_inv.readers
        assert authors_group in comment_inv.edit['note']['readers']['param']['enum']
        sig_values = [
            item.get('prefix') if 'prefix' in item else item.get('value', '')
            for item in comment_inv.edit['signatures']['param']['items']
        ]
        assert any(authors_group == sig for sig in sig_values)

        ## Step 3: Close Official_Comment again and verify the extension manager re-opens it
        latest_comment_stage = pc_client.get_references(
            referent=request_form.id,
            invitation=f'openreview.net/Support/-/Request{request_form.number}/Comment_Stage'
        )[0]

        closed_comment_stage_content = dict(latest_comment_stage.content)
        closed_comment_stage_content['participants'] = [
            participant for participant in latest_comment_stage.content['participants']
            if participant != 'Authors'
        ]
        closed_comment_stage_content['commentary_end_date'] = (
            datetime.datetime.strptime(
                latest_comment_stage.content['commentary_end_date'],
                '%Y/%m/%d %H:%M'
            ) + datetime.timedelta(minutes=1)
        ).strftime('%Y/%m/%d %H:%M')

        official_comment_log_count = len(openreview_client.get_process_logs(invitation=f'{venue_id}/-/Official_Comment'))
        pc_client.post_note(
            openreview.Note(
                content=closed_comment_stage_content,
                forum=latest_comment_stage.forum,
                invitation=latest_comment_stage.invitation,
                readers=latest_comment_stage.readers,
                referent=latest_comment_stage.referent,
                replyto=latest_comment_stage.replyto,
                signatures=['~Program_ARRChair1'],
                writers=[]
            )
        )

        helpers.await_queue()
        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Official_Comment',
            count=official_comment_log_count + 1
        )

        comment_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Official_Comment')
        assert authors_group not in comment_inv.invitees
        assert authors_group not in comment_inv.readers
        assert authors_group not in comment_inv.edit['note']['readers']['param']['enum']
        sig_values = [
            item.get('prefix') if 'prefix' in item else item.get('value', '')
            for item in comment_inv.edit['signatures']['param']['items']
        ]
        assert not any(authors_group == sig for sig in sig_values)

        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Author_Response_Extension_Manager',
                content={
                    'review_issue_report_delay_ms': {
                        'value': process_inv.content['review_issue_report_delay_ms']['value'] + 1
                    }
                }
            )
        )

        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=2,
            process_index=0
        )

        comment_inv = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Official_Comment')
        assert authors_group in comment_inv.invitees
        assert authors_group in comment_inv.readers
        assert authors_group in comment_inv.edit['note']['readers']['param']['enum']
        sig_values = [
            item.get('prefix') if 'prefix' in item else item.get('value', '')
            for item in comment_inv.edit['signatures']['param']['items']
        ]
        assert any(authors_group == sig for sig in sig_values)

        ## Step 4: Post 3 reviews on a submission
        target_submission = submissions[0]  # Submission1 — should have 0 reviews
        reviewer_usernames = ['~Reviewer_ARRThree1', '~Reviewer_ARRFour1', '~Reviewer_ARRFive1']
        added_reviewer_usernames = ['~Reviewer_ARRThree1', '~Reviewer_ARRFive1']
        submission_reviewers_group_id = f'{venue_id}/Submission{target_submission.number}/Reviewers'
        openreview_client.add_members_to_group(
            openreview_client.get_group(submission_reviewers_group_id),
            added_reviewer_usernames
        )

        review_edits = []
        for reviewer in reviewer_usernames:
            email = {
                '~Reviewer_ARRThree1': 'reviewer3@aclrollingreview.com',
                '~Reviewer_ARRFour1': 'reviewer4@aclrollingreview.com',
                '~Reviewer_ARRFive1': 'reviewer5@aclrollingreview.com',
            }[reviewer]
            rev_client = openreview.api.OpenReviewClient(username=email, password=helpers.strong_password)
            anon_groups = rev_client.get_groups(
                prefix=f'{venue_id}/Submission{target_submission.number}/Reviewer_',
                signatory=reviewer
            )
            assert len(anon_groups) >= 1
            anon_id = anon_groups[0].id

            rev_edit = rev_client.post_note_edit(
                invitation=f'{venue_id}/Submission{target_submission.number}/-/Official_Review',
                signatures=[anon_id],
                note=openreview.api.Note(
                    content={
                        "confidence": {"value": 5},
                        "paper_summary": {"value": 'some summary'},
                        "summary_of_strengths": {"value": 'some strengths'},
                        "summary_of_weaknesses": {"value": 'some weaknesses'},
                        "comments_suggestions_and_typos": {"value": 'some comments'},
                        "soundness": {"value": 1},
                        "excitement": {"value": 1.5},
                        "overall_assessment": {"value": 1},
                        "ethical_concerns": {"value": "There are no concerns with this submission"},
                        "reproducibility": {"value": 1},
                        "datasets": {"value": 1},
                        "software": {"value": 1},
                        "needs_ethics_review": {'value': 'No'},
                        "Knowledge_of_or_educated_guess_at_author_identity": {"value": "No, I do not have even an educated guess about author identity"},
                        "secondary_reviewer": {"value": [reviewer]},
                        "publication_ethics_policy_compliance": {"value": "I did not use any generative AI tools for this review"}
                    }
                )
            )
            helpers.await_queue_edit(openreview_client, edit_id=rev_edit['id'])
            review_edits.append(rev_edit)

        ## Step 5: Test reviewer_response_delay while author response is still open
        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Author_Response_Extension_Manager',
                content={
                    'reviewer_response_delay_ms': {'value': 0}
                }
            )
        )

        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=3,
            process_index=0
        )

        target_authors = 'aclweb.org/ACL/ARR/2023/August/Submission1/Authors'
        comment_inv_target = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission1/-/Official_Comment')
        assert target_authors in comment_inv_target.invitees
        assert target_authors in comment_inv_target.readers
        target_sig_values = [
            item.get('prefix') if 'prefix' in item else item.get('value', '')
            for item in comment_inv_target.edit['signatures']['param']['items']
        ]
        assert any(target_authors == sig for sig in target_sig_values)
        target_inner_readers = comment_inv_target.edit['note']['readers']['param']['enum']
        assert target_authors in target_inner_readers

        ## Step 6: Restore reviewer_response_delay, then close the author response window only
        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Author_Response_Extension_Manager',
                content={
                    'reviewer_response_delay_ms': {
                        'value': process_inv.content['reviewer_response_delay_ms']['value']
                    }
                }
            )
        )

        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=4,
            process_index=0
        )

        ## Step 7: Test author_response_delay — set to 0 and verify Official_Comment closes for >= 3 reviews paper
        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Author_Response_Extension_Manager',
                content={
                    'author_response_delay_ms': {'value': 0}
                }
            )
        )

        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=5,
            process_index=0
        )

        submissions = pc_client_v2.get_all_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc', details='replies')
        target_submission = submissions[0]  # Refresh target submission
        assert len([r for r in target_submission.details.get('replies', []) if any('Official_Review' in i for i in r.get('invitations', []))]) >= 3

        ## target_submission (>= 3 reviews): Authors should be removed from invitees, outer readers, signatures
        comment_inv_target = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission1/-/Official_Comment')
        assert target_authors not in comment_inv_target.invitees
        assert target_authors not in comment_inv_target.readers
        target_sig_values = [
            item.get('prefix') if 'prefix' in item else item.get('value', '')
            for item in comment_inv_target.edit['signatures']['param']['items']
        ]
        assert not any(target_authors == sig for sig in target_sig_values)
        assert target_authors in comment_inv_target.edit['note']['readers']['param']['enum']

        ## few_reviews_submission (< 3 reviews): Authors should still be present
        few_authors = f'{venue_id}/Submission{few_reviews_submission.number}/Authors'
        comment_inv_few = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission2/-/Official_Comment')
        assert few_authors in comment_inv_few.invitees

        ## Step 8: Test reviewer_response_delay — set to 0 and verify inner readers removal for >= 3 reviews paper
        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Author_Response_Extension_Manager',
                content={
                    'reviewer_response_delay_ms': {'value': 0}
                }
            )
        )

        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=6,
            process_index=0
        )

        comment_inv_target = openreview_client.get_invitation('aclweb.org/ACL/ARR/2023/August/Submission1/-/Official_Comment')
        inner_readers = comment_inv_target.edit['note']['readers']['param']['enum']
        assert target_authors not in inner_readers

        ## Step 9: Test review_issue_report_delay — set to 0 and verify Review_Issue_Report expdate
        openreview_client.post_invitation_edit(
            invitations=f'{venue_id}/-/Edit',
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Author_Response_Extension_Manager',
                content={
                    'review_issue_report_delay_ms': {'value': 0}
                }
            )
        )

        helpers.await_queue_edit(
            openreview_client,
            invitation=f'{venue_id}/-/Author_Response_Extension_Manager',
            count=7,
            process_index=0
        )

        ## With delay=0, Review_Issue_Report expdate should equal the 3rd review's tcdate
        third_review_note = openreview_client.get_note(review_edits[2]['note']['id'])
        third_review_tcdate = third_review_note.tcdate
        rir_inv = openreview_client.get_invitation(
            'aclweb.org/ACL/ARR/2023/August/Submission1/Official_Review1/-/Review_Issue_Report'
        )
        assert rir_inv.expdate == third_review_tcdate
        rir_inv = openreview_client.get_invitation(
            'aclweb.org/ACL/ARR/2023/August/Submission1/Official_Review2/-/Review_Issue_Report'
        )
        assert rir_inv.expdate == third_review_tcdate
        rir_inv = openreview_client.get_invitation(
            'aclweb.org/ACL/ARR/2023/August/Submission1/Official_Review3/-/Review_Issue_Report'
        )
        assert rir_inv.expdate == third_review_tcdate

        ## Cleanup: remove test-only reviews and temporary reviewer memberships
        cleanup_ddate = openreview.tools.datetime_millis(datetime.datetime.now())
        for review_edit in review_edits:
            delete_edit = openreview_client.post_note_edit(
                invitation=f'{venue_id}/-/Edit',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                note=openreview.api.Note(
                    id=review_edit['note']['id'],
                    ddate=cleanup_ddate
                )
            )

        openreview_client.remove_members_from_group(
            submission_reviewers_group_id,
            added_reviewer_usernames
        )


    def test_reviewer_management_forms(self, client, openreview_client, helpers, test_client):
        """Test all new reviewer management forms: delay notifications, emergency declarations, and performance ratings"""
        
        # Setup clients
        pc_client = openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        venue_id = 'aclweb.org/ACL/ARR/2023/August'
        
        # Get submissions for testing
        submissions = openreview_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        submission = submissions[1]  # Use second submission for testing

        reviewer_group = openreview_client.get_group(f'{venue_id}/Submission{submission.number}/Reviewers')
        reviewer = reviewer_group.members[0]
        anon_rev_groups = openreview_client.get_groups(
            prefix=f'aclweb.org/ACL/ARR/2023/August/Submission{submission.number}/Reviewer_',
            signatory=reviewer
        )
        anon_reviewer_group = anon_rev_groups[0].id
        
        # Get existing reviewers and area chairs
        reviewer_client = openreview.api.OpenReviewClient(username='openreview.net', password=helpers.strong_password)
        reviewer_client.impersonate(reviewer)
        
        # Get venue configuration
        request_form = pc_client.get_notes(invitation='openreview.net/Support/-/Request_Form')[1]
        
        # Configure dates
        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)
        
        # Enable all new forms via ARR Configuration
        pc_client.post_note(
            openreview.Note(
                content={
                    'delay_notification_start_date': now.strftime('%Y/%m/%d %H:%M'),
                    'delay_notification_exp_date': due_date.strftime('%Y/%m/%d %H:%M'),
                    'emergency_declaration_start_date': now.strftime('%Y/%m/%d %H:%M'),
                    'emergency_declaration_exp_date': due_date.strftime('%Y/%m/%d %H:%M'),
                    'great_or_irresponsible_reviewer_start_date': now.strftime('%Y/%m/%d %H:%M'),
                    'great_or_irresponsible_reviewer_exp_date': due_date.strftime('%Y/%m/%d %H:%M'),
                    'great_or_irresponsible_AC_start_date': now.strftime('%Y/%m/%d %H:%M'),
                    'great_or_irresponsible_AC_exp_date': due_date.strftime('%Y/%m/%d %H:%M')
                },
                forum=request_form.id,
                referent=request_form.id,
                invitation=f'openreview.net/Support/-/Request{request_form.number}/ARR_Configuration',
                readers=['aclweb.org/ACL/ARR/2023/August/Program_Chairs', 'openreview.net/Support'],
                signatures=['~Program_ARRChair1'],
                writers=[]
            )
        )
        
        helpers.await_queue()
        
        # Test 1: Delay Notification Form (Reviewer submitting delay notification)
        assert openreview_client.get_invitation(f'{venue_id}/-/Delay_Notification')
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Delay_Notification')
        
        # Reviewer submits delay notification for their review
        delay_edit = reviewer_client.post_note_edit(
            invitation=f'{venue_id}/Submission{submission.number}/-/Delay_Notification',
            signatures=[anon_reviewer_group],
            note=openreview.api.Note(
                content={
                    'notification': {'value': 'My review will be submitted on December 25, 2023 at 11:59 PM EST. I have a family emergency that requires immediate attention.'}
                }
            )
        )
        
        assert reviewer_client.get_note(delay_edit['note']['id'])
        delay_note = openreview_client.get_note(delay_edit['note']['id'])
        assert delay_note.content['notification']['value']
        assert 'December 25' in delay_note.content['notification']['value']
        
        # Test 2: Emergency Declaration Form (Reviewer declaring emergency)
        assert openreview_client.get_invitation(f'{venue_id}/-/Emergency_Declaration')
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Emergency_Declaration')
        
        emergency_edit = reviewer_client.post_note_edit(
            invitation=f'{venue_id}/Submission{submission.number}/-/Emergency_Declaration',
            signatures=[anon_reviewer_group],
            note=openreview.api.Note(
                content={
                    'declaration': {'value': 'Medical'},
                    'emergency_replacement': {'value': ['~Reviewer_ARRSix1']},
                    'explanation': {'value': 'I have been hospitalized and will be unable to complete my review for at least 2 weeks.'}
                }
            )
        )
        
        assert reviewer_client.get_note(emergency_edit['note']['id'])
        emergency_note = openreview_client.get_note(emergency_edit['note']['id'])
        assert emergency_note.content['declaration']['value'] == 'Medical'
        assert 'hospitalized' in emergency_note.content['explanation']['value']
        
        # Test 3: Great or Irresponsible Reviewer Report (AC evaluating reviewer)
        assert openreview_client.get_invitation(f'{venue_id}/-/Great_or_Irresponsible_Reviewer_Report')
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Great_or_Irresponsible_Reviewer_Report')

        ac_client = openreview.api.OpenReviewClient(username='ac2@aclrollingreview.com', password=helpers.strong_password)
        sac_client = openreview.api.OpenReviewClient(username='sac2@aclrollingreview.com', password=helpers.strong_password)
        ac_group = openreview_client.get_group(f'{venue_id}/Submission3/Area_Chairs')
        ac = ac_group.members[0]
        anon_ac_groups = openreview_client.get_groups(
            prefix=f'aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chair_',
            signatory=ac
        )
        anon_ac_group = anon_ac_groups[0].id
        sac_group = openreview_client.get_group(f'{venue_id}/Submission3/Senior_Area_Chairs')
        
        # AC rates reviewer as great
        great_reviewer_edit = ac_client.post_note_edit(
            invitation=f'{venue_id}/Submission3/Official_Review3/-/Great_or_Irresponsible_Reviewer_Report',
            signatures=[anon_ac_group],
            note=openreview.api.Note(
                content={
                    'rating': {'value': '0: This review merits a \'great reviewer\' award'},
                    'justification': {'value': 'Exceptionally thorough review with constructive feedback and deep engagement with the paper.'}
                }
            )
        )
        
        assert ac_client.get_note(great_reviewer_edit['note']['id'])
        great_reviewer_note = openreview_client.get_note(great_reviewer_edit['note']['id'])
        assert '0:' in great_reviewer_note.content['rating']['value']
        assert 'thorough' in great_reviewer_note.content['justification']['value']
        
        # SAC also evaluates a reviewer as irresponsible
        poor_reviewer_edit = sac_client.post_note_edit(
            invitation=f'{venue_id}/Submission3/Official_Review3/-/Great_or_Irresponsible_Reviewer_Report',
            signatures=[sac_group.id],
            note=openreview.api.Note(
                content={
                    'rating': {'value': '1: This review is unacceptable in quality'},
                    'justification': {'value': 'Review was only two sentences and showed no understanding of the paper.'}
                }
            )
        )
        
        assert sac_client.get_note(poor_reviewer_edit['note']['id'])
        poor_reviewer_note = openreview_client.get_note(poor_reviewer_edit['note']['id'])
        assert '1:' in poor_reviewer_note.content['rating']['value']
        
        # Test 4: Great or Irresponsible AC Report (SAC evaluating AC)
        # Add SAC to Submission 4
        sac_group = openreview_client.get_group(f'{venue_id}/Submission4/Senior_Area_Chairs')
        openreview_client.add_members_to_group(
            f'{venue_id}/Submission4/Senior_Area_Chairs',
            ['~SAC_ARRTwo1']
        )
        
        assert openreview_client.get_invitation(f'{venue_id}/-/Great_or_Irresponsible_AC_Report')
        helpers.await_queue_edit(openreview_client, invitation=f'{venue_id}/-/Great_or_Irresponsible_AC_Report')
        
        great_ac_edit = sac_client.post_note_edit(
            invitation=f'{venue_id}/Submission4/Meta_Review4/-/Great_or_Irresponsible_AC_Report',
            signatures=[sac_group.id],
            note=openreview.api.Note(
                content={
                    'rating': {'value': '0: This meta-review merits a \'great area chair\' award'},
                    'justification': {'value': 'AC went above and beyond in managing the review process and providing synthesis.'}
                }
            )
        )
        
        assert sac_client.get_note(great_ac_edit['note']['id'])
        great_ac_note = openreview_client.get_note(great_ac_edit['note']['id'])
        assert '0:' in great_ac_note.content['rating']['value']
        assert 'above and beyond' in great_ac_note.content['justification']['value']
    
    def test_email_options(self, client, openreview_client, helpers, test_client, request_page, selenium):
        venue_id = 'aclweb.org/ACL/ARR/2023/August'
        pc_client = openreview.api.OpenReviewClient(username='pc@aclrollingreview.org', password=helpers.strong_password)
        pc_console_client = openreview.Client(username='pc@aclrollingreview.org', password=helpers.strong_password)
        submissions = pc_client.get_notes(invitation=f'{venue_id}/-/Submission', sort='number:asc')
        submissions_by_number = {s.number : s for s in submissions}
        submissions_by_id = {s.id : s for s in submissions}
        now = datetime.datetime.now()
        now_millis = openreview.tools.datetime_millis(now)

        def assert_submission_query(console_group_id, console_client, query_text, expected_numbers):
            request_page(
                selenium,
                f'http://localhost:3030/group?id={console_group_id}#submission-status',
                console_client,
                wait_for_element='header'
            )
            selenium.find_element(By.LINK_TEXT, 'Submission Status').click()
            paper_status = WebDriverWait(selenium, 10).until(
                lambda driver: driver.find_element(By.ID, 'submission-status')
            )
            search_input = paper_status.find_element(By.CLASS_NAME, 'search-input')
            search_input.clear()
            search_input.send_keys(query_text)
            search_input.send_keys(Keys.ENTER)

            def get_displayed_paper_numbers(driver):
                note_numbers = driver.find_element(By.ID, 'submission-status').find_elements(By.CLASS_NAME, 'note-number')
                return [int(note_number.text) for note_number in note_numbers]

            assert WebDriverWait(selenium, 20).until(
                lambda driver: get_displayed_paper_numbers(driver) == expected_numbers
            )

        sac_console_client = openreview.Client(
            username='sac2@aclrollingreview.com',
            password=helpers.strong_password
        )

        ## Build missing data
        # Reviewer who is available and responded to emergency form
        helpers.create_user('reviewer7@aclrollingreview.com', 'Reviewer', 'ARRSeven')
        helpers.create_user('reviewer8@aclrollingreview.com', 'Reviewer', 'ARREight')
        openreview_client.add_members_to_group('aclweb.org/ACL/ARR/2023/August/Reviewers', ['~Reviewer_ARRSeven1', '~Reviewer_ARREight1'])
        rev_client = openreview.api.OpenReviewClient(username = 'reviewer7@aclrollingreview.com', password=helpers.strong_password)
        rev_two_client = openreview.api.OpenReviewClient(username = 'reviewer2@aclrollingreview.com', password=helpers.strong_password)
        rev_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Max_Load_And_Unavailability_Request',
            signatures=['~Reviewer_ARRSeven1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' },
                    'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' }
                }
            )
        )
        rev_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Reviewer_Agreement',
            signatures=['~Reviewer_ARRSeven1'],
            note=openreview.api.Note(
                content = {
                    'emergency_reviewing_agreement': { 'value': 'Yes' },
                    'emergency_load': { 'value': 4 },
                    'research_area': { 'value': ['NLP and Code Models', 'Machine Translation'] }
                }
            )
        )
        rev_client = openreview.api.OpenReviewClient(username = 'reviewer8@aclrollingreview.com', password=helpers.strong_password)
        rev_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Max_Load_And_Unavailability_Request',
            signatures=['~Reviewer_ARREight1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' },
                    'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' }
                }
            )
        )

        # Update reviewer two's fields to cover more cases
        load_note = rev_two_client.get_all_notes(invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Max_Load_And_Unavailability_Request')[0]
        openreview_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/-/Edit',
            readers=['aclweb.org/ACL/ARR/2023/August'],
            writers=['aclweb.org/ACL/ARR/2023/August'],
            signatures=['aclweb.org/ACL/ARR/2023/August'],
            note=openreview.api.Note(
                id=load_note.id,
                ddate=now_millis,
            )
        )
        rev_two_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Max_Load_And_Unavailability_Request',
            signatures=['~Reviewer_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' },
                    'meta_data_donation': { 'value': 'Yes, I consent to donating anonymous metadata of my review for research.' }
                }
            )
        )
        rev_two_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Reviewers/-/Emergency_Reviewer_Agreement',
            signatures=['~Reviewer_ARRTwo1'],
            note=openreview.api.Note(
                content = {
                    'emergency_reviewing_agreement': { 'value': 'Yes' },
                    'emergency_load': { 'value': 4 },
                    'research_area': { 'value': ['NLP and Code Models', 'Machine Translation'] }
                }
            )
        )
        
    
        ## Build missing data
        # AC that has been assigned 2 papers and responded to 1 (checklist) - paper 4 and 5
        helpers.create_user('ac4@aclrollingreview.com', 'AC', 'ARRFour')
        helpers.create_user('ac5@aclrollingreview.com', 'AC', 'ARRFive')
        helpers.create_user('ac6@aclrollingreview.com', 'AC', 'ARRSix')
        openreview_client.add_members_to_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs', [
            '~AC_ARRFour1',
            '~AC_ARRFive1',
            '~AC_ARRSix1'
        ])
        ac_client = openreview.api.OpenReviewClient(username = 'ac4@aclrollingreview.com', password=helpers.strong_password)
        edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment',
            head = submissions[4].id,
            tail = '~AC_ARRFour1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Submission5/Senior_Area_Chairs'],
            weight = 1
        ))
        helpers.await_queue_edit(openreview_client, edit_id=edge.id)

        edge = openreview_client.post_edge(openreview.api.Edge(
            invitation = 'aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment',
            head = submissions[5].id,
            tail = '~AC_ARRFour1',
            signatures = ['aclweb.org/ACL/ARR/2023/August/Submission6/Senior_Area_Chairs'],
            weight = 1
        ))
        helpers.await_queue_edit(openreview_client, edit_id=edge.id)

        ac_sig = openreview_client.get_groups(
            prefix=f'aclweb.org/ACL/ARR/2023/August/Submission6/Area_Chair_',
            signatory='~AC_ARRFour1'
        )[0]
        chk_edit = ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Submission6/-/Action_Editor_Checklist',
            signatures=[ac_sig.id],
            note=openreview.api.Note(
                content = {
                    "appropriateness" : { "value" : "Yes" },
                    "appropriateness_justification" : { "value" : "N/A - this paper makes a contribution to computational processing of natural language." },
                    "formatting" : { "value" : "Yes" },
                    "formatting_justification" : { "value" : "N/A - this paper is properly formatted." },
                    "length" : { "value" : "Yes" },
                    "length_justification" : { "value" : "N/A - this paper is within the page limits." },
                    "anonymity" : { "value" : "Yes" },
                    "anonymity_justification" : { "value" : "N/A - this paper is properly anonymized." },
                    "responsible_checklist" : { "value" : "Yes" },
                    "potential_violation_justification" : { "value" : "N/A - no potential responsible checklist violation was identified." },
                    "limitations" : { "value" : "Yes" },
                    "limitations_justification" : { "value" : "N/A - this paper has the 'Limitations' section." },
                    "overall_level" : { "value" : "Yes" },
                    "overall_level_justification" : { "value" : "N/A - this seems like a good-faith submission worthy of full review." },
                    "number_of_assignments" : { "value" : "Yes" },
                    "diversity" : { "value" : "Yes" },
                    "need_ethics_review" : { "value" : "No" },
                    "ethics_review_justification" : { "value" : "There is an issue" }
                }
            )
        )

        # AC with load no assignment and responded emergency
        ac_client = openreview.api.OpenReviewClient(username = 'ac5@aclrollingreview.com', password=helpers.strong_password)
        ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Max_Load_And_Unavailability_Request',
            signatures=['~AC_ARRFive1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' }
                }
            )
        )
        # AC with load no assignment no emergency
        ac_client = openreview.api.OpenReviewClient(username = 'ac6@aclrollingreview.com', password=helpers.strong_password)
        ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Max_Load_And_Unavailability_Request',
            signatures=['~AC_ARRSix1'],
            note=openreview.api.Note(
                content = {
                    'maximum_load_this_cycle': { 'value': 6 },
                    'maximum_load_this_cycle_for_resubmissions': { 'value': 'Yes' }
                }
            )
        )
        ac_client.post_note_edit(
            invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Emergency_Metareviewer_Agreement',
            signatures=['~AC_ARRSix1'],
            note=openreview.api.Note(
                content = {
                    'emergency_reviewing_agreement': { 'value': 'Yes' },
                    'emergency_load': { 'value': 4 },
                    'research_area': { 'value': ['NLP and Code Models'] }
                }
            )
        )

        # Additional submission-status query data
        ac_one_client = openreview.api.OpenReviewClient(username='ac1@aclrollingreview.com', password=helpers.strong_password)
        ac_one_sig = ac_one_client.get_groups(
            prefix=f'{venue_id}/Submission2/Area_Chair_',
            signatory='~AC_ARROne1'
        )[0].id
        ac_delay_edit = ac_one_client.post_note_edit(
            invitation=f'{venue_id}/Submission2/-/Delay_Notification',
            signatures=[ac_one_sig],
            note=openreview.api.Note(
                content={
                    'notification': {'value': 'My meta-review will be submitted tomorrow due to an unexpected emergency.'}
                }
            )
        )
        assert ac_one_client.get_note(ac_delay_edit['note']['id'])
        ac_emergency_edit = ac_one_client.post_note_edit(
            invitation=f'{venue_id}/Submission2/-/Emergency_Declaration',
            signatures=[ac_one_sig],
            note=openreview.api.Note(
                content={
                    'declaration': {'value': 'Medical'},
                    'emergency_replacement': {'value': ['~AC_ARRSix1']},
                    'explanation': {'value': 'I have a medical emergency and need to step back from this assignment.'}
                }
            )
        )
        assert ac_one_client.get_note(ac_emergency_edit['note']['id'])

        reviewer_one_client = openreview.api.OpenReviewClient(username='reviewer1@aclrollingreview.com', password=helpers.strong_password)
        reviewer_one_sig = reviewer_one_client.get_groups(
            prefix=f'{venue_id}/Submission3/Reviewer_',
            signatory='~Reviewer_ARROne1'
        )[0].id
        reviewer_delay_edit = reviewer_one_client.post_note_edit(
            invitation=f'{venue_id}/Submission3/-/Delay_Notification',
            signatures=[reviewer_one_sig],
            note=openreview.api.Note(
                content={
                    'notification': {'value': 'My review is complete, but I am also notifying the chairs about a delay.'}
                }
            )
        )
        assert reviewer_one_client.get_note(reviewer_delay_edit['note']['id'])

        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=1 AND reviewerEmergencyDeclarationCount=0 AND reviewerDelayNotificationCount=0 AND assignedReviewersMinusEmergencyDeclarationsCount=1 AND completedReviewsPlusDelayNotificationsCount=0',
            [1]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND reviewerEmergencyDeclarationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND areaChairEmergencyDeclarationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND reviewerDelayNotificationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND areaChairDelayNotificationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND assignedReviewersMinusEmergencyDeclarationsCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND completedReviewsPlusDelayNotificationsCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=2 AND reviewerEmergencyDeclarationCount=1 AND areaChairEmergencyDeclarationCount=1 AND reviewerDelayNotificationCount=1 AND areaChairDelayNotificationCount=1 AND assignedReviewersMinusEmergencyDeclarationsCount=1 AND completedReviewsPlusDelayNotificationsCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Program_Chairs',
            pc_console_client,
            '+number=3 AND reviewerEmergencyDeclarationCount=0 AND areaChairEmergencyDeclarationCount=0 AND reviewerDelayNotificationCount=1 AND areaChairDelayNotificationCount=0 AND assignedReviewersMinusEmergencyDeclarationsCount=1 AND completedReviewsPlusDelayNotificationsCount=2',
            [3]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND reviewerEmergencyDeclarationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND areaChairEmergencyDeclarationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND reviewerDelayNotificationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND areaChairDelayNotificationCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND assignedReviewersMinusEmergencyDeclarationsCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND completedReviewsPlusDelayNotificationsCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=2 AND reviewerEmergencyDeclarationCount=1 AND areaChairEmergencyDeclarationCount=1 AND reviewerDelayNotificationCount=1 AND areaChairDelayNotificationCount=1 AND assignedReviewersMinusEmergencyDeclarationsCount=1 AND completedReviewsPlusDelayNotificationsCount=1',
            [2]
        )
        assert_submission_query(
            f'{venue_id}/Senior_Area_Chairs',
            sac_console_client,
            '+number=3 AND reviewerEmergencyDeclarationCount=0 AND areaChairEmergencyDeclarationCount=0 AND reviewerDelayNotificationCount=1 AND areaChairDelayNotificationCount=0 AND assignedReviewersMinusEmergencyDeclarationsCount=1 AND completedReviewsPlusDelayNotificationsCount=2',
            [3]
        )

        def send_email(email_option, role):
            role_tab_id_format = role.replace('_', '-')
            role_message_id_format = role.replace('_', '')
            request_page(selenium, f"http://localhost:3030/group?id=aclweb.org/ACL/ARR/2023/August/Program_Chairs#{role_tab_id_format}-status", pc_client, wait_for_element='header')
            status_table = selenium.find_element(By.ID, f'{role_tab_id_format}-status')
            reviewer_msg_div = status_table.find_element(By.CLASS_NAME, 'ac-status-menu').find_element(By.ID, f'message-{role_message_id_format}s')
            modal_content = reviewer_msg_div.find_element(By.CLASS_NAME, 'modal-dialog').find_element(By.CLASS_NAME, 'modal-content')
            modal_body = modal_content.find_element(By.CLASS_NAME, 'modal-body')
            modal_form = modal_body.find_element(By.CLASS_NAME, 'form-group')
            message_button = status_table.find_element(By.CLASS_NAME, 'message-button')
            message_button.click()
            message_dropdown = message_button.find_element(By.CLASS_NAME, 'message-button-dropdown')
            message_menu = message_dropdown.find_element(By.CLASS_NAME, 'dropdown-select__menu-list')

            custom_funcs = message_menu.find_elements(By.XPATH, '*')

            opts = [e for e in custom_funcs if e.text == email_option][0].click()
            reviewer_msg_div = WebDriverWait(selenium, 10).until(
                lambda driver: driver.find_element(By.ID, f'{role_tab_id_format}-status')
                                .find_element(By.CLASS_NAME, 'ac-status-menu')
                                .find_element(By.ID, f'message-{role_message_id_format}s')
            )
            modal_content = reviewer_msg_div.find_element(By.CLASS_NAME, 'modal-dialog').find_element(By.CLASS_NAME, 'modal-content')
            modal_body = modal_content.find_element(By.CLASS_NAME, 'modal-body')
            modal_form = modal_body.find_element(By.CLASS_NAME, 'form-group')
            
            # Wait for textarea to be interactable and handle the error
            email_body = WebDriverWait(selenium, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, 'textarea.form-control.message-body[name="message"]'))
            )
            
            # Scroll into view and focus the element
            selenium.execute_script("arguments[0].scrollIntoView(true);", email_body)
            selenium.execute_script("arguments[0].focus();", email_body)
            time.sleep(1)  # Brief pause to ensure element is ready
            
            modal_footer = modal_content.find_element(By.CLASS_NAME, 'modal-footer')
            
            # Send keys to the textarea
            email_body.send_keys(email_option)  
            
            next_buttons = modal_footer.find_element(By.CLASS_NAME, 'btn-primary')
            next_buttons.click()
            next_buttons.click()

            time.sleep(0.5)     

        def users_with_message(email_option, members):
            profile_ids = set()
            email_map = { email : profile.id
                for profile in openreview.tools.get_profiles(
                    openreview_client,
                    members
                )
                for email in profile.content['emails']
            }
            for email, id in email_map.items():
                if any(message['content']['text'].startswith(email_option) for message in openreview_client.get_messages(to=email)):
                    profile_ids.add(id)
            return profile_ids

        reviewer_email_options = [
            'Available Reviewers with No Assignments',
            'Available Reviewers with No Assignments and No Emergency Reviewing Response'
        ]

        reviewers = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Reviewers').members
    
        send_email('Reviewers with assignments', 'reviewer')
        assert users_with_message('Reviewers with assignments', reviewers) == {
            '~Reviewer_ARRTwo1',
            '~Reviewer_ARROne1'
        }

        send_email('Reviewers with at least one incomplete checklist', 'reviewer')
        assert users_with_message('Reviewers with at least one incomplete checklist', reviewers) == {
            '~Reviewer_ARROne1',
            '~Reviewer_ARRTwo1',
            '~Reviewer_ARRFour1'
        }

        send_email('Reviewers with assignments who have submitted 0 reviews', 'reviewer')
        assert users_with_message('Reviewers with assignments who have submitted 0 reviews', reviewers) == {
            '~Reviewer_ARRTwo1'
        }

        send_email('Available reviewers with less than max cap assignments', 'reviewer')
        assert users_with_message('Available reviewers with less than max cap assignments', reviewers) == {
            '~Reviewer_ARRTwo1',
            '~Reviewer_ARROne1'
        }

        send_email('Available reviewers with less than max cap assignments and signed up for emergencies', 'reviewer')
        assert users_with_message('Available reviewers with less than max cap assignments and signed up for emergencies', reviewers) == {
            '~Reviewer_ARRTwo1'
        }

        send_email('Unavailable reviewers (are not in the cycle and without assignments)', 'reviewer')
        assert users_with_message('Unavailable reviewers (are not in the cycle and without assignments)', reviewers) == {
            '~Reviewer_ARRNA1',
            '~Reviewer_ARRSix1',
            '~Reviewer_ARRThree1'
        }

        ac_email_options = [
            'ACs with assigned checklists, none completed',
            'ACs with assigned checklists, not all completed',
        ]

        area_chairs = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members

        ## Test 'Available ACs with No Assignments and No Emergency Metareviewing Response'
        send_email('Available ACs with No Assignments and No Emergency Metareviewing Response', 'area_chair')
        assert users_with_message('Available ACs with No Assignments and No Emergency Metareviewing Response', area_chairs) == {'~AC_ARRFive1'}

        ## Test 'Available Area Chairs with No Assignments'
        send_email('Available ACs with No Assignments', 'area_chair')
        assert users_with_message('Available ACs with No Assignments', area_chairs) == {'~AC_ARRFive1', '~AC_ARRSix1'}

        ## Test 'ACs with any submitted meta-review'
        send_email('ACs with any submitted meta-review', 'area_chair')
        assert users_with_message('ACs with any submitted meta-review', area_chairs) == {'~AC_ARROne1'}

        ## Test 'ACs with assigned checklists, not all completed'
        send_email('ACs with assigned checklists, not all completed', 'area_chair')
        emailed_users = users_with_message('ACs with assigned checklists, not all completed', area_chairs)

        assignment_edges = {
            group['id']['tail']: [edge['head'] for edge in group['values']] for group in openreview_client.get_grouped_edges(
                invitation='aclweb.org/ACL/ARR/2023/August/Area_Chairs/-/Assignment',
                groupby='tail',
                select='head'
            )
        }

        acs_with_missing_checklists = set()
        # Check note data directly
        for ac in area_chairs:
            try:
                assigned_ids = assignment_edges[ac]
            except KeyError:
                continue
            missing_checklists = False

            for sub_id in assigned_ids:
                paper_number = submissions_by_id[sub_id].number
                anon_groups = openreview_client.get_groups(
                    prefix=f'aclweb.org/ACL/ARR/2023/August/Submission{paper_number}/Area_Chair_',
                    signatory=ac
                )
                assert len(anon_groups) == 1
                anon_sig = anon_groups[0]
                checklists = openreview_client.get_all_notes(
                    invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{paper_number}/-/Action_Editor_Checklist",
                    signature=anon_sig.id
                )
                if len(checklists) <= 0:
                    missing_checklists = True
            
            if missing_checklists:
                acs_with_missing_checklists.add(ac)

        assert emailed_users == acs_with_missing_checklists
        assert emailed_users == {'~AC_ARROne1', '~AC_ARRFour1', '~AC_ARRTwo1'}

        ## Test 'ACs with assigned checklists, none completed'
        send_email('ACs with assigned checklists, none completed', 'area_chair')
        emailed_users = users_with_message('ACs with assigned checklists, none completed', area_chairs)

        acs_with_zero_submitted_checklists = set()
        for ac in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Area_Chairs').members:
            try:
                assigned_ids = assignment_edges[ac]
            except KeyError:
                continue
            zero_submitted_checklists = True

            for sub_id in assigned_ids:
                paper_number = submissions_by_id[sub_id].number
                anon_groups = openreview_client.get_groups(
                    prefix=f'aclweb.org/ACL/ARR/2023/August/Submission{paper_number}/Area_Chair_',
                    signatory=ac
                )
                assert len(anon_groups) == 1
                anon_sig = anon_groups[0]
                checklists = openreview_client.get_all_notes(
                    invitation=f"aclweb.org/ACL/ARR/2023/August/Submission{paper_number}/-/Action_Editor_Checklist",
                    signature=anon_sig.id
                )
                if len(checklists) > 0:
                    zero_submitted_checklists = False
            
            if zero_submitted_checklists:
                acs_with_zero_submitted_checklists.add(ac)
        print(acs_with_zero_submitted_checklists)

        assert emailed_users == {'~AC_ARRTwo1'}
        assert emailed_users == acs_with_zero_submitted_checklists


    def test_commitment_venue(self, client, test_client, openreview_client, helpers):

        now = datetime.datetime.now()
        due_date = now + datetime.timedelta(days=3)

        # Post the request form note
        helpers.create_user('pc@c3nlp.org', 'Program', 'NLPChair')
        pc_client = openreview.Client(username='pc@c3nlp.org', password=helpers.strong_password)

        request_form_note = pc_client.post_note(openreview.Note(
            invitation='openreview.net/Support/-/Request_Form',
            signatures=['~Program_NLPChair1'],
            readers=[
                'openreview.net/Support',
                '~Program_NLPChair1'
            ],
            writers=[],
            content={
                'title': '60th Annual Meeting of the Association for Computational Linguistics',
                'Official Venue Name': '60th Annual Meeting of the Association for Computational Linguistics',
                'Abbreviated Venue Name': 'ACL 2024',
                'Official Website URL': 'https://2024.aclweb.org',
                'program_chair_emails': ['pc@c3nlp.org'],
                'contact_email': 'pc@c3nlp.org',
                'publication_chairs':'No, our venue does not have Publication Chairs',
                'Area Chairs (Metareviewers)': 'Yes, our venue has Area Chairs',
                'senior_area_chairs': 'Yes, our venue has Senior Area Chairs',
                'ethics_chairs_and_reviewers': 'No, our venue does not have Ethics Chairs and Reviewers',
                'Venue Start Date': '2024/07/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'Author and Reviewer Anonymity': 'Double-blind',
                'reviewer_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'area_chair_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'senior_area_chair_identity': ['Program Chairs', 'Assigned Senior Area Chair', 'Assigned Area Chair', 'Assigned Reviewers'],
                'Open Reviewing Policy': 'Submissions and reviews should both be private.',
                'submission_readers': 'Program chairs and paper authors only',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'api_version': '2',
                'submission_license': ['CC BY 4.0'],
                'commitments_venue': 'Yes',
                'venue_organizer_agreement': [
                    'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.',
                    'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.',
                    'When assembling our group of reviewers and meta-reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)',
                    'We acknowledge that, if our venue\'s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.',
                    'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.',
                    'We will treat the OpenReview staff with kindness and consideration.'
                ]
            }))

        helpers.await_queue()

        # Post a deploy note
        client.post_note(openreview.Note(
            content={'venue_id': 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment'},
            forum=request_form_note.forum,
            invitation='openreview.net/Support/-/Request{}/Deploy'.format(request_form_note.number),
            readers=['openreview.net/Support'],
            referent=request_form_note.forum,
            replyto=request_form_note.forum,
            signatures=['openreview.net/Support'],
            writers=['openreview.net/Support']
        ))

        helpers.await_queue()

        assert openreview_client.get_group('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment')
        assert openreview_client.get_group('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Senior_Area_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Area_Chairs')
        assert openreview_client.get_group('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Reviewers')
        assert openreview_client.get_group('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Authors')

        submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/-/Submission')
        assert submission_invitation
        assert submission_invitation.duedate
        assert submission_invitation.signatures == ['~Super_User1']
        assert 'paper_link' in submission_invitation.edit['note']['content']
        assert submission_invitation.preprocess

        assert openreview_client.get_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Reviewers/-/Expertise_Selection')
        assert openreview_client.get_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Area_Chairs/-/Expertise_Selection')
        assert openreview_client.get_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Senior_Area_Chairs/-/Expertise_Selection')

        pc_client.post_note(openreview.Note(
            invitation=f'openreview.net/Support/-/Request{request_form_note.number}/Revision',
            forum=request_form_note.id,
            readers=['aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Program_Chairs', 'openreview.net/Support'],
            referent=request_form_note.id,
            replyto=request_form_note.id,
            signatures=['~Program_NLPChair1'],
            writers=[],
            content={
                'title': '60th Annual Meeting of the Association for Computational Linguistics',
                'Official Venue Name': '60th Annual Meeting of the Association for Computational Linguistics',
                'Abbreviated Venue Name': 'ACL 2024',
                'Official Website URL': 'https://2024.aclweb.org',
                'program_chair_emails': ['pc@c3nlp.org'],
                'contact_email': 'pc@c3nlp.org',
                'publication_chairs':'No, our venue does not have Publication Chairs',
                'Venue Start Date': '2024/07/01',
                'Submission Deadline': due_date.strftime('%Y/%m/%d'),
                'Location': 'Virtual',
                'submission_reviewer_assignment': 'Automatic',
                'How did you hear about us?': 'ML conferences',
                'Expected Submissions': '100',
                'use_recruitment_template': 'Yes',
                'Additional Submission Options': {
                    "paper_link": {
                        'value': {
                        'param': {
                            'type': 'string',
                            'regex': 'https:\/\/openreview\.net\/forum\?id=.*',
                            'mismatchError': 'must be a valid link to an OpenReview submission: https://openreview.net/forum?id=...'
                        }
                    },
                        'description': 'This is a different description.',
                        'order': 7
                    },
                    "supplementary_material": {
                        "value": {
                            "param": {
                                "type": "file",
                                "extensions": [
                                    "zip",
                                    "pdf",
                                    "tgz",
                                    "gz"
                                ],
                                "maxSize": 100,
                                "optional": True,
                                "deletable": True
                            }
                        },
                        "description": "All supplementary material must be self-contained and zipped into a single file. Note that supplementary material will be visible to reviewers and the public throughout and after the review period, and ensure all material is anonymized. The maximum file size is 100MB.",
                        "order": 8
                    }
                },
                'remove_submission_options': ['TL;DR', 'pdf']
            }
        ))
        helpers.await_queue()

        submission_invitation = openreview_client.get_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/-/Submission')
        assert submission_invitation
        assert submission_invitation.signatures == ['~Super_User1']
        assert 'supplementary_material' in submission_invitation.edit['note']['content']
        assert 'TLDR' not in submission_invitation.edit['note']['content']
        assert 'paper_link' in submission_invitation.edit['note']['content']
        assert submission_invitation.edit['note']['content']['paper_link']['description'] == 'This is a different description.'
        assert submission_invitation.preprocess

        ## post ARR august submissions
        august_submissions = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission')

        test_client = openreview.api.OpenReviewClient(token=test_client.token)
        for submission in august_submissions:
            openreview_client.post_note_edit(invitation='aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/-/Submission',
                    signatures=['~SomeFirstName_User1'],
                    note=openreview.api.Note(
                    content = {
                        'title': { 'value': submission.content['title']['value'] },
                        'abstract': { 'value': submission.content['abstract']['value'] },
                        'authorids': { 'value': submission.content['authorids']['value'] },
                        'authors': { 'value': submission.content['authors']['value'] },
                        'keywords': { 'value': ['machine learning'] },
                        'paper_link': { 'value': 'https://openreview.net/forum?id=' + submission.id },
                    }
                ))
        
        pc_client_v2 = openreview.api.OpenReviewClient(username='pc@c3nlp.org', password=helpers.strong_password)
        notes = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', number=3)
        assert len(notes) == 0

        openreview.arr.ARR.process_commitment_venue(openreview_client, 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment', get_previous_url_submission=True)
        
        openreview_client.flush_members_cache('pc@c3nlp.org')
        
        august_submissions = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', sort='number:asc')
        june_submissions = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/June/-/Submission', sort='number:asc')

        # Submission # 1
        assert 'aclweb.org/ACL/ARR/2023/August/Submission1/Commitment_Readers' in august_submissions[0].readers
        assert 'aclweb.org/ACL/ARR/2023/June/Submission1/Commitment_Readers' in june_submissions[0].readers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission1/Commitment_Readers').members
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission1/Commitment_Readers').members
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission1/Reviewers').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission1/Area_Chairs').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission1/Reviewers').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission1/Area_Chairs').deanonymizers

        # Submission # 2
        assert august_submissions[1].readers == ['everyone']
        assert 'aclweb.org/ACL/ARR/2023/June/Submission2/Commitment_Readers' in june_submissions[1].readers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Commitment_Readers').members
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Commitment_Readers').members
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Reviewers').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission2/Area_Chairs').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Reviewers').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission2/Area_Chairs').deanonymizers

        # Check June reviews
        june_reviews = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Official_Review')
        assert len(june_reviews) == 2
        assert 'aclweb.org/ACL/ARR/2023/June/Submission2/Commitment_Readers' in june_reviews[0].readers
        assert 'aclweb.org/ACL/ARR/2023/June/Submission2/Commitment_Readers' in june_reviews[1].readers
        # Check June meta review
        june_meta_reviews = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/June/Submission2/-/Meta_Review')
        assert len(june_meta_reviews) == 1
        assert 'aclweb.org/ACL/ARR/2023/June/Submission2/Commitment_Readers' in june_meta_reviews[0].readers
        
        # Submission # 3
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Commitment_Readers' in august_submissions[2].readers
        assert 'aclweb.org/ACL/ARR/2023/June/Submission3/Commitment_Readers' in june_submissions[2].readers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission3/Commitment_Readers').members
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Commitment_Readers').members
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission3/Reviewers').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission3/Area_Chairs').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Reviewers').deanonymizers
        assert 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment' not in openreview_client.get_group('aclweb.org/ACL/ARR/2023/June/Submission3/Area_Chairs').deanonymizers
        # Check August reviews
        august_reviews = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Review')
        assert len(august_reviews) == 1
        assert 'aclweb.org/ACL/ARR/2023/August/Submission3/Commitment_Readers' in august_reviews[0].readers
        # Check June reviews
        june_reviews = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/June/Submission3/-/Official_Review')
        assert len(june_reviews) == 1
        assert 'aclweb.org/ACL/ARR/2023/June/Submission3/Commitment_Readers' in june_reviews[0].readers        

        notes = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/-/Submission', number=3)
        assert len(notes) == 1
        submssion3 = notes[0]

        notes = pc_client_v2.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Review')
        assert len(notes) == 1

        notes = pc_client_v2.get_notes(forum=submssion3.id, domain='aclweb.org/ACL/ARR/2023/August')
        assert len(notes) == 5 # submission + review + 3 reports

        ## the reviewers and area chairs assigned to a commitment submission should be able to
        ## read the ARR submission it commits, not only the Program Chairs
        commitment_venue_id = 'aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment'

        helpers.create_user('reviewer_c3nlp@c3nlp.org', 'Reviewer', 'Commitment')
        helpers.create_user('ac_c3nlp@c3nlp.org', 'AreaChair', 'Commitment')

        ## the commitment submission that links ARR August submission #3
        commitment_submissions = openreview_client.get_all_notes(invitation=f'{commitment_venue_id}/-/Submission')
        commitment_submission = [s for s in commitment_submissions if s.content['paper_link']['value'].endswith(august_submissions[2].id)][0]

        ## activate the paper committee groups, in production this runs at the submission deadline
        now_ms = openreview.tools.datetime_millis(datetime.datetime.now())
        for role in ['Reviewers', 'Area_Chairs']:
            openreview_client.post_invitation_edit(
                invitations=f'{commitment_venue_id}/-/Edit',
                readers=[commitment_venue_id],
                writers=[commitment_venue_id],
                signatures=[commitment_venue_id],
                invitation=openreview.api.Invitation(
                    id=f'{commitment_venue_id}/{role}/-/Submission_Group',
                    cdate=now_ms,
                    signatures=[commitment_venue_id]
                )
            )

        helpers.await_queue_edit(openreview_client, edit_id=f'{commitment_venue_id}/Reviewers/-/Submission_Group-0-1', count=2)
        helpers.await_queue_edit(openreview_client, edit_id=f'{commitment_venue_id}/Area_Chairs/-/Submission_Group-0-1', count=2)

        assert openreview_client.get_group(f'{commitment_venue_id}/Submission{commitment_submission.number}/Reviewers')
        assert openreview_client.get_group(f'{commitment_venue_id}/Submission{commitment_submission.number}/Area_Chairs')

        openreview_client.add_members_to_group(f'{commitment_venue_id}/Reviewers', '~Reviewer_Commitment1')
        openreview_client.add_members_to_group(f'{commitment_venue_id}/Area_Chairs', '~AreaChair_Commitment1')
        openreview_client.add_members_to_group(f'{commitment_venue_id}/Submission{commitment_submission.number}/Reviewers', '~Reviewer_Commitment1')
        openreview_client.add_members_to_group(f'{commitment_venue_id}/Submission{commitment_submission.number}/Area_Chairs', '~AreaChair_Commitment1')

        reviewer_client = openreview.api.OpenReviewClient(username='reviewer_c3nlp@c3nlp.org', password=helpers.strong_password)
        ac_client = openreview.api.OpenReviewClient(username='ac_c3nlp@c3nlp.org', password=helpers.strong_password)

        ## only the venue was given access, so the assigned committee can not read the ARR submission yet
        for committee_client in [reviewer_client, ac_client]:
            with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
                committee_client.get_note(august_submissions[2].id)

        openreview.arr.ARR.process_commitment_venue(openreview_client, commitment_venue_id, invitation_reply_ids=['Official_Review', 'Meta_Review'], additional_readers=['Reviewers', 'Area_Chairs'], get_previous_url_submission=True)

        openreview_client.flush_members_cache('reviewer_c3nlp@c3nlp.org')
        openreview_client.flush_members_cache('ac_c3nlp@c3nlp.org')

        ## the paper committee groups of the commitment submission are members of the Commitment_Readers group
        commitment_readers_group = openreview_client.get_group('aclweb.org/ACL/ARR/2023/August/Submission3/Commitment_Readers')
        assert f'{commitment_venue_id}/Submission{commitment_submission.number}/Reviewers' in commitment_readers_group.members
        assert f'{commitment_venue_id}/Submission{commitment_submission.number}/Area_Chairs' in commitment_readers_group.members

        august_review = openreview_client.get_notes(invitation='aclweb.org/ACL/ARR/2023/August/Submission3/-/Official_Review')[0]

        for committee_client in [reviewer_client, ac_client]:
            assert committee_client.get_note(august_submissions[2].id).number == 3
            assert committee_client.get_note(august_review.id).id == august_review.id

        ## and the previous submission linked in the previous_URL field of the ARR submission
        previous_url = august_submissions[2].content['previous_URL']['value']
        previous_submission = openreview_client.get_note(previous_url.split('=')[-1])

        previous_readers_group = openreview_client.get_group(f'aclweb.org/ACL/ARR/2023/June/Submission{previous_submission.number}/Commitment_Readers')
        assert f'{commitment_venue_id}/Submission{commitment_submission.number}/Reviewers' in previous_readers_group.members
        assert f'{commitment_venue_id}/Submission{commitment_submission.number}/Area_Chairs' in previous_readers_group.members

        previous_review = openreview_client.get_notes(invitation=f'aclweb.org/ACL/ARR/2023/June/Submission{previous_submission.number}/-/Official_Review')[0]

        for committee_client in [reviewer_client, ac_client]:
            assert committee_client.get_note(previous_submission.id).number == previous_submission.number
            assert committee_client.get_note(previous_review.id).id == previous_review.id

        ## a user that is not assigned to any commitment submission can not read the ARR submission
        helpers.create_user('reviewer2_c3nlp@c3nlp.org', 'ReviewerTwo', 'Commitment')
        openreview_client.add_members_to_group(f'{commitment_venue_id}/Reviewers', '~ReviewerTwo_Commitment1')
        openreview_client.flush_members_cache('reviewer2_c3nlp@c3nlp.org')

        unassigned_reviewer_client = openreview.api.OpenReviewClient(username='reviewer2_c3nlp@c3nlp.org', password=helpers.strong_password)
        with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
            unassigned_reviewer_client.get_note(august_submissions[2].id)

        ## the PCs of the commitment venue are impersonators of the commitment venue, so they can
        ## impersonate its reviewers. The impersonated session is scoped to the commitment venue:
        ## it can not read the ARR submission, because the PCs are not impersonators of ARR
        venue = openreview.helpers.get_conference(client, request_form_note.forum)
        venue.set_impersonators(impersonators=['~Program_NLPChair1'])

        assert '~Program_NLPChair1' in openreview_client.get_group(commitment_venue_id).impersonators

        impersonated_client = openreview.api.OpenReviewClient(username='pc@c3nlp.org', password=helpers.strong_password)
        result = impersonated_client.impersonate('~Reviewer_Commitment1')
        assert result.get('token')
        assert result.get('user', {}).get('id') == '~Reviewer_Commitment1'

        ## the impersonation is effective: the session reads the paper group it is assigned to
        assert impersonated_client.get_group(f'{commitment_venue_id}/Submission{commitment_submission.number}/Reviewers')

        ## but not the ARR submission that commitment links, even though the reviewer itself can
        with pytest.raises(openreview.OpenReviewException, match='does not have permission to see Note'):
            impersonated_client.get_note(august_submissions[2].id)

        venue.invitation_builder.expire_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Senior_Area_Chairs/-/Submission_Group')
        venue.invitation_builder.expire_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Area_Chairs/-/Submission_Group')
        venue.invitation_builder.expire_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/Reviewers/-/Submission_Group')        
        venue.invitation_builder.expire_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/-/Post_Submission')
        venue.invitation_builder.expire_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/-/Desk_Rejection')                
        venue.invitation_builder.expire_invitation('aclweb.org/ACL/2024/Workshop/C3NLP_ARR_Commitment/-/Withdrawal')        
