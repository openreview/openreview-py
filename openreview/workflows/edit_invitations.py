import os
import time
import datetime
from openreview import tools
from openreview.api import Invitation

class EditInvitationsBuilder(object):

    def __init__(self, client, venue_id, update_wait_time=5000):
        self.client = client
        self.venue_id = venue_id
        self.domain_group = client.get_group(self.venue_id)
        self.update_wait_time = 1000 if 'localhost' in client.baseurl else update_wait_time
        self.spleep_time_for_logs = 0.5 if 'localhost' in client.baseurl else 10
        self.update_date_string = "#{4/mdate} + " + str(self.update_wait_time)

    def save_invitation(self, invitation, replacement=None):
        if self.get_content_value('request_form_invitation') is None:
            print('Venue was created using the legacy request form, skipping edit invitations.')
            return
        
        self.client.post_invitation_edit(invitations=self.get_content_value('meta_invitation_id', f'{self.venue_id}/-/Edit'),
            readers=[self.venue_id],
            writers=[self.venue_id],
            signatures=[self.venue_id],
            replacement=replacement,
            invitation=invitation
        )
        invitation = self.client.get_invitation(invitation.id)

        if invitation.date_processes and len(invitation.date_processes[0]['dates']) > 1 and self.update_date_string == invitation.date_processes[0]['dates'][1]:
            expected_statuses = {'error', 'ok'}
            log_id = invitation.id + '-0-1'
            min_sdate = invitation.tmdate + self.update_wait_time - 1000
            process_logs = [log for log in self.client.get_process_logs(id=log_id, min_sdate=min_sdate) if log['status'] in expected_statuses]
            count = 0
            max_count = 1800 / self.spleep_time_for_logs
            while len(process_logs) == 0 and count < max_count: ## wait up to 30 minutes
                time.sleep(self.spleep_time_for_logs)
                process_logs = [log for log in self.client.get_process_logs(id=log_id, min_sdate=min_sdate) if log['status'] in expected_statuses]
                count += 1

            if len(process_logs) == 0:
                raise openreview.OpenReviewException('Time out waiting for invitation to complete: ' + invitation.id)

            if process_logs[0]['status'] == 'error':
                raise openreview.OpenReviewException('Error saving invitation: ' + invitation.id)

        return invitation
    
    def expire_invitation(self, invitation_id):
        invitation = tools.get_invitation(self.client, id=invitation_id)

        if invitation:
            now = tools.datetime_millis(datetime.datetime.now())
            self.save_invitation(invitation=Invitation(id=invitation.id,
                    cdate=now if (invitation.cdate and invitation.cdate > now) else None,
                    duedate=now if (invitation.duedate and invitation.duedate > now) else None,
                    expdate=now,
                    signatures=[self.venue_id]
                )
            )

    def get_process_content(self, file_path):
        process = None
        with open(os.path.join(os.path.dirname(__file__), file_path)) as f:
            process = f.read()
            return process

    def get_content_value(self, field_name, default_value=None):
        if self.domain_group and self.domain_group.content:
            return self.domain_group.content.get(field_name, {}).get('value', default_value)
        return default_value

    def set_edit_submission_dates_invitation(self, process_file=None, preprocess_file=None, due_date=None):

        venue_id = self.venue_id
        submission_id = self.get_content_value('submission_id', f'{venue_id}/-/Submission')
        invitation_id = submission_id + '/Dates'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': {
                    'activation_date': {
                        'value': {
                            'param': {
                                'type': 'date',
                                'range': [ 0, 9999999999999 ]
                            }
                        },
                        'description': 'Date and time when the submission form opens and authors can start submitting.'
                    },
                    'due_date': {
                        'value': {
                            'param': {
                                'type': 'date',
                                'range': [ 0, 9999999999999 ]
                            }
                        },
                        'description': 'Submission deadline shown to authors. The submission form stays open for 30 more minutes after this date, giving authors a grace period to finish submissions started before the deadline.'
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': submission_id,
                    'signatures': [venue_id],
                    'cdate': '${2/content/activation_date/value}',
                    'duedate': '${2/content/due_date/value}',
                    'expdate': '${2/content/due_date/value}+1800000' ## 30 minutes buffer period
                }
            }
        )

        if process_file:
            invitation.process = self.get_process_content(process_file)

        if preprocess_file:
            invitation.preprocess = self.get_process_content(preprocess_file)

        # add due_date only if it is in the future
        if due_date and due_date > tools.datetime_millis(datetime.datetime.now()):
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_submission_content_invitation(self, process_file=None, due_date=None):

        venue_id = self.venue_id
        submission_id = self.get_content_value('submission_id', f'{venue_id}/-/Submission')
        invitation_id = submission_id + '/Form_Fields'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'content': {
                        'value': {
                            'param': {
                                'type': 'content'
                            }
                        }
                    },
                    'license': {
                        'value': {
                            'param': {
                                'type': 'object[]',
                                'input': 'select',
                                'items':  [
                                    {'value': {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}, 'optional': True, 'description': 'CC BY 4.0'},
                                    {'value': {'value': 'CC BY-SA 4.0', 'description': 'CC BY-SA 4.0'}, 'optional': True, 'description': 'CC BY-SA 4.0'},
                                    {'value': {'value': 'CC BY-NC 4.0', 'description': 'CC BY-NC 4.0'}, 'optional': True, 'description': 'CC BY-NC 4.0'},
                                    {'value': {'value': 'CC BY-ND 4.0', 'description': 'CC BY-ND 4.0'}, 'optional': True, 'description': 'CC BY-ND 4.0'},
                                    {'value': {'value': 'CC BY-NC-SA 4.0', 'description': 'CC BY-NC-SA 4.0'}, 'optional': True, 'description': 'CC BY-NC-SA 4.0'},
                                    {'value': {'value': 'CC BY-NC-ND 4.0', 'description': 'CC BY-NC-ND 4.0'}, 'optional': True, 'description': 'CC BY-NC-ND 4.0'},
                                    {'value': {'value': 'CC0 1.0', 'description': 'CC0 1.0'}, 'optional': True, 'description': 'CC0 1.0'}
                                ]
                            }
                        },
                        'description': 'Which license should be applied to each submission? We recommend "CC BY 4.0". If you select multiple licenses, you allow authors to choose their license upon submission.'
                    }
                },
                'invitation': {
                    'id': submission_id,
                    'signatures': [venue_id],
                    'edit': {
                        'note': {
                            'content': '${4/content/content/value}',
                            'license': {
                                'param': {
                                    'enum': ['${7/content/license/value}']
                                }
                            }
                        }
                    }
                }
            }
        )

        if process_file:
            invitation.process = self.get_process_content(process_file)
        
        # Add preprocess to validate venue/venueid cannot be deleted
        invitation.preprocess = self.get_process_content('process/submission_form_fields_preprocess.js')

        # add due_date only if it is in the future
        if due_date and due_date > tools.datetime_millis(datetime.datetime.now()):
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_submission_notification_invitation(self, due_date=None):

        venue_id = self.venue_id
        submission_id = self.get_content_value('submission_id', f'{venue_id}/-/Submission')
        invitation_id = submission_id + '/Notifications'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'users_to_notify': {
                        'description': 'Select which groups should be notified when a submission is posted.',
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'items': [
                                    {'value': 'program_chairs', 'optional': True, 'description': 'Program Chairs'},
                                    {'value': 'submission_authors', 'optional': True, 'description': 'Submission Authors'}
                                ],
                                'input': 'checkbox'
                            }
                        }
                    },
                    'submission_email_template': {
                        'description': 'Please review the email sent to authors when a submission is posted. Make sure not to remove the parenthesized tokens.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'textarea'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': submission_id,
                    'signatures': [venue_id],
                    'content': {
                        'users_to_notify': {
                            'value': '${4/content/users_to_notify/value}'
                        },
                        'submission_email_template': {
                            'value': '${4/content/submission_email_template/value}'
                        }
                    }
                }
            }
        )

        # add due_date only if it is in the future
        if due_date and due_date > tools.datetime_millis(datetime.datetime.now()):
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_submission_readers_invitation(self, invitation_id, include_assigned_committee=False, include_publication_chairs=False,content={}):

        venue_id = self.venue_id
        submission_name = self.get_content_value('submission_name', 'Submission')
        sub_invitation_id = f'{invitation_id}/Readers'
        authors_name = self.get_content_value('authors_name', 'Authors')
        reviewers_name = self.get_content_value('reviewers_name', 'Reviewers')

        readers_items = [
            {'value': venue_id, 'optional': True, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            readers_items.append(
                {'value': self.get_content_value('senior_area_chairs_id'), 'optional': True, 'description': 'All Senior Area Chairs'}
            )
            if include_assigned_committee:
                readers_items.append(
                    {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{senior_area_chairs_name}', 'optional': True, 'description': 'Assigned Senior Area Chairs'}
                )

        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            readers_items.append(
                {'value': self.get_content_value('area_chairs_id'), 'optional': True, 'description': 'All Area Chairs'}
            )
            if include_assigned_committee:
                readers_items.append(
                    {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{area_chairs_name}', 'optional': True, 'description': 'Assigned Area Chairs'}
                )

        readers_items.append(
            {'value': self.get_content_value('reviewers_id'), 'optional': True, 'description': 'All Reviewers'}
        )
        if include_assigned_committee:
            readers_items.append(
                {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{reviewers_name}', 'optional': True, 'description': 'Assigned Reviewers'}
            )

        # publication chairs only work with accepted submissions, so the option is offered only where the caller
        # asks for it (the accepted submissions release) and only when the venue was deployed with publication chairs
        publication_chairs_id = self.get_content_value('publication_chairs_id')
        if include_publication_chairs and publication_chairs_id:
            readers_items.append(
                {'value': publication_chairs_id, 'optional': True, 'description': 'Publication Chairs'}
            )

        readers_items.extend([
            {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{authors_name}', 'optional': True, 'description': 'Submission Authors'},
            {'value': 'everyone', 'optional': True, 'description': 'Public'}
        ])

        edit_content = {
            'readers': {
                'value': {
                    'param': {
                        'type': 'string[]',
                        'input': 'select',
                        'items':  readers_items
                    }
                }
            }
        }

        if content:
            edit_content.update(content)

        invitation = Invitation(
            id = sub_invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            preprocess = self.get_process_content('process/edit_note_readers_preprocess.py'),
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' : edit_content,
                'invitation': {
                    'id': f'{invitation_id}',
                    'signatures': [venue_id],
                    'edit': {
                        'note': {
                            'readers': ['${5/content/readers/value}']
                        }
                    }
                }
            }
        )

        invitation_content = {}
        if content:
            for key in content.keys():
                invitation_content[key] = {
                    'value': '${4/content/' + key + '/value}'
                }
            invitation.edit['invitation']['content'] = invitation_content

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_ethics_release_readers_invitation(self, invitation_id, paper_number='${{3/id}/number}'):

        venue_id = self.venue_id
        submission_name = self.get_content_value('submission_name', 'Submission')
        ethics_chairs_id = self.get_content_value('ethics_chairs_id')
        ethics_reviewers_name = self.get_content_value('ethics_reviewers_name', 'Ethics_Reviewers')

        # the release invitation adds the readers to the ones the note already has; paper_number is how the
        # release edit refers to the paper number from where the reader sits (readers/add/<index>): the number
        # of the note three levels up for submissions, the noteNumber of the edit four levels up for replies
        readers_items = []
        if ethics_chairs_id:
            readers_items.append({'value': ethics_chairs_id, 'optional': True, 'description': 'All Ethics Chairs'})
        readers_items.append({'value': f'{venue_id}/{submission_name}{paper_number}/{ethics_reviewers_name}', 'optional': True, 'description': 'Assigned Ethics Reviewers'})

        invitation = Invitation(
            id = f'{invitation_id}/Readers',
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' : {
                    'readers': {
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'select',
                                'items': readers_items
                            }
                        }
                    }
                },
                'invitation': {
                    'id': invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'note': {
                            'readers': {
                                'const': {
                                    'add': ['${8/content/readers/value}']
                                }
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_submission_field_readers_invitation(self, invitation_id, due_date=None):

        venue_id = self.venue_id
        sub_invitation_id = f'{invitation_id}/Restrict_Field_Visibility'

        invitation = Invitation(
            id = sub_invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' : {
                    'content_readers': {
                        'value': {
                            'param': {
                                'type': 'json'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'note': {
                            'content': '${4/content/content_readers/value}'
                        }
                    }
                }
            }
        )

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_preprocess_one_level_invitation(self, invitation_id):

        venue_id = self.venue_id
        sub_invitation_id = f'{invitation_id}/Preprocess'

        invitation = Invitation(
            id = sub_invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'preprocess_script': {
                        'value': {
                            'param': {
                                'type': 'script'
                            }
                        }
                    },
                },
                'invitation': {
                    'id': invitation_id,
                    'signatures': [venue_id],
                    'preprocess': '${2/content/preprocess_script/value}',
                }
            }
        )

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_process_script_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        sub_invitation_id = f'{super_invitation_id}/Process'

        invitation = Invitation(
            id = sub_invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'process_script': {
                        'value': {
                            'param': {
                                'type': 'script'
                            }
                        }
                    },
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'process_script': {
                            'value': '${4/content/process_script/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_dates_invitation(self, super_invitation_id, process_file=None, preprocess_file=None, include_activation_date=True, include_due_date=True, include_expiration_date=True, due_date=None):

        venue_id = self.venue_id
        invitation_id = f'{super_invitation_id}/Dates'

        content = {}
        invitation_body = {}
        if include_activation_date:
            content['activation_date'] = {
                'value': {
                    'param': {
                        'type': 'date',
                        'range': [ 0, 9999999999999 ]
                    }
                }
            }
            invitation_body['cdate'] = '${4/content/activation_date/value}'

        if include_due_date:
            content['due_date'] = {
                'value': {
                    'param': {
                        'type': 'date',
                        'range': [ 0, 9999999999999 ]
                    }
                }
            }
            invitation_body['duedate'] = '${4/content/due_date/value}'

        if include_expiration_date:
            content['expiration_date'] = {
                'value': {
                    'param': {
                        'type': 'date',
                        'range': [ 0, 9999999999999 ]
                    }
                }
            }
            invitation_body['expdate'] = '${4/content/expiration_date/value}'

        if content:
            invitation = Invitation(
                id = invitation_id,
                invitees = [venue_id],
                signatures = [venue_id],
                readers = [venue_id],
                writers = [venue_id],
                edit = {
                    'content': content,
                    'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'invitation': {
                        'id': super_invitation_id,
                        'signatures': [venue_id],
                        'edit': {
                            'invitation': invitation_body
                        }
                    }
                }
            )

            if include_activation_date:
                invitation.edit['invitation']['cdate'] = '${2/content/activation_date/value}'

            if process_file:
                invitation.process = self.get_process_content(f'{process_file}')

            if preprocess_file:
                invitation.preprocess = self.get_process_content(f'{preprocess_file}')

            if due_date:
                invitation.duedate = due_date

            self.save_invitation(invitation, replacement=True)
            return invitation

    def set_edit_content_invitation(self, super_invitation_id, content={}, process_file=None, preprocess_file=None, due_date=None, allow_license_edition=False):

        venue_id = self.venue_id

        super_invitation = self.client.get_invitation(id=super_invitation_id)

        invitation_id = super_invitation_id + '/Form_Fields'

        edit_content = {
            'note': {
                'content': '${4/content/content/value}'
            }        
        }

        ## TODO: support more than one level of edit
        if super_invitation.edit and 'invitation' in super_invitation.edit:
            edit_content = {
                'invitation': {
                    'edit': {
                        'note': {
                            'content': '${6/content/content/value}'
                        }
                    }
                }                
            }


        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'content': {
                        'value': {
                            'param': {
                                'type': 'content'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'edit': {
                        'note': {
                            'content': '${4/content/content/value}'
                        }
                    },                
                    'signatures': [venue_id],
                    'edit': edit_content
                }
            }  
        )

        if content:
            invitation.edit['content'].update(content)

            invitation_content = {}
            for key in content.keys():
                invitation_content[key] = {
                    'value': '${4/content/' + key + '/value}'
                }

            invitation.edit['invitation']['content'] = invitation_content

        if process_file:
            invitation.process = self.get_process_content(f'{process_file}')

        if preprocess_file:
            invitation.preprocess = self.get_process_content(f'{preprocess_file}')

        if due_date:
            invitation.duedate = due_date

        if allow_license_edition:
            invitation.edit['content'].update({
                'license': {
                    'value': {
                        'param': {
                            'type': 'object[]',
                            'input': 'select',
                            'items':  [
                                {'value': {'value': 'CC BY 4.0', 'description': 'CC BY 4.0'}, 'optional': True, 'description': 'CC BY 4.0'},
                                {'value': {'value': 'CC BY-SA 4.0', 'description': 'CC BY-SA 4.0'}, 'optional': True, 'description': 'CC BY-SA 4.0'},
                                {'value': {'value': 'CC BY-NC 4.0', 'description': 'CC BY-NC 4.0'}, 'optional': True, 'description': 'CC BY-NC 4.0'},
                                {'value': {'value': 'CC BY-ND 4.0', 'description': 'CC BY-ND 4.0'}, 'optional': True, 'description': 'CC BY-ND 4.0'},
                                {'value': {'value': 'CC BY-NC-SA 4.0', 'description': 'CC BY-NC-SA 4.0'}, 'optional': True, 'description': 'CC BY-NC-SA 4.0'},
                                {'value': {'value': 'CC BY-NC-ND 4.0', 'description': 'CC BY-NC-ND 4.0'}, 'optional': True, 'description': 'CC BY-NC-ND 4.0'},
                                {'value': {'value': 'CC0 1.0', 'description': 'CC0 1.0'}, 'optional': True, 'description': 'CC0 1.0'}
                            ]
                        }
                    },
                    'description': 'Which license should be applied to each submission? We recommend "CC BY 4.0". If you select multiple licenses, you allow authors to choose their license upon submission.'
                }
            })
            invitation.edit['invitation']['edit']['invitation']['edit']['note']['license'] = {
                'param': {
                    'enum': ['${9/content/license/value}']
                }
            }

        self.save_invitation(invitation, replacement=False)
        return invitation
    
    def set_edit_reply_readers_invitation(self, super_invitation_id, include_signatures=True, due_date=None, include_authors=False, include_ethics=False):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Readers'
        submission_name = self.get_content_value('submission_name', 'Submission')
        program_chairs_id = self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')
        authors_name = self.domain_group.get_content_value('authors_name', 'Authors')
        reviewers_name = self.domain_group.get_content_value('reviewers_name', 'Reviewers')

        reply_readers = [
            {'value': program_chairs_id, 'optional': True, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            reply_readers.extend([
                {'value': self.get_content_value('senior_area_chairs_id'), 'optional': True, 'description': 'All Senior Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{senior_area_chairs_name}', 'optional': True, 'description': 'Assigned Senior Area Chairs'}
            ])

        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            reply_readers.extend([
                {'value': self.get_content_value('area_chairs_id'), 'optional': True, 'description': 'All Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{area_chairs_name}', 'optional': True, 'description': 'Assigned Area Chairs'}
            ])

        reply_readers.extend([
            {'value': self.get_content_value('reviewers_id'), 'optional': True, 'description': 'All Reviewers'},
            {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{reviewers_name}', 'optional': True, 'description': 'Assigned Reviewers'},
            {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{reviewers_name}/Submitted', 'optional': True, 'description': 'Assigned Reviewers who already submitted their review'}
        ])

        # the ethics committee only exists for the submissions flagged for ethics review,
        # so only the ethics review invitations offer it
        if include_ethics:
            ethics_chairs_id = self.get_content_value('ethics_chairs_id')
            ethics_reviewers_name = self.get_content_value('ethics_reviewers_name', 'Ethics_Reviewers')
            if ethics_chairs_id:
                reply_readers.append({'value': ethics_chairs_id, 'optional': True, 'description': 'Ethics Chairs'})
            reply_readers.extend([
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{ethics_reviewers_name}', 'optional': True, 'description': 'Assigned Ethics Reviewers'},
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{ethics_reviewers_name}/Submitted', 'optional': True, 'description': 'Assigned Ethics Reviewers who already submitted their ethics review'}
            ])

        if include_signatures:
            reply_readers.append({'value': '${3/signatures}', 'optional': True, 'description': 'Reviewer who submitted the review'})

        if include_authors:
            reply_readers.extend([
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{authors_name}', 'optional': True, 'description': 'Submission Authors'},
                {'value': 'everyone', 'optional': True, 'description': 'Public'}
            ])

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            preprocess = self.get_process_content('process/edit_note_readers_preprocess.py'),
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'readers': {
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'select',
                                'items': reply_readers
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'invitation': {
                            'edit': {
                                'note': {
                                    'readers': ['${7/content/readers/value}']
                                }
                            }
                        }
                    }
                }
            }  
        )

        if due_date:
            invitation.duedate = due_date
        
        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_email_settings_invitation(self, super_invitation_id, due_date=None):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Notifications'

        vowels = ('a','e','i','o','u')

        invitation_name = super_invitation_id.split('/-/')[-1].lower().replace('_', ' ')
        invitation_name = 'an ' + invitation_name if invitation_name.startswith(vowels) else 'a ' + invitation_name

        options = [
           {'value': 'program_chairs', 'optional': True, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            options.append({'value': 'submission_senior_area_chairs', 'optional': True, 'description': 'Assigned Senior Area Chairs'})
        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            options.append({'value': 'submission_area_chairs', 'optional': True, 'description': 'Assigned Area Chairs'})
        options.extend([
            {'value': 'submission_reviewers', 'optional': True, 'description': 'Assigned Reviewers'},
            {'value': 'submission_authors', 'optional': True, 'description': 'Submission Authors'}
        ])

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'users_to_notify': {
                    'description': f'Select which groups should be notified when {invitation_name} is posted. Note that the email will be sent to a selected user only if they are also readers of the note.',
                    'value': {
                        'param': {
                            'type': 'string[]',
                            'items': options,
                            'input': 'checkbox'
                        }
                    }
                },
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'users_to_notify': {
                            'value': '${4/content/users_to_notify/value}'
                        }
                    }
                }
            }
        )

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_participants_readers_selection_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Writers_and_Readers'
        submission_name = self.get_content_value('submission_name', 'Submission')
        program_chairs_id = self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')
        authors_name = self.domain_group.get_content_value('authors_name', 'Authors')
        reviewers_name = self.domain_group.get_content_value('reviewers_name', 'Reviewers')

        reply_readers = [
            {'value': {'value': program_chairs_id, 'optional': False}, 'optional': False, 'description': 'Program Chairs'}
        ]
        participants = [
            {'value': program_chairs_id, 'optional': False, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            reply_readers.extend([
                {'value': {'value': self.get_content_value('senior_area_chairs_id'), 'optional': False }, 'optional': True, 'description': 'All Senior Area Chairs'},
                {'value': {'value': f'{venue_id}/{submission_name}' + '${8/content/noteNumber/value}' +f'/{senior_area_chairs_name}', 'optional': False }, 'optional': True, 'description': 'Assigned Senior Area Chairs'}
            ])
            participants.append(
                {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{senior_area_chairs_name}', 'optional': True, 'description': 'Assigned Senior Area Chairs'}
            )

        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            reply_readers.extend([
                {'value': {'value': self.get_content_value('area_chairs_id'), 'optional': True }, 'optional': True, 'description': 'All Area Chairs'},
                {'value': {'value': f'{venue_id}/{submission_name}' + '${8/content/noteNumber/value}' +f'/{area_chairs_name}', 'optional': True }, 'optional': True, 'description': 'Assigned Area Chairs'}
            ])
            participants.append(
                {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{area_chairs_name}', 'optional': True, 'description': 'Assigned Area Chairs'}
            )

        reply_readers.extend([
            {'value': {'value': self.get_content_value('reviewers_id'), 'optional': True }, 'optional': True, 'description': 'All Reviewers'},
            {'value': {'value': f'{venue_id}/{submission_name}' + '${8/content/noteNumber/value}' +f'/{reviewers_name}', 'optional': True }, 'optional': True, 'description': 'Assigned Reviewers'},
            {'value': {'value': f'{venue_id}/{submission_name}' + '${8/content/noteNumber/value}' +f'/{reviewers_name}/Submitted', 'optional': True }, 'optional': True, 'description': 'Assigned Reviewers who already submitted their review'},
            {'value': {'inGroup': f'{venue_id}/{submission_name}' + '${8/content/noteNumber/value}' +f'/{reviewers_name}', 'optional': True }, 'optional': True, 'description': 'Individual Assigned Reviewers'},
            {'value': {'value': f'{venue_id}/{submission_name}' + '${8/content/noteNumber/value}' +f'/{authors_name}', 'optional': True }, 'optional': True, 'description': 'Submission Authors'}
        ])
        participants.extend([
            {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{reviewers_name}', 'optional': True, 'description': 'Assigned Reviewers'},
            {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{reviewers_name}/Submitted', 'optional': True, 'description': 'Assigned Reviewers who already submitted their review'},
            {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{authors_name}', 'optional': True, 'description': 'Submission Authors'}
        ])

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'writers': {
                        'order': 1,
                        'description': 'Who should be able to participate in this stage (read and write comments)?',
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'select',
                                'items':  participants
                            }
                        }
                    },
                    'readers': {
                        'order': 2,
                        'description': 'Who should be able to only read comments?',
                        'value': {
                            'param': {
                                'type': 'object[]',
                                'input': 'select',
                                'items': reply_readers
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'invitation': {
                            # the participants also read the paper invitation, since only its readers can post with it; a
                            # participant added later, who wasn't one of the readers set at deployment, could otherwise not post
                            'readers': [venue_id, '${5/content/writers/value}'],
                            'invitees': ['${5/content/writers/value}'],
                            'edit': {
                                'note': {
                                    'readers': {
                                        'param': {
                                            'items': '${8/content/readers/value}'
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_dates_one_level_invitation(self, super_invitation_id, include_due_date=False, include_exp_date=False, due_date=None, include_pdate=False):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Dates'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': {
                    'activation_date': {
                        'value': {
                            'param': {
                                'type': 'date',
                                'range': [ 0, 9999999999999 ]
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'cdate': '${2/content/activation_date/value}'
                }
            }
        )

        if include_due_date:
            invitation.edit['content']['due_date'] = {
                'value': {
                    'param': {
                        'type': 'date',
                        'range': [ 0, 9999999999999 ]
                    }
                }
            }
            invitation.edit['invitation']['duedate'] = '${2/content/due_date/value}'
            if not include_exp_date:
                invitation.edit['invitation']['expdate'] = '${2/content/due_date/value}+1800000'

        if include_exp_date:
            invitation.edit['content']['expiration_date'] = {
                'value': {
                    'param': {
                        'type': 'date',
                        'range': [ 0, 9999999999999 ]
                    }
                }
            }
            invitation.edit['invitation']['expdate'] = '${2/content/expiration_date/value}'

        if include_pdate:
            invitation.edit['content']['publication_date'] = {
                'value': {
                    'param': {
                        'type': 'date',
                        'range': [ 0, 9999999999999 ]
                    }
                }
            }
            invitation.edit['invitation']['edit'] = {
                'note': {
                    'pdate': '${4/content/publication_date/value}'
                }
            }

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_readers_one_level_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Readers'
        submission_name = self.get_content_value('submission_name', 'Submission')
        authors_name = self.get_content_value('authors_name', 'Authors')
        reviewers_name = self.get_content_value('reviewers_name', 'Reviewers')

        readers_items = [
            {'value': f'{venue_id}/Program_Chairs', 'optional': True, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            readers_items.extend([
                {'value': self.get_content_value('senior_area_chairs_id'), 'optional': True, 'description': 'All Senior Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{senior_area_chairs_name}', 'optional': True, 'description': 'Assigned Senior Area Chairs'}
            ])

        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            readers_items.extend([
                {'value': self.get_content_value('area_chairs_id'), 'optional': True, 'description': 'All Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{area_chairs_name}', 'optional': True, 'description': 'Assigned Area Chairs'}
            ])

        readers_items.extend([
                {'value': self.get_content_value('reviewers_id'), 'optional': True, 'description': 'All Reviewers'},
                {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{reviewers_name}', 'optional': True, 'description': 'Assigned Reviewers'},
                {'value': f'{venue_id}/{submission_name}' + '${{2/id}/number}' +f'/{authors_name}', 'optional': True, 'description': 'Submission Authors'},
                {'value': 'everyone', 'optional': True, 'description': 'Public'}
            ])

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'readers': {
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'select',
                                'items':  readers_items
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'note': {
                            'readers': ['${5/content/readers/value}']
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_bidding_settings_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Settings'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': {
                    'bid_count': {
                        'value': {
                            'param': {
                                'type': 'integer'
                            }
                        }
                    },
                    'labels': {
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'regex': '.+'
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'minReplies': '${2/content/bid_count/value}',
                    'edge': {
                        'label': {
                            'param': {
                                'enum' : ['${6/content/labels/value}'],
                                'input': 'radio'
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_conflict_settings_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Policy'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            process = self.get_process_content('workflow_process/edit_conflict_policy_process.py'),
            edit = {
                'content': {
                    'conflict_policy': {
                        'description': 'Select the conflict policy to use, or select "I will upload my own conflicts" if you prefer to upload your own.',
                        'value': {
                            'param': {
                                    'type': 'string',
                                    'enum': ['Default', 'NeurIPS', 'Comprehensive', 'I will upload my own conflicts']
                                }
                        }
                    },
                    'conflict_n_years': {
                        'description': 'Select the number of years to consider for conflicts. If all profile history should be take into account, select 0.',
                        'value': {
                            'param': {
                                'type': 'integer',
                                'minimum': 0,
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'conflict_policy': {
                            'value': '${4/content/conflict_policy/value}'
                        },
                        'conflict_n_years': {
                            'value': '${4/content/conflict_n_years/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_affinities_settings_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Model'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            preprocess = self.get_process_content('workflow_process/edit_affinities_settings_process.py'),
            edit = {
                'content': {
                    'affinity_score_model': {
                        'description': f'Select the model to use for calculating affinity scores between reviewers and submissions, or select "I will upload my own affinity scores" if you prefer to upload your own.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'enum': ['specter2+scincl', 'specter2', 'scincl', 'specter+mfr', 'I will upload my own affinity scores'],
                                'default': 'specter2+scincl',
                            }
                        }
                    },
                    'expertise_job_id': {
                        'description': 'If you have used the expertise API to calculate affinity scores, enter the job ID here and select "I will upload my own affinity scores" in the model field.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'optional': True,
                                'deletable': True
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'affinity_score_model': {
                            'value': '${4/content/affinity_score_model/value}'
                        },
                        'expertise_job_id': {
                            'value': '${4/content/expertise_job_id/value?}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_affinities_file_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Upload_Scores'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': {
                    'upload_affinity_scores': {
                        'description': 'If you would like to use your own affinity scores, upload a CSV file containing affinity scores for reviewer-paper pairs (one reviewer-paper pair per line in the format: submission_id, reviewer_id, affinity_score)',
                        'value': {
                            'param': {
                                    'type': 'file',
                                    'maxSize': 50,
                                    'extensions': ['csv']
                                }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'upload_affinity_scores': {
                            'value': '${4/content/upload_affinity_scores/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_decision_options_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Decision_Options'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            process = self.get_process_content('workflow_process/edit_decision_options_process.py'),
            edit = {
                'content': {
                    'decision_options': {
                        'description': 'List all decision options. Provide comma separated values, e.g. "Accept (Best Paper), Invite to Archive, Reject". Default options are: "Accept", "Reject"',
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'regex': r'^[\w ()]+$',
                                'mismatchError': 'can only contain letters, numbers, spaces, underscores and parentheses'
                            }
                        }
                    },
                    'accept_decision_options': {
                        'description': 'Select the decision options that signify acceptance. Must be a subset of the decision options listed above.',
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'enum': ['${3/decision_options/value}'],
                                'input': 'select'
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'decision_options': {
                            'value': '${4/content/decision_options/value}'
                        },
                        'accept_decision_options': {
                            'value': '${4/content/accept_decision_options/value}'
                        }
                    },
                    'edit': {
                        'invitation': {
                            'edit':{
                                'note': {
                                    'content': {
                                        'decision': {
                                            'value': {
                                                'param': {
                                                    'type': 'string',
                                                    'enum': ['${11/content/decision_options/value}'],
                                                    'input': 'radio'
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_decisions_file_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Decision_CSV'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': {
                    'decision_CSV': {
                        'description': 'Upload a CSV file containing decisions for papers (one decision per line in the format: paper_number, decision, comment). Please do not add the column names as the first row',
                        'value': {
                            'param': {
                                'type': 'file',
                                'maxSize': 50,
                                'extensions': ['csv']
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'decision_CSV': {
                            'value': '${4/content/decision_CSV/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_assignment_match_settings_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Match'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            preprocess = self.get_process_content('process/deploy_assignments_preprocess.py'),
            edit = {
                'content': {
                    'match_name': {
                        'value': {
                            'param': {
                                    'type': 'string',
                                    'regex': '.*'
                                }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'match_name': {
                            'value': '${4/content/match_name/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_group_deanonymizers_invitation(self, super_invitation_id, readers_only=False, include_ethics=False):

        venue_id = self.venue_id
        invitation_id = super_invitation_id+ '/Deanonymizers'
        submission_name = self.get_content_value('submission_name', 'Submission')
        program_chairs_id = self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')
        reviewers_name = self.domain_group.get_content_value('reviewers_name', 'Reviewers')

        deanonymizers = [
            {'value': venue_id, 'optional': False, 'description': 'Venue'},
            {'value': program_chairs_id, 'optional': False, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            deanonymizers.extend([
                {'value': f'{venue_id}/{senior_area_chairs_name}', 'optional': True, 'description': 'All Senior Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{senior_area_chairs_name}', 'optional': True, 'description': 'Assigned Senior Area Chairs'}
            ])

        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            deanonymizers.extend([
                {'value': f'{venue_id}/{area_chairs_name}', 'optional': True, 'description': 'All Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{area_chairs_name}', 'optional': True, 'description': 'Assigned Area Chairs'}
            ])

        deanonymizers.extend([
            {'value': f'{venue_id}/{reviewers_name}', 'optional': True, 'description': 'All Reviewers'},
            {'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{reviewers_name}', 'optional': True, 'description': 'Assigned Reviewers'},
        ])

        if include_ethics:
            ethics_chairs_id = self.get_content_value('ethics_chairs_id')
            ethics_reviewers_name = self.get_content_value('ethics_reviewers_name', 'Ethics_Reviewers')
            if ethics_chairs_id:
                deanonymizers.append({'value': ethics_chairs_id, 'optional': True, 'description': 'Ethics Chairs'})
            deanonymizers.append({'value': f'{venue_id}/{submission_name}' + '${3/content/noteNumber/value}' +f'/{ethics_reviewers_name}', 'optional': True, 'description': 'Assigned Ethics Reviewers'})

        if not readers_only:
            group_edit = {
                'deanonymizers': ['${5/content/identity_visibility/value}']
            }
        else:
            group_edit = {
                'readers': ['${5/content/identity_visibility/value}']
            }

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'identity_visibility': {
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'select',
                                'items': deanonymizers
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'group': group_edit
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_email_date_invitation(self, super_invitation_id, due_date=None):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Dates'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            process = self.get_process_content('workflow_process/email_authors_dates_process.py'),
            edit = {
                'content': {
                    'activation_date': {
                        'value': {
                            'param': {
                                'type': 'date',
                                'range': [ 0, 9999999999999 ]
                            }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'activation_date': {
                            'value': '${4/content/activation_date/value}'
                        }
                    }
                }
            }
        )

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_email_template_invitation(self, super_invitation_id):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Templates'

        edit_content = {
            'email_subject': {
                'description': 'The subject of the email to be sent to authors. Make sure not to remove the parenthesized tokens. If an email with this subject has already been sent, it will be skipped — to re-send emails for this step, change the subject.',
                'value': {
                    'param': {
                        'type': 'string',
                        'regex': '.+',
                    }
                }
            },
            'email_content': {
                'description': 'The content of the email to be sent to authors.  Make sure not to remove the parenthesized tokens.',
                'value': {
                    'param': {
                        'type': 'string',
                        'maxLength': 100000,
                        'input': 'textarea'
                    }
                }
            }
        }

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': edit_content,
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'subject': {
                            'value': '${4/content/email_subject/value}'
                        },
                        'message': {
                            'value': '${4/content/email_content/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_fields_email_template_invitation(self, super_invitation_id, due_date=None, is_review_invitation=False):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Fields_to_Include'

        default_fields = ['review', 'rating', 'confidence'] if is_review_invitation else ['decision', 'comment']

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'content': {
                    'fields': {
                        'value': {
                            'param': {
                                    'type': 'string[]',
                                    'enum': default_fields #default review fields
                                }
                        }
                    }
                },
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'fields_to_include': {
                            'value': ['${5/content/fields/value}']
                        }
                    }
                }
            }
        )

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_review_release_reply_readers_invitation(self, super_invitation_id, include_signatures=True, due_date=None):

        venue_id = self.venue_id
        invitation_id = super_invitation_id + '/Readers'
        submission_name = self.get_content_value('submission_name', 'Submission')
        program_chairs_id = self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')
        authors_name = self.domain_group.get_content_value('authors_name', 'Authors')
        reviewers_name = self.domain_group.get_content_value('reviewers_name', 'Reviewers')

        reply_readers = [
            {'value': program_chairs_id, 'optional': True, 'description': 'Program Chairs'}
        ]

        senior_area_chairs_name = self.get_content_value('senior_area_chairs_name')
        if senior_area_chairs_name:
            reply_readers.extend([
                {'value': self.get_content_value('senior_area_chairs_id'), 'optional': True, 'description': 'All Senior Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{senior_area_chairs_name}', 'optional': True, 'description': 'Assigned Senior Area Chairs'}
            ])

        area_chairs_name = self.get_content_value('area_chairs_name')
        if area_chairs_name:
            reply_readers.extend([
                {'value': self.get_content_value('area_chairs_id'), 'optional': True, 'description': 'All Area Chairs'},
                {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{area_chairs_name}', 'optional': True, 'description': 'Assigned Area Chairs'}
            ])

        reply_readers.extend([
            {'value': self.get_content_value('reviewers_id'), 'optional': True, 'description': 'All Reviewers'},
            {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{reviewers_name}', 'optional': True, 'description': 'Assigned Reviewers'},
            {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{reviewers_name}/Submitted', 'optional': True, 'description': 'Assigned Reviewers who already submitted their review'}
        ])

        if include_signatures:
            reply_readers.append({'value': '${3/signatures}', 'optional': True, 'description': 'Reviewer who submitted the review'})

        reply_readers.extend([
            {'value': f'{venue_id}/{submission_name}' + '${5/content/noteNumber/value}' +f'/{authors_name}', 'optional': True, 'description': 'Submission Authors'},
            {'value': 'everyone', 'optional': True, 'description': 'Public'}                  
        ])

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            preprocess = self.get_process_content('process/edit_note_readers_preprocess.py'),
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'readers': {
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'select',
                                'items': reply_readers
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'edit': {
                        'invitation': {
                            'edit': {
                                'invitation': {
                                    'edit': {
                                        'note': {
                                            'readers': ['${9/content/readers/value}']
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        )

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_committee_recruitment_invitation(self, super_invitation_id, process_file=None, due_date=None):

        venue_id = self.venue_id

        invitation_id = super_invitation_id + '/Reduced_Load'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'reduced_load_options': {
                        'order': 1,
                        'description': 'Enter comma-separated values that you want to allow as reduced load. If you do not want to allow reduced load, leave this field empty.',
                        'value': {
                            'param': {
                                #'type': 'integer[]',
                                'type': 'string[]',
                                'input': 'text',
                                'default': []
                            }
                        }
                    },
                    'allow_accept_with_reduced_load': {
                        'order': 2,
                        'description': 'Allow reviewers to accept with reduced load. If value is False then only reviewers that decline the invitation will be able to select a reduced load.',
                        'value': {
                            'param': {
                                'type': 'boolean',
                                'default': False
                            }
                        }
                    },
                },
                'invitation': {
                    'id': super_invitation_id,
                    'content': {
                        'allow_accept_with_reduced_load': {
                            'value': '${4/content/allow_accept_with_reduced_load/value}'
                        }
                    },
                    'edit': {
                        'note': {
                            'content': {
                                'reduced_load': {
                                    'order': 6,
                                    'description': 'Please select the number of submissions that you would be comfortable reviewing.',
                                    'value': {
                                        'param': {
                                            #'type': 'integer',
                                            'type': 'string',
                                            'enum': ['${9/content/reduced_load_options/value}'],
                                            'input': 'select',
                                            'optional': True,
                                            'deletable': True
                                        }
                                    }
                                }                                
                            }
                        }
                    },                
                    'signatures': [venue_id]
                }
            }  
        )


        if process_file:
            invitation.process = self.get_process_content(f'{process_file}')

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)

        invitation_id = super_invitation_id + '/Response_Emails'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'accepted_message_subject_template': {
                        'order': 1,
                        'description': 'Accepted response subject',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'text'
                            }
                        }
                    },
                    'accepted_message_body_template': {
                        'order': 2,
                        'description': 'Accepted response subject',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'textarea'
                            }
                        }
                    },
                    'declined_message_subject_template': {
                        'order': 3,
                        'description': 'Accepted response subject',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'text'
                            }
                        }
                    },
                    'declined_message_body_template': {
                        'order': 4,
                        'description': 'Accepted response subject',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'textarea'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'content': {
                        'declined_message_subject_template': {
                            'value': '${4/content/declined_message_subject_template/value}'
                        },
                        'declined_message_body_template': {
                            'value': '${4/content/declined_message_body_template/value}'
                        },
                        'accepted_message_subject_template': {
                            'value': '${4/content/accepted_message_subject_template/value}'
                        },
                        'accepted_message_body_template': {
                            'value': '${4/content/accepted_message_body_template/value}'
                        }                                                                        
                    },               
                    'signatures': [venue_id]
                }
            }  
        )


        if process_file:
            invitation.process = self.get_process_content(f'{process_file}')

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)

        invitation_id = super_invitation_id + '/Overlap_Committees'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'no_overlap_committee_ids': {
                        'order': 1,
                        'description': 'List of committee group ids that invited users cannot be members of when accepting this invitation. Users that are already members of any of these groups will be asked to decline that role first. Delete this value to allow users to serve in multiple roles.',
                        'value': {
                            'param': {
                                'type': 'string[]',
                                'input': 'text',
                                'deletable': True
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'content': {
                        'no_overlap_committee_ids': {
                            'value': '${4/content/no_overlap_committee_ids/value}'
                        }
                    },
                    'signatures': [venue_id]
                }
            }
        )

        if process_file:
            invitation.process = self.get_process_content(f'{process_file}')

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)

        return invitation

    def set_edit_committee_recruitment_request_invitation(self, super_invitation_id, process_file=None, due_date=None):

        venue_id = self.venue_id

        invitation_id = super_invitation_id + '/Request_Emails'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            preprocess = self.get_process_content('process/committee_recruitment_request_pre_process.js'),
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'invite_message_subject_template': {
                        'order': 1,
                        'description': 'Invite message subject',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'text'
                            }
                        }
                    },
                    'invite_message_body_template': {
                        'order': 2,
                        'description': 'Invite message body',
                        'value': {
                            'param': {
                                'type': 'string',
                                'input': 'textarea'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'edit': {
                        'content': {
                            'invite_message_subject_template': {
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'maxLength': 200,
                                        'regex': '.*',                                        
                                        'default': '${7/content/invite_message_subject_template/value}'
                                    }
                                }
                            },
                            'invite_message_body_template': {
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'maxLength': 200000,
                                        'input': 'textarea',
                                        'markdown': True,
                                        'regex': '.*',                                        
                                        'default': '${7/content/invite_message_body_template/value}'
                                    }
                                }
                            },
                        }
                    },                                          
                    'signatures': [venue_id]
                }
            }  
        )


        if process_file:
            invitation.process = self.get_process_content(f'{process_file}')

        if due_date:
            invitation.duedate = due_date

        self.save_invitation(invitation, replacement=False)
        
        return invitation

    def set_edit_prompt_invitation(self, super_invitation_id):

        venue_id = self.venue_id

        invitation_id = super_invitation_id + '/Settings'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'prompt': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'maxLength': 200000,
                                'input': 'textarea'
                            }
                        }
                    },
                    'model': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'enum': ['gemini/gemini-2.0-flash'],
                                'default': 'gemini/gemini-2.0-flash'
                            }
                        }
                    },
                    'api_key': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'regex': '.*'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'prompt': {
                            'value': '${4/content/prompt/value}'
                        },
                        'model': {
                            'value': '${4/content/model/value}'
                        },
                        'api_key': {
                            'value': '${4/content/api_key/value}',
                            'readers': [venue_id]  # make sure api_key is private
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_payment_amount_invitation(self, super_invitation_id):

        venue_id = self.venue_id

        invitation_id = super_invitation_id + '/Amount'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'amount': {
                        'description': 'Full fee per submission, in the minor unit of the currency: 2000 is 20.00 USD. A submission whose authors all list institutions in countries with a lower fee pays the highest of those fees instead. Fees that are already paid or waived, and payments already in progress, keep the amount they were started with.',
                        'value': {
                            'param': {
                                'type': 'integer',
                                'minimum': 1
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'amount': {
                            'value': '${4/content/amount/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_payment_country_fees_invitation(self, super_invitation_id, support_group_id):

        venue_id = self.venue_id

        invitation_id = super_invitation_id + '/Country_Fees'
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id, support_group_id],
            signatures = [venue_id],
            readers = [venue_id, support_group_id],
            writers = [venue_id],
            preprocess = self.get_process_content('workflow_process/edit_submission_fee_country_fees_pre_process.py'),
            edit = {
                'signatures': {
                    'param': {
                        'items': [
                            { 'value': self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs'), 'optional': True },
                            { 'value': support_group_id, 'optional': True }
                        ]
                    }
                },
                'readers': [venue_id, support_group_id],
                'writers': [venue_id],
                'content': {
                    'country_fees': {
                        'description': 'Fees by country, from ISO 3166-1 alpha-2 codes to fees from 0 to the full amount, in the minor unit of the currency, for example {"ET": 0, "IN": 1000}. A submission whose authors all list institutions, all in countries of this table, pays the highest of those countries\' fees, and any other submission pays the full amount. Enter {"delete": true} to remove the table, so every submission pays the full amount. Fees that are already paid or waived, and payments already in progress, keep the amount they were started with.',
                        'value': {
                            'param': {
                                'type': 'json'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'country_fees': {
                            'value': '${4/content/country_fees/value}'
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_llm_chat_settings_invitation(self, super_invitation_id, include_reply_invitations=False, llm_models=None):

        venue_id = self.venue_id

        invitation_id = super_invitation_id + '/Settings'

        # the models of the venue replace the default ones, and the first one is the default
        llm_models = llm_models or ['claude-sonnet-4-6', 'claude-sonnet-5-5', 'claude-haiku-5-5', 'gemini-2.5-flash', 'gpt-6-astra', 'gpt-6.1-sol', 'gpt-6-luna']
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [self.get_content_value('program_chairs_id', f'{venue_id}/Program_Chairs')],
                'readers': [venue_id],
                'writers': [venue_id],
                'content' :{
                    'llm_api_key': {
                        'order': 1,
                        'description': 'Key of the LLM gateway. Set a budget on the key in the gateway to cap what the venue spends. The history of this step keeps the previous keys, so revoke a key in the gateway when you replace it.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'regex': '.+'
                            }
                        }
                    },
                    'llm_base_url': {
                        'order': 2,
                        'description': 'URL of the LLM gateway. The key, the submissions and the messages are sent to it, so it must use https.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'regex': '^https://.+',
                                'mismatchError': 'must be an https URL, e.g. https://litellm.openreview.net',
                                'default': 'https://litellm.openreview.net'
                            }
                        }
                    },
                    'llm_model': {
                        'order': 3,
                        'description': 'Model that answers the messages. Each chat is created with this model, changing it does not change the existing chats.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'enum': llm_models,
                                'default': llm_models[0],
                                'input': 'radio'
                            }
                        }
                    },
                    'llm_prompt': {
                        'order': 4,
                        'description': 'Instructions for the model.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'maxLength': 200000,
                                'input': 'textarea'
                            }
                        }
                    },
                    'llm_token_limit': {
                        'order': 5,
                        'description': 'Maximum number of tokens the assistant can use in each chat, one committee member on one submission. The tokens read from the prompt cache are not counted, so the limit does not cap what the venue spends: set a budget on the key in the gateway for that. Each chat is created with this limit, changing it does not change the existing chats.',
                        'value': {
                            'param': {
                                'type': 'integer',
                                'minimum': 0,
                                'default': 1000000
                            }
                        }
                    },
                    'llm_show_usage': {
                        'order': 6,
                        'description': 'Should the committee members see how much of the token limit they have used? The usage is added at the end of each answer in their chat.',
                        'value': {
                            'param': {
                                'type': 'boolean',
                                'enum': [
                                    { 'value': True, 'description': 'Yes, show the usage to the committee members.' },
                                    { 'value': False, 'description': 'No, the usage is visible to the venue only.' }
                                ],
                                'input': 'radio',
                                'default': False
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'llm_api_key': {
                            'value': '${4/content/llm_api_key/value}',
                            'readers': [venue_id]  # make sure llm_api_key is private
                        },
                        'llm_base_url': {
                            'value': '${4/content/llm_base_url/value}'
                        },
                        'llm_model': {
                            'value': '${4/content/llm_model/value}'
                        },
                        'llm_prompt': {
                            'value': '${4/content/llm_prompt/value}'
                        },
                        'llm_token_limit': {
                            'value': '${4/content/llm_token_limit/value}'
                        },
                        'llm_show_usage': {
                            'value': '${4/content/llm_show_usage/value}'
                        }
                    }
                }
            }
        )

        # the chats that get the forum replies, e.g. the reviews, rebuttals and comments for the area chairs
        if include_reply_invitations:
            invitation.edit['content']['llm_reply_invitations'] = {
                'order': 7,
                'description': 'Names of the invitations whose forum replies are sent to the model with the submission, e.g. Official_Review, Author_Rebuttal, Official_Comment. The replies sent are the ones the committee member can read that have the other readers of the chat, e.g. the senior area chairs, as readers too: with Official_Comment, a comment that only these readers can read is sent too. Delete the value to send no forum replies.',
                'value': {
                    'param': {
                        'type': 'string[]',
                        'input': 'text',
                        'regex': r'^\w+$',
                        'mismatchError': 'must be invitation names with underscores instead of spaces, e.g. Official_Review',
                        'deletable': True
                    }
                }
            }
            invitation.edit['invitation']['content']['llm_reply_invitations'] = {
                'value': '${4/content/llm_reply_invitations/value}'
            }

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_track_invitation(self, group_id, track_options=[]):

        venue_id = self.venue_id

        invitation_id = f'{group_id}/-/Track'
        pretty_committee_name = group_id.split('/')[-1].replace('_', ' ')

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'track': {
                        'order': 1,
                        'description': f'Which submission track should {pretty_committee_name} be restricted to? Leave empty for the group to consider every submission.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'enum': track_options,
                                'optional': True,
                                'deletable': True
                            }
                        }
                    }
                },
                'group': {
                    'id': group_id,
                    'content': {
                        'track': { 'value': '${4/content/track/value?}' }
                    }
                }
            },
            process = self.get_process_content('workflow_process/committee_track_process.py')
        )

        self.save_invitation(invitation, replacement=True)
        return invitation

    def set_edit_reviewer_reassignment_invitation(self, group_id, area_chairs_name=None, reviewers_name=None, reviewer_roles=None):

        venue_id = self.venue_id

        invitation_id = f'{group_id}/-/Reviewer_Reassignment'
        area_chairs_name = area_chairs_name or self.get_content_value('area_chairs_name')
        pretty_ac_name = area_chairs_name.replace('_', ' ')
        reviewers_name = reviewers_name or self.get_content_value('reviewers_name')
        pretty_reviewers_name = reviewers_name.replace('_', ' ')
        
        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                  'enable_reviewers_reassignment': {
                        'order': 1,
                        'description': f'Would you like to allow {pretty_ac_name} to reassign {pretty_reviewers_name} to submissions? Make sure there are deployed or proposed assignments created before enabling this option.',
                        'value': {
                            'param': {
                                'type': 'boolean',
                                'enum': [True, False]
                            }
                        }
                    },
                  'reviewers_name': {
                        'order': 2,
                        'description': f'Which group of reviewers should {pretty_ac_name} be able to edit assignments for?',
                        'value': {
                            'param': {
                                'type': 'string',
                                'enum': reviewer_roles if reviewer_roles else [reviewers_name],
                                'default': reviewers_name,
                                'optional': True
                            }
                        }
                    },
                  'reviewers_proposed_assignment_title': {
                        'order': 3,
                        'description': f'If you would like {pretty_ac_name} to edit proposed assignments, enter the title of the matching they should edit. Leave empty for them to edit deployed assignments.',
                        'value': {
                            'param': {
                                'type': 'string',
                                'optional': True,
                                'deletable': True
                            }
                        }
                    }
                },
                'group': {
                    'id': group_id,
                    'content': {
                        'enable_reviewers_reassignment': { 'value': '${4/content/enable_reviewers_reassignment/value}'},
                        'reviewers_name': { 'value': '${4/content/reviewers_name/value?}'},
                        'reviewers_proposed_assignment_title': { 'value': '${4/content/reviewers_proposed_assignment_title/value?}'}
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)

    def set_edit_reveal_authors(self, super_invitation_id, process_file=None):

        venue_id = self.venue_id
        invitation_id = f'{super_invitation_id}/Reveal_Authors'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'reveal_author_identities': {
                        'description': 'Select whether you want to reveal the author identities to the readers of the submissions. If you select False, author identities will remain visible only to the program chairs and the paper authors.',
                        'value': {
                            'param': {
                                'type': 'boolean'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': super_invitation_id,
                    'signatures': [venue_id],
                    'content': {
                        'reveal_author_identities': {
                            'value': '${4/content/reveal_author_identities/value}'
                        }
                    }
                }
            }
        )

        if process_file:
            invitation.process = self.get_process_content(process_file)

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_edit_max_reviewers_assigned_invitation(self, group_id):

        venue_id = self.venue_id

        invitation_id = f'{group_id}/-/Submission_Max_Reviewers'

        invitation = Invitation(
            id = invitation_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'submission_assignment_max_reviewers': {
                        'order': 1,
                        'description': 'What is the maximum number of reviewers that can be assigned to a submission?',
                        'value': {
                            'param': {
                                'type': 'integer',
                                'minimum': 0
                            }
                        }
                    }
                },
                'group': {
                    'id': group_id,
                    'content': {
                        'submission_assignment_max_reviewers': { 'value': '${4/content/submission_assignment_max_reviewers/value}'}
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)