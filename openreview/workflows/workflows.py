import openreview.api
import openreview
from openreview.api import Invitation
import os

class Workflows():

    def __init__(self, client, super_id):
        self.support_group_id = f'{super_id}/Support'        #openreview.net/Support
        self.client = client
        self.super_id = super_id                        #openreview.net
        self.meta_invitation_id = f'{super_id}/-/Edit'  #openreview.net/-/Edit
        self.support_meta_invitation_id = f'{self.support_group_id}/-/Edit'  #openreview.net/Support/-/Edit
        self.update_wait_time = 5000
        self.update_date_string = "#{4/mdate} + " + str(self.update_wait_time)
        self.invitation_edit_process = '''def process(client, invitation):
    domain = client.get_group(invitation.domain)
    meta_invitation = client.get_invitation(domain.content['meta_invitation_id']['value'])
    script = meta_invitation.content["invitation_edit_script"]['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime,
        'date_index': date_index
    }
    exec(script, funcs)
    funcs['process'](client, invitation)
'''
        self.group_edit_process = '''def process(client, invitation):
    domain = client.get_group(invitation.domain)
    meta_invitation = client.get_invitation(domain.content['meta_invitation_id']['value'])
    script = meta_invitation.content["group_edit_script"]['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime,
        'date_index': date_index
    }
    exec(script, funcs)
    funcs['process'](client, invitation)
'''

    def setup(self):
        self.set_venues_homepage()
        self.set_workflows_group()
        self.set_conference_review_request()
        self.set_conference_review_deployment()
        self.set_conference_review_comment()
        self.set_conference_review_status_comment()
        self.set_conference_review_internal_status()
        self.set_conference_review_cancel_request()
        self.set_conference_feedback_form()
        self.set_arr_commitment_review_request()
        self.set_conference_review_deployment(workflow_name='ARR_Commitment_Workflow', process_file='workflow_process/arr_commitment_workflow_deployment.py')
        self.set_conference_review_comment(workflow_name='ARR_Commitment_Workflow')
        self.set_conference_review_status_comment(workflow_name='ARR_Commitment_Workflow')
        self.set_conference_review_internal_status(workflow_name='ARR_Commitment_Workflow')
        self.set_conference_review_cancel_request(workflow_name='ARR_Commitment_Workflow')
        self.set_conference_feedback_form(workflow_name='ARR_Commitment_Workflow')
        self.set_arr_commitment_release()

    def get_process_content(self, file_path):
        process = None
        with open(os.path.join(os.path.dirname(__file__), file_path)) as f:
            process = f.read()
            return process

    def get_webfield_content(self, file_path):
        webfield = None
        with open(os.path.join(os.path.dirname(__file__), file_path)) as f:
            webfield = f.read()
            return webfield

    def post_invitation_edit(self, invitation):
        return self.client.post_invitation_edit(invitations=self.support_meta_invitation_id,
            readers=['~Super_User1'],
            writers=['~Super_User1'],
            signatures=['~Super_User1'],
            invitation=invitation,
            replacement=True
        )

    def set_venues_homepage(self):

        self.client.post_group_edit(
            invitation=self.meta_invitation_id,
            signatures=['~Super_User1'],
            group=openreview.api.Group(
                id='venues',
                web=self.get_webfield_content('webfield/venuepageWebfield.js'),
            )
        )

    def set_workflows_group(self):

        support_group_id = self.support_group_id

        self.client.post_group_edit(
            invitation=self.meta_invitation_id,
            signatures=['~Super_User1'],
            group=openreview.api.Group(
                id=f'{support_group_id}/Venue_Request',
                readers=[support_group_id],
                writers=[support_group_id],
                signatures=[support_group_id],
                signatories=[]
            )
        )

    def set_conference_review_request(self):

        super_id = self.super_id
        support_group_id = self.support_group_id
        conference_venue_invitation_id = f'{support_group_id}/Venue_Request/-/Conference_Review_Workflow'

        invitation = Invitation(
            id = conference_venue_invitation_id,
            invitees = ['~'],
            readers = ['everyone'],
            writers = [],
            signatures = [super_id],
            preprocess = self.get_process_content('workflow_process/request_form_preprocess.py'),
            edit = {
                'signatures': {
                    'param': {
                        'items': [
                            { 'value': support_group_id, 'optional': True },
                            { 'prefix': '~.*', 'optional': True }
                        ]
                    }
                },
                'writers': ['${2/note/writers}'],
                'readers': ['${2/note/readers}'],
                'note': {
                    'signatures': ['${3/signatures}'],
                    'readers': [ self.support_group_id, '${2/content/program_chair_emails/value}', '${3/signatures}' ],
                    'writers': [ self.support_group_id, '${2/content/program_chair_emails/value}', '${3/signatures}'],
                    'content': {
                        'title': {
                            'description': 'Used for display purposes. This is copied from the Official Venue Name',
                            'order': 1,
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'const': '${2/official_venue_name/value}',
                                    'hidden': True
                                }
                            }
                        },
                        'official_venue_name': {
                            'order': 2,
                            'description': 'The official name of your venue. This will appear on your venue\'s OpenReview page. Example: "Seventh International Conference on Learning Representations',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'abbreviated_venue_name': {
                            'order': 3,
                            'description': 'The abbreviated name for your venue. Please include the year as well. This will be used to identify your venue on OpenReview and in email subject lines. Example: "ICLR 2019"',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'venue_website_url': {
                            'order': 4,
                            'description': 'The URL of the official website for your venue.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'location': {
                            'order': 5,
                            'description': 'Where will your venue be held? This will be displayed on your venue\'s OpenReview page. Example: "Vancouver, Canada"',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'venue_start_date': {
                            'order': 6,
                            'description': 'What date does the venue start?',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ]
                                }
                            }
                        },
                        'program_chair_emails': {
                            'order': 7,
                            'description': 'Search program chair profiles by first, middle and last name or OpenReview profile ID. If a program chair does not have a profile at the time of submission, you will be able to add them as program chair later.',
                            'value': {
                                'param': {
                                    'fieldName': 'Program Chair Profile IDs',
                                    'type': 'profile[]',
                                    'regex': r'~.*'
                                }
                            }
                        },
                        'contact_email': {
                            'order': 8,
                            'description': 'Single point of contact *lower-cased* email address which will be displayed on the venue page. For example: pc@venue.org',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$"
                                }
                            }
                        },
                        'submission_start_date': {
                            'order': 9,
                            'description': 'When should your OpenReview submission portal open?',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ]
                                }
                            }
                        },
                        'submission_deadline': {
                            'order': 10,
                            'description': 'By when do authors need to submit their manuscripts? If your venue has two deadlines, this is the abstract deadline.',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ]
                                }
                            }
                        },
                        'full_submission_deadline': {
                            'order': 11,
                            'description': 'When is the full submission deadline for your venue, if applicable? Leave empty if your venue does not have two deadlines.',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ],
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'reviewer_groups_names': {
                            'order': 12,
                            'description': 'Please provide the designated name to be used for reviewers. Use underscores for spaces and capitalize as needed. Leave empty to use the default "Reviewers".',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'submission_reviewer_group_names': {
                            'order': 13,
                            'description': 'Please provide the name(s) of the reviewer groups to be created for each submission. Provide one name to put every reviewer role into the same group per submission, or one name per reviewer role, in the same order, to give each role its own group. Leave empty to use the first reviewer role name.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'area_chairs_support': {
                            'order': 14,
                            'description': "Does your venue have area chairs? Leave unchecked if your venue does not have area chairs.",
                            'value': {
                                'param': {
                                    'type': "boolean",
                                    'enum': [{ 'value': True, 'description': 'Yes, my venue does have Area Chairs.'}],
                                    'input': 'checkbox',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'area_chair_groups_names': {
                            'order': 15,
                            'description': 'Please provide the designated name to be used for area chairs. Use underscores for spaces and capitalize as needed. Leave empty to use the default "Area_Chairs". Ignore if your venue does not have area chairs.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'submission_area_chair_group_names': {
                            'order': 16,
                            'description': 'Please provide the name(s) of the area chair groups to be created for each submission. Provide one name to put every area chair role into the same group per submission, or one name per area chair role, in the same order, to give each role its own group. Leave empty to use the first area chair role name. Ignore if your venue does not have area chairs.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'senior_area_chairs_support': {
                            'order': 17,
                            'description': "Does your venue have senior area chairs? Leave unchecked if your venue does not have senior area chairs. In order to have senior area chairs, your venue must also have area chairs.",
                            'value': {
                                'param': {
                                    'type': "boolean",
                                    'enum': [{ 'value': True, 'description': 'Yes, my venue does have Senior Area Chairs.'}],
                                    'input': 'checkbox',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'senior_area_chair_groups_names': {
                            'order': 18,
                            'description': 'Please provide the designated name to be used for senior area chairs. Use underscores for spaces and capitalize as needed. Leave empty to use the default "Senior_Area_Chairs". Ignore if your venue does not have senior area chairs.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'publication_chairs_support': {
                            'order': 19,
                            'description': "Does your venue have publication chairs? Leave unchecked if your venue does not have publication chairs. The Publication Chairs will only have access to accepted submissions (including author names) and the author accepted group in order to email authors of accepted submissions.",
                            'value': {
                                'param': {
                                    'type': "boolean",
                                    'enum': [{ 'value': True, 'description': 'Yes, my venue does have Publication Chairs.'}],
                                    'input': 'checkbox',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'publication_chairs_emails': {
                            'order': 20,
                            'description': "Please provide a comma-separated list of the *lower-cased* email addresses of the Publication Chairs. Leave empty if none.",
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$",
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'colocated': {
                            'order': 21,
                            'description': 'Please provide the name of the conference, organization, or academic institution with which your event is colocated. If your event is independent of a conference or organization, you can leave this blank or write "independent"',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'previous_venue': {
                            'order': 22,
                            'description': 'If possible, please provide a link to the previous iteration of this venue on OpenReview.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'expected_submissions': {
                            'order': 23,
                            'description': 'How many submissions do you expect to receive for this venue? Please provide a number. This will help us plan for the expected load on our servers.',
                            'value': {
                                'param': {
                                    'type': 'integer',
                                    'minimum': 1
                                }
                            }
                        },
                        'how_did_you_hear_about_us': {
                            'order': 24,
                            'description': 'How did you hear about OpenReview?',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'optional': True,
                                    'deletable': True,
                                    'input': 'textarea'
                                }
                            }
                        },
                        'other_important_information': {
                            'order': 25,
                            'description': 'Please provide any other important information about your venue that you would like to share with OpenReview. Please use this space to clarify any questions for which you could not use any of the provided options, and to clarify any other information that you think we may need.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'optional': True,
                                    'deletable': True,
                                    'input': 'textarea'
                                }
                            }
                        },
                        'release_role_participation': {
                            'order': 26,
                            'description': 'Should role participation be collected for all participants—including reviewers, area chairs, senior area chairs, program chairs, publication chairs, workflow chairs, and any other role—and made publicly available in the OpenReview profile of each participant? Select "No" if you do not want this information to become public.',
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [
                                        { 'value': True, 'description': 'Yes, collect role participation and make it publicly available in each participant\'s OpenReview profile.' },
                                        { 'value': False, 'description': 'No, do not make role participation publicly available.' }
                                    ],
                                    'input': 'radio',
                                    'default': True,
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'venue_organizer_agreement': {
                            'order': 27,
                            'description': 'In order to use OpenReview, venue chairs must agree to the following:',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'items': [
                                        { 'value': 'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.', 'description': 'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.', 'optional': True},
                                        { 'value': 'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.', 'description': 'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.', 'optional': True},
                                        { 'value': 'When assembling our group of reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)', 'description': 'When assembling our group of reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)', 'optional': True},
                                        { 'value': 'We acknowledge that, if our venue\'s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.', 'description': 'We acknowledge that, if our venue’s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.', 'optional': True},
                                        { 'value': 'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.', 'description': 'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.', 'optional': True},
                                        { 'value': 'We will treat the OpenReview staff with kindness and consideration.', 'description': 'We will treat the OpenReview staff with kindness and consideration.', 'optional': True},
                                        { 'value': 'We acknowledge that authors and reviewers will be required to share their preferred email.', 'description': 'We acknowledge that authors and reviewers will be required to share their preferred email.', 'optional': True},
                                        { 'value': 'We acknowledge that certain metadata for accepted papers, specifically the paper title, abstract and author list, will be publicly released on OpenReview.', 'description': 'We acknowledge that certain metadata for accepted papers, specifically the paper title, abstract and author list, will be publicly released on OpenReview.', 'optional': True}
                                    ],
                                    'input': 'checkbox'
                                }
                            }
                        }
                    },
                    'id' : {
                        'param': {
                            'withInvitation': conference_venue_invitation_id,
                            'optional': True
                        }
                    }
                }
            },
            process=self.get_process_content('workflow_process/support_process.py')
        )

        self.post_invitation_edit(invitation)

    def set_arr_commitment_review_request(self):

        super_id = self.super_id
        support_group_id = self.support_group_id
        commitment_venue_invitation_id = f'{support_group_id}/Venue_Request/-/ARR_Commitment_Workflow'

        invitation = Invitation(
            id = commitment_venue_invitation_id,
            invitees = ['~'],
            readers = ['everyone'],
            writers = [],
            signatures = [super_id],
            preprocess = self.get_process_content('workflow_process/request_form_preprocess.py'),
            edit = {
                'signatures': {
                    'param': {
                        'items': [
                            { 'value': support_group_id, 'optional': True },
                            { 'prefix': '~.*', 'optional': True }
                        ]
                    }
                },
                'writers': ['${2/note/writers}'],
                'readers': ['${2/note/readers}'],
                'note': {
                    'signatures': ['${3/signatures}'],
                    'readers': [ self.support_group_id, '${2/content/program_chair_emails/value}', '${3/signatures}' ],
                    'writers': [ self.support_group_id, '${2/content/program_chair_emails/value}', '${3/signatures}'],
                    'content': {
                        'title': {
                            'description': 'Used for display purposes. This is copied from the Official Venue Name',
                            'order': 1,
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'const': '${2/official_venue_name/value}',
                                    'hidden': True
                                }
                            }
                        },
                        'official_venue_name': {
                            'order': 2,
                            'description': 'The official name of your venue. This will appear on your venue\'s OpenReview page. Example: "Seventh International Conference on Learning Representations',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'abbreviated_venue_name': {
                            'order': 3,
                            'description': 'The abbreviated name for your venue. Please include the year as well. This will be used to identify your venue on OpenReview and in email subject lines. Example: "ICLR 2019"',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'venue_website_url': {
                            'order': 4,
                            'description': 'The URL of the official website for your venue.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'location': {
                            'order': 5,
                            'description': 'Where will your venue be held? This will be displayed on your venue\'s OpenReview page. Example: "Vancouver, Canada"',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}'
                                }
                            }
                        },
                        'venue_start_date': {
                            'order': 6,
                            'description': 'What date does the venue start?',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ]
                                }
                            }
                        },
                        'program_chair_emails': {
                            'order': 7,
                            'description': 'Search program chair profiles by first, middle and last name or OpenReview profile ID. If a program chair does not have a profile at the time of submission, you will be able to add them as program chair later.',
                            'value': {
                                'param': {
                                    'fieldName': 'Program Chair Profile IDs',
                                    'type': 'profile[]',
                                    'regex': r'~.*'
                                }
                            }
                        },
                        'contact_email': {
                            'order': 8,
                            'description': 'Single point of contact *lower-cased* email address which will be displayed on the venue page. For example: pc@venue.org',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$"
                                }
                            }
                        },
                        'submission_start_date': {
                            'order': 9,
                            'description': 'When should your OpenReview submission portal open?',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ]
                                }
                            }
                        },
                        'submission_deadline': {
                            'order': 10,
                            'description': 'By when do authors need to commit their ARR submissions?',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ]
                                }
                            }
                        },
                        'area_chairs_support': {
                            'order': 11,
                            'description': "Does your venue have Area Chairs who will write meta reviews for the committed submissions? Leave unchecked if decisions are made by the Program Chairs only.",
                            'value': {
                                'param': {
                                    'type': "boolean",
                                    'enum': [{ 'value': True, 'description': 'Yes, my venue does have Area Chairs.'}],
                                    'input': 'checkbox',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'publication_chairs_support': {
                            'order': 12,
                            'description': "Does your venue have publication chairs? Leave unchecked if your venue does not have publication chairs. The Publication Chairs will only have access to accepted submissions (including author names) and the author accepted group in order to email authors of accepted submissions.",
                            'value': {
                                'param': {
                                    'type': "boolean",
                                    'enum': [{ 'value': True, 'description': 'Yes, my venue does have Publication Chairs.'}],
                                    'input': 'checkbox',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'publication_chairs_emails': {
                            'order': 13,
                            'description': "Please provide a comma-separated list of the *lower-cased* email addresses of the Publication Chairs. Leave empty if none.",
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$",
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'colocated': {
                            'order': 14,
                            'description': 'Please provide the name of the conference, organization, or academic institution with which your event is colocated. If your event is independent of a conference or organization, you can leave this blank or write "independent"',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'previous_venue': {
                            'order': 15,
                            'description': 'If possible, please provide a link to the previous iteration of this venue on OpenReview.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}',
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'expected_submissions': {
                            'order': 16,
                            'description': 'How many submissions do you expect to receive for this venue? Please provide a number. This will help us plan for the expected load on our servers.',
                            'value': {
                                'param': {
                                    'type': 'integer',
                                    'minimum': 1
                                }
                            }
                        },
                        'how_did_you_hear_about_us': {
                            'order': 17,
                            'description': 'How did you hear about OpenReview?',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'optional': True,
                                    'deletable': True,
                                    'input': 'textarea'
                                }
                            }
                        },
                        'other_important_information': {
                            'order': 18,
                            'description': 'Please provide any other important information about your venue that you would like to share with OpenReview. Please use this space to clarify any questions for which you could not use any of the provided options, and to clarify any other information that you think we may need.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'optional': True,
                                    'deletable': True,
                                    'input': 'textarea'
                                }
                            }
                        },
                        'venue_organizer_agreement': {
                            'order': 19,
                            'description': 'In order to use OpenReview, venue chairs must agree to the following:',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'items': [
                                        { 'value': 'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.', 'description': 'OpenReview natively supports a wide variety of reviewing workflow configurations. However, if we want significant reviewing process customizations or experiments, we will detail these requests to the OpenReview staff at least three months in advance.', 'optional': True},
                                        { 'value': 'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.', 'description': 'We will ask authors and reviewers to create an OpenReview Profile well in advance of the paper submission deadlines.', 'optional': True},
                                        { 'value': 'When assembling our group of reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)', 'description': 'When assembling our group of reviewers, we will only include email addresses or OpenReview Profile IDs of people we know to have authored publications relevant to our venue.  (We will not solicit new reviewers using an open web form, because unfortunately some malicious actors sometimes try to create "fake ids" aiming to be assigned to review their own paper submissions.)', 'optional': True},
                                        { 'value': 'We acknowledge that, if our venue\'s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.', 'description': 'We acknowledge that, if our venue’s reviewing workflow is non-standard, or if our venue is expecting more than a few hundred submissions for any one deadline, we should designate our own Workflow Chair, who will read the OpenReview documentation and manage our workflow configurations throughout the reviewing process.', 'optional': True},
                                        { 'value': 'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.', 'description': 'We acknowledge that OpenReview staff work Monday-Friday during standard business hours US Eastern time, and we cannot expect support responses outside those times.  For this reason, we recommend setting submission and reviewing deadlines Monday through Thursday.', 'optional': True},
                                        { 'value': 'We will treat the OpenReview staff with kindness and consideration.', 'description': 'We will treat the OpenReview staff with kindness and consideration.', 'optional': True},
                                        { 'value': 'We acknowledge that authors and reviewers will be required to share their preferred email.', 'description': 'We acknowledge that authors and reviewers will be required to share their preferred email.', 'optional': True},
                                        { 'value': 'We acknowledge that certain metadata for accepted papers, specifically the paper title, abstract and author list, will be publicly released on OpenReview.', 'description': 'We acknowledge that certain metadata for accepted papers, specifically the paper title, abstract and author list, will be publicly released on OpenReview.', 'optional': True}
                                    ],
                                    'input': 'checkbox'
                                }
                            }
                        }
                    },
                    'id' : {
                        'param': {
                            'withInvitation': commitment_venue_invitation_id,
                            'optional': True
                        }
                    }
                }
            },
            process=self.get_process_content('workflow_process/support_process.py')
        )

        self.post_invitation_edit(invitation)

    def set_conference_review_deployment(self, workflow_name='Conference_Review_Workflow', process_file='workflow_process/conference_review_workflow_deployment.py'):

        support_group_id = self.support_group_id
        deploy_invitation_id = f'{support_group_id}/Venue_Request/{workflow_name}/-/Deployment'

        invitation = Invitation(
            id = deploy_invitation_id,
            invitees = [support_group_id],
            readers = [support_group_id],
            writers = [support_group_id],
            signatures = [self.super_id],
            edit = {
                'signatures': { 
                    'param': { 
                        'items': [ { 'value': support_group_id, 'optional': True } ] 
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True                                 
                    }
                },
                'readers': ['${2/note/content/venue_id/value}'],
                'writers': [support_group_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': f'{support_group_id}/Venue_Request/-/{workflow_name}'
                        }
                    },
                    'content': {
                        'venue_id': {
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.*'
                                }
                            }
                        },
                        'redeployment': {
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [True, False],
                                    'input': 'radio',
                                    'optional': True
                                }
                            }
                        }
                    }
                }
            },
            preprocess=self.get_process_content('workflow_process/conferenceWorkflowDeploymentPreprocess.js'),
            process=self.get_process_content(process_file)
        )

        self.post_invitation_edit(invitation)

    def set_conference_review_comment(self, workflow_name='Conference_Review_Workflow'):

        support_group_id = self.support_group_id
        comment_invitation_id = f'{support_group_id}/Venue_Request/{workflow_name}/-/Comment'

        invitation = Invitation(id=comment_invitation_id,
            invitees=[support_group_id],
            readers=[support_group_id],
            writers=[support_group_id],
            signatures=[support_group_id],
            content={
                'comment_process_script': {
                    'value': self.get_process_content('workflow_process/venue_comment_process.py')
                }
            },
            edit = {
                'signatures': [support_group_id],
                'readers': [support_group_id],
                'writers': [support_group_id],
                'content': {
                    'noteNumber': {
                        'value': {
                            'param': {
                                'type': 'integer'
                            }
                        }
                    },
                    'noteId': {
                        'value': {
                            'param': {
                                'type': 'string'
                            }
                        }
                    }
                },
                'replacement': True,
                'invitation': {
                    'id': f'{support_group_id}/Venue_Request/{workflow_name}' + '${2/content/noteNumber/value}' + '/-/Comment',
                    'signatures': [self.super_id],
                    'readers': [support_group_id, '${{3/content/noteId/value}/content/program_chair_emails/value}'],
                    'writers': [support_group_id],
                    'invitees': [support_group_id, '${{3/content/noteId/value}/content/program_chair_emails/value}'],
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['comment_process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [
                                    { 'value': support_group_id, 'optional': True },
                                    { 'prefix': '~.*', 'optional': True}
                                ]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'writers': [support_group_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': f'{support_group_id}/Venue_Request/{workflow_name}' + '${6/content/noteNumber/value}' + '/-/Comment',
                                    'optional': True
                                }
                                },
                            'forum': '${4/content/noteId/value}',
                            'replyto': {
                                'param': {
                                    'withForum': '${6/content/noteId/value}'
                                }
                            },
                            'ddate': {
                                'param': {
                                    'range': [ 0, 9999999999999 ],
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'signatures': ['${3/signatures}'],
                            'readers': [support_group_id, '${{3/note/forum}/content/program_chair_emails/value}'],
                            'writers': ['${3/signatures}'],
                            'content': {
                                'title': {
                                    'order': 1,
                                    'description': 'Brief summary of your comment.',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 500,
                                            'optional': True,
                                            'deletable': True
                                        }
                                    }
                                },
                                'comment': {
                                    'order': 2,
                                    'description': 'Your comment or reply (max 200000 characters).',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 200000,
                                            'markdown': True,
                                            'input': 'textarea'
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        )

        self.post_invitation_edit(invitation)

    def set_conference_review_status_comment(self, workflow_name='Conference_Review_Workflow'):

        support_group_id = self.support_group_id
        status_invitation_id = f'{support_group_id}/Venue_Request/{workflow_name}/-/Status'

        invitation = Invitation(id=status_invitation_id,
            invitees=['venues'],
            readers=['venues'],
            writers=[support_group_id],
            signatures=[support_group_id],
            edit = {
                'signatures': {
                    'param': {
                        'regex': '.+'
                    }
                },
                'readers': {
                    'param': {
                        'items': [
                            { 'value': support_group_id, 'optional': False },
                            { 'inGroup': 'venues', 'optional': False }
                        ]
                    }
                },
                'writers': [support_group_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': f'{support_group_id}/Venue_Request/{workflow_name}/-/Status',
                            'optional': True
                        }
                    },
                    'forum': {
                        'param': {
                            'withInvitation': f'{support_group_id}/Venue_Request/-/{workflow_name}'
                        }
                    },
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'readers': ['${3/readers}'],
                    'writers': [support_group_id],
                    'signatures': ['${3/signatures}'],
                    'content': {
                        'title': {
                            'order': 1,
                            'description': 'Brief summary of your comment.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 500,
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        },
                        'comment': {
                            'order': 2,
                            'description': 'Your comment or reply (max 200000 characters).',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 200000,
                                    'markdown': True,
                                    'input': 'textarea'
                                }
                            }
                        }
                    }
                }
            },
            process = self.get_process_content('workflow_process/venue_comment_process.py')
        )

        self.post_invitation_edit(invitation)

    def set_conference_review_internal_status(self, workflow_name='Conference_Review_Workflow'):

        support_group_id = self.support_group_id
        status_invitation_id = f'{support_group_id}/Venue_Request/{workflow_name}/-/Internal_Status'

        invitation = Invitation(id=status_invitation_id,
            invitees=[support_group_id],
            readers=[support_group_id],
            writers=[support_group_id],
            signatures=[support_group_id],
            edit = {
                'signatures': { 
                    'param': { 
                        'items': [ { 'value': support_group_id, 'optional': True } ] 
                    }
                },
                'readers': [support_group_id],
                'writers': [support_group_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': f'{support_group_id}/Venue_Request/-/{workflow_name}',
                        }
                    },
                    'content': {
                        'status': {
                            'order': 1,
                            'description': 'Internal status for this venue. This will not be visible to the PCs. Leave empty to delete a previous status.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'regex': '.{0,500}',
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'readers': [support_group_id],
                        }
                    }
                }
            }
        )

        self.post_invitation_edit(invitation)

    def set_conference_review_cancel_request(self, workflow_name='Conference_Review_Workflow'):

        super_id = self.super_id
        support_group_id = self.support_group_id
        cancel_invitation_id = f'{support_group_id}/Venue_Request/{workflow_name}/-/Cancel_Request'

        invitation = Invitation(id=cancel_invitation_id,
            invitees=[support_group_id, '~'],
            readers=['everyone'],
            writers=[support_group_id],
            signatures=[super_id],
            edit = {
                'signatures': {
                    'param': {
                        'items': [
                            { 'value': support_group_id, 'optional': True },
                            { 'prefix': '~.*', 'optional': True }
                        ]
                    }
                },
                'readers': [support_group_id, '${2/signatures}'],
                'writers': [support_group_id, '${2/signatures}'],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': f'{support_group_id}/Venue_Request/-/{workflow_name}',
                        }
                    },
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    }
                }
            }
        )

        self.post_invitation_edit(invitation)

    def set_arr_commitment_release(self):

        support_group_id = self.support_group_id
        release_invitation_id = f'{support_group_id}/Venue_Request/ARR_Commitment_Workflow/-/ARR_Release'

        invitation = Invitation(
            id=release_invitation_id,
            invitees=[support_group_id],
            readers=[support_group_id],
            writers=[support_group_id],
            signatures=[self.super_id],
            description='Run this step after the commitment deadline to give the venue read access to the committed ARR submissions and their reviews and meta reviews. It can be run multiple times to process new commitments.',
            edit={
                'signatures': {
                    'param': {
                        'items': [ { 'value': support_group_id, 'optional': True } ]
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'readers': [support_group_id],
                'writers': [support_group_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': f'{support_group_id}/Venue_Request/-/ARR_Commitment_Workflow'
                        }
                    },
                    'content': {
                        'arr_reply_invitation_names': {
                            'order': 1,
                            'description': 'Invitation names of the ARR submission replies to release to the venue, for example: Official_Review, Meta_Review, Official_Comment.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'default': ['Official_Review', 'Meta_Review']
                                }
                            }
                        },
                        'arr_additional_readers': {
                            'order': 2,
                            'description': 'Committee role names that should be given access to the released ARR data per commitment submission, in addition to the Program Chairs, for example: Area_Chairs. Leave empty to give access to the Program Chairs only.',
                            'value': {
                                'param': {
                                    'type': 'string[]',
                                    'regex': '^[a-zA-Z_]+$',
                                    'default': ['Area_Chairs'],
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        }
                    }
                }
            },
            process=self.get_process_content('workflow_process/arr_commitment_release_process.py')
        )

        self.post_invitation_edit(invitation)

    def set_conference_feedback_form(self, workflow_name='Conference_Review_Workflow'):

        support_group_id = self.support_group_id
        feedback_invitation_id = f'{support_group_id}/Venue_Request/{workflow_name}/-/Feedback'

        invitation = Invitation(id=feedback_invitation_id,
            invitees=[support_group_id],
            readers=[support_group_id],
            writers=[support_group_id],
            signatures=[support_group_id],
            content={
                'comment_process_script': {
                    'value': self.get_process_content('workflow_process/venue_comment_process.py')
                }
            },
            edit = {
                'signatures': [support_group_id],
                'readers': [support_group_id],
                'writers': [support_group_id],
                'content': {
                    'noteNumber': {
                        'value': {
                            'param': {
                                'type': 'integer'
                            }
                        }
                    },
                    'noteId': {
                        'value': {
                            'param': {
                                'type': 'string'
                            }
                        }
                    },
                    'venue_id': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'regex': '.*'
                            }
                        }
                    }
                },
                'replacement': True,
                'invitation': {
                    'id': f'{support_group_id}/Venue_Request/{workflow_name}' + '${2/content/noteNumber/value}' + '/-/Feedback',
                    'signatures': [self.super_id],
                    'readers': ['${3/content/venue_id/value}'],
                    'writers': [support_group_id],
                    'invitees': ['${3/content/venue_id/value}'],
                    'maxReplies': 1,
                    'description': 'We would love to hear your feedback about your experience managing your venue on OpenReview. Please share any comments, suggestions, or feedback you have about your experience, including any features you found particularly helpful, any parts of the process you found frustrating or unclear, and any other thoughts you have about how we can improve the OpenReview experience for venue organizers in the future.',
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['comment_process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [
                                    { 'value': support_group_id, 'optional': True },
                                    { 'prefix': '~.*', 'optional': True}
                                ]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'writers': [support_group_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': f'{support_group_id}/Venue_Request/{workflow_name}' + '${6/content/noteNumber/value}' + '/-/Feedback',
                                    'optional': True
                                }
                                },
                            'forum': '${4/content/noteId/value}',
                            'replyto': '${4/content/noteId/value}',
                            'ddate': {
                                'param': {
                                    'range': [ 0, 9999999999999 ],
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'signatures': ['${3/signatures}'],
                            'readers': [support_group_id, '${5/content/venue_id/value}'],
                            'writers': ['${3/signatures}'],
                            'content': {
                                'overall_rating': {
                                    'order': 1,
                                    'description': 'How would you rate your overall experience with managing your venue? (5 = excellent, 1 = very poor)',
                                    'value': {
                                        'param': {
                                            'type': 'integer',
                                            'enum': [
                                                { 'value': 5, 'description': '5: Excellent - Intuitive and easy to understand'},
                                                { 'value': 4, 'description': '4: Good - Mostly able to run the conference with little assistance'},
                                                { 'value': 3, 'description': '3: Fair - Some features were confusing, but figured out navigation over time'},
                                                { 'value': 2, 'description': '2: Poor - Struggled to navigate the UI, but documentation helped; some OpenReview support needed'},
                                                { 'value': 1, 'description': '1: Very poor - Could not navigate the UI; documentation did not help; needed OpenReview support for basic tasks'}
                                            ],
                                            'input': 'radio'
                                        }
                                    }
                                },
                                'support_resources_accessed': {
                                    'order': 2,
                                    'description': 'Which forms of support did you access while managing your venue? Select all that apply.',
                                    'value': {
                                        'param': {
                                            'type': 'string[]',
                                            'enum': [
                                                'OpenReview support team',
                                                'OpenReview documentation site',
                                                'OpenReview GitHub',
                                                'Workflow step timeline descriptions',
                                                'LLM (ChatGPT, Claude, etc)',
                                                'Colleagues',
                                                'Other external sources',
                                                'None of the above'
                                            ],
                                            'input': 'checkbox'
                                        }
                                    }
                                },
                                'positives': {
                                    'order': 3,
                                    'description': 'What went well with your experience with the OpenReview platform? Please describe any features you found particularly helpful, or anything that went smoothly during your experience.',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 200000,
                                            'markdown': True,
                                            'input': 'textarea'
                                        }
                                    }
                                },
                                'pain_points': {
                                    'order': 4,
                                    'description': 'What parts of the experience were unclear, frustrating, or blocking? For example the venue editing, submission, recruitment, assignments, or decision process. Specific examples will help us improve the tool. Please describe any bugs, unclear labels, or unexpected behavior you encountered.',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 200000,
                                            'markdown': True,
                                            'input': 'textarea'
                                        }
                                    }
                                },
                                'new_feature_requests': {
                                    'order': 5,
                                    'description': 'Are there any new features you would like to see in OpenReview? Please describe any features you wish had been available during your experience managing your venue.',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 200000,
                                            'markdown': True,
                                            'input': 'textarea',
                                            'optional': True
                                        }
                                    }
                                },
                                'other_comments': {
                                    'order': 6,
                                    'description': 'Use this space to share any other feedback that is not reflected in the questions above. We are especially interested in any support resources you wish had been available during your experience managing your venue.',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 200000,
                                            'markdown': True,
                                            'input': 'textarea',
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

        self.post_invitation_edit(invitation)