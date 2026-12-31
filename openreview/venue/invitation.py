import csv
import datetime
import inspect
import json
import os
import time
import re
from openreview.api import Invitation
from openreview.api import Note
from openreview.stages import *
from openreview.workflows import EditInvitationsBuilder
from .. import tools
from openreview.venue_request.process.ithenticate_eula_process import process as iThenticate_eula_process_function

SHORT_BUFFER_MIN = 30
LONG_BUFFER_DAYS = 10

# Each visible workflow invitation declares which timeline stage it belongs to through the
# `workflow_stage_name` content field. The UI groups all invitations that share the same
# value and renders each group as a stage in the timeline (the stage name is pretty-printed
# for display). The groups are sorted by the position of their stage name in the
# `workflow_stages` array stored in the venue group content; stage names missing from the
# array are placed at the end. Venue organizers can add a new stage by passing a new
# `workflow_stage_name` to `venue.create_custom_stage`, optionally choosing its position
# in the timeline with `workflow_stage_insert_after`.

# Default timeline order of the workflow stages, seeded into the venue group content as
# `workflow_stages` when the venue is deployed.
DEFAULT_WORKFLOW_STAGE_ORDER = [
    'recruitment',
    'submission',
    'bidding',
    'assignment',
    'reviewing',
    'discussion',
    'meta_review',
    'decision',
    'camera_ready',
    'public_release',
    'statistics',
]

# Stages whose invitations belong to a specific committee role. The timeline shows one
# group per role ('recruitment - Reviewers', 'recruitment - Area_Chairs', ...); invitations
# in these stages that are not scoped to a role group keep the generic stage name.
ROLE_SCOPED_WORKFLOW_STAGES = (
    'recruitment',
    'bidding',
    'assignment',
    'statistics',
)

def get_workflow_stage_order(venue):
    '''Expand the default stage order into this venue's timeline order: each role-scoped
    stage keeps its generic entry followed by one entry per committee role, senior roles
    first to match the usual chronology.'''
    roles = []
    if venue.use_senior_area_chairs:
        roles.extend(venue.senior_area_chair_roles)
    if venue.use_area_chairs:
        roles.extend(venue.area_chair_roles)
    roles.extend(venue.reviewer_roles)
    order = []
    for stage in DEFAULT_WORKFLOW_STAGE_ORDER:
        order.append(stage)
        if stage in ROLE_SCOPED_WORKFLOW_STAGES:
            order.extend(f'{stage} - {role}' for role in roles)
    return order

# Stage assignment for invitations whose name is fixed regardless of stage configuration.
# Stage objects with configurable names (review, comment, decision, ...) are resolved
# dynamically in `InvitationBuilder.get_workflow_stage_map`.
STATIC_WORKFLOW_STAGE_BY_NAME = {
    'Recruitment': 'recruitment',
    'Submission': 'submission',
    'Submission_Change_Before_Bidding': 'bidding',
    'Submission_Change_Before_Reviewing': 'reviewing',
    'Conflict': 'assignment',
    'Affinity_Score': 'assignment',
    'Assignment': 'assignment',
    'Submission_Group': 'assignment',
    'Bid': 'bidding',
    'Review_Count': 'statistics',
    'Review_Assignment_Count': 'statistics',
    'Review_Days_Late_Sum': 'statistics',
    'Review_Days_Late_Count': 'statistics',
    'Discussion_Reply_Count': 'statistics',
    'Meta_Review_Count': 'statistics',
    'Meta_Review_Assignment_Count': 'statistics',
    'Meta_Review_Days_Late_Count': 'statistics',
}

class InvitationBuilder(object):

    def __init__(self, venue, update_wait_time=5000):
        self.client = venue.client
        self.venue = venue
        self.venue_id = venue.venue_id
        self.update_wait_time = 1000 if 'localhost' in venue.client.baseurl else update_wait_time
        self.spleep_time_for_logs = 0.5 if 'localhost' in venue.client.baseurl else 10
        self.update_date_string = "#{4/mdate} + " + str(self.update_wait_time)
        self.invitation_edit_process = '''def process(client, invitation):
    meta_invitation = client.get_invitation("''' + self.venue.get_meta_invitation_id() + '''")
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
    meta_invitation = client.get_invitation("''' + self.venue.get_meta_invitation_id() + '''")
    script = meta_invitation.content["group_edit_script"]['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime,
        'date_index': date_index
    }
    exec(script, funcs)
    funcs['process'](client, invitation)
'''

    def _should_update_meta_invitation(self, invitation):
        if 'invitation_edit_script' not in invitation.content or 'group_edit_script' not in invitation.content:
            return True
        if invitation.content['invitation_edit_script']['value'] != self.get_process_content('process/invitation_edit_process.py'):
            return True
        if invitation.content['group_edit_script']['value'] != self.get_process_content('process/group_edit_process.py'):
            return True
        if self.venue.support_user not in invitation.invitees or self.venue.support_user not in invitation.readers:
            return True

    def get_workflow_stage_map(self):
        '''Return a mapping from workflow invitation name to its `workflow_stage_name`.

        Combines the fixed-name assignments in STATIC_WORKFLOW_STAGE_BY_NAME with the
        names of the currently configured stage objects, so that renaming a stage (e.g.
        a custom Official_Review name) keeps the grouping correct.
        '''
        venue = self.venue
        stage_map = dict(STATIC_WORKFLOW_STAGE_BY_NAME)

        for bid_stage in (venue.bid_stages or []):
            stage_map[bid_stage.name] = 'bidding'
        for registration_stage in (venue.registration_stages or []):
            stage_map[registration_stage.name] = 'recruitment'
        if venue.submission_stage:
            stage_map[venue.submission_stage.name] = 'submission'
            stage_map[venue.submission_stage.withdrawal_name] = 'reviewing'
            stage_map[venue.submission_stage.desk_rejection_name] = 'reviewing'
        if venue.review_stage:
            stage_map[venue.review_stage.name] = 'reviewing'
        if venue.comment_stage:
            stage_map[venue.comment_stage.official_comment_name] = 'discussion'
            stage_map[venue.comment_stage.public_name] = 'discussion'
        if venue.review_rebuttal_stage:
            stage_map[venue.review_rebuttal_stage.name] = 'discussion'
        if venue.meta_review_stage:
            stage_map[venue.meta_review_stage.name] = 'meta_review'
            if venue.use_senior_area_chairs:
                sac_acronym = ''.join([s[0].upper() for s in venue.senior_area_chairs_name.split('_')])
                stage_map[f'{venue.meta_review_stage.name}_{sac_acronym}_Revision'] = 'meta_review'
        if venue.decision_stage:
            stage_map[venue.decision_stage.name] = 'decision'
        if venue.submission_revision_stage:
            stage_map[venue.submission_revision_stage.name] = getattr(venue.submission_revision_stage, 'workflow_stage_name', None) or 'camera_ready'
        if venue.submission_stage:
            stage_map[f'Full_{venue.submission_stage.name}'] = 'submission'
        if venue.custom_stage and getattr(venue.custom_stage, 'workflow_stage_name', None):
            stage_map[venue.custom_stage.name] = venue.custom_stage.workflow_stage_name

        return stage_map

    def get_workflow_stage_name(self, invitation_id):
        '''Resolve the `workflow_stage_name` for an invitation from its id, or None. Role-scoped
        stages are suffixed with the role group the invitation belongs to.'''
        if not invitation_id or '/-/' not in invitation_id:
            return None
        group_id, _, invitation_name = invitation_id.partition('/-/')
        stage_name = self.get_workflow_stage_map().get(invitation_name)
        if stage_name in ROLE_SCOPED_WORKFLOW_STAGES and group_id.startswith(self.venue_id + '/'):
            role = group_id[len(self.venue_id) + 1:]
            return f'{stage_name} - {role}'
        return stage_name

    def update_domain_workflow_stages(self, workflow_stage_name, insert_after=None):
        '''Insert a stage name into the `workflow_stages` array of the venue group, which
        defines the order in which the timeline UI renders the stage groups.

        No-op if the venue group has no `workflow_stages` content or the stage is already
        listed. The stage is placed right after `insert_after` when that stage is present,
        appended at the end otherwise.'''
        domain_group = self.client.get_group(self.venue_id)
        workflow_stages = domain_group.get_content_value('workflow_stages')
        if workflow_stages is None or workflow_stage_name in workflow_stages:
            return

        if insert_after in workflow_stages:
            workflow_stages.insert(workflow_stages.index(insert_after) + 1, workflow_stage_name)
        else:
            workflow_stages.append(workflow_stage_name)

        self.client.post_group_edit(
            invitation=self.venue.get_meta_invitation_id(),
            readers=[self.venue_id],
            writers=[self.venue_id],
            signatures=[self.venue_id],
            group=openreview.api.Group(
                id=self.venue_id,
                content={ 'workflow_stages': { 'value': workflow_stages } }
            )
        )

    def save_invitation(self, invitation, replacement=None):
        # Stamp the workflow stage so the timeline UI can group invitations by stage.
        # Only done for template-related workflows; unknown invitations are left untouched.
        if self.venue.is_template_related_workflow():
            workflow_stage_name = self.get_workflow_stage_name(invitation.id)
            if workflow_stage_name:
                if invitation.content is None:
                    invitation.content = {}
                invitation.content.setdefault('workflow_stage_name', { 'value': workflow_stage_name })

        self.client.post_invitation_edit(invitations=self.venue.get_meta_invitation_id(),
            readers=[self.venue_id],
            writers=[self.venue_id],
            signatures=[self.venue_id],
            replacement=replacement,
            invitation=invitation
        )
        invitation = self.client.get_invitation(invitation.id)

        if invitation.date_processes and len(invitation.date_processes[0].get('dates', [])) > 1 and self.update_date_string == invitation.date_processes[0]['dates'][1]:
            expected_statuses = ['error', 'ok']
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
        invitation = tools.get_invitation(self.client, id = invitation_id)

        if invitation:
            now = tools.datetime_millis(datetime.datetime.now())
            self.save_invitation(invitation=Invitation(id=invitation.id,
                    cdate=now if (invitation.cdate and invitation.cdate > now) else None,
                    duedate=now if (invitation.duedate and invitation.duedate > now) else None,
                    expdate=now,
                    signatures=[self.venue_id]
                )
            )

    def unexpire_invitation(self, invitation_id):
        invitation = tools.get_invitation(self.client, id = invitation_id)

        if invitation:
            self.save_invitation(invitation=Invitation(id=invitation.id,
                    expdate={ "delete": True },
                    signatures=[self.venue_id]
                )
            )            

    def get_process_content(self, file_path):
        process = None
        with open(os.path.join(os.path.dirname(__file__), file_path)) as f:
            process = f.read()
            return process

    def set_meta_invitation(self):
        venue_id=self.venue_id
        meta_invitation = openreview.tools.get_invitation(self.client, self.venue.get_meta_invitation_id())

        if meta_invitation is None or self._should_update_meta_invitation(meta_invitation):
            self.client.post_invitation_edit(invitations=None,
                readers=[venue_id],
                writers=[venue_id],
                signatures=['~Super_User1'],
                invitation=Invitation(id=self.venue.get_meta_invitation_id(),
                    invitees=[venue_id, self.venue.support_user],
                    readers=[venue_id, self.venue.support_user],
                    signatures=['~Super_User1'],
                    content={
                        'invitation_edit_script': {
                            'value': self.get_process_content('process/invitation_edit_process.py')
                        },
                        'group_edit_script': {
                            'value': self.get_process_content('process/group_edit_process.py')
                        }
                    },
                    edit=True
                )
            )

    def set_submission_invitation(self):
        venue_id = self.venue_id
        submission_stage = self.venue.submission_stage
        submission_license = self.venue.submission_license
        commitments_venue = submission_stage.commitments_venue

        content = submission_stage.get_content(api_version='2', conference=self.venue, venue_id=self.venue.get_submission_venue_id(), include_field_readers=True)

        if submission_stage.unified_authors:
            edit_authors_ref = '${2/note/content/authors/value/*/username}'
            note_authors_ref = '${2/content/authors/value/*/username}'
        else:
            edit_authors_ref = '${2/note/content/authorids/value}'
            note_authors_ref = '${2/content/authorids/value}'

        edit_readers = ['everyone'] if submission_stage.create_groups else [venue_id, edit_authors_ref]
        note_readers = ['everyone'] if submission_stage.create_groups else [venue_id, note_authors_ref]

        submission_id = submission_stage.get_submission_id(self.venue)
        submission_cdate = tools.datetime_millis(submission_stage.start_date if submission_stage.start_date else datetime.datetime.now())
        submission_duedate = tools.datetime_millis(submission_stage.due_date) if submission_stage.due_date else None

        if submission_duedate and submission_cdate > submission_duedate:
            submission_cdate = submission_duedate

        submission_invitation = Invitation(
            id=submission_id,
            description = submission_stage.description if submission_stage.description else { 'delete': True },
            invitees = ['~'],
            signatures = [venue_id] if not commitments_venue else ['~Super_User1'],
            readers = ['everyone'],
            writers = [venue_id],
            cdate = submission_cdate,
            duedate = submission_duedate,
            expdate = tools.datetime_millis(submission_stage.exp_date) if submission_stage.exp_date else None,
            humanVerificationRequired = tools.DEFAULT_HUMAN_VERIFICATION,
            content = {
                'submission_email_template': {
                    'value': f'''Your submission to {self.venue.short_name} has been {{{{action}}}}.

Submission Number: {{{{note_number}}}}

Title: {{{{note_title}}}}{{{{note_authors}}}} {{{{note_abstract}}}}

To view your submission, click here: https://openreview.net/forum?id={{{{note_forum}}}}'''
                }
            },
            edit = {
                'signatures': {
                    'param': {
                        'items': [
                            { 'prefix': '~.*', 'optional': True },
                            { 'value': self.venue.get_program_chairs_id(), 'optional': True }
                        ]
                    }
                },
                'readers': edit_readers,
                'writers': [venue_id, edit_authors_ref],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'note': {
                    'id': {
                        'param': {
                            'withVenueid': self.venue.get_submission_venue_id(),
                            'optional': True
                        }
                    },
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'signatures': [ '${3/signatures}' ],
                    'readers': note_readers,
                    'writers': [venue_id, note_authors_ref],
                    'content': content
                }
            },
            process=self.get_process_content('process/submission_process.py')
        )

        # Set license for all submissions or allow authors to set license
        if submission_license:
            if isinstance(submission_license, str): # Existing venues have license as a string
                submission_invitation.edit['note']['license'] = submission_license
            elif len(submission_license) == 1:
                submission_invitation.edit['note']['license'] = submission_license[0]
            elif isinstance(submission_license, dict):
                submission_invitation.edit['note']['license'] = {
                    "param": {
                        "enum": [ submission_license ]
                    }
                }
            else:
                license_options = [ { "value": license, "description": license } for license in submission_license ]
                submission_invitation.edit['note']['license'] = {
                    "param": {
                        "enum": license_options
                    }
                }

        if commitments_venue:
            submission_invitation.preprocess=self.get_process_content('process/submission_commitments_preprocess.py')

        if self.venue.is_template_related_workflow():
            submission_invitation.content['users_to_notify'] = {
                'value': ['submission_authors'] # by default only authors are notified
            }
            submission_invitation.instructions = 'Configure the contents of the article submission form, the email notification sent for when a new submission is posted, and the time when the article submission will open (activation) and the article submission due date. By default, the expiration date is set to 30 minutes after the due date.'
        else:
            submission_invitation.content['email_authors'] = { 'value': True }
            submission_invitation.content['email_program_chairs'] = { 'value': self.venue.submission_stage.email_pcs }

        submission_invitation = self.save_invitation(submission_invitation, replacement=False)
        
        if self.venue.is_template_related_workflow():
            cdate = submission_cdate-1800000 # 3o min before cdate

            edit_invitations_builder = EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_submission_content_invitation('../workflows/workflow_process/edit_submission_content_process.py', due_date=cdate)
            edit_invitations_builder.set_edit_submission_notification_invitation(due_date=cdate)
            edit_invitations_builder.set_edit_submission_dates_invitation('../workflows/workflow_process/edit_submission_deadline_process.py', preprocess_file='../workflows/workflow_process/edit_submission_dates_preprocess.py', due_date=cdate)

    def set_submission_deletion_invitation(self, submission_revision_stage):

        venue_id = self.venue_id
        invitation_name = 'Deletion'
        revision_stage = submission_revision_stage
        deletion_invitation_id = self.venue.get_invitation_id(invitation_name)
        deletion_cdate = tools.datetime_millis(revision_stage.start_date if revision_stage.start_date else datetime.datetime.now())
        deletion_expdate = tools.datetime_millis(revision_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if revision_stage.due_date else None

        invitation = Invitation(id=deletion_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=deletion_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'deletion_process_script': {
                    'value': self.get_process_content('process/submission_deletion_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(invitation_name, '${2/content/noteNumber/value}'),
                    'signatures': [venue_id],
                    'readers': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'writers': [venue_id],
                    'invitees': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'cdate': deletion_cdate,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['deletion_process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'ddate': {
                            'param': {
                                'range': [ 0, 9999999999999 ],
                                'optional': True
                            }
                        },
                        'signatures': {
                            'param': {
                                'items': [
                                    { 'value': self.venue.get_authors_id(number='${7/content/noteNumber/value}'), 'optional': True },
                                    { 'value': self.venue.get_program_chairs_id(), 'optional': True }
                                ]
                            }
                        },
                        'readers': [venue_id, self.venue.get_authors_id(number='${4/content/noteNumber/value}')],
                        'writers': [venue_id, self.venue.get_authors_id(number='${4/content/noteNumber/value}')],
                        'note': {
                            'id': '${4/content/noteId/value}',
                            'ddate': {
                                'param': {
                                    'range': [ 0, 9999999999999 ],
                                    'optional': True,
                                    'deletable': True
                                }
                            }
                        }
                    }
                }
            }
        )

        if deletion_expdate:
            invitation.edit['invitation']['expdate'] = deletion_expdate

        self.save_invitation(invitation, replacement=False)

        expire_invitation = Invitation (
            id=self.venue.get_invitation_id('Deletion_Expiration'),
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'invitation': {
                    'id': {
                        'param': {
                            'regex': self.venue.get_paper_group_prefix()
                        }
                    },
                    'signatures': [venue_id],
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'deletable': True
                        }
                    }
                }
            }
        )

        self.save_invitation(expire_invitation, replacement=True)
        return invitation

    def set_post_submission_invitation(self, source=None):

        if self.venue.is_template_related_workflow():
            return

        venue_id = self.venue_id
        submission_stage = self.venue.submission_stage

        submission_id = submission_stage.get_submission_id(self.venue)
        post_submission_id = self.venue.get_post_submission_id()
        post_submission_cdate = tools.datetime_millis(submission_stage.exp_date) if submission_stage.exp_date else None

        hidden_field_names = submission_stage.get_hidden_field_names()
        note_content = { f: { 'readers': [venue_id, self.venue.get_authors_id('${{4/id}/number}')] } for f in hidden_field_names }

        existing_invitation = openreview.tools.get_invitation(self.client, post_submission_id)
        if existing_invitation and 'content' in existing_invitation.edit['note']:
            for field, value in existing_invitation.edit['note']['content'].items():
                if field not in hidden_field_names and 'readers' in value:
                    note_content[field] = {
                        'readers': { 'param': { 'const': { 'delete': True } } }
                    }

        submission_invitation = Invitation(
            id=post_submission_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            cdate=post_submission_cdate,
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.get_process_content('process/post_submission_process.py')
            }],
            content = {
                'source': {
                    'value': {
                        'venueid': [self.venue.get_submission_venue_id()]
                    }
                }
            },
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id, self.venue.get_authors_id('${{2/note/id}/number}')],
                'writers': [venue_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': submission_id,
                            'optional': True
                        }
                    },
                    'odate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'signatures': [ self.venue.get_authors_id('${{2/id}/number}') ],
                    'readers': submission_stage.get_readers(self.venue, '${{2/id}/number}'),
                    'writers': [venue_id, self.venue.get_authors_id('${{2/id}/number}')],
                }
            }
        )

        if source:
            submission_invitation.content = {
                'source': {
                    'value': source
                }
            }

        note_content['_bibtex'] = {
            'value': {
                'param': {
                    'type': 'string',
                    'maxLength': 200000,
                    'input': 'textarea',
                    'optional': True,
                    'deletable': True
                }
            }
        }

        if note_content:
            submission_invitation.edit['note']['content'] = note_content

        submission_invitation = self.save_invitation(submission_invitation, replacement=False)

    def set_pc_submission_revision_invitation(self):
        venue_id = self.venue_id
        submission_license = self.venue.submission_license
        submission_stage = self.venue.submission_stage
        cdate = tools.datetime_millis(submission_stage.exp_date) if submission_stage.exp_date else None

        submission_id = submission_stage.get_submission_id(self.venue)

        content = submission_stage.get_content(api_version='2', conference=self.venue)

        submission_invitation = Invitation(
            id=self.venue.get_pc_submission_revision_id(),
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            cdate = cdate,
            edit = {
                'signatures': [self.venue.get_program_chairs_id()],
                'readers': [self.venue.get_program_chairs_id(), self.venue.get_authors_id('${2/note/number}')],
                'writers': [venue_id],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': submission_id,
                            'optional': True
                        }
                    },
                    'content': content,
                    'signatures': [self.venue.get_authors_id('${2/number}')]
                }
            },
            process=self.get_process_content('process/pc_submission_revision_process.py')
        )

        # Allow PCs to revise license
        if submission_license:
            if isinstance(submission_license, str):
                submission_invitation.edit['note']['license'] = submission_license
            elif len(submission_license) == 1:
                submission_invitation.edit['note']['license'] = submission_license[0]
            elif isinstance(submission_license, dict):
                submission_invitation.edit['note']['license'] = {
                    'param': {
                        'enum': [submission_license]
                    }
                }
            else:
                license_options = [ { "value": license, "description": license } for license in submission_license ]
                submission_invitation.edit['note']['license'] = {
                    "param": {
                        "enum": license_options
                    }
                }

        submission_invitation = self.save_invitation(submission_invitation, replacement=True)

    def set_review_invitation(self):

        venue_id = self.venue_id
        review_stage = self.venue.review_stage
        # The set of reviewer roles invited to this review invitation. Configured on the
        # ReviewStage to match how assignments were deployed (one Official_Review for
        # multiple roles, or one per role). Falls back to [venue.reviewers_name] for
        # backward compatibility with older callers that don't set this explicitly.
        reviewer_roles = review_stage.submission_reviewer_roles or [self.venue.reviewers_name]
        review_invitation_id = self.venue.get_invitation_id(review_stage.name)
        review_cdate = tools.datetime_millis(review_stage.start_date if review_stage.start_date else datetime.datetime.now())
        review_duedate = tools.datetime_millis(review_stage.due_date) if review_stage.due_date else None
        review_expdate = tools.datetime_millis(review_stage.exp_date) if review_stage.exp_date else None
        if not review_expdate:
            review_expdate = tools.datetime_millis(review_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if review_stage.due_date else None

        content = review_stage.get_content(api_version='2', conference=self.venue)


        invitation = Invitation(id=review_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=review_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'source': {
                    'value': review_stage.get_submission_source(self.venue)
                },
                'rating_field_name': {
                    'value': 'rating'
                },
                'confidence_field_name': {
                    'value': 'confidence'
                },
                'reviewer_roles': {
                    'value': reviewer_roles
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(review_stage.child_invitations_name, '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': [venue_id] + [self.venue.get_reviewers_id(number='${3/content/noteNumber/value}', name=name) for name in reviewer_roles],
                    'writers': [venue_id],
                    'invitees': [venue_id] + [self.venue.get_reviewers_id(number='${3/content/noteNumber/value}', name=name) for name in reviewer_roles],
                    'maxReplies': 1,
                    'cdate': review_cdate,
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in review_stage.get_signatures(self.venue, '${7/content/noteNumber/value}')]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'nonreaders': ['${2/note/nonreaders}'],
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id(review_stage.child_invitations_name, '${6/content/noteNumber/value}'),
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
                            'readers': review_stage.get_readers(self.venue, '${5/content/noteNumber/value}', '${3/signatures}'),
                            'nonreaders': review_stage.get_nonreaders(self.venue, '${5/content/noteNumber/value}'),
                            'writers': [venue_id, '${3/signatures}'],
                            'content': content
                        }
                    }
                }

            }
        )

        if review_stage.process_path:
            invitation.content['review_process_script'] = {
               'value': self.get_process_content(review_stage.process_path)
            }
            invitation.edit['invitation']['process'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['review_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''

        if review_stage.preprocess_path:
            invitation.content['review_preprocess_script'] = {
                'value': self.get_process_content(review_stage.preprocess_path)
            }
            invitation.edit['invitation']['preprocess'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['review_preprocess_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''

        if review_duedate:
            invitation.edit['invitation']['duedate'] = review_duedate

        if review_expdate:
            invitation.edit['invitation']['expdate'] = review_expdate

        if review_stage.description:
            invitation.edit['invitation']['description'] = review_stage.description
        else:
            invitation.edit['invitation']['description'] = { 'param': { 'const': { 'delete': True } } }

        if review_stage.source_submissions_query:
            invitation.content['source']['value']['content'] = review_stage.source_submissions_query

        # the workflow venues don't change the review readers of the submissions flagged for ethics review
        if self.venue.ethics_review_stage and not self.venue.is_template_related_workflow():
            invitation.edit['content']['noteReaders'] = {
                'value': {
                    'param': {
                        'type': 'string[]', 'regex': f'{venue_id}/.*|everyone'
                    }
                }
            }
            invitation.content['review_readers'] = {
                'value': review_stage.get_readers(self.venue, '{number}')
            }
            note_readers = ['${5/content/noteReaders/value}']
            if review_stage.release_to_reviewers in [openreview.stages.ReviewStage.Readers.REVIEWER_SIGNATURE, openreview.stages.ReviewStage.Readers.REVIEWERS_SUBMITTED] and not review_stage.public:
                note_readers.append('${3/signatures}')
            invitation.edit['invitation']['edit']['note']['readers'] = note_readers

        if self.venue.is_template_related_workflow():
            invitation.content['users_to_notify'] = {
                'value': ['program_chairs', 'submission_reviewers']  # by default only program chairs and assigned reviewers are notified
            }
            invitation.description = 'Configure the contents of the official review form (form fields can be added or removed), who can see the reviews, who should be notified when a new review is posted, and set the date/time when the reviewing form is available to reviewers, when reviews are due, and when the reviewing form is no longer available to reviewers.'
        else:
            invitation.content['email_program_chairs'] = { 'value': review_stage.email_pcs}
            invitation.content['email_area_chairs'] = { 'value': True }
            invitation.content['email_reviewers'] = { 'value': True }
            invitation.content['email_authors'] = { 'value': True }

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            content = {
                'rating_field_name': {
                    'value': {
                        'param': {
                            'type': 'string',
                            'regex': '.*',
                            'default': 'rating'
                        }
                    }
                },
                'confidence_field_name': {
                    'value': {
                        'param': {
                            'type': 'string',
                            'regex': '.*',
                            'default': 'confidence'
                        }
                    }
                }
            }
            edit_invitations_builder.set_edit_content_invitation(
                review_invitation_id,
                content,
                process_file='../workflows/workflow_process/edit_review_field_names_process.py',
                preprocess_file='../workflows/workflow_process/edit_review_field_names_pre_process.py')
            edit_invitations_builder.set_edit_reply_readers_invitation(review_invitation_id)
            edit_invitations_builder.set_edit_email_settings_invitation(review_invitation_id)
            edit_invitations_builder.set_edit_dates_invitation(review_invitation_id)

        return invitation

    def set_submission_fee_invitation(self):

        venue_id = self.venue_id
        fee_stage = self.venue.submission_fee_stage
        support_user = self.venue.support_user
        fee_invitation_id = self.venue.get_invitation_id(fee_stage.name)
        waiver_invitation_id = self.venue.get_invitation_id(fee_stage.waiver_name)
        revision_invitation_id = self.venue.get_invitation_id(fee_stage.revision_name)
        fee_cdate = tools.datetime_millis(fee_stage.start_date if fee_stage.start_date else datetime.datetime.now())
        fee_duedate = tools.datetime_millis(fee_stage.due_date)
        fee_expdate = tools.datetime_millis(fee_stage.exp_date)
        amount = fee_stage.amount
        currency = fee_stage.currency
        country_fees = fee_stage.country_fees
        reminder_days = fee_stage.reminder_days

        domain = self.client.get_group(venue_id)
        full_submission_invitation_id = domain.get_content_value('full_submission_invitation_id')
        full_submission_invitation = tools.get_invitation(self.client, full_submission_invitation_id) if full_submission_invitation_id else None
        if full_submission_invitation and full_submission_invitation.ddate:
            full_submission_invitation = None

        if full_submission_invitation:
            deadline_name = 'Full Submission'
            submission_closes = full_submission_invitation.edit['invitation'].get('expdate')
        else:
            deadline_name = 'Submission'
            submission_invitation = tools.get_invitation(self.client, self.venue.get_submission_id())
            submission_closes = submission_invitation.expdate if submission_invitation else None

        if submission_closes and fee_cdate < submission_closes:
            raise openreview.OpenReviewException(f'The submission fee activation date must be later than or equal to the {deadline_name} deadline + grace period (30 minutes). Please update the {deadline_name} dates first or select a later date.')

        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
            raise openreview.OpenReviewException('The submission fee must be a positive integer in the minor unit of the currency: 2000 is 20.00 USD.')

        if currency != 'USD':
            raise openreview.OpenReviewException('The submission fee currency must be USD.')

        if not isinstance(country_fees, dict):
            raise openreview.OpenReviewException('The fees by country must be an object from ISO 3166-1 alpha-2 codes to fees, for example {"ET": 0, "IN": 1000}.')

        for country, fee in country_fees.items():
            if not re.fullmatch('[A-Z]{2}', country):
                raise openreview.OpenReviewException(f'{country} is not an ISO 3166-1 alpha-2 country code.')
            if not isinstance(fee, int) or isinstance(fee, bool) or fee < 0 or fee > amount:
                raise openreview.OpenReviewException(f'The fee of {country} must be an integer from 0 to the full amount, {amount}.')

        if not isinstance(reminder_days, list) or any(not isinstance(days, int) or isinstance(days, bool) or days < 1 for days in reminder_days) or len(set(reminder_days)) < len(reminder_days):
            raise openreview.OpenReviewException('The reminder days must be a list of distinct positive integers, the days before the due date when the authors of unpaid fees are reminded, for example [7, 1].')

        reminder_days = sorted(reminder_days, reverse=True)
        reminder_texts = [f'{days} day' if days == 1 else f'{days} days' for days in reminder_days]
        reminder_when = ', '.join(reminder_texts[:-1]) + ' and ' + reminder_texts[-1] if len(reminder_texts) > 1 else ''.join(reminder_texts)
        if reminder_days:
            reminder_description = f'Authors are reminded by email {reminder_when} before the due date while the fee of their submission is unpaid, and notified when it is paid or waived.'
        else:
            reminder_description = 'Authors are notified by email when the fee of their submission is paid or waived.'

        date_processes = [{
            'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
            'script': self.get_process_content('process/submission_fee_invitation_process.py')
        }]
        if reminder_days:
            date_processes.append({
                'dates': [f'#{{4/edit/invitation/duedate}} - {days * 86400000}' for days in reminder_days],
                'script': self.get_process_content('process/submission_fee_reminder_process.py')
            })

        waiver_invitation = Invitation(id=waiver_invitation_id,
            invitees=[venue_id],
            signatures=[support_user],
            readers=[venue_id, support_user],
            writers=[support_user],
            description='The program chairs waive the submission fee of a submission as an exception, and the venue covers the fee. A waiver is a reply to the submission in its forum, with a comment that gives the reason, and OpenReview support records it right away as a waived payment covered by the venue. OpenReview support also waives the fees that the fees by country waive, without a reply in the forum, by setting the activation date of this invitation, which runs its date process. Only the program chairs and OpenReview support can see the waivers.',
            content={
                'payment_name': {
                    'value': fee_stage.name
                }
            },
            preprocess=self.get_process_content('process/fee_waiver_pre_process.py'),
            process=self.get_process_content('process/fee_waiver_process.py'),
            date_processes=[{
                'dates': ['#{4/cdate}', self.update_date_string],
                'script': self.get_process_content('process/submission_fee_country_waiver_process.py')
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id, support_user],
                'writers': [support_user],
                'note': {
                    'forum': {
                        'param': {
                            'withInvitation': self.venue.get_submission_id()
                        }
                    },
                    'replyto': {
                        'param': {
                            'withInvitation': self.venue.get_submission_id()
                        }
                    },
                    'signatures': [venue_id],
                    'readers': [venue_id, support_user],
                    'writers': [support_user],
                    'content': {
                        'comment': {
                            'order': 1,
                            'description': 'Why the venue covers the submission fee of this submission.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'input': 'textarea'
                                }
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(waiver_invitation, replacement=True)

        revision_invitation = Invitation(id=revision_invitation_id,
            invitees=[support_user],
            signatures=[venue_id],
            readers=[venue_id, support_user],
            writers=[venue_id],
            description='OpenReview support changes the status of an existing payment of this venue by hand through this invitation: from pending to paid after checking a charge for an amount the checkout did not expect, or from paid to refunded after a refund made in the dashboard of the payment processor. Only the status changes, with a comment that gives the reason: the submission and the payer of the payment stay as they were, and OpenReview support signs the edit. Only the program chairs and OpenReview support can see these edits and the comment.',
            edit={
                'signature': { 'param': { 'const': support_user } },
                'readers': [venue_id, support_user],
                'writers': [support_user],
                'payment': {
                    'id': { 'param': { 'regex': '.+' } },
                    'status': { 'param': { 'enum': ['paid', 'refunded'] } },
                    'content': {
                        'comment': {
                            'description': 'The reason for the new status, for example what was checked in the dashboard of the payment processor.',
                            'readers': [venue_id, support_user],
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000
                                }
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(revision_invitation, replacement=True)

        with open(os.path.join(os.path.dirname(__file__), 'webfield/submissionFeesWebfield.js')) as webfield_reader:
            webfield_content = webfield_reader.read()

        invitation = Invitation(id=fee_invitation_id,
            invitees=[venue_id],
            signatures=[venue_id],
            readers=[venue_id, support_user],
            writers=[venue_id],
            cdate=fee_cdate,
            web=webfield_content,
            description=f'After the full submission deadline, the authors of every active submission pay a submission fee through the OpenReview payment processor. The fee of each submission is set from the countries of its authors\' institutions: waived, reduced or the full amount. {reminder_description} Submission fees are non-refundable, and whoever pays accepts it on the checkout page. Payments are visible to the program chairs, the authors of the submission and OpenReview support. Authors can start a payment until the expiration date and have 24 hours to complete it. After that, the venue chooses whether to desk reject the submissions with unpaid fees: the venue is responsible for the fees of the unpaid submissions it keeps.',
            date_processes=date_processes,
            content={
                'amount': {
                    'value': amount
                },
                'currency': {
                    'value': currency
                },
                'waiver_name': {
                    'value': fee_stage.waiver_name
                },
                'revision_name': {
                    'value': fee_stage.revision_name
                },
                'submission_fee_payment_process_script': {
                    'value': self.get_process_content('process/submission_fee_payment_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'amount': {
                        'value': {
                            'param': {
                                'type': 'integer',
                                'minimum': 0
                            }
                        }
                    }
                },
                'replacement': True,
                'invitation': {
                    'id': self.venue.get_invitation_id(fee_stage.name, '${2/content/noteNumber/value}'),
                    'signatures': [venue_id],
                    'readers': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}'), support_user],
                    'writers': [venue_id, support_user],
                    'invitees': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}'), support_user],
                    'cdate': fee_cdate,
                    'duedate': fee_duedate,
                    'expdate': fee_expdate,
                    'process': '''def process_update(client, payment, invitation, existing_payment):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['submission_fee_payment_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process_update'](client, payment, invitation, existing_payment)''',
                    'content': {
                        'terms': {
                            'value': 'I agree to the [OpenReview Terms of Use](https://openreview.net/legal/terms) and understand that submission fees are non-refundable.'
                        }
                    },
                    'edit': {
                        'signature': { 'param': { 'const': support_user } },
                        'readers': [venue_id, self.venue.get_authors_id(number='${4/content/noteNumber/value}'), support_user],
                        'writers': [support_user],
                        'payment': {
                            'note': '${4/content/noteId/value}',
                            'amount': '${4/content/amount/value}',
                            'currency': currency,
                            'status': { 'param': { 'enum': ['pending', 'waived'] } },
                            'signature': { 'param': { 'regex': f'~.*|{support_user}' } },
                            'readers': [venue_id, self.venue.get_authors_id(number='${5/content/noteNumber/value}'), support_user],
                            'writers': [support_user],
                            'transactionId': { 'param': { 'regex': '.*', 'optional': True } },
                            'content': {
                                'comment': {
                                    'description': 'The reason for the status of the payment.',
                                    'readers': [venue_id, support_user],
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 5000,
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

        if country_fees:
            invitation.content['country_fees'] = { 'value': country_fees }

        invitation = self.save_invitation(invitation, replacement=True)

        self.client.post_group_edit(
            invitation=self.venue.get_meta_invitation_id(),
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            group=openreview.api.Group(
                id=venue_id,
                content={
                    'submission_fee_payment_id': { 'value': fee_invitation_id }
                }
            )
        )

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
            edit_invitations_builder.set_edit_dates_invitation(fee_invitation_id, preprocess_file='workflow_process/edit_submission_fee_dates_pre_process.py')
            edit_invitations_builder.set_edit_payment_amount_invitation(fee_invitation_id)
            edit_invitations_builder.set_edit_payment_country_fees_invitation(fee_invitation_id, support_user)

        return invitation

    def update_review_invitations(self):

        source_submissions_query_mapping = self.venue.source_submissions_query_mapping
        if not source_submissions_query_mapping:
            source_submissions_query_mapping = {
                self.venue.review_stage.name: None
            }

        for stage_name in source_submissions_query_mapping.keys():

            print('Updating invitation:', stage_name)

            invitation = openreview.tools.get_invitation(self.client, self.venue.get_invitation_id(stage_name))
            if invitation:

                note_readers = ['${5/content/noteReaders/value}']

                review_readers = invitation.edit['invitation']['edit']['note']['readers']
                review_readers = [reader.replace('${5/content/noteNumber/value}', '{number}') for reader in review_readers]
                if '${5/content/noteReaders/value}' in review_readers:
                    if '${3/signatures}' in review_readers:
                        note_readers.append('${3/signatures}')
                    review_readers = []
                else:
                    if '${3/signatures}' in review_readers:
                        note_readers.append('${3/signatures}')
                        review_readers.remove('${3/signatures}')

                review_invitation = Invitation(id=invitation.id,
                    edit={
                        'content': {
                            'noteReaders': {
                                'value': {
                                    'param': {
                                        'type': 'string[]', 'regex': f'{self.venue_id}/.*|everyone'
                                    }
                                }
                            }
                        },
                        'invitation': {
                            'edit': {
                                'note': {
                                    'readers': note_readers
                                }
                            }
                        }
                    }
                )
                if review_readers:
                    review_invitation.content = {
                        'review_readers': {
                            'value': review_readers
                        }
                    }

                self.client.post_invitation_edit(invitations=self.venue.get_meta_invitation_id(),
                    signatures=[self.venue_id],
                    replacement=False,
                    invitation=review_invitation
                )

    def update_meta_review_invitations(self):

        if not self.venue.meta_review_stage:
            return

        stage_name = self.venue.meta_review_stage.name

        print('Updating invitation:', stage_name)

        invitation = openreview.tools.get_invitation(self.client, self.venue.get_invitation_id(stage_name))
        if invitation:

            note_readers = ['${5/content/noteReaders/value}']

            review_readers = invitation.edit['invitation']['edit']['note']['readers']
            review_readers = [reader.replace('${5/content/noteNumber/value}', '{number}') for reader in review_readers]
            if '${5/content/noteReaders/value}' in review_readers:
                if '${3/signatures}' in review_readers:
                    note_readers.append('${3/signatures}')
                review_readers = []
            else:
                if '${3/signatures}' in review_readers:
                    note_readers.append('${3/signatures}')
                    review_readers.remove('${3/signatures}')

            meta_review_invitation = Invitation(id=invitation.id,
                edit={
                    'content': {
                        'noteReaders': {
                            'value': {
                                'param': {
                                    'type': 'string[]', 'regex': f'{self.venue_id}/.*|everyone'
                                }
                            }
                        }
                    },
                    'invitation': {
                        'edit': {
                            'note': {
                                'readers': note_readers
                            }
                        }
                    }
                }
            )
            if review_readers:
                meta_review_invitation.content = {
                    'review_readers': {
                        'value': review_readers
                    }
                }

            self.client.post_invitation_edit(invitations=self.venue.get_meta_invitation_id(),
                signatures=[self.venue_id],
                replacement=False,
                invitation=meta_review_invitation
            )

    def set_review_rebuttal_invitation(self):

        venue_id = self.venue_id
        review_rebuttal_stage = self.venue.review_rebuttal_stage
        review_rebuttal_invitation_id = self.venue.get_invitation_id(review_rebuttal_stage.name)
        review_rebuttal_cdate = tools.datetime_millis(review_rebuttal_stage.start_date if review_rebuttal_stage.start_date else datetime.datetime.now())
        review_rebuttal_duedate = tools.datetime_millis(review_rebuttal_stage.due_date) if review_rebuttal_stage.due_date else None
        review_rebuttal_expdate = tools.datetime_millis(review_rebuttal_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if review_rebuttal_stage.due_date else None

        content = review_rebuttal_stage.get_content(api_version='2', conference=self.venue)

        paper_invitation_id = self.venue.get_invitation_id(name=review_rebuttal_stage.name, number='${2/content/noteNumber/value}')
        with_invitation = self.venue.get_invitation_id(name=review_rebuttal_stage.name, number='${6/content/noteNumber/value}')
        reply_to = '${4/content/noteId/value}'

        if not review_rebuttal_stage.single_rebuttal and not review_rebuttal_stage.unlimited_rebuttals:
            submission_prefix = venue_id + '/' + self.venue.submission_stage.name + '${2/content/noteNumber/value}/'
            review_prefix = self.venue.review_stage.name + '${2/content/replyNumber/value}'
            paper_invitation_id = self.venue.get_invitation_id(name=review_rebuttal_stage.name, prefix=submission_prefix+review_prefix)
            submission_prefix = venue_id + '/' + self.venue.submission_stage.name + '${6/content/noteNumber/value}/'
            review_prefix = self.venue.review_stage.name + '${6/content/replyNumber/value}'
            with_invitation = self.venue.get_invitation_id(name=review_rebuttal_stage.name, prefix=submission_prefix+review_prefix)
            reply_to = '${4/content/replyto/value}'

        if review_rebuttal_stage.unlimited_rebuttals:
            reply_to = {
                'param': {
                    'withForum': '${6/content/noteId/value}'
                }
            }

        invitation = Invitation(id=review_rebuttal_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=review_rebuttal_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content = {
                'review_rebuttal_process_script': {
                    'value': self.get_process_content('process/review_rebuttal_process.py')
                },
                'reply_to': {
                    'value': 'reviews' if not review_rebuttal_stage.single_rebuttal and not review_rebuttal_stage.unlimited_rebuttals else 'forum'
                },
                'email_program_chairs': {
                    'value': review_rebuttal_stage.email_pcs
                },
                'email_area_chairs': {
                    'value': review_rebuttal_stage.email_acs
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': paper_invitation_id,
                    'signatures': [venue_id],
                    'readers': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'writers': [venue_id],
                    'minReplies': 1,
                    'invitees': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'cdate': review_rebuttal_cdate,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['review_rebuttal_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [{ 'value': self.venue.get_authors_id(number='${7/content/noteNumber/value}') }]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': with_invitation,
                                    'optional': True
                                }
                            },
                            'forum': '${4/content/noteId/value}',
                            'replyto': reply_to,
                            'ddate': {
                                'param': {
                                    'range': [ 0, 9999999999999 ],
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'signatures': ['${3/signatures}'],
                            'readers': review_rebuttal_stage.get_invitation_readers(self.venue, '${5/content/noteNumber/value}'),
                            'writers': [venue_id, '${3/signatures}'],
                            'content': content
                        }
                    }
                }
            }
        )

        if not review_rebuttal_stage.unlimited_rebuttals:
            invitation.edit['invitation']['maxReplies'] = 1

        if review_rebuttal_duedate:
            invitation.edit['invitation']['duedate'] = review_rebuttal_duedate

        if review_rebuttal_expdate:
            invitation.edit['invitation']['expdate'] = review_rebuttal_expdate

        if not review_rebuttal_stage.single_rebuttal and not review_rebuttal_stage.unlimited_rebuttals:
            invitation.edit['content']['replyNumber'] = {
                'value': {
                    'param': {
                        'type': 'integer',
                        'optional': True
                    }
                }
            }
            invitation.edit['content']['replyto'] = {
                'value': {
                    'param': {
                        'type': 'string',
                        'optional': True
                    }
                }
            }

        if self.venue.is_template_related_workflow():
            invitation.content['users_to_notify'] = {
                'value': ['submission_reviewers', 'submission_authors']
            }
            invitation.description = 'Configure the contents of the author rebuttal form (form fields can be added or removed), who can see the rebuttals, who should be notified when a new rebuttal is posted, and set the date/time when the rebuttal form is available to authors, when rebuttals are due, and when the rebuttal form is no longer available to authors. Enable authors to submit a single rebuttal per submission.'
        else:
            invitation.content['email_program_chairs'] = { 'value': review_rebuttal_stage.email_pcs }
            invitation.content['email_area_chairs'] = { 'value': review_rebuttal_stage.email_acs }
            invitation.content['email_reviewers'] = { 'value': True }
            invitation.content['email_authors'] = { 'value': True }

        self.save_invitation(invitation, replacement=True)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_content_invitation(review_rebuttal_invitation_id)
            edit_invitations_builder.set_edit_reply_readers_invitation(review_rebuttal_invitation_id, include_signatures=False, include_authors=True)
            edit_invitations_builder.set_edit_email_settings_invitation(review_rebuttal_invitation_id)
            edit_invitations_builder.set_edit_dates_invitation(review_rebuttal_invitation_id)

        return invitation

    def set_meta_review_invitation(self):

        venue_id = self.venue_id
        meta_review_stage = self.venue.meta_review_stage
        meta_review_invitation_id = self.venue.get_invitation_id(meta_review_stage.name)
        meta_review_cdate = tools.datetime_millis(meta_review_stage.start_date if meta_review_stage.start_date else datetime.datetime.now())
        meta_review_duedate = tools.datetime_millis(meta_review_stage.due_date) if meta_review_stage.due_date else None
        meta_review_expdate = tools.datetime_millis(meta_review_stage.exp_date) if meta_review_stage.exp_date else None
        if not meta_review_expdate:
            meta_review_expdate = tools.datetime_millis(meta_review_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if meta_review_stage.due_date else None

        content = meta_review_stage.get_content(api_version='2', conference=self.venue)


        invitation = Invitation(id=meta_review_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=meta_review_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content = {
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                    }
                },
                'recommendation_field_name': {
                    'value': 'recommendation'
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(meta_review_stage.child_invitations_name, '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': [venue_id, self.venue.get_area_chairs_id(number='${3/content/noteNumber/value}')],
                    'writers': [venue_id],
                    'invitees': [venue_id, self.venue.get_area_chairs_id(number='${3/content/noteNumber/value}')],
                    'noninvitees': [self.venue.get_authors_id(number='${3/content/noteNumber/value}')] + ([self.venue.get_secondary_area_chairs_id('${3/content/noteNumber/value}')] if self.venue.use_secondary_area_chairs else []),
                    'maxReplies': 1,
                    'cdate': meta_review_cdate,
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in meta_review_stage.get_signatures(self.venue, '${7/content/noteNumber/value}')]
                            }
                        },
                        'readers': meta_review_stage.get_readers(self.venue, '${4/content/noteNumber/value}'),
                        'nonreaders': meta_review_stage.get_nonreaders(self.venue, '${4/content/noteNumber/value}'),
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id(meta_review_stage.child_invitations_name, '${6/content/noteNumber/value}'),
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
                            'readers': meta_review_stage.get_readers(self.venue, '${5/content/noteNumber/value}'),
                            'nonreaders': meta_review_stage.get_nonreaders(self.venue, '${5/content/noteNumber/value}'),
                            'writers': meta_review_stage.get_writers(self.venue, '${5/content/noteNumber/value}'),
                            'content': content
                        }
                    }
                }
            }
        )

        if meta_review_stage.process_path:
            invitation.content['metareview_process_script'] = {
               'value': self.get_process_content(meta_review_stage.process_path)
            }
            invitation.edit['invitation']['process'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['metareview_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''

        if meta_review_stage.preprocess_path:
            invitation.content['metareview_preprocess_script'] = {
                'value': self.get_process_content(meta_review_stage.preprocess_path)
            }
            invitation.edit['invitation']['preprocess'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['metareview_preprocess_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''

        if meta_review_duedate:
            invitation.edit['invitation']['duedate'] = meta_review_duedate

        if meta_review_expdate:
            invitation.edit['invitation']['expdate'] = meta_review_expdate

        if meta_review_stage.description:
            invitation.edit['invitation']['description'] = meta_review_stage.description
        else:
            invitation.edit['invitation']['description'] = { 'param': { 'const': { 'delete': True } } }

        if meta_review_stage.source_submissions_query:
            invitation.content['source']['value']['content'] = meta_review_stage.source_submissions_query

        # the workflow venues don't change the meta review readers of the submissions flagged for ethics review
        if self.venue.ethics_review_stage and not self.venue.is_template_related_workflow():
            invitation.edit['content']['noteReaders'] = {
                'value': {
                    'param': {
                        'type': 'string[]', 'regex': f'{venue_id}/.*|everyone'
                    }
                }
            }
            invitation.content['review_readers'] = {
                'value': meta_review_stage.get_readers(self.venue, '{number}')
            }
            note_readers = ['${5/content/noteReaders/value}']
            if meta_review_stage.release_to_reviewers in [openreview.stages.MetaReviewStage.Readers.REVIEWERS_SUBMITTED] and not meta_review_stage.public:
                note_readers.append('${3/signatures}')
            invitation.edit['invitation']['edit']['note']['readers'] = note_readers

        if self.venue.is_template_related_workflow():
            invitation.description = 'Configure the contents of the meta review form (form fields can be added or removed), who can see the meta reviews, who should be notified when a new meta review is posted, and set the date/time when the meta reviewing form is available to area chairs, when meta reviews are due, and when the meta reviewing form is no longer available to area chairs.'

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            metareview_content = {
                'recommendation_field_name': {
                    'value': {
                        'param': {
                            'type': 'string',
                            'regex': '.*',
                            'default': 'recommendation'
                        }
                    }
                }
            }
            edit_invitations_builder.set_edit_content_invitation(
                meta_review_invitation_id,
                metareview_content,
                process_file='../workflows/workflow_process/edit_recommendation_field_name_process.py',
                preprocess_file='../workflows/workflow_process/edit_recommendation_field_name_pre_process.py'
                )
            edit_invitations_builder.set_edit_reply_readers_invitation(meta_review_invitation_id)
            # edit_invitations_builder.set_edit_email_settings_invitation(meta_review_invitation_id)
            edit_invitations_builder.set_edit_dates_invitation(meta_review_invitation_id)

        if self.venue.use_senior_area_chairs:
            # Build SAC acronym
            sac_acronym = ''.join([s[0].upper() for s in self.venue.senior_area_chairs_name.split('_')])

            meta_review_sac_edit_invitation_id = self.venue.get_invitation_id(meta_review_stage.name + f'_{sac_acronym}_Revision')
            invitation = Invitation(id=meta_review_sac_edit_invitation_id,
                invitees=[venue_id],
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                cdate=meta_review_cdate,
                date_processes=[{
                    'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                    'script': self.invitation_edit_process
                }],
                content = {
                    'source': {
                        'value': {
                            'venueid': self.venue.get_active_venue_ids(),
                        }
                    } 
                },
                edit={
                    'signatures': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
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
                        'id': self.venue.get_invitation_id(meta_review_stage.child_invitations_name + f'_{sac_acronym}_Revision', '${2/content/noteNumber/value}'),
                        'signatures': [ venue_id ],
                        'readers': [venue_id, self.venue.get_senior_area_chairs_id(number='${3/content/noteNumber/value}')],
                        'writers': [venue_id],
                        'invitees': [venue_id, self.venue.get_senior_area_chairs_id(number='${3/content/noteNumber/value}')],
                        'cdate': meta_review_cdate,
                        'edit': {
                            'signatures': {
                                'param': {
                                    'items': [
                                        { 'value': self.venue.get_senior_area_chairs_id(number='${7/content/noteNumber/value}') }
                                    ]
                                }
                            },
                            'readers': meta_review_stage.get_readers(self.venue, '${4/content/noteNumber/value}'),
                            'nonreaders': meta_review_stage.get_nonreaders(self.venue, '${4/content/noteNumber/value}'),
                            'writers': [venue_id],
                            'note': {
                                'id': {
                                    'param': {
                                        'withInvitation': self.venue.get_invitation_id(meta_review_stage.child_invitations_name, '${6/content/noteNumber/value}')
                                    }
                                },
                                'forum': '${4/content/noteId/value}',
                                'content': content
                            }
                        }
                    }
                }
            )

            if meta_review_expdate:
                invitation.edit['invitation']['expdate'] = meta_review_expdate

            if meta_review_stage.source_submissions_query:
                invitation.content['source']['value']['content'] = meta_review_stage.source_submissions_query

            if self.venue.is_template_related_workflow():
                invitation.description = f'Set the date/time when the meta review {sac_acronym} revision period is open to senior area chairs, when meta reviews revisions are due, and when the meta review revision form is no longer available to senior area chairs.'

            self.save_invitation(invitation, replacement=False)

            if self.venue.is_template_related_workflow():
                edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
                edit_invitations_builder.set_edit_dates_invitation(meta_review_sac_edit_invitation_id)
                edit_invitations_builder.set_edit_content_invitation(meta_review_sac_edit_invitation_id)

        return invitation

    def set_recruitment_invitation(self, committee_name, options):
        venue = self.venue

        invitation_content = {
            'hash_seed': { 'value': openreview.tools.create_hash_seed(), 'readers': [ venue.venue_id ]},
            'venue_id': { 'value': self.venue_id },
            'committee_name': { 'value': venue.get_committee_name(committee_name, pretty=True) },
            'committee_id': { 'value': venue.get_committee_id(committee_name) },
            'committee_invited_id': { 'value': venue.get_committee_id_invited(committee_name) },
            'committee_declined_id': { 'value': venue.get_committee_id_declined(committee_name) },
            'allow_accept_with_reduced_load': { 'value': options.get('allow_accept_with_reduced_load') }
        }

        if not options.get('allow_overlap_official_committee'):
            if committee_name == venue.reviewers_name and venue.use_area_chairs:
                invitation_content['overlap_committee_name'] = { 'value': venue.area_chairs_name }
                invitation_content['overlap_committee_id'] = { 'value': venue.get_area_chairs_id() }
            elif committee_name == venue.area_chairs_name:
                invitation_content['overlap_committee_name'] = { 'value': venue.reviewers_name }
                invitation_content['overlap_committee_id'] = { 'value': venue.get_reviewers_id() }
        else:
                invitation_content['overlap_committee_name'] = { 'delete': True }
                invitation_content['overlap_committee_id'] = { 'delete': True  }

        content = deepcopy(default_content.recruitment_v2)

        reduced_load = options.get('reduced_load_on_decline', None)
        reduced_load_dict = {}
        if reduced_load:
            reduced_load_dict = {
                'order': 6,
                'description': 'Please select the number of submissions that you would be comfortable reviewing.',
                'value': {
                    'param': {
                        'type': 'string',
                        'enum': reduced_load,
                        'input': 'select',
                        'optional': True,
                        'deletable': True
                    }
                }
            }
            content['reduced_load'] = reduced_load_dict

        process_content = self.get_process_content('process/recruitment_process.py')
        pre_process_content = self.get_process_content('process/recruitment_pre_process.js')

        with open(os.path.join(os.path.dirname(__file__), 'webfield/recruitResponseWebfield.js')) as webfield_reader:
            webfield_content = webfield_reader.read()

        invitation_id=venue.get_recruitment_id(venue.get_committee_id(name=committee_name))
        current_invitation=tools.get_invitation(self.client, id = invitation_id)

        #if invitation does not exist, post it
        if not current_invitation:
            recruitment_invitation = Invitation(
                id = invitation_id,
                invitees = ['everyone'],
                signatures = [venue.id],
                readers = ['everyone'],
                writers = [venue.id],
                content = invitation_content,
                edit = {
                    'signatures': { 
                        'param': { 
                            'items': [
                                { 'prefix': '~.*', 'optional': True }, 
                                { 'value': '(guest)', 'optional': True }
                            ]
                        }
                    },
                    'readers': [venue.id],
                    'note' : {
                        'signatures':['${3/signatures}'],
                        'readers': [venue.id, '${2/content/user/value}'],
                        'writers': [venue.id],
                        'content': content
                    }
                },
                process = process_content,
                preprocess = pre_process_content,
                web = webfield_content
            )

            return self.save_invitation(recruitment_invitation, replacement=True)
        else:
            print('current invitation', current_invitation.edit['note']['content'].get('reduced_load', {}))
            print('new invitation', reduced_load_dict)
            updated_invitation = Invitation(
                id = invitation_id
            )
            if current_invitation.edit['note']['content'].get('reduced_load', {}) != reduced_load_dict:
                updated_invitation.edit = {
                    'note': {
                        'content' : {
                            'reduced_load': reduced_load_dict if reduced_load_dict else { 'delete': True }
                        }
                    }
                }

            updated_invitation_content = {}

            if 'overlap_committee_name' in invitation_content and current_invitation.content.get('overlap_committee_name', {}) != invitation_content['overlap_committee_name']:
                updated_invitation_content['overlap_committee_name'] = invitation_content['overlap_committee_name']
                updated_invitation_content['overlap_committee_id'] = invitation_content['overlap_committee_id']

            if current_invitation.content.get('allow_accept_with_reduced_load') != invitation_content['allow_accept_with_reduced_load']:
                updated_invitation_content['allow_accept_with_reduced_load'] = invitation_content['allow_accept_with_reduced_load']

            if updated_invitation_content:
                updated_invitation.content = updated_invitation_content

            if updated_invitation.content or updated_invitation.edit:
                return self.save_invitation(updated_invitation)
            else:
                print('do not update recruitment invitation')
                return current_invitation

    def set_bid_invitations(self):

        venue = self.venue
        venue_id = self.venue_id

        for bid_stage in venue.bid_stages:
            match_group_id = bid_stage.committee_id

            invitation_readers = bid_stage.get_invitation_readers(venue)

            paper_number = '${{2/head}/number}'
            bid_readers = bid_stage.get_readers(venue, number=paper_number)
            bid_readers[-1] = bid_readers[-1].replace('{signatures}', '${2/tail}')
            bid_nonreaders = bid_stage.get_nonreaders(venue, number=paper_number)

            head = {
                'param': {
                    'type': 'note',
                    'withInvitation': venue.submission_stage.get_submission_id(venue)
                }
            }
            if match_group_id == venue.get_senior_area_chairs_id() and not venue.sac_paper_assignments:
                head = {
                    'param': {
                        'type': 'profile',
                        'options': {
                            'group': venue.get_area_chairs_id()
                        }
                    }
                }
                bid_readers = [venue_id, '${2/tail}']
                bid_nonreaders = None

            bid_score_spec = bid_stage.default_scores_spec

            bid_invitation_id = venue.get_invitation_id(bid_stage.name, prefix=match_group_id)

            template_name = 'profileBidWebfield.js' if match_group_id == venue.get_senior_area_chairs_id() and not venue.sac_paper_assignments else 'paperBidWebfield.js'
            with open(os.path.join(os.path.dirname(__file__), 'webfield/' + template_name)) as webfield_reader:
                webfield_content = webfield_reader.read()

            bid_invitation = Invitation(
                id=bid_invitation_id,
                cdate = tools.datetime_millis(bid_stage.start_date),
                duedate = tools.datetime_millis(bid_stage.due_date) if bid_stage.due_date else None,
                expdate = tools.datetime_millis(bid_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if bid_stage.due_date else None,
                responseArchiveDate = venue.get_edges_archive_date(),
                humanVerificationRequired = tools.DEFAULT_EDGE_TAG_HUMAN_VERIFICATION,
                invitees = [match_group_id],
                signatures = [venue_id],
                readers = invitation_readers,
                writers = [venue_id],
                minReplies = bid_stage.request_count,
                web = webfield_content,
                content = {
                    'committee_name': { 'value': venue.get_committee_name(match_group_id) },
                    'scores_spec': { 'value': bid_score_spec }
                },
                edge = {
                    'id': {
                        'param': {
                            'withInvitation': bid_invitation_id,
                            'optional': True
                        }
                    },
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'cdate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'readers':  bid_readers,
                    'writers': [ venue_id, '${2/tail}' ],
                    'signatures': {
                        'param': {
                            'items': [
                                { 'value': '${3/tail}', 'optional': True },
                                { 'value': venue_id, 'optional': True }
                            ]
                        }
                    },
                    'head': head,
                    'tail': {
                        'param': {
                            'type': 'profile',
                            'inGroup': match_group_id,
                            'options': {
                                'group': match_group_id
                            }
                        },
                    },
                    'label': {
                        'param': {
                            'enum': bid_stage.get_bid_options(),
                            'input': 'radio'
                        }
                    }
                }
            )

            if bid_nonreaders:
                bid_invitation.edge['nonreaders'] = bid_nonreaders

            if self.venue.is_template_related_workflow():
                bid_invitation.description = f'Configure the settings for reviewer bidding, set the number of bids reviewers are expected to complete, select the bid labels, and set the date/time when the bidding is available to reviewers, when bids are due, and when bidding is no longer available to reviewers.'

            bid_invitation = self.save_invitation(bid_invitation, replacement=True)

            if self.venue.is_template_related_workflow():

                edit_invitations_builder = EditInvitationsBuilder(self.client, self.venue_id)
                edit_invitations_builder.set_edit_bidding_settings_invitation(bid_invitation_id)
                edit_invitations_builder.set_edit_dates_one_level_invitation(bid_invitation_id, include_due_date=True, include_exp_date=True)

            configuration_invitation = tools.get_invitation(self.client, f'{match_group_id}/-/Assignment_Configuration')
            if configuration_invitation:
                updated_config = False
                scores_spec_param = configuration_invitation.edit['note']['content']['scores_specification']['value']['param']
                if 'default' in scores_spec_param and bid_invitation.id not in scores_spec_param:
                    scores_spec_param['default'][bid_invitation.id] = bid_score_spec
                    updated_config = True
                elif 'default' not in scores_spec_param:
                    scores_spec_param['default'] = {
                        bid_invitation.id: bid_score_spec
                    }
                    updated_config = True
                if updated_config:
                    self.client.post_invitation_edit(invitations=venue.get_meta_invitation_id(),
                        signatures=[venue_id],
                        invitation=openreview.api.Invitation(
                            id=configuration_invitation.id,
                            edit={
                                'note': {
                                    'content': {
                                        'scores_specification': {
                                            'value': {
                                                'param': scores_spec_param
                                            }
                                        }
                                    }
                                }
                            }
                        )
                    )

    def set_official_comment_invitation(self):
        venue_id = self.venue_id
        comment_stage = self.venue.comment_stage
        official_comment_invitation_id = self.venue.get_invitation_id(comment_stage.official_comment_name)
        comment_cdate = tools.datetime_millis(comment_stage.start_date if comment_stage.start_date else datetime.datetime.now())
        comment_expdate = tools.datetime_millis(comment_stage.end_date) if comment_stage.end_date else None

        content = deepcopy(default_content.comment_v2)
        invitees = comment_stage.get_invitees(self.venue, number='${3/content/noteNumber/value}')

        comment_readers = comment_stage.get_readers(self.venue, '${5/content/noteNumber/value}')
        if comment_stage.reader_selection:
            comment_readers = {
                'param': {
                    'items': comment_stage.get_readers(self.venue, '${8/content/noteNumber/value}', api_version='2'),
                }
            }

        invitation = Invitation(id=official_comment_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=comment_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'comment_preprocess_script': {
                    'value': self.get_process_content(comment_stage.preprocess_path)
                },
                'comment_process_script': {
                    'value': self.get_process_content(comment_stage.process_path)
                },
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                    }
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(comment_stage.official_comment_name, '${2/content/noteNumber/value}'),
                    'description': comment_stage.get_description(self.venue),
                    'signatures': [ venue_id ],
                    'readers': invitees,
                    'writers': [venue_id],
                    'invitees': invitees,
                    'cdate': comment_cdate,
                    'preprocess': '''async function process(client, edit, invitation) {
  client.throwErrors = true;
  const { invitations } = await client.getInvitations({ id: invitation.invitations[0] })
  const metaInvitation = invitations[0];
  const script = metaInvitation.content.comment_preprocess_script.value;
  eval(`var process = ${script}`);
  await process(client, edit, invitation);
}''' if comment_stage.check_mandatory_readers and comment_stage.reader_selection else '',
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['comment_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in comment_stage.get_signatures(self.venue, '${7/content/noteNumber/value}')]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        # 'nonreaders': [],
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id(comment_stage.official_comment_name, '${6/content/noteNumber/value}'),
                                    'optional': True
                                }
                            },
                            'forum': '${4/content/noteId/value}',
                            'replyto': {
                                'param': {
                                    'withForum': '${6/content/noteId/value}',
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
                            'readers': comment_readers,
                            # 'nonreaders': [],
                            'writers': [venue_id, '${3/signatures}'],
                            'content': content
                        }
                    }
                }

            }
        )

        if comment_expdate:
            invitation.edit['invitation']['expdate'] = comment_expdate

        if self.venue.ethics_review_stage and self.venue.ethics_review_stage.enable_comments:
            invitation.edit['content']['noteReaders'] = {
                'value': {
                    'param': {
                        'type': 'string[]', 'regex': f'{venue_id}/.*|everyone'
                    }
                }
            }
            invitation.content['comment_readers'] = {
                'value': comment_stage.get_readers(self.venue, '{number}')
            }
            invitation.content['readers_selection'] = {
                'value': comment_stage.reader_selection
            }
            comment_readers = ['${5/content/noteReaders/value}']
            if comment_stage.reader_selection:
                comment_readers = {
                    'param': {
                        'enum': ['${7/content/noteReaders/value}']
                    }
                }
            invitation.edit['invitation']['edit']['note']['readers'] = comment_readers

            invitation.edit['invitation']['invitees'].extend([self.venue.get_ethics_reviewers_id('${3/content/noteNumber/value}'), self.venue.get_ethics_chairs_id()])
            invitation.edit['invitation']['edit']['signatures']['param']['items'].append({ 'prefix': self.venue.get_ethics_reviewers_id('${7/content/noteNumber/value}', anon=True), 'optional': True })
            invitation.edit['invitation']['edit']['signatures']['param']['items'].append({ 'value': self.venue.get_ethics_chairs_id(), 'optional': True })

        if self.venue.is_template_related_workflow():
            invitation.content['users_to_notify'] = {
                'value': ['submission_reviewers', 'submission_authors']  # by default only assigned reviewers and authors are notified of comments
            }
            invitation.description = 'Configure the contents of the official comment form, typically available to all readers of the submission. The ability to add such official comments can be enabled or disabled, form fields can be added or removed, select the participants and additional readers of the comments, select which users should be notified when comments are posted, and set the dates in which commenting is enabled.'
        else:
            invitation.content['email_program_chairs'] = { 'value': comment_stage.email_pcs }
            invitation.content['email_senior_area_chairs'] = { 'value': comment_stage.email_sacs }
            invitation.content['email_area_chairs'] = { 'value': True }
            invitation.content['email_reviewers'] = { 'value': True }
            invitation.content['email_authors'] = { 'value': True }

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_content_invitation(official_comment_invitation_id)
            edit_invitations_builder.set_edit_participants_readers_selection_invitation(official_comment_invitation_id)
            edit_invitations_builder.set_edit_email_settings_invitation(official_comment_invitation_id)
            edit_invitations_builder.set_edit_dates_invitation(official_comment_invitation_id, include_due_date=False)

        return invitation

    def set_public_comment_invitation(self):
        venue_id = self.venue_id
        comment_stage = self.venue.comment_stage
        public_comment_invitation = self.venue.get_invitation_id(comment_stage.public_name)
        comment_cdate = tools.datetime_millis(comment_stage.start_date if comment_stage.start_date else datetime.datetime.now())
        comment_expdate = tools.datetime_millis(comment_stage.end_date) if comment_stage.end_date else None

        content = deepcopy(default_content.comment_v2)

        invitation = Invitation(id=public_comment_invitation,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=comment_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'comment_process_script': {
                    'value': self.get_process_content('process/comment_process.py')
                },
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                        'readers': ['everyone']
                    }
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(comment_stage.public_name, '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': ['everyone'],
                    'writers': [venue_id],
                    'invitees': ['everyone'],
                    'noninvitees': self.venue.get_committee('${3/content/noteNumber/value}', with_authors = True),
                    'cdate': comment_cdate,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['comment_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': {
                            'param': {
                                'regex': '~.*'
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id(comment_stage.public_name, '${6/content/noteNumber/value}'),
                                    'optional': True
                                }
                            },
                            'forum': '${4/content/noteId/value}',
                            'replyto': {
                                'param': {
                                    'withForum': '${6/content/noteId/value}',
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
                            'readers': ['everyone'],
                            'writers': [venue_id, '${3/signatures}'],
                            'content': content
                        }
                    }
                }

            }
        )

        if comment_expdate:
            invitation.edit['invitation']['expdate'] = comment_expdate

        if self.venue.is_template_related_workflow():
            invitation.description = 'Set the date/time when the public comment form is available to the public and when it is no longer available.'

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_dates_invitation(public_comment_invitation, include_due_date=False)

        return invitation

    def set_chat_invitation(self):
        venue_id = self.venue_id
        comment_stage = self.venue.comment_stage
        chat_invitation = self.venue.get_invitation_id('Chat')
        emoji_chat_invitation = self.venue.get_invitation_id('Chat_Reaction')
        comment_cdate = tools.datetime_millis(comment_stage.start_date if comment_stage.start_date else datetime.datetime.now())
        comment_expdate = tools.datetime_millis(comment_stage.end_date) if comment_stage.end_date else None

        if not comment_stage.enable_chat:
            invitation = tools.get_invitation(self.client, chat_invitation)
            if invitation:
                self.client.post_invitation_edit(
                    invitations=self.venue.get_meta_invitation_id(),
                    signatures = [venue_id],
                    invitation = openreview.api.Invitation(
                        id = chat_invitation,
                        edit = {
                            'invitation': {
                                'expdate': tools.datetime_millis(datetime.datetime.now())
                            }
                        }
                    )
                )

                self.client.post_invitation_edit(
                    invitations=self.venue.get_meta_invitation_id(),
                    signatures = [venue_id],
                    invitation = openreview.api.Invitation(
                        id = self.venue.submission_stage.get_submission_id(self.venue),
                        reply_forum_views = { 'delete': True }
                    )
                )

                self.client.post_invitation_edit(
                    invitations=self.venue.get_meta_invitation_id(),
                    signatures = [venue_id],
                    invitation = openreview.api.Invitation(
                        id = emoji_chat_invitation,
                        edit = {
                            'invitation': {
                                'expdate': tools.datetime_millis(datetime.datetime.now())
                            }
                        }
                    )
                )


            return
        
        invitees = comment_stage.get_chat_invitees(self.venue, number='${3/content/noteNumber/value}')

        invitation = Invitation(id=chat_invitation,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=comment_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'chat_process_script': {
                    'value': self.get_process_content('process/chat_comment_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                'replacement': False,
                'invitation': {
                    'id': self.venue.get_invitation_id('Chat', '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': invitees,
                    'writers': [venue_id],
                    'invitees': invitees,
                    'cdate': comment_cdate,
                    'dateprocesses':[{
                        'dates': [],
                        'script': self.get_process_content('process/chat_date_comment_process.py')
                    }],
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['chat_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': {
                            'param': {
                                #'enum': comment_stage.get_chat_signatures(self.venue, '${6/content/noteNumber/value}')
                                'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in comment_stage.get_chat_signatures(self.venue, '${7/content/noteNumber/value}')]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id('Chat', '${6/content/noteNumber/value}'),
                                    'optional': True
                                }
                            },
                            'forum': '${4/content/noteId/value}',
                            'replyto': {
                                'param': {
                                    'withForum': '${6/content/noteId/value}',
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
                            'readers': comment_stage.get_chat_readers(self.venue, '${5/content/noteNumber/value}'),
                            'writers': [venue_id, '${3/signatures}'],
                            'content': {
                                'message': {
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 1000,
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

        if comment_expdate:
            invitation.edit['invitation']['expdate'] = comment_expdate

        self.save_invitation(invitation, replacement=False)

        self.client.post_invitation_edit(
            invitations=self.venue.get_meta_invitation_id(),
            signatures = [venue_id],
            invitation = openreview.api.Invitation(
                id = self.venue.submission_stage.get_submission_id(self.venue),
                reply_forum_views = [
                    {
                        'id': 'discussion',
                        'label': 'Discussion',
                        'filter': f'-invitations:{venue_id}/{self.venue.submission_stage.name}${{note.number}}/-/Chat',
                        'nesting': 3,
                        'sort': 'date-desc',
                        'layout': 'default',
                        'live': True
                    },
                    {
                        'id': 'committee-chat',
                        'label': 'Committee Members Chat',
                        'filter': f'invitations:{venue_id}/{self.venue.submission_stage.name}${{note.number}}/-/Chat,{venue_id}/{self.venue.submission_stage.name}${{note.number}}/-/{self.venue.review_stage.name}',
                        'nesting': 1,
                        'sort': 'date-asc',
                        'layout': 'chat',
                        'live': True,
                        'expandedInvitations': [f'{venue_id}/{self.venue.submission_stage.name}${{note.number}}/-/Chat']
                    }
                ]
            )
        )

        invitation = Invitation(id=emoji_chat_invitation,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=comment_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                    }
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id('Chat_Reaction', '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': comment_stage.get_chat_invitees(self.venue, number='${3/content/noteNumber/value}'),
                    'writers': [venue_id],
                    'invitees': comment_stage.get_chat_invitees(self.venue, number='${3/content/noteNumber/value}'),
                    'cdate': comment_cdate,
                    'tag': {
                        'id': {
                            'param': {
                                'withInvitation': self.venue.get_invitation_id('Chat_Reaction', '${5/content/noteNumber/value}'),
                                'optional': True
                            }
                        },
                        'forum': '${3/content/noteId/value}',
                        'note': {
                            'param': {
                                'withForum': '${5/content/noteId/value}',
                            }
                        },
                        'ddate': {
                            'param': {
                                'range': [ 0, 9999999999999 ],
                                'optional': True,
                                'deletable': True
                            }
                        },
                        'signature': {
                            'param': {
                                'enum': [ { 'prefix': s } if '.*' in s else { 'value': s } for s in comment_stage.get_chat_signatures(self.venue, '${7/content/noteNumber/value}')]
                            }
                        },
                        'readers': comment_stage.get_chat_readers(self.venue, '${4/content/noteNumber/value}'),
                        'writers': [venue_id, '${2/signature}'],
                        'label': {
                            'param': {
                                'enum': ['👍', '👎', '👌', '👆', '😄', '😂', '🔥', '🚀', '✅']
                            }
                        }
                    }
                }
            }
        )

        if comment_expdate:
            invitation.edit['invitation']['expdate'] = comment_expdate

        self.save_invitation(invitation, replacement=False)
        return invitation

    def set_llm_chat_invitation(self, committee_id, llm_models=None):

        venue = self.venue
        venue_id = self.venue_id

        if committee_id in [venue.get_reviewers_id(name=name) for name in venue.reviewer_roles]:
            is_area_chairs = False
        elif venue.use_area_chairs and committee_id in [venue.get_area_chairs_id(name=name) for name in venue.area_chair_roles]:
            is_area_chairs = True
        else:
            raise openreview.OpenReviewException(f'The LLM chat can only be created for the reviewers or the area chairs, not for {committee_id}')

        # e.g. Reviewer_ or Area_Chair_, the prefix of the anonymous groups of the committee
        anon_committee_name = venue.get_anon_committee_name(committee_id.split('/')[-1])
        submission_name = venue.submission_stage.name
        assistant_id = f'{venue_id}/AI_Review_Assistant'
        super_invitation_id = f'{committee_id}/-/LLM_Interaction'

        # the group that signs the answers of the LLM
        if not openreview.tools.get_group(self.client, assistant_id):
            self.client.post_group_edit(
                invitation=venue.get_meta_invitation_id(),
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                group=openreview.api.Group(
                    id=assistant_id,
                    readers=[venue_id, assistant_id],
                    writers=[venue_id],
                    signatures=[venue_id],
                    signatories=[venue_id],
                    members=[]
                )
            )

        # the SACs of the submission read the chats, and its ACs read the chats of its reviewers
        def get_chat_readers(number, anon_group_id):
            readers = [venue_id]
            if venue.use_senior_area_chairs:
                readers.append(venue.get_senior_area_chairs_id(number))
            if venue.use_area_chairs and not is_area_chairs:
                readers.extend(venue.get_submission_area_chairs_ids(number))
            readers.append(assistant_id)
            readers.append(anon_group_id)
            return readers

        if is_area_chairs:
            description = 'This step runs automatically at its "activation date", and creates a private chat with an AI assistant for every area chair assigned to a submission. Once it is active, assigning an area chair creates their chat and unassigning them closes it; deploying assignments does not, set the activation date again after a deployment to create the chats of the members it assigns. Its "expiration date" closes the chats, e.g. once the reviews are over. Besides the submission, the assistant gets the reviews, rebuttals and comments of the forum that the area chair and the other readers of the chat can read. Configure the LLM gateway and the prompt in "Settings" and the code that answers the messages in "Process".'
        else:
            description = 'This step runs automatically at its "activation date", and creates a private chat with an AI assistant for every reviewer assigned to a submission. Once it is active, assigning a reviewer creates their chat and unassigning them closes it; deploying assignments does not, set the activation date again after a deployment to create the chats of the members it assigns. Its "expiration date" closes the chats, e.g. once the reviews are over. Configure the LLM gateway and the prompt in "Settings" and the code that answers the messages in "Process".'

        # one chat per anonymous group of the committee, created by the date process and running the process_script
        # stored in the content of this invitation; the date process also runs after each change of this invitation
        # and posts the existing chats again, so the change reaches them
        invitation = Invitation(id=super_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            description=description,
            date_processes=[{
                'dates': ['#{4/cdate}', self.update_date_string],
                'script': self.get_process_content('../workflows/workflow_process/llm_chat_invitations_process.py')
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                # a chat deleted when its member was unassigned is created again when the member is assigned again: an
                # edit that is not a replacement would change it but leave it deleted
                'replacement': True,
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
                    # copied from this invitation to every chat by the date process, which overrides a change of one chat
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
                    'preprocess': self.get_process_content('../workflows/workflow_process/llm_chat_preprocess.py'),
                    # a committee member who sends more than 20 messages in an hour, e.g. through an agent, has to
                    # pass a human verification challenge; the answers are posted by the venue, which is not counted
                    'humanVerificationRequired': { 'limit': 20, 'windowMs': 3600000 },
                    'process': '''def process(client, edit, invitation):
    import base64
    import requests

    # the replies posted by the assistant run this process too
    if edit.signatures[0] in [edit.domain, f'{edit.domain}/AI_Review_Assistant']:
        return

    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime,
        're': re,
        'base64': base64,
        'requests': requests,
        'super_invitation': meta_invitation
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'invitees': [
                        venue_id,
                        assistant_id,
                        '${3/content/anonGroupId/value}'
                    ],
                    'readers': get_chat_readers('${3/content/noteNumber/value}', '${3/content/anonGroupId/value}'),
                    'writers': [venue_id],
                    'signatures': [venue_id],
                    # the model and the token limit of this chat, the workflow chairs can change them for this chat
                    # only; readable by the venue only, the committee member can read the chat invitation
                    'content': {
                        'llm_model': {
                            'value': '${4/content/llm_model/value}',
                            'readers': [venue_id]
                        },
                        'llm_token_limit': {
                            'value': '${4/content/llm_token_limit/value}',
                            'readers': [venue_id]
                        }
                    },
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [
                                    { 'value': '${7/content/anonGroupId/value}', 'optional': True },
                                    { 'value': assistant_id, 'optional': True }
                                ]
                            }
                        },
                        'readers': get_chat_readers('${4/content/noteNumber/value}', '${4/content/anonGroupId/value}'),
                        'writers': [venue_id],
                        'note': {
                            'forum': '${4/content/noteId/value}',
                            'replyto': {
                                'param': {
                                    'withForum': '${6/content/noteId/value}'
                                }
                            },
                            'signatures': ['${3/signatures}'],
                            'readers': get_chat_readers('${5/content/noteNumber/value}', '${5/content/anonGroupId/value}'),
                            'writers': [venue_id],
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
                                },
                                # the model and the LLM usage of each answer of the assistant, readable by the venue only
                                'llm_model': {
                                    'order': 2,
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'optional': True
                                        }
                                    },
                                    'readers': [venue_id]
                                },
                                'tokens_spent': {
                                    'order': 3,
                                    'value': {
                                        'param': {
                                            'type': 'integer',
                                            'minimum': 0,
                                            'optional': True
                                        }
                                    },
                                    'readers': [venue_id]
                                },
                                'cost_in_dollars': {
                                    'order': 4,
                                    'value': {
                                        'param': {
                                            'type': 'float',
                                            'minimum': 0,
                                            'optional': True
                                        }
                                    },
                                    'readers': [venue_id]
                                }
                            }
                        }
                    }
                }
            }
        )

        # the stage is meant to be created once, then the program chairs set the activation date and the settings
        # through the Dates, Settings and Process invitations; creating it again starts fresh
        # not active yet, without a cdate the date process would run right away
        invitation.cdate = openreview.tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(days=30))
        invitation.content = {
            'process_script': {
                'value': self.get_process_content('../workflows/workflow_process/llm_chat_process.py')
            },
            'llm_base_url': {
                'value': 'https://litellm.openreview.net'
            },
            # the chats need a model when they are created, before the program chairs save the settings: the default
            # one of the Settings invitation
            'llm_model': {
                'value': llm_models[0] if llm_models else 'claude-sonnet-4-6'
            },
            'llm_token_limit': {
                'value': 1000000
            },
            'llm_show_usage': {
                'value': False
            }
        }
        if is_area_chairs:
            invitation.content['llm_prompt'] = {
                'value': f'''You are an AI assistant that helps an area chair of {venue.short_name} assess a submission they oversee and its review record. The submission PDF, its metadata and the reviews, rebuttals and comments of the forum are attached to the first message of the conversation.

- Explain the main strengths and weaknesses raised by each review, and where the reviews agree or disagree.
- Take into account how the authors' rebuttal and the discussion address each critique.
- When reviews disagree, weigh each competing critique against the paper, pointing to the sections, figures, tables or pages that support or contradict it.
- Distinguish factual errors in a review from differences of opinion or emphasis, and say when a criticism is not supported by the paper or when the paper does not address it.
- Point out issues in the submission that none of the reviews mention, if any.
- Be concise and format your answers with Markdown.
- Do not try to identify the authors of the submission or the reviewers.
- Support the area chair's assessment, but do not write the meta-review or recommend a decision on their behalf.'''
            }
            # the forum replies of these invitations are sent to the LLM too
            invitation.content['llm_reply_invitations'] = {
                'value': ['Official_Review', 'Author_Rebuttal', 'Official_Comment']
            }
        else:
            invitation.content['llm_prompt'] = {
                'value': f'''You are an AI assistant that helps a reviewer of {venue.short_name} understand the submission they were assigned to review. The submission PDF and its metadata are attached to the first message of the conversation.

- Answer the reviewer's questions based on the submission, pointing to the relevant section, figure, table or page when you can.
- If the submission does not address something, say so instead of guessing.
- Be concise and format your answers with Markdown.
- Do not try to identify the authors of the submission.
- Help the reviewer reason about the paper, but do not write the review or recommend a decision on their behalf.'''
            }

        self.save_invitation(invitation, replacement=True)

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
        edit_invitations_builder.set_edit_dates_invitation(super_invitation_id, include_due_date=False)
        edit_invitations_builder.set_edit_llm_chat_settings_invitation(super_invitation_id, include_reply_invitations=is_area_chairs, llm_models=llm_models)
        edit_invitations_builder.set_edit_process_script_invitation(super_invitation_id)

        # the chats of each committee have their own forum tab: a tab shows only the replies readable by the chat it
        # posts to, so a member of both committees of a submission needs both tabs to see both chats
        all_chats = f'{venue_id}/{submission_name}${{note.number}}/.*/-/LLM_Interaction'
        committee_chats = f'{venue_id}/{submission_name}${{note.number}}/{anon_committee_name}.*/-/LLM_Interaction'

        if is_area_chairs:
            tab = {
                'id': f'{anon_committee_name.lower()}llm_interaction',
                'label': f"{anon_committee_name[:-1].replace('_', ' ')} AI Chat",
                # one tab per area chair chat when a submission has more than one AC
                'tabPerInvitation': True,
                # instructions shown above the chat
                'message': 'Ask the AI assistant about this submission and its reviews: it reads the submission PDF, its metadata and the reviews, rebuttals and comments of the forum that you can read. **It can make mistakes**, so check its answers against the paper and the reviews. Write your meta-review yourself, do not ask the assistant to write it or to recommend a decision.',
                'filter': f'invitations:{committee_chats}',
                'nesting': 1,
                'sort': 'date-asc',
                'layout': 'chat',
                'live': True,
                'expandedInvitations': [committee_chats]
            }
        else:
            tab = {
                'id': f'{anon_committee_name.lower()}llm_interaction',
                'label': f"{anon_committee_name[:-1].replace('_', ' ')} AI Chat",
                # one tab per reviewer chat for the AC and the SACs of the submission, who read them
                'tabPerInvitation': True,
                # instructions shown above the chat
                'message': 'Ask the AI assistant about this submission: it reads the submission PDF and its metadata. **It can make mistakes**, so check its answers against the paper. Write your review yourself, do not ask the assistant to write it.',
                'filter': f'invitations:{committee_chats}',
                'nesting': 1,
                'sort': 'date-asc',
                'layout': 'chat',
                'live': True,
                'expandedInvitations': [committee_chats]
            }

        # the stage of the first committee sets the discussion tab, which leaves out the chats of both committees, and
        # the stage of the other committee adds its tab
        submission_invitation = self.client.get_invitation(venue.submission_stage.get_submission_id(venue))
        forum_views = submission_invitation.reply_forum_views or [
            {
                'id': 'discussion',
                'label': 'Discussion',
                'filter': f'-invitations:{all_chats}',
                'nesting': 3,
                'sort': 'date-desc',
                'layout': 'default',
                'live': True
            }
        ]
        # creating the stage again replaces the tab of the committee
        tab_ids = [view['id'] for view in forum_views]
        if tab['id'] in tab_ids:
            forum_views[tab_ids.index(tab['id'])] = tab
        else:
            forum_views.append(tab)

        self.save_invitation(openreview.api.Invitation(
            id=submission_invitation.id,
            reply_forum_views=forum_views
        ))

        return self.client.get_invitation(super_invitation_id)

    def set_decision_invitation(self):

        venue_id = self.venue_id
        decision_stage = self.venue.decision_stage
        decision_invitation_id = self.venue.get_invitation_id(decision_stage.name)
        decision_cdate = tools.datetime_millis(decision_stage.start_date if decision_stage.start_date else datetime.datetime.now())
        decision_due_date = tools.datetime_millis(decision_stage.due_date) if decision_stage.due_date else None
        decision_expdate = tools.datetime_millis(decision_stage.due_date + datetime.timedelta(days = LONG_BUFFER_DAYS)) if decision_stage.due_date else None

        content = decision_stage.get_content(api_version='2', conference=self.venue)

        invitation = Invitation(id=decision_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=decision_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'decision_process_script': {
                    'value': self.get_process_content('process/decision_process.py')
                },
                'email_authors': {
                    'value': decision_stage.email_authors
                },
                'decision_field_name': {
                    'value': 'decision'
                },
                'decision_options': {
                    'value': decision_stage.options
                },
                'accept_decision_options': {
                    'value': decision_stage.accept_options
                },
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                    }
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(decision_stage.name, '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'invitees': [venue_id, self.venue.support_user],
                    'maxReplies': 1,
                    'minReplies': 1,
                    'cdate': decision_cdate,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['decision_process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'signatures': [self.venue.get_program_chairs_id()],
                        'readers': decision_stage.get_readers(self.venue, '${4/content/noteNumber/value}'),
                        'nonreaders': decision_stage.get_nonreaders(self.venue, '${4/content/noteNumber/value}'),
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id(decision_stage.name, '${6/content/noteNumber/value}'),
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
                            'readers': decision_stage.get_readers(self.venue, '${5/content/noteNumber/value}'),
                            'nonreaders': decision_stage.get_nonreaders(self.venue, '${5/content/noteNumber/value}'),
                            'writers': [venue_id, '${3/signatures}'],
                            'content': content
                        }
                    }
                }

            }
        )

        if decision_due_date:
            invitation.edit['invitation']['duedate'] = decision_due_date

        if decision_expdate:
            invitation.edit['invitation']['expdate'] = decision_expdate

        if self.venue.is_template_related_workflow():
            invitation.description = 'Configure the decision options of the decision form (including which options represent an acceptance), who can see the decisions, and set the date/time when the decision form is available to Program Chairs, when decisions are due, and when the decision form is no longer available to Program Chairs.'

        self.save_invitation(invitation, replacement=True)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_reply_readers_invitation(decision_invitation_id)
            edit_invitations_builder.set_edit_decision_options_invitation(decision_invitation_id)
            edit_invitations_builder.set_edit_dates_invitation(decision_invitation_id)

        return invitation

    def set_withdrawal_invitation(self):
        venue_id = self.venue_id
        submission_stage = self.venue.submission_stage
        if submission_stage.second_due_date:
            expdate = submission_stage.second_due_date_exp_date
        else:
            expdate = submission_stage.exp_date
        cdate = tools.datetime_millis(expdate if expdate else datetime.datetime.now())
        exp_date = tools.datetime_millis(self.venue.submission_stage.withdraw_submission_exp_date) if self.venue.submission_stage.withdraw_submission_exp_date else None

        if exp_date and exp_date < cdate:
            cdate = exp_date

        withdraw_note_content = submission_stage.get_withdrawal_content()

        invitation = Invitation(id=self.venue.get_invitation_id(submission_stage.withdrawal_name),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=cdate,
            date_processes=[{
                'dates': [self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'process_script': {
                    'value': self.get_process_content('process/withdrawal_submission_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(submission_stage.withdrawal_name, '${2/content/noteNumber/value}'),
                    'invitees': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'readers': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'writers': [venue_id],
                    'signatures': [venue_id],
                    'maxReplies': 1,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)''',
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [{ 'value': self.venue.get_authors_id(number='${7/content/noteNumber/value}') }]
                            }
                        },
                        'readers': submission_stage.get_withdrawal_readers(self.venue, '${4/content/noteNumber/value}'),
                        'writers': [ venue_id, self.venue.get_authors_id(number='${4/content/noteNumber/value}')],
                        'note': {
                            'forum': '${4/content/noteId/value}',
                            'replyto': '${4/content/noteId/value}',
                            'signatures': [self.venue.get_authors_id(number='${5/content/noteNumber/value}')],
                            'readers': ['${3/readers}'],
                            'writers': [ venue_id ],
                            'content': withdraw_note_content
                        }
                    }
                }

            }
        )

        if cdate:
            invitation.edit['invitation']['cdate'] = cdate
            invitation.date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }]

        if self.venue.is_template_related_workflow():
            invitation.description = 'Configure the time frame during which authors can withdraw their submission.'

        if exp_date:
            invitation.edit['invitation']['expdate'] = exp_date

        self.save_invitation(invitation, replacement=False)

        content = {
            'authors': {
                'readers' : [venue_id, self.venue.get_authors_id('${{4/id}/number}')]
            },
            'venue': {
                'value': tools.pretty_id(self.venue.get_withdrawn_submission_venue_id())
            },
            'venueid': {
                'value': self.venue.get_withdrawn_submission_venue_id()
            }
        }
        if not submission_stage.unified_authors:
            content['authorids'] = {
                'readers' : [venue_id, self.venue.get_authors_id('${{4/id}/number}')]
            }
        if submission_stage.withdrawn_submission_reveal_authors:
            content['authors'] = {
                'readers': { 'param': { 'const': { 'delete': True } } }
            }
            if not submission_stage.unified_authors:
                content['authorids'] = {
                    'readers': { 'param': { 'const': { 'delete': True } } }
                }

        withdrawn_invitation = Invitation (
            id=self.venue.get_withdrawn_id(),
            invitees = [venue_id] if not self.venue.is_template_related_workflow() else [f'{venue_id}/Automated_Administrator'],
            noninvitees = [self.venue.get_program_chairs_id()],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': self.venue.submission_stage.get_submission_id(self.venue)
                        }
                    },
                    'content': content,
                    'readers' : submission_stage.get_withdrawal_readers(self.venue, '${{2/id}/number}')
                }
            },
            process=self.get_process_content('process/withdrawn_submission_process.py')
        )

        if submission_stage.withdrawn_submission_public:
            withdrawn_invitation.edit['note']['readers'] = ['everyone']

        if self.venue.is_template_related_workflow():
            due_date =  tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(weeks=52))  # 1 year
            withdrawn_invitation.duedate = due_date
            withdrawn_invitation.expdate = due_date

        self.save_invitation(withdrawn_invitation, replacement=True)

        expire_invitation = Invitation (
            id=self.venue.get_invitation_id('Withdraw_Expiration'),
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'invitation': {
                    'id': {
                        'param': {
                            'regex': self.venue.get_paper_group_prefix()
                        }
                    },
                    'signatures': [venue_id],
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'deletable': True
                        }
                    }
                }
            }
        )

        self.save_invitation(expire_invitation, replacement=True)

        invitation = Invitation(id=self.venue.get_invitation_id(submission_stage.withdrawal_name + '_Reversion'),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            content={
                'process_script': {
                    'value': self.get_process_content('process/withdrawal_reversion_submission_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'noteId': {
                        'value': {
                            'param': {
                                'type': 'string'
                            }
                        }
                    },
                    'withdrawalId': {
                        'value': {
                            'param': {
                                'type': 'string'
                            }
                        }
                    }
                },
                'replacement': True,
                'invitation': {
                    'id': self.venue.get_invitation_id(submission_stage.withdrawal_name + '_Reversion', '${{2/content/noteId/value}/number}'),
                    'invitees': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'signatures': [venue_id],
                    'maxReplies': 1,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)''',
                    'edit': {
                        'signatures': [self.venue.get_program_chairs_id()],
                        'readers': submission_stage.get_withdrawal_readers(self.venue, '${{4/content/noteId/value}/number}'),
                        'writers': [ venue_id],
                        'note': {
                            'forum': '${4/content/noteId/value}',
                            'replyto': '${4/content/withdrawalId/value}',
                            'signatures': [self.venue.get_program_chairs_id()],
                            'readers': ['${3/readers}'],
                            'writers': [ venue_id ],
                            'content': {
                                'revert_withdrawal_confirmation': {
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'enum': [
                                                'We approve the reversion of withdrawn submission.'
                                            ],
                                            'input': 'checkbox'
                                        }
                                    },
                                    'description': 'Please confirm to reverse the withdrawal.',
                                    'order': 1
                                },
                                'comment': {
                                    'order': 2,
                                    'description': 'Add formatting using Markdown and formulas using LaTeX. For more information see https://openreview.net/faq.',
                                    'value': {
                                        'param': {
                                            'type': 'string',
                                            'maxLength': 200000,
                                            'input': 'textarea',
                                            'optional': True,
                                            'deletable': True,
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

        self.save_invitation(invitation, replacement=True)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_dates_invitation(self.venue.get_invitation_id(submission_stage.withdrawal_name), process_file='../workflows/workflow_process/edit_withdrawal_cdate_process.py', include_activation_date=True, include_due_date=False)
            edit_invitations_builder.set_edit_readers_one_level_invitation(self.venue.get_withdrawn_id())
            edit_invitations_builder.set_edit_reveal_authors(self.venue.get_withdrawn_id(), process_file='workflow_process/edit_reveal_authors_process.py')

    def set_desk_rejection_invitation(self):
        venue_id = self.venue_id
        submission_stage = self.venue.submission_stage
        if submission_stage.second_due_date:
            expdate = submission_stage.second_due_date_exp_date
        else:
            expdate = submission_stage.exp_date
        cdate = tools.datetime_millis(expdate) if expdate else None
        # Desk rejection opens after the last submission deadline (the full submission deadline when there is one), so the
        # 90-day window has to start from that same deadline: counting from the abstract deadline would give an error 
        # whenever the full submission deadline is more than 90 days after the abstract deadline.
        last_due_date = submission_stage.second_due_date or submission_stage.due_date
        exp_date = tools.datetime_millis(last_due_date + datetime.timedelta(days = 90)) if last_due_date else None

        content = deepcopy(default_content.desk_reject_v2)

        invitation = Invitation(id=self.venue.get_invitation_id(submission_stage.desk_rejection_name),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=cdate,
            date_processes=[{
                'dates': [self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'process_script': {
                    'value': self.get_process_content('process/desk_rejection_submission_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(submission_stage.desk_rejection_name, '${2/content/noteNumber/value}'),
                    'invitees': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'signatures': [venue_id],
                    'maxReplies': 1,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)''',
                    'edit': {
                        'signatures': [self.venue.get_program_chairs_id()],
                        'readers': submission_stage.get_desk_rejection_readers(self.venue, '${4/content/noteNumber/value}'),
                        'writers': [venue_id],
                        'note': {
                            'forum': '${4/content/noteId/value}',
                            'replyto': '${4/content/noteId/value}',
                            'signatures': ['${3/signatures}'],
                            'readers': ['${3/readers}'],
                            'writers': [ venue_id ],
                            'content': content
                        }
                    }
                }
            }
        )

        if exp_date:
            invitation.edit['invitation']['expdate'] = exp_date

        if cdate:
            invitation.edit['invitation']['cdate'] = cdate
            invitation.date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }]

        if self.venue.is_template_related_workflow():
            invitation.description = 'Configure the time frame during which program organizers can desk-reject submissions.'

        self.save_invitation(invitation, replacement=False)

        content = {
            'authors': {
                'readers' : [venue_id, self.venue.get_authors_id('${{4/id}/number}')]
            },
            'venue': {
                'value': tools.pretty_id(self.venue.get_desk_rejected_submission_venue_id())
            },
            'venueid': {
                'value': self.venue.get_desk_rejected_submission_venue_id()
            }
        }
        if not submission_stage.unified_authors:
            content['authorids'] = {
                'readers' : [venue_id, self.venue.get_authors_id('${{4/id}/number}')]
            }
        if submission_stage.desk_rejected_submission_reveal_authors:
            content['authors'] = {
                'readers': { 'param': { 'const': { 'delete': True } } }
            }
            if not submission_stage.unified_authors:
                content['authorids'] = {
                    'readers': { 'param': { 'const': { 'delete': True } } }
                }

        desk_rejected_invitation = Invitation (
            id=self.venue.get_desk_rejected_id(),
            invitees = [venue_id] if not self.venue.is_template_related_workflow() else [f'{venue_id}/Automated_Administrator'],
            noninvitees = [self.venue.get_program_chairs_id()],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': self.venue.submission_stage.get_submission_id(self.venue)
                        }
                    },
                    'content': content,
                    'readers': submission_stage.get_desk_rejection_readers(self.venue, '${{2/id}/number}')
                }
            },
            process=self.get_process_content('process/desk_rejected_submission_process.py')
        )

        if submission_stage.desk_rejected_submission_public:
            desk_rejected_invitation.edit['note']['readers'] = ['everyone']

        if self.venue.is_template_related_workflow():
            due_date =  tools.datetime_millis(datetime.datetime.now() + datetime.timedelta(weeks=52))  # 1 year
            desk_rejected_invitation.duedate = due_date
            desk_rejected_invitation.expdate = due_date

        self.save_invitation(desk_rejected_invitation, replacement=True)

        expire_invitation = Invitation (
            id=self.venue.get_invitation_id('Desk_Reject_Expiration'),
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'invitation': {
                    'id': {
                        'param': {
                            'regex': self.venue.get_paper_group_prefix()
                        }
                    },
                    'signatures': [venue_id],
                    'ddate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'deletable': True
                        }
                    }
                }
            }
        )

        self.save_invitation(expire_invitation, replacement=True)

        content = default_content.desk_reject_reversion_v2

        invitation = Invitation(id=self.venue.get_invitation_id(submission_stage.desk_rejection_name + '_Reversion'),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            content={
                'process_script': {
                    'value': self.get_process_content('process/desk_rejection_reversion_submission_process.py')
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'noteId': {
                        'value': {
                            'param': {
                                'type': 'string'
                            }
                        }
                    },
                    'deskRejectionId': {
                        'value': {
                            'param': {
                                'type': 'string'
                            }
                        }
                    }
                },
                'replacement': True,
                'invitation': {
                    'id': self.venue.get_invitation_id(submission_stage.desk_rejection_name + '_Reversion', '${{2/content/noteId/value}/number}'),
                    'invitees': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'signatures': [venue_id],
                    'maxReplies': 1,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)''',
                    'edit': {
                        'signatures': [self.venue.get_program_chairs_id()],
                        'readers': submission_stage.get_desk_rejection_readers(self.venue, '${{4/content/noteId/value}/number}'),
                        'writers': [ venue_id],
                        'note': {
                            'forum': '${4/content/noteId/value}',
                            'replyto': '${4/content/deskRejectionId/value}',
                            'signatures': [self.venue.get_program_chairs_id()],
                            'readers': ['${3/readers}'],
                            'writers': [ venue_id ],
                            'content': content
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=True)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_dates_invitation(self.venue.get_invitation_id(submission_stage.desk_rejection_name), process_file='../workflows/workflow_process/edit_desk_rejection_cdate_process.py', include_activation_date=True, include_due_date=False)
            edit_invitations_builder.set_edit_readers_one_level_invitation(self.venue.get_desk_rejected_id())
            edit_invitations_builder.set_edit_reveal_authors(self.venue.get_desk_rejected_id(), process_file='workflow_process/edit_reveal_authors_process.py')

    def set_submission_revision_invitation(self, submission_revision_stage=None):

        venue_id = self.venue_id
        submission_license = self.venue.submission_license
        revision_stage = submission_revision_stage if submission_revision_stage else self.venue.submission_revision_stage
        revision_invitation_id = self.venue.get_invitation_id(revision_stage.name)
        revision_cdate = tools.datetime_millis(revision_stage.start_date if revision_stage.start_date else datetime.datetime.now())
        revision_duedate = tools.datetime_millis(revision_stage.due_date) if revision_stage.due_date else None
        revision_expdate = tools.datetime_millis(revision_stage.exp_date) if revision_stage.exp_date else None
        if not revision_expdate:
            revision_expdate = tools.datetime_millis(revision_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if revision_stage.due_date else None

        if revision_duedate and revision_duedate < revision_cdate:
            revision_cdate = revision_duedate

        content = revision_stage.get_content(api_version='2', conference=self.venue)

        invitation = Invitation(id=revision_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=revision_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'revision_process_script': {
                    'value': self.get_process_content('process/submission_revision_process.py')
                },
                'source': {
                    'value': revision_stage.get_source_submissions(self.venue)
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(revision_stage.name, '${2/content/noteNumber/value}'),
                    'signatures': [venue_id],
                    'readers': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'writers': [venue_id],
                    'invitees': [venue_id, self.venue.get_authors_id(number='${3/content/noteNumber/value}')],
                    'cdate': revision_cdate,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['revision_process_script']['value']
    funcs = {
        'openreview': openreview,
        'datetime': datetime
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                    'edit': {
                        'ddate': {
                            'param': {
                                'range': [ 0, 9999999999999 ],
                                'optional': True
                            }
                        },
                        'signatures': {
                            'param': {
                                'items': [
                                    { 'value': self.venue.get_authors_id(number='${7/content/noteNumber/value}'), 'optional': True },
                                    { 'value': self.venue.get_program_chairs_id(), 'optional': True }
                                ]
                            }
                        },
                        'readers': revision_stage.get_edit_readers(self.venue, '${4/content/noteNumber/value}'),
                        'writers': [venue_id, self.venue.get_authors_id(number='${4/content/noteNumber/value}')],
                        'note': {
                            'id': '${4/content/noteId/value}',
                            'content': content
                        }
                    }
                }
            }
        )

        if revision_duedate:
            invitation.edit['invitation']['duedate'] = revision_duedate

        if revision_expdate:
            invitation.edit['invitation']['expdate'] = revision_expdate

        if revision_stage.preprocess_path:
            invitation.edit['invitation']['preprocess'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['revision_preprocess_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''
            invitation.content['revision_preprocess_script'] = {'value': self.get_process_content(revision_stage.preprocess_path)}

        # Allow license edition until full paper deadline
        if submission_license and revision_stage.allow_license_edition:
            if isinstance(submission_license, str):
                invitation.edit['invitation']['edit']['note']['license'] = submission_license
            elif len(submission_license) == 1:
                invitation.edit['invitation']['edit']['note']['license'] = submission_license[0]
            elif isinstance(submission_license, dict):
                invitation.edit['invitation']['edit']['note']['license'] = {
                    'param': {
                        'enum': [submission_license]
                    }
                }
            else:
                license_options = [ { "value": license, "description": license } for license in submission_license ]
                invitation.edit['invitation']['edit']['note']['license'] = {
                    "param": {
                        "enum": license_options
                    }
                }

        if self.venue.is_template_related_workflow():
            invitation_name = revision_stage.name.lower().replace('_', ' ')
            invitation.description = f'Configure the contents of the {invitation_name} form and set the date/time when the revision form is available to authors, when revisions are due, and when the revision form is no longer available to authors.'

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            domain_group = self.client.get_group(self.venue_id)
            is_full_submission_revision = revision_invitation_id == domain_group.content.get('full_submission_invitation_id', {}).get('value', '')
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_content_invitation(revision_invitation_id, allow_license_edition=revision_stage.allow_license_edition)
            process_file = '../workflows/workflow_process/edit_full_submission_deadline_process.py' if is_full_submission_revision else None
            preprocess_file = '../workflows/workflow_process/edit_full_submission_dates_preprocess.py' if is_full_submission_revision else None
            edit_invitations_builder.set_edit_dates_invitation(revision_invitation_id, process_file=process_file, preprocess_file=preprocess_file)

        return invitation

    def set_custom_stage_invitation(self):

        venue_id = self.venue_id
        custom_stage = self.venue.custom_stage
        custom_stage_invitation_id = self.venue.get_invitation_id(custom_stage.name)
        custom_stage_cdate = tools.datetime_millis(custom_stage.start_date if custom_stage.start_date else datetime.datetime.now())
        custom_stage_duedate = tools.datetime_millis(custom_stage.due_date) if custom_stage.due_date else None
        custom_stage_expdate = tools.datetime_millis(custom_stage.exp_date) if custom_stage.exp_date else None
        if not custom_stage_expdate:
            custom_stage_expdate = tools.datetime_millis(custom_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if custom_stage.due_date else None

        content = custom_stage.get_content(api_version='2', conference=self.venue)

        custom_stage_replyto = custom_stage.get_reply_to()
        custom_stage_source = custom_stage.get_source_submissions(self.venue)
        custom_stage_reply_type = custom_stage.get_reply_type()
        note_writers = None
        all_signatures = custom_stage.get_signatures(self.venue, '${7/content/noteNumber/value}')

        if custom_stage_reply_type == 'reply':
            paper_invitation_id = self.venue.get_invitation_id(name=custom_stage.child_invitations_name, number='${2/content/noteNumber/value}')
            with_invitation = self.venue.get_invitation_id(name=custom_stage.child_invitations_name, number='${6/content/noteNumber/value}')
            note_id = {
                'param': {
                    'withInvitation': with_invitation,
                    'optional': True
                }
            }
            edit_readers = ['${2/note/readers}']
            note_readers = custom_stage.get_readers(self.venue, '${5/content/noteNumber/value}')
            note_nonreaders = custom_stage.get_nonreaders(self.venue, number='${5/content/noteNumber/value}')
            note_writers = [venue_id, '${3/signatures}']
            invitees = custom_stage.get_invitees(self.venue, number='${3/content/noteNumber/value}')
            noninvitees = custom_stage.get_noninvitees(self.venue, number='${3/content/noteNumber/value}')
            if custom_stage_replyto == 'forum':
                reply_to = '${4/content/noteId/value}'
            elif custom_stage_replyto == 'withForum':
                reply_to = {
                    'param': {
                        'withForum': '${6/content/noteId/value}'
                    }
                }

        elif custom_stage_reply_type == 'revision':
            if custom_stage_reply_type in ['forum', 'withForum']:
                raise openreview.OpenReviewException('Custom stage cannot be used for revisions to submissions. Use the Submission Revision Stage instead.')

        if custom_stage_replyto not in ['forum', 'withForum']:
            custom_stage_source['reply_to'] = custom_stage_replyto
            paper_invitation_id = self.venue.get_invitation_id(name=custom_stage.child_invitations_name, prefix='${2/content/invitationPrefix/value}')
            with_invitation = self.venue.get_invitation_id(name=custom_stage.child_invitations_name, prefix='${6/content/invitationPrefix/value}')
            note_id = {
                'param': {
                    'withInvitation': with_invitation,
                    'optional': True
                }
            }
            reply_to = '${4/content/replyto/value}'

            if custom_stage_reply_type == 'revision':
                note_id = '${4/content/replyto/value}'
                reply_to = None
                edit_readers = [venue_id, '${2/signatures}']
                note_readers = None
                invitees = [venue_id, '${3/content/replytoSignatures/value}']
                noninvitees = []
                note_nonreaders = []
                all_signatures = ['${7/content/replytoSignatures/value}']

        process_path = 'process/custom_stage_process.py' if custom_stage.process_path is None else custom_stage.process_path
        invitation_content = {
            'source': { 'value': custom_stage_source },
            #'reply_to': { 'value': custom_stage_replyto },
            'email_pcs': { 'value': custom_stage.email_pcs },
            'email_sacs': { 'value': custom_stage.email_sacs },
            'notify_readers': { 'value': custom_stage.notify_readers },
            'email_template': { 'value': custom_stage.email_template if custom_stage.email_template else '' },
            'custom_stage_process_script': { 'value': self.get_process_content(process_path)}
        }

        if custom_stage.workflow_stage_name:
            invitation_content['workflow_stage_name'] = { 'value': custom_stage.workflow_stage_name }

        invitation = Invitation(id=custom_stage_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=custom_stage_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content = invitation_content,
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': paper_invitation_id,
                    'signatures': [venue_id],
                    'readers': invitees,
                    'writers': [venue_id],
                    'minReplies': 1,
                    'invitees': invitees,
                    'noninvitees': noninvitees,
                    'cdate': custom_stage_cdate,
                    'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['custom_stage_process_script']['value']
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
                                'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in all_signatures]
                            }
                        },
                        'readers': edit_readers,
                        'nonreaders': ['${2/note/nonreaders}'] if note_nonreaders else [],
                        'writers': [venue_id, '${2/signatures}'],
                        'note': {
                            'id': note_id,
                            'forum': '${4/content/noteId/value}',
                            'ddate': {
                                'param': {
                                    'range': [ 0, 9999999999999 ],
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'signatures': ['${3/signatures}'],
                            'content': content
                        }
                    }
                }
            }
        )

        if reply_to:
            invitation.edit['invitation']['edit']['note']['replyto'] = reply_to

        if custom_stage_replyto not in ['forum', 'withForum']:
            invitation.edit['content']['replyNumber'] = {
                'value': {
                    'param': {
                        'type': 'integer',
                        'optional': True
                    }
                }
            }
            invitation.edit['content']['replyto'] = {
                'value': {
                    'param': {
                        'type': 'string',
                        'optional': True
                    }
                }
            }
            invitation.edit['content']['invitationPrefix'] = {
                'value': {
                    'param': {
                        'type': 'string',
                        'optional': True
                    }
                }
            }

        if '${3/content/replytoReplytoSignatures/value}' in invitees:
            invitation.edit['content']['replytoReplytoSignatures'] = {
                'value': {
                    'param': {
                        'type': 'string',
                        'optional': True
                    }
                }
            }

        if custom_stage_reply_type == 'revision' or '${5/content/replytoSignatures/value}' in note_readers:
            invitation.edit['content']['replytoSignatures'] = {
                'value': {
                    'param': {
                        'type': 'string',
                        'optional': True
                    }
                }
            }

        if note_readers:
            invitation.edit['invitation']['edit']['note']['readers'] = note_readers

        if note_nonreaders:
            invitation.edit['invitation']['edit']['note']['nonreaders'] = note_nonreaders

        if note_writers:
            invitation.edit['invitation']['edit']['note']['writers'] = note_writers

        if custom_stage_duedate:
            invitation.edit['invitation']['duedate'] = custom_stage_duedate
        if custom_stage_expdate:
            invitation.edit['invitation']['expdate'] = custom_stage_expdate
        if not custom_stage.multi_reply:
            invitation.edit['invitation']['maxReplies'] = 1
        if custom_stage.preprocess_path:
            invitation.edit['invitation']['preprocess'] = self.get_process_content(custom_stage.preprocess_path)

        if custom_stage.description:
            invitation.edit['invitation']['description'] = custom_stage.description
        else:
            invitation.edit['invitation']['description'] = { 'param': { 'const': { 'delete': True } } }

        if self.venue.is_template_related_workflow():
            invitation_name = custom_stage.name.lower().replace('_', ' ')
            invitation.description = f'Configure the contents of the {invitation_name} form and set the date/time when the form is available to the participants, when replies are due, and when the form is no longer available.'

        self.save_invitation(invitation, replacement=False)

        if custom_stage.workflow_stage_name:
            self.update_domain_workflow_stages(custom_stage.workflow_stage_name, insert_after=custom_stage.workflow_stage_insert_after)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_content_invitation(custom_stage_invitation_id)
            edit_invitations_builder.set_edit_dates_invitation(custom_stage_invitation_id)

        return invitation

    def set_assignment_invitation(self, committee_id, submission_content=None, cdate=None):

        venue = self.venue
        venue_id = venue.get_id()
        assignment_invitation_id = venue.get_assignment_id(committee_id, deployed=True)
        committee_name = self.venue.get_committee_name(committee_id)
        is_reviewer = committee_name in venue.reviewer_roles
        is_area_chair = committee_name in venue.area_chair_roles
        is_senior_area_chair = committee_name in venue.senior_area_chair_roles
        review_stage = venue.review_stage if is_reviewer else venue.meta_review_stage
        is_ethics_reviewer = committee_id == venue.get_ethics_reviewers_id()

        area_chairs_id = self.venue.get_area_chairs_id()
        senior_area_chairs_id = self.venue.get_senior_area_chairs_id()
        default_submission_name = committee_name
        if is_reviewer:
            area_chairs_id = committee_id.replace(committee_name, self.venue.area_chairs_name)
            senior_area_chairs_id = committee_id.replace(committee_name, self.venue.senior_area_chairs_name)
            default_submission_name = venue.get_submission_committee_name(committee_name)

        if is_area_chair:
            area_chairs_id = committee_id
            senior_area_chairs_id = committee_id.replace(committee_name, self.venue.senior_area_chairs_name)
            default_submission_name = venue.get_submission_committee_name(committee_name)

        content = {
            'review_name': {
                'value': review_stage.name if review_stage else 'Official_Review'
            },
            'reviewers_id': {
                'value': committee_id
            },
            'reviewers_name': {
                'value': default_submission_name
            },
            'reviewers_anon_name': {
                'value': venue.get_anon_committee_name(default_submission_name)
            },
            'committee_role': {
                'value':  venue.get_standard_committee_role(committee_id=venue.get_reviewers_id())
            },
            'submission_committee_name': {
                'value': default_submission_name
            }
        }
        if committee_name == venue.area_chairs_name and venue.use_senior_area_chairs and not venue.sac_paper_assignments:
            content['sync_sac_id'] = {
                'value': venue.get_senior_area_chairs_id(number='{number}')
            }
            content['sac_assignment_id'] = {
                'value': venue.get_assignment_id(senior_area_chairs_id, deployed=True) if is_area_chair and venue.use_senior_area_chairs else ''
            }

        if is_ethics_reviewer:
            content = {
                'review_name': {
                    'value': venue.ethics_review_stage.name
                },
                'reviewers_id': {
                    'value': venue.get_ethics_reviewers_id()
                },
                'reviewers_name': {
                    'value': venue.ethics_reviewers_name
                },
                'reviewers_anon_name': {
                    'value': venue.anon_ethics_reviewers_name()
                },
                'committee_role': {
                    'value': venue.get_standard_committee_role(committee_id=venue.get_ethics_reviewers_id())
                }
            }

        preprocess = self.get_process_content('process/assignment_pre_process.js')
        process = self.get_process_content('process/assignment_post_process.py')

        invitation_readers = [venue_id]
        edge_invitees = [venue_id]
        edge_readers = [venue_id]
        edge_writers = [venue_id]
        edge_signatures = [venue_id, venue.get_program_chairs_id()]
        edge_nonreaders = []
        edge_head = {
            'param': {
                'type': 'note',
                'withVenueid': venue.get_submission_venue_id()
            }
        }
        if submission_content:
            edge_head['param']['withContent'] = submission_content

        if is_reviewer:
            edge_nonreaders = [venue.get_authors_id(number='${{2/head}/number}')]
            if venue.use_senior_area_chairs:
                invitation_readers.append(senior_area_chairs_id)
                edge_invitees.append(senior_area_chairs_id)
                edge_readers.append(venue.get_senior_area_chairs_id(number='${{2/head}/number}'))
                edge_writers.append(venue.get_senior_area_chairs_id(number='${{2/head}/number}'))
                edge_signatures.append(venue.get_senior_area_chairs_id(number='${{3/head}/number}'))
            if venue.use_area_chairs:
                invitation_readers.append(area_chairs_id)
                edge_invitees.append(area_chairs_id)
                edge_readers.append(venue.get_area_chairs_id(number='${{2/head}/number}'))
                edge_writers.append(venue.get_area_chairs_id(number='${{2/head}/number}'))
                edge_signatures.append(venue.get_area_chairs_id(number='${{3/head}/number}', anon=True))

        if is_ethics_reviewer:
            invitation_readers.append(venue.get_ethics_chairs_id())
            edge_nonreaders = [venue.get_authors_id(number='${{2/head}/number}')]
            edge_invitees.append(venue.get_ethics_chairs_id())
            edge_readers.append(venue.get_ethics_chairs_id())
            edge_writers.append(venue.get_ethics_chairs_id())
            edge_signatures.append(venue.get_ethics_chairs_id())

        if is_area_chair:
            invitation_readers.append(area_chairs_id)
            edge_nonreaders = [venue.get_authors_id(number='${{2/head}/number}')]
            content['committee_role'] = {
                'value':  venue.get_standard_committee_role(committee_id=area_chairs_id)
            }
            if venue.use_senior_area_chairs:
                invitation_readers.append(senior_area_chairs_id)
                edge_invitees.append(senior_area_chairs_id)
                edge_readers.append(venue.get_senior_area_chairs_id(number='${{2/head}/number}'))
                edge_writers.append(venue.get_senior_area_chairs_id(number='${{2/head}/number}'))
                edge_signatures.append(venue.get_senior_area_chairs_id(number='${{3/head}/number}'))

        if is_senior_area_chair:
            content = {
                'committee_role': {
                    'value':  venue.get_standard_committee_role(committee_id=senior_area_chairs_id)
                }
            }
            if not venue.sac_paper_assignments:
                edge_head = {
                    'param': {
                        'type': 'profile',
                        'inGroup': area_chairs_id
                    }
                }
                process = self.get_process_content('process/sac_assignment_post_process.py')
                preprocess=None
                edge_readers.append('${2/head}')
            else:
                invitation_readers.append(senior_area_chairs_id)
                edge_nonreaders = [venue.get_authors_id(number='${{2/head}/number}')]
                content['reviewers_id'] = {
                    'value': venue.get_senior_area_chairs_id()
                }
                content['reviewers_name'] = {
                        'value': venue.senior_area_chairs_name
                    }

        edge_readers.append('${2/tail}')

        invitation = Invitation(
            id = assignment_invitation_id,
            invitees = edge_invitees,
            readers = invitation_readers,
            writers = [venue_id],
            signatures = [venue.id],
            process=process,
            preprocess=preprocess,
            content=content,
            responseArchiveDate = venue.get_edges_archive_date(),
            edge = {
                'id': {
                    'param': {
                        'withInvitation': assignment_invitation_id,
                        'optional': True
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'readers':  edge_readers,
                'nonreaders': edge_nonreaders,
                'writers': edge_writers,
                'signatures': {
                    'param': { 
                        'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in edge_signatures], 
                        'default': [venue.get_program_chairs_id()]
                    }
                },
                'head': edge_head,
                'tail': {
                    'param': {
                        'type': 'profile',
                        'options': {
                            'group': committee_id
                        }
                    }
                },
                'weight': {
                    'param': {
                        'minimum': -1
                    }
                }
            }
        )

        if cdate:
            invitation.cdate = cdate
        if self.venue.is_template_related_workflow():
            baseurl = tools.get_site_url(self.client)
            link = f'{baseurl}/assignments?group={committee_id}'
            invitation.description = f'<span>Create draft assignments <a href={link}>here</a>.</span>'
        self.save_invitation(invitation, replacement=True)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_dates_one_level_invitation(assignment_invitation_id, include_exp_date=True)

    def set_expertise_selection_invitations(self):

        venue_id = self.venue_id
        expertise_selection_stage = self.venue.expertise_selection_stage

        with open(os.path.join(os.path.dirname(__file__), 'webfield/expertiseSelectionWebfield.js')) as webfield_reader:
            webfield_content = webfield_reader.read()

        def build_expertise_selection(committee_id):
            expertise_selection_id = self.venue.get_invitation_id(expertise_selection_stage.name, prefix=committee_id)
            invitation = Invitation(
                id= expertise_selection_id,
                cdate = tools.datetime_millis(expertise_selection_stage.start_date),
                duedate = tools.datetime_millis(expertise_selection_stage.due_date),
                expdate = tools.datetime_millis(expertise_selection_stage.due_date + datetime.timedelta(days = LONG_BUFFER_DAYS)) if expertise_selection_stage.due_date else None,
                responseArchiveDate = self.venue.get_edges_archive_date(),
                humanVerificationRequired = tools.DEFAULT_EDGE_TAG_HUMAN_VERIFICATION,
                invitees = [committee_id],
                signatures = [venue_id],
                readers = [venue_id, committee_id],
                writers = [venue_id],
                minReplies=1,
                web = webfield_content,
                edge = {
                    'id': {
                        'param': {
                            'withInvitation': expertise_selection_id,
                            'optional': True
                        }
                    },
                    'ddate': {
                        'param': {
                            # 'type': 'date',
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'cdate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'readers': [ venue_id, '${2/tail}' ],
                    'writers': [ venue_id, '${2/tail}' ],
                    'signatures': [ '${2/tail}' ],
                    'head': {
                        'param': {
                            'type': 'note'
                        }
                    },
                    'tail': {
                        'param': {
                            'type': 'profile',
                            'inGroup': committee_id,
                            'options': {
                                'group': committee_id
                            }
                        }
                    },
                    'label': {
                        'param': {
                            'enum': ['Include' if expertise_selection_stage.include_option else 'Exclude'],
                        }
                    }
                }
            )

            self.save_invitation(invitation, replacement=True)

        build_expertise_selection(self.venue.get_reviewers_id())

        if self.venue.use_area_chairs:
            build_expertise_selection(self.venue.get_area_chairs_id())

        if self.venue.use_senior_area_chairs:
            build_expertise_selection(self.venue.get_senior_area_chairs_id())

    def set_registration_invitations(self):

        venue = self.venue
        venue_id = self.venue_id

        for registration_stage in venue.registration_stages:
            committee_id = registration_stage.committee_id

            readers = [venue_id, committee_id]

            registration_parent_invitation_id = venue.get_invitation_id(name=f'{registration_stage.name}_Form', prefix=committee_id)
            invitation = Invitation(
                id = registration_parent_invitation_id,
                readers = [venue_id],
                writers = [venue_id],
                signatures = [venue_id],
                invitees = [venue_id, venue.support_user],
                edit = {
                    'signatures': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'note': {
                        'id': {
                            'param': {
                                'withInvitation': registration_parent_invitation_id,
                                'optional': True
                            }
                        },
                        'ddate': {
                            'param': {
                                'range': [ 0, 9999999999999 ],
                                'optional': True,
                                'deletable': True
                            }
                        },
                        'readers': readers,
                        'writers': [venue_id],
                        'signatures': [venue_id],
                        'content': {
                            'title': {
                                'order': 1,
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'maxLength': 250
                                    }
                                }
                            },
                            'instructions': {
                                'order': 2,
                                'value': {
                                    'param': {
                                        'type': 'string',
                                        'maxLength': 250000,
                                        'markdown': True,
                                        'input': 'textarea'
                                    }
                                }
                            }
                        }
                    }
                }
            )
            self.save_invitation(invitation, replacement=True)

            registration_notes = self.client.get_notes(invitation=registration_parent_invitation_id)
            if registration_notes:
                print('Updating existing registration note')
                forum_edit = self.client.post_note_edit(invitation = self.venue.get_meta_invitation_id(),
                    signatures=[venue_id],
                    note = Note(
                        id = registration_notes[0].id,
                        content = {
                            'instructions': { 'value': registration_stage.instructions },
                            'title': { 'value': registration_stage.title}
                        }
                    ))
            else:
                forum_edit = self.client.post_note_edit(invitation=invitation.id,
                    signatures=[venue_id],
                    note = Note(
                        signatures = [venue_id],
                        content = {
                            'instructions': { 'value': registration_stage.instructions },
                            'title': { 'value': registration_stage.title}
                        }
                    )
                )
            forum_note_id = forum_edit['note']['id']
            start_date = registration_stage.start_date
            due_date = registration_stage.due_date
            expdate = registration_stage.expdate if registration_stage.expdate else due_date

            registration_content = registration_stage.get_content(api_version='2', conference=self.venue)

            committee_name = venue.get_committee_name(committee_id, pretty=True)

            registration_invitation_id = venue.get_invitation_id(name=f'{registration_stage.name}', prefix=committee_id)
            invitation=Invitation(id=registration_invitation_id,
                invitees=[committee_id],
                readers=readers,
                writers=[venue_id],
                signatures=[venue_id],
                cdate = tools.datetime_millis(start_date) if start_date else None,
                duedate = tools.datetime_millis(due_date) if due_date else None,
                expdate = tools.datetime_millis(expdate) if expdate else None,
                maxReplies = 1,
                minReplies = 1,
                description = f'Configure the content of the {committee_name} registration form, set the date/time when the registration is available, when it is due, and when it is no longer available. Change the registration form title and instructions [here]({tools.get_site_url(self.client)}/forum?id={forum_note_id}).',
                edit={
                    'signatures': { 'param': { 'regex': '~.*' }},
                    'readers': [venue_id, '${2/signatures}'],
                    'note': {
                        'id': {
                            'param': {
                                'withInvitation': registration_invitation_id,
                                'optional': True
                            }
                        },
                        'ddate': {
                            'param': {
                                'range': [ 0, 9999999999999 ],
                                'optional': True,
                                'deletable': True
                            }
                        },
                        'forum': forum_note_id,
                        'replyto': forum_note_id,
                        'signatures': ['${3/signatures}'],
                        'readers': [venue_id, '${3/signatures}'],
                        'writers': [venue_id, '${3/signatures}'],
                        'content': registration_content
                    }
                }
            )
            self.save_invitation(invitation, replacement=True)

            if self.venue.is_template_related_workflow():
                edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
                edit_invitations_builder.set_edit_dates_one_level_invitation(registration_invitation_id, include_due_date=True, include_exp_date=True)
                edit_invitations_builder.set_edit_content_invitation(registration_invitation_id)

    def set_paper_recruitment_invitation(self, invitation_id, committee_id, invited_committee_name, hash_seed, assignment_title=None, due_date=None, invited_label='Invited', accepted_label='Accepted', declined_label='Declined', proposed=False):
        venue = self.venue

        process_file='process/simple_paper_recruitment_process.py' if proposed else 'process/paper_recruitment_process.py'
        process_content = self.get_process_content(process_file)
        preprocess_content = self.get_process_content('process/paper_recruitment_pre_process.js')

        invitation_content = {
            'committee_name': { 'value':  venue.get_committee_name(committee_id, pretty=True) },
            'hash_seed': { 'value': hash_seed, 'readers': [ venue.venue_id ]},
            'committee_id': { 'value': committee_id },
            'committee_invited_id': { 'value': venue.get_committee_id(name=invited_committee_name + '/Invited') if invited_committee_name else ''},
            'invite_assignment_invitation_id': { 'value': venue.get_assignment_id(committee_id, invite=True)},
            'assignment_invitation_id': { 'value': venue.get_assignment_id(committee_id) if assignment_title else venue.get_assignment_id(committee_id, deployed=True) },
            'invited_label': { 'value': invited_label },
            'accepted_label': { 'value': accepted_label },
            'declined_label': { 'value': declined_label },
            'assignment_title': { 'value': assignment_title } if assignment_title else { 'delete': True },
            'external_committee_id': { 'value': venue.get_committee_id(name=invited_committee_name) if invited_committee_name else '' },
            'external_paper_committee_id': {'value': venue.get_committee_id(name=invited_committee_name, number='{number}') if assignment_title else ''}
        }

        content = deepcopy(default_content.paper_recruitment_v2)

        with open(os.path.join(os.path.dirname(__file__), 'webfield/paperRecruitResponseWebfield.js')) as webfield_reader:
            webfield_content = webfield_reader.read()

        paper_recruitment_invitation = Invitation(
                id = invitation_id,
                invitees = ['everyone'],
                signatures = [venue.id],
                readers = ['everyone'],
                writers = [venue.id],
                content = invitation_content,
                edit = {
                    'signatures': { 
                        'param': { 
                            'items': [
                                { 'prefix': '~.*', 'optional': True }, 
                                { 'value': '(guest)', 'optional': True }
                            ]
                        }
                    },
                    'readers': [venue.id],
                    'note' : {
                        'signatures':['${3/signatures}'],
                        'readers': [venue.id, '${2/content/user/value}', '${2/content/inviter/value}'],
                        'writers': [venue.id, '${3/signatures}'],
                        'content': content
                    }
                },
                process = process_content,
                preprocess = preprocess_content,
                web = webfield_content
            )
        self.save_invitation(paper_recruitment_invitation, replacement=True)

    def set_submission_reviewer_group_invitation(self, reviewers_name=None):

        venue_id = self.venue_id
        invitation_id = self.venue.get_invitation_id(f'{self.venue.submission_stage.name}_Group', prefix=self.venue.get_reviewers_id(name=reviewers_name))
        cdate=tools.datetime_millis(self.venue.submission_stage.second_due_date_exp_date if self.venue.submission_stage.second_due_date_exp_date else self.venue.submission_stage.exp_date)

        invitation = Invitation(id=invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=cdate,
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.group_edit_process
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                'group': {
                    'id': self.venue.get_reviewers_id(number='${2/content/noteNumber/value}', name=reviewers_name),
                    'readers': self.venue.group_builder.get_reviewer_paper_group_readers('${3/content/noteNumber/value}', name=reviewers_name),
                    'nonreaders': [self.venue.get_authors_id('${3/content/noteNumber/value}')],
                    'deanonymizers': self.venue.group_builder.get_reviewer_identity_readers('${3/content/noteNumber/value}', name=reviewers_name),
                    'writers': self.venue.group_builder.get_reviewer_paper_group_writers('${3/content/noteNumber/value}'),
                    'signatures': [self.venue.id],
                    'signatories': [self.venue.id],
                    'anonids': True
                }

            }
        )

        if self.venue.is_template_related_workflow():
            invitation.description = f'This step runs automatically at its "activation date", and creates a Reviewers group for each article submission. Here configure the Deanonymizers which will determine which groups can see the Reviewers\' true identities. You can set this step\'s Activation date earlier than the article submission deadline if you want to create the groups earlier.'

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_group_deanonymizers_invitation(invitation_id)
            edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_submission_area_chair_group_invitation(self, area_chairs_name=None):

        venue_id = self.venue_id
        invitation_id = self.venue.get_invitation_id(f'{self.venue.submission_stage.name}_Group', prefix=self.venue.get_area_chairs_id(name=area_chairs_name))
        cdate=tools.datetime_millis(self.venue.submission_stage.second_due_date_exp_date if self.venue.submission_stage.second_due_date_exp_date else self.venue.submission_stage.exp_date)


        invitation = Invitation(id=invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=cdate,
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.group_edit_process
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                'group': {
                    'id': self.venue.get_area_chairs_id(number='${2/content/noteNumber/value}', name=area_chairs_name),
                    'readers': self.venue.group_builder.get_area_chair_paper_group_readers('${3/content/noteNumber/value}', name=area_chairs_name),
                    'nonreaders': [self.venue.get_authors_id('${3/content/noteNumber/value}')],
                    'deanonymizers': self.venue.group_builder.get_area_chair_identity_readers('${3/content/noteNumber/value}', name=area_chairs_name),
                    'writers': [self.venue.id],
                    'signatures': [self.venue.id],
                    'signatories': [self.venue.id],
                    'anonids': True,
                }

            }
        )

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_group_deanonymizers_invitation(invitation_id)
            edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_submission_senior_area_chair_group_invitation(self):

        venue_id = self.venue_id
        invitation_id = self.venue.get_invitation_id(f'{self.venue.submission_stage.name}_Group', prefix=self.venue.get_senior_area_chairs_id())
        cdate=tools.datetime_millis(self.venue.submission_stage.second_due_date_exp_date if self.venue.submission_stage.second_due_date_exp_date else self.venue.submission_stage.exp_date)


        invitation = Invitation(id=invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=cdate,
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.group_edit_process
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                'group': {
                    'id': self.venue.get_senior_area_chairs_id(number='${2/content/noteNumber/value}'),
                    'readers': self.venue.group_builder.get_senior_area_chair_identity_readers('${3/content/noteNumber/value}'),
                    'nonreaders': [self.venue.get_authors_id('${3/content/noteNumber/value}')],
                    'writers': [self.venue.id],
                    'signatures': [self.venue.id],
                    'signatories': [self.venue.id, self.venue.get_senior_area_chairs_id(number='${3/content/noteNumber/value}')],
                }

            }
        )

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_group_deanonymizers_invitation(invitation_id, readers_only=True)
            edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_ethics_paper_groups_invitation(self):

        venue = self.venue
        venue_id = self.venue_id
        ethics_stage = venue.ethics_review_stage
        invitation_id = venue.get_invitation_id(f'{venue.submission_stage.name}_Group', prefix=self.venue.get_ethics_reviewers_id())

        invitation = Invitation(id=invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=tools.datetime_millis(datetime.datetime.now()),
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.group_edit_process
            }],
            content = {
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                        'content': { 'flagged_for_ethics_review': True }
                    }
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                'group': {
                    'id': venue.get_ethics_reviewers_id(number='${2/content/noteNumber/value}'),
                    'readers': [venue_id,
                                venue.get_ethics_reviewers_id(number='${3/content/noteNumber/value}'),
                                venue.get_ethics_chairs_id()],
                    'nonreaders': [venue.get_authors_id('${3/content/noteNumber/value}')],
                    'deanonymizers': [venue_id, venue.get_ethics_chairs_id()],
                    'writers': [venue_id],
                    'signatures': [venue_id],
                    'signatories': [venue_id],
                    'anonids': True
                }
            }
        )

        if self.venue.is_template_related_workflow():
            invitation.description = 'This step creates an Ethics Reviewers group for each submission flagged for ethics review, when the submission is flagged. Here configure the Deanonymizers which will determine which groups can see the Ethics Reviewers\' true identities.'

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_group_deanonymizers_invitation(invitation_id, include_ethics=True)
            edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_ethics_submission_release_invitation(self, activation_date):
        """Create the step that gives the ethics committee access to the submissions flagged for ethics review.

        Its edits add the ethics committee to the readers of a flagged submission and keep the readers it already
        has. At its activation date, and whenever it is edited, it releases every flagged submission that is not
        public; a submission flagged after the activation date is released when it is flagged.

        :param activation_date: Timestamp (ms) when the flagged submissions are released
        :type activation_date: int
        :return: The ethics participation invitation
        :rtype: openreview.api.Invitation
        """
        venue = self.venue
        venue_id = self.venue_id
        invitation_id = venue.get_invitation_id(f'{venue.submission_stage.name}_Ethics_Release')

        invitation = Invitation(
            id=invitation_id,
            invitees=[f'{venue_id}/Automated_Administrator'],
            signatures=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            cdate=activation_date,
            description='This step runs automatically at its "activation date", and gives the ethics committee access to the submissions flagged for ethics review. The ethics committee participates in the comments of the submissions flagged after the activation date as soon as they are flagged. Here configure which members of the ethics committee can read the flagged submissions.',
            content={
                'source': {
                    'value': {
                        'venueid': [venue.get_submission_venue_id()],
                        'content': { 'flagged_for_ethics_review': True }
                    }
                }
            },
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.get_process_content('../workflows/process/ethics_submission_release_process.py')
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': venue.get_submission_id()
                        }
                    },
                    # the escaped list operation is stored as is, so the Readers edit can replace the readers it
                    # adds, and each note edit receives { 'add': [...] }; its variables have the same depth as in a
                    # param const, the paper number is three levels up from the reader (readers/add/<index>)
                    'readers': {
                        'const': {
                            'add': [
                                venue.get_ethics_chairs_id(),
                                venue.get_ethics_reviewers_id(number='${{3/id}/number}')
                            ]
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
        edit_invitations_builder.set_edit_ethics_release_readers_invitation(invitation_id)
        edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_ethics_review_release_invitation(self, activation_date):
        """Create the step that gives the ethics committee access to the reviews of the submissions flagged for ethics review.

        :param activation_date: Timestamp (ms) when the reviews of the flagged submissions are released
        :type activation_date: int
        :return: The ethics participation invitation
        :rtype: openreview.api.Invitation
        """
        return self.set_ethics_reply_release_invitation(self.venue.review_stage, 'reviews', activation_date)

    def set_ethics_meta_review_release_invitation(self, activation_date):
        """Create the step that gives the ethics committee access to the meta reviews of the submissions flagged for ethics review.

        :param activation_date: Timestamp (ms) when the meta reviews of the flagged submissions are released
        :type activation_date: int
        :return: The ethics participation invitation
        :rtype: openreview.api.Invitation
        """
        return self.set_ethics_reply_release_invitation(self.venue.meta_review_stage, 'meta reviews', activation_date)

    def set_ethics_reply_release_invitation(self, stage, replies_label, activation_date):
        """Create the step that gives the ethics committee access to the replies of a stage, such as the reviews,
        of the submissions flagged for ethics review.

        The reply invitations are not edited: its edits add the ethics committee to the readers of a reply and keep
        the readers it already has. At its activation date, and whenever it is edited, it releases the replies of every
        flagged submission that are not public; afterwards, the replies of a submission are released when the submission
        is flagged and when a reply is posted or edited on a flagged submission.

        :param stage: Stage of the replies, its name names the release and its child invitations are the ones of the replies
        :type stage: openreview.stages.ReviewStage or openreview.stages.MetaReviewStage
        :param replies_label: Name of the replies in the description of the release, e.g. 'reviews'
        :type replies_label: str
        :param activation_date: Timestamp (ms) when the replies of the flagged submissions are released
        :type activation_date: int
        :return: The ethics participation invitation
        :rtype: openreview.api.Invitation
        """
        venue = self.venue
        venue_id = self.venue_id
        invitation_id = venue.get_invitation_id(f'{stage.name}_Ethics_Release')
        # the paper number of the reply comes from the noteNumber of the release edit; the param/<key> segments
        # don't count in the depth, so the edit is four levels up from the reader (note/readers/add/<index>)
        # and two levels up from the reply id (note/id)
        paper_number = '${4/content/noteNumber/value}'

        invitation = Invitation(
            id=invitation_id,
            invitees=[f'{venue_id}/Automated_Administrator'],
            signatures=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            cdate=activation_date,
            description=f'This step runs automatically at its "activation date", and gives the ethics committee access to the {replies_label} of the submissions flagged for ethics review. The {replies_label} of submissions flagged after the activation date are released when the submissions are flagged, and {replies_label} posted afterwards are released when they are posted. Here configure which members of the ethics committee can read the {replies_label}.',
            content={
                'source': {
                    'value': {
                        'venueid': [venue.get_submission_venue_id()],
                        'content': { 'flagged_for_ethics_review': True }
                    }
                },
                # name of the reply invitation of each submission, used to find the replies to release
                'reply_name': {
                    'value': stage.child_invitations_name
                }
            },
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.get_process_content('../workflows/process/ethics_reply_release_process.py')
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'noteNumber': {
                        'value': {
                            'param': {
                                'type': 'integer'
                            }
                        }
                    }
                },
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': venue.get_invitation_id(stage.child_invitations_name, number='${2/content/noteNumber/value}')
                        }
                    },
                    # the escaped list operation is stored as is, so the Readers edit can replace the readers it
                    # adds, and each note edit receives { 'add': [...] }; its variables have the same depth as in a
                    # param const
                    'readers': {
                        'const': {
                            'add': [
                                venue.get_ethics_chairs_id(),
                                venue.get_ethics_reviewers_id(number=paper_number)
                            ]
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
        edit_invitations_builder.set_edit_ethics_release_readers_invitation(invitation_id, paper_number=paper_number)
        edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_ethics_comment_participation_invitation(self, activation_date):
        """Create the step that lets the ethics committee participate in the official comments of the submissions
        flagged for ethics review.

        Its edits change the official comment invitation of a flagged submission: the ethics chairs and the ethics
        reviewers of the submission can read the invitation and post comments with it, and they are reader options of
        the comments. The comments already posted keep their readers. At its activation date, and whenever it is edited,
        it adds the ethics committee to the comment invitations of every flagged submission; afterwards, to the comment
        invitation of a submission when the submission is flagged, and again whenever the official comment invitations are
        updated, since that replaces them.

        :param activation_date: Timestamp (ms) when the ethics committee starts participating in the comments of the flagged submissions
        :type activation_date: int
        :return: The ethics participation invitation
        :rtype: openreview.api.Invitation
        """
        venue = self.venue
        venue_id = self.venue_id
        comment_name = venue.comment_stage.official_comment_name
        invitation_id = venue.get_invitation_id(f'{comment_name}_Ethics_Participation')
        # the paper number comes from the noteNumber of the participation edit; the param/<key> segments of that
        # edit don't count in the depth, so the edit is four levels up from an added group (invitation/readers/add/<index>)
        # and two levels up from the invitation id (invitation/id)
        paper_number = '${4/content/noteNumber/value}'
        ethics_committee = [venue.get_ethics_chairs_id(), venue.get_ethics_reviewers_id(number=paper_number)]

        invitation = Invitation(
            id=invitation_id,
            invitees=[f'{venue_id}/Automated_Administrator'],
            signatures=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            cdate=activation_date,
            description='This step runs automatically at its "activation date", and lets the ethics committee participate in the official comments of the submissions flagged for ethics review: the ethics chairs and the assigned ethics reviewers can post comments and can be selected as readers of the comments. The ethics committee participates in the comments of the submissions flagged after the activation date as soon as they are flagged.',
            content={
                'source': {
                    'value': {
                        'venueid': [venue.get_submission_venue_id()],
                        'content': { 'flagged_for_ethics_review': True }
                    }
                },
                # name of the comment invitation of each submission, used to find the comment invitations to add the ethics committee to
                'reply_name': {
                    'value': comment_name
                }
            },
            date_processes=[{
                'dates': ["#{4/cdate}", self.update_date_string],
                'script': self.get_process_content('../workflows/process/ethics_comment_participation_process.py')
            }],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'noteNumber': {
                        'value': {
                            'param': {
                                'type': 'integer'
                            }
                        }
                    },
                    # the options of the signatures and of the comment readers are param items, which an edit
                    # replaces as a whole; the process sends the options the comment invitation already has
                    # with the ethics committee added to them
                    'signatureItems': {
                        'value': {
                            'param': {
                                'type': 'object[]'
                            }
                        }
                    },
                    'readerItems': {
                        'value': {
                            'param': {
                                'type': 'object[]'
                            }
                        }
                    }
                },
                'invitation': {
                    'id': venue.get_invitation_id(comment_name, number='${2/content/noteNumber/value}'),
                    'signatures': [venue_id],
                    # only the readers of an invitation can post with it, so the ethics committee reads it as well
                    'readers': {
                        'param': {
                            'const': {
                                'add': ethics_committee
                            }
                        }
                    },
                    'invitees': {
                        'param': {
                            'const': {
                                'add': ethics_committee
                            }
                        }
                    },
                    # the params of the comment edits belong to the comment invitation, so for the participation edit every
                    # segment of their path counts in the depth (invitation/edit/signatures/param/items)
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': '${5/content/signatureItems/value}'
                            }
                        },
                        'note': {
                            'readers': {
                                'param': {
                                    'items': '${6/content/readerItems/value}'
                                }
                            }
                        }
                    }
                }
            }
        )

        self.save_invitation(invitation, replacement=False)

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
        edit_invitations_builder.set_edit_dates_one_level_invitation(invitation_id)

        return invitation

    def set_ethics_review_invitation(self):

        venue_id = self.venue_id
        ethics_review_stage = self.venue.ethics_review_stage
        ethics_review_invitation_id = self.venue.get_invitation_id(ethics_review_stage.name)
        ethics_review_cdate = tools.datetime_millis(ethics_review_stage.start_date if ethics_review_stage.start_date else datetime.datetime.now())
        ethics_review_duedate = tools.datetime_millis(ethics_review_stage.due_date) if ethics_review_stage.due_date else None
        ethics_review_expdate = tools.datetime_millis(ethics_review_stage.exp_date) if ethics_review_stage.exp_date else None
        if not ethics_review_expdate:
            ethics_review_expdate = tools.datetime_millis(ethics_review_stage.due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if ethics_review_stage.due_date else None

        content = ethics_review_stage.get_content(api_version='2', conference=self.venue)

        invitation = Invitation(id=ethics_review_invitation_id,
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=ethics_review_cdate,
            date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
            }],
            content={
                'source': {
                    'value': {
                        'venueid': self.venue.get_active_venue_ids(),
                        'content': { 'flagged_for_ethics_review': True }                        
                    }
                }
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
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
                    'id': self.venue.get_invitation_id(ethics_review_stage.name, '${2/content/noteNumber/value}'),
                    'signatures': [ venue_id ],
                    'readers': [venue_id, self.venue.get_ethics_reviewers_id(number='${3/content/noteNumber/value}')],
                    'writers': [venue_id],
                    'invitees': [venue_id, self.venue.get_ethics_reviewers_id(number='${3/content/noteNumber/value}')],
                    'maxReplies': 1,
                    'cdate': ethics_review_cdate,
                    'edit': {
                        'signatures': {
                            'param': {
                                'items': [ { 'prefix': s, 'optional': True } if '.*' in s else { 'value': s, 'optional': True } for s in ethics_review_stage.get_signatures(self.venue, '${7/content/noteNumber/value}')]
                            }
                        },
                        'readers': ['${2/note/readers}'],
                        'nonreaders': ['${2/note/nonreaders}'],
                        'writers': [venue_id],
                        'note': {
                            'id': {
                                'param': {
                                    'withInvitation': self.venue.get_invitation_id(ethics_review_stage.name, '${6/content/noteNumber/value}'),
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
                            'readers': ethics_review_stage.get_readers(self.venue, '${5/content/noteNumber/value}', '${3/signatures}'),
                            'nonreaders': ethics_review_stage.get_nonreaders(self.venue, '${5/content/noteNumber/value}'),
                            'writers': [venue_id, '${3/signatures}'],
                            'content': content
                        }
                    }
                }

            }
        )

        if ethics_review_stage.process_path:
            invitation.content['ethics_review_process_script'] = {
               'value': self.get_process_content(ethics_review_stage.process_path)
            }
            invitation.edit['invitation']['process'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['ethics_review_process_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''

        if ethics_review_stage.preprocess_path:
            invitation.content['ethics_review_preprocess_script'] = {
                'value': self.get_process_content(ethics_review_stage.preprocess_path)
            }
            invitation.edit['invitation']['preprocess'] = '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['ethics_review_preprocess_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
'''

        if ethics_review_duedate:
            invitation.edit['invitation']['duedate'] = ethics_review_duedate

        if ethics_review_expdate:
            invitation.edit['invitation']['expdate'] = ethics_review_expdate

        if self.venue.is_template_related_workflow():
            invitation.description = 'Configure the contents of the ethics review form (form fields can be added or removed), who can see the ethics reviews, and set the date/time when the ethics review form is available to ethics reviewers, when ethics reviews are due, and when the ethics review form is no longer available to ethics reviewers. The ethics review form is only created for the submissions flagged for ethics review.'

        self.save_invitation(invitation, replacement=False)

        if self.venue.is_template_related_workflow():
            edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, self.venue_id)
            edit_invitations_builder.set_edit_content_invitation(ethics_review_invitation_id)
            edit_invitations_builder.set_edit_reply_readers_invitation(ethics_review_invitation_id, include_ethics=True)
            edit_invitations_builder.set_edit_dates_invitation(ethics_review_invitation_id)

        return invitation

    def set_ethics_stage_invitation(self):
        venue_id = self.venue_id
        ethics_review_stage = self.venue.ethics_review_stage
        ethics_stage_name = ethics_review_stage.name
        ethics_stage_id = f'{venue_id}/-/{ethics_stage_name}_Flag'
        submission_id = self.venue.submission_stage.get_submission_id(self.venue)

        flag_readers = [venue_id, self.venue.get_ethics_chairs_id(), self.venue.get_ethics_reviewers_id('${{4/id}/number}')]
        if self.venue.use_senior_area_chairs:
            flag_readers.append(self.venue.get_senior_area_chairs_id('${{4/id}/number}'))
        if self.venue.use_area_chairs:
            flag_readers.append(self.venue.get_area_chairs_id('${{4/id}/number}'))
        flag_readers.append(self.venue.get_reviewers_id('${{4/id}/number}'))

        ethics_stage_invitation = Invitation(
            id=ethics_stage_id,
            invitees = [venue_id],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'note': {
                    'id': {
                        'param': {
                            'withInvitation': submission_id,
                            'optional': True
                        }
                    },
                    'signatures': [ self.venue.get_authors_id('${{2/id}/number}') ],
                    'writers': [venue_id, self.venue.get_authors_id('${{2/id}/number}')],
                    'content': {
                        'flagged_for_ethics_review': {
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [True, False],
                                    'input': 'radio'
                                }
                            },
                            'readers': flag_readers
                        },
                        'ethics_comments': {
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 5000,
                                    'markdown': True,
                                    'input': 'textarea',
                                    'optional': True,
                                    'deletable': True
                                }
                            },
                            'readers': [venue_id, self.venue.get_ethics_chairs_id(), self.venue.get_ethics_reviewers_id('${{4/id}/number}')]
                        }
                    }
                }
            }
        )

        # the workflow venues have their own flag process, it doesn't change the readers of the submission and its replies
        if self.venue.is_template_related_workflow():
            ethics_stage_invitation.process = self.get_process_content('../workflows/process/ethics_review_flag_process.py')
        elif ethics_review_stage.flag_process_path:
            ethics_stage_invitation.process = self.get_process_content(ethics_review_stage.flag_process_path)

        self.save_invitation(ethics_stage_invitation, replacement=False)
        return ethics_stage_invitation

    def set_SAC_ethics_flag_invitation(self, sac_ethics_flag_duedate=None):

        venue_id = self.venue_id
        venue = self.venue
        ethics_review_stage = self.venue.ethics_review_stage
        if ethics_review_stage:
            sac_ethics_flag_name = f'SAC_{ethics_review_stage.name}_Flag'
            sac_ethics_flag_id = f'{venue_id}/-/{sac_ethics_flag_name}'
            cdate = tools.datetime_millis(datetime.datetime.now())

            invitation = Invitation(id=sac_ethics_flag_id,
                invitees=[venue_id],
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                cdate=cdate,
                date_processes=[{
                'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                'script': self.invitation_edit_process
                }],
                content={
                    'sac_ethics_flag_script': {
                        'value': self.get_process_content('process/sac_ethics_flag_process.py')
                    }
                },
                edit={
                        'signatures': [venue_id],
                        'readers': [venue_id],
                        'writers': [venue_id],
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
                            'id': self.venue.get_invitation_id(sac_ethics_flag_name, '${2/content/noteNumber/value}'),
                            'signatures': [venue_id],
                            'readers': [venue_id, self.venue.get_senior_area_chairs_id(number='${3/content/noteNumber/value}')],
                            'writers': [venue_id],
                            'invitees': [venue_id, self.venue.get_senior_area_chairs_id(number='${3/content/noteNumber/value}')],
                            'maxReplies': 1,
                            'cdate': cdate,
                            'process': '''def process(client, edit, invitation):
    meta_invitation = client.get_invitation(invitation.invitations[0])
    script = meta_invitation.content['sac_ethics_flag_script']['value']
    funcs = {
        'openreview': openreview
    }
    exec(script, funcs)
    funcs['process'](client, edit, invitation)
''',
                            'edit': {
                                'signatures': {
                                    'param': {
                                        'items': [
                                            { 'value': venue.get_senior_area_chairs_id(number='${7/content/noteNumber/value}'), 'optional': True },
                                            { 'value': venue.get_program_chairs_id(), 'optional': True }
                                        ]
                                    }
                                },
                                'readers': ['${2/note/readers}'],
                                'nonreaders': ['${2/note/nonreaders}'],
                                'writers': [venue_id],
                                'note': {
                                    'id': {
                                        'param': {
                                            'withInvitation': self.venue.get_invitation_id(sac_ethics_flag_name, '${6/content/noteNumber/value}'),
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
                                    'readers': [venue.get_program_chairs_id(), venue.get_senior_area_chairs_id(number='${5/content/noteNumber/value}')],
                                    'nonreaders': [venue.get_authors_id(number='${5/content/noteNumber/value}')],
                                    'writers': [venue_id, '${3/signatures}'],
                                    'content': {
                                        'ethics_review_flag': {
                                            'value': {
                                                'param': {
                                                    'type': 'string',
                                                    'enum': ['Yes'],
                                                    'input': 'checkbox'
                                                }
                                            }
                                        },
                                        'comments': {
                                            'value': {
                                                'param': {
                                                    'type': 'string',
                                                    'maxLength': 5000,
                                                    'markdown': True,
                                                    'input': 'textarea',
                                                    'optional': True,
                                                    'deletable': True
                                                }
                                            },
                                            'description': 'Optional comment to Program Chairs.'
                                        }
                                    }
                                }
                            }
                        }
                    }
            )

            if sac_ethics_flag_duedate:
                invitation.edit['invitation']['expdate'] = tools.datetime_millis(sac_ethics_flag_duedate)

            self.save_invitation(invitation, replacement=True)

    def set_reviewer_recommendation_invitation(self, start_date, due_date, total_recommendations):

        venue_id = self.venue_id
        venue = self.venue

        recommendation_invitation_id = venue.get_recommendation_id()

        with open(os.path.join(os.path.dirname(__file__), 'webfield/recommendationWebfield.js')) as webfield_reader:
            webfield_content = webfield_reader.read()

        recommendation_invitation = Invitation(
            id=recommendation_invitation_id,
            cdate=tools.datetime_millis(start_date) if start_date else None,
            duedate=tools.datetime_millis(due_date) if due_date else None,
            expdate=tools.datetime_millis(due_date + datetime.timedelta(minutes = SHORT_BUFFER_MIN)) if due_date else None,
            responseArchiveDate = venue.get_edges_archive_date(),
            invitees=[venue.get_area_chairs_id()] + ([venue.get_senior_area_chairs_id()] if venue.use_senior_area_chairs else []),
            signatures = [venue_id],
            readers = [venue_id, venue.get_area_chairs_id()] + ([venue.get_senior_area_chairs_id()] if venue.use_senior_area_chairs else []),
            writers = [venue_id],
            minReplies = total_recommendations,
            web = webfield_content,
            content = {
                'total_recommendations': {
                    'value': total_recommendations
                }
            },
            edge = {
                'id': {
                    'param': {
                        'withInvitation': recommendation_invitation_id,
                        'optional': True
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'readers':  [venue_id, venue.get_area_chairs_id(number='${{2/head}/number}'), venue.get_senior_area_chairs_id(number='${{2/head}/number}')] if venue.use_senior_area_chairs else [venue_id, venue.get_area_chairs_id(number='${{2/head}/number}')],
                'nonreaders': [venue.get_authors_id(number='${{2/head}/number}')],
                'writers': [venue_id, venue.get_area_chairs_id(number='${{2/head}/number}'), venue.get_senior_area_chairs_id(number='${{2/head}/number}')] if venue.use_senior_area_chairs else [venue_id, venue.get_area_chairs_id(number='${{2/head}/number}')],
                'signatures': {
                    'param': { 
                        'items': [ 
                            { 'prefix': venue.get_area_chairs_id(number='${{3/head}/number}', anon=True), 'optional': True },
                            { 'value': venue.get_senior_area_chairs_id(number='${{3/head}/number}'), 'optional': True },
                            { 'value': venue_id, 'optional': True },
                            { 'value': venue.get_program_chairs_id(), 'optional': True }
                            
                        ], 
                        'default': [venue.get_program_chairs_id()]
                    }
                },
                'head': {
                    'param': {
                        'type': 'note',
                        'withInvitation': venue.submission_stage.get_submission_id(venue)
                    }
                },
                'tail': {
                    'param': {
                        'type': 'profile',
                        'inGroup': venue.get_reviewers_id()
                    }
                },
                'weight': {
                    'param': {
                        'enum': [1,2,3,4,5,6,7,8,9,10]
                    }
                }
            }
        )

        recommendation_invitation = self.save_invitation(recommendation_invitation, replacement=True)
        return recommendation_invitation
        
    def set_group_recruitment_invitations(self, committee_name):
        
        venue_id = self.venue_id
        venue = self.venue
        
        invitation = Invitation(id=venue.get_committee_id_invited(committee_name)+'/-/Members',
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            process=self.get_process_content('process/group_recruitment_process.py'),
            content={
                'committee_name': { 'value': committee_name },
                'official_committee_roles': { 'value': venue.get_committee_names()},
                'hash_seed': { 
                    'value': openreview.tools.create_hash_seed(), 
                    'readers': [ venue_id ]
                },
            },
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {            
                    'inviteeDetails': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'maxLength': 200000,
                                'input': 'textarea',
                                'optional': True,
                                'markdown': True
                            }
                        }
                    }
                },
                'group': {
                    'id': venue.get_committee_id_invited(committee_name),
                    'content': {
                        'last_recruitment': {
                            'value': '${4/tmdate}'
                        }
                    }
                }
            })
        
        self.save_invitation(invitation, replacement=False)

        pretty_role = committee_name.replace('_', ' ')
        pretty_role = pretty_role[:-1] if pretty_role.endswith('s') else pretty_role

        invitation = Invitation(id=venue.get_committee_id_invited(committee_name)+'/-/Recruitment_Settings',
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'content': {
                    'reduced_load': {
                        'value': {
                            'param': {
                                'type': 'integer[]',
                                'optional': True
                            }
                        }
                    },
                    'recruitment_subject': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'regex': '.+',
                                'optional': True,
                                'default': f'[{venue.short_name}] Invitation to serve as {pretty_role}'
                            }
                        }
                    },
                    'recruitment_template': {
                        'value': {
                            'param': {
                                'type': 'string',
                                'maxLength': 5000,
                                'input': 'textarea',
                                'optional': True
                            }
                        }
                    },
                    'allow_overlap': {
                        'value': {
                            'param': {
                                'type': 'boolean',
                                'enum': [True, False]
                            }
                        }
                    }
                },
                'group': {
                    'id': venue.get_committee_id_invited(committee_name),
                    'content': {
                        'reduced_load': {
                            'value': '${4/content/reduced_load/value}'
                        },
                        'recruitment_subject': {
                            'value': '${4/content/recruitment_subject/value}'
                        },
                        'recruitment_template': {
                            'value': '${4/content/recruitment_template/value}'
                        },
                        'allow_overlap': {
                            'value': '${4/content/allow_overlap/value}'
                        }
                    }
                }
            })
        
        self.save_invitation(invitation, replacement=False)

    def set_group_matching_setup_invitations(self, committee_id):
        
        venue_id = self.venue_id
        committee_name = openreview.tools.pretty_id(committee_id.split('/')[-1]).lower()
        cdate = tools.datetime_millis(self.venue.submission_stage.exp_date) if self.venue.submission_stage.exp_date else None
        
        invitation = Invitation(id=self.venue.get_matching_setup_id(committee_id),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            cdate=cdate,
            process=self.get_process_content('process/group_matching_setup_process.py'),
            edit={
                'signatures': [venue_id],
                'readers': [venue_id],
                'writers': [venue_id],
                'group': {
                    'id': committee_id,
                    'content': {
                        'assignment_mode': {
                            'order': 1,
                            'description': f'How do you want to assign {committee_name} to submissions?. Automatic assignment will assign {committee_name} to submissions based on their expertise and/or bids. Manual assignment will allow you to assign reviewers to submissions manually.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'enum': ['Automatic', 'Manual']
                                }
                            }
                        },
                        'affinity_score_model': {
                            'order': 2,
                            'description': f'Select the model to use for calculating affinity scores between {committee_name} and submissions or leaving it blank to not compute affinity scores.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'optional': True,
                                    'enum': ['specter2+scincl', 'specter2', 'scincl', 'specter+mfr']
                                }
                            }
                        },
                        'affinity_score_upload': {
                            'order': 3,
                            'description': f'If you would like to use your own affinity scores, upload a CSV file containing affinity scores for user-paper pairs (one user-paper pair per line in the format: submission_id, user_id, affinity_score)',
                            'value': {
                                'param': {
                                    'type': 'file',
                                    'optional': True,
                                    'maxSize': 50,
                                    'extensions': ['csv']
                                }
                            }
                        },
                        'conflict_policy': {
                            'order': 4,
                            'description': f'Select the policy to compute conflicts between the submissions and the {committee_name}. Leaving it blank to not compute any conflicts.',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'optional': True,
                                    'enum': ['Default', 'NeurIPS', 'Authors_Only'] ## TODO: Add the authors only policy
                                }
                            }
                        },
                        'conflict_n_years': {
                            'order': 5,
                            'description': 'If conflict policy was selected, enter the number of the years we should use to get the information from the OpenReview profile in order to detect conflicts. Leave it empty if you want to use all the available information.',
                            'value': {
                                'param': {
                                    'type': 'integer',
                                    'minimum': 1,
                                    'optional': True
                                }
                            }
                        }                    
                    }
                }
            })
        
        self.save_invitation(invitation, replacement=False)


    def set_submission_message_invitation(self):

        venue_id = self.venue_id
        invitation = None

        if self.venue.use_reviewers:
            invitation_id = self.venue.get_invitation_id(f'{self.venue.submission_stage.name}_Message', prefix=self.venue.get_reviewers_id())
            cdate=tools.datetime_millis(self.venue.submission_stage.second_due_date_exp_date if self.venue.submission_stage.second_due_date_exp_date else self.venue.submission_stage.exp_date)
            venue_sender = self.venue.get_message_sender()

            committee = [venue_id]
            committee_signatures = [venue_id, self.venue.get_program_chairs_id()]
            if self.venue.use_senior_area_chairs:
                committee.append(self.venue.get_senior_area_chairs_id('${3/content/noteNumber/value}'))
                committee_signatures.append(self.venue.get_senior_area_chairs_id('${6/content/noteNumber/value}'))
            if self.venue.use_area_chairs:
                committee.append(self.venue.get_area_chairs_id('${3/content/noteNumber/value}'))
                committee_signatures.append(self.venue.get_area_chairs_id('${6/content/noteNumber/value}', anon=True))

            invitation = Invitation(id=invitation_id,
                invitees=[venue_id],
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],                                
                cdate=cdate,
                date_processes=[{
                    'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                    'script': self.invitation_edit_process
                }],
                edit={
                    'signatures': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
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
                        'id': self.venue.get_message_id(number='${2/content/noteNumber/value}'),
                        'signatures': [ venue_id ],
                        'readers': committee,
                        'writers': [venue_id],
                        'invitees': committee,
                        'cdate': cdate,
                        'message': {
                            'replyTo': { 'param': { 'regex': r'([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,},){0,}([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,})', 'optional': True } },
                            'subject': { 'param': { 'minLength': 1 } },
                            'message': { 'param': { 'minLength': 1 } },
                            'groups': { 'param': { 'inGroup': self.venue.get_reviewers_id('${5/content/noteNumber/value}') } },
                            'parentGroup': { 'param': { 'const': self.venue.get_reviewers_id('${5/content/noteNumber/value}') } },
                            'ignoreGroups': { 'param': { 'regex': r'~.*|([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,},){0,}([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,})', 'optional': True } },
                            'signature': { 'param': { 'enum': committee_signatures } },
                            'fromName': venue_sender['fromName'],
                            'fromEmail': venue_sender['fromEmail'],
                            'useJob': { 'param': { 'enum': [True, False], 'optional': True } },
                        }
                    }

                }
            )

            self.save_invitation(invitation, replacement=True)

        if self.venue.use_area_chairs:
            invitation_id = self.venue.get_invitation_id(f'{self.venue.submission_stage.name}_Message', prefix=self.venue.get_area_chairs_id())
            cdate=tools.datetime_millis(self.venue.submission_stage.second_due_date_exp_date if self.venue.submission_stage.second_due_date_exp_date else self.venue.submission_stage.exp_date)
            venue_sender = self.venue.get_message_sender()

            committee = [venue_id]
            committee_signatures = [venue_id, self.venue.get_program_chairs_id()]
            if self.venue.use_senior_area_chairs:
                committee.append(self.venue.get_senior_area_chairs_id('${3/content/noteNumber/value}'))
                committee_signatures.append(self.venue.get_senior_area_chairs_id('${6/content/noteNumber/value}'))

            invitation = Invitation(id=invitation_id,
                invitees=[venue_id],
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],                                
                cdate=cdate,
                date_processes=[{
                    'dates': ["#{4/edit/invitation/cdate}", self.update_date_string],
                    'script': self.invitation_edit_process
                }],
                edit={
                    'signatures': [venue_id],
                    'readers': [venue_id],
                    'writers': [venue_id],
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
                        'id': self.venue.get_message_id(committee_id=self.venue.get_area_chairs_id('${2/content/noteNumber/value}')),
                        'signatures': [ venue_id ],
                        'readers': committee,
                        'writers': [venue_id],
                        'invitees': committee,
                        'cdate': cdate,
                        'message': {
                            'replyTo': { 'param': { 'regex': r'([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,},){0,}([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,})', 'optional': True } },
                            'subject': { 'param': { 'minLength': 1 } },
                            'message': { 'param': { 'minLength': 1 } },
                            'groups': { 'param': { 'inGroup': self.venue.get_area_chairs_id('${5/content/noteNumber/value}') } },
                            'parentGroup': { 'param': { 'const': self.venue.get_area_chairs_id('${5/content/noteNumber/value}') } },
                            'ignoreGroups': { 'param': { 'regex': r'~.*|([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,},){0,}([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,})', 'optional': True } },
                            'signature': { 'param': { 'enum': committee_signatures } },
                            'fromName': venue_sender['fromName'],
                            'fromEmail': venue_sender['fromEmail'],
                            'useJob': { 'param': { 'enum': [True, False], 'optional': True } },
                        }
                    }

                }
            )

            self.save_invitation(invitation, replacement=True)            

        if self.venue.use_reviewers:
            ## invitation to message all reviewers
            invitation = Invitation(id=self.venue.get_message_id(committee_id=self.venue.get_reviewers_id()),
                readers=[venue_id],
                invitees=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                message = {
                    'replyTo': { 'param': { 'regex': r'([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,},){0,}([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,})', 'optional': True } },
                    'subject': { 'param': { 'minLength': 1 } },
                    'message': { 'param': { 'minLength': 1 } },
                    'groups': { 'param': { 'inGroup': self.venue.get_reviewers_id() } },
                    'parentGroup': { 'param': { 'const': self.venue.get_reviewers_id() } },
                    'ignoreGroups': { 'param': { 'regex': r'~.*|([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,},){0,}([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,})', 'optional': True } },
                    'signature': { 'param': { 'enum': [venue_id, self.venue.get_program_chairs_id()] } },
                    'fromName': venue_sender['fromName'],
                    'fromEmail': venue_sender['fromEmail'],
                    'useJob': { 'param': { 'enum': [True, False], 'optional': True } },
                }
            )

            self.save_invitation(invitation, replacement=True)

        if self.venue.use_area_chairs:
            invitation = Invitation(id=self.venue.get_message_id(committee_id=self.venue.get_area_chairs_id()),
                readers=[venue_id] + ([self.venue.get_senior_area_chairs_id()] if self.venue.use_senior_area_chairs else []),
                invitees=[venue_id] + ([self.venue.get_senior_area_chairs_id()] if self.venue.use_senior_area_chairs else []),
                writers=[venue_id],
                signatures=[venue_id],
                message = {
                    'replyTo': { 'param': { 'regex': r'([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,},){0,}([a-z0-9_\-\.]+@[a-z0-9_\-\.]+\.[a-z]{2,})', 'optional': True } },
                    'subject': { 'param': { 'minLength': 1 } },
                    'message': { 'param': { 'minLength': 1 } },
                    'groups': { 'param': { 'inGroup': self.venue.get_area_chairs_id() } },
                    'parentGroup': { 'param': { 'const': self.venue.get_area_chairs_id() } },
                    'ignoreGroups': { 'param': { 'regex': r'~.*|([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,},){0,}([a-z0-9_\-\.]{2,}@[a-z0-9_\-\.]{2,}\.[a-z]{2,})', 'optional': True } },
                    'signature': { 'param': { 'enum': [venue_id, self.venue.get_program_chairs_id(), '~.*'] } },
                    'fromName': venue_sender['fromName'],
                    'fromEmail': venue_sender['fromEmail'],
                    'useJob': { 'param': { 'enum': [True, False], 'optional': True } },
                }
            )

            self.save_invitation(invitation, replacement=True)

        return invitation
    
    def set_preferred_emails_invitation(self):

        venue_id = self.venue_id

        if not self.venue.preferred_emails_groups:
            return

        if openreview.tools.get_invitation(self.client, self.venue.get_preferred_emails_invitation_id()):
            return

        invitation = Invitation(
            id=self.venue.get_preferred_emails_invitation_id(),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=['~Super_User1'], ## it should be the super user to get full email addresses
            minReplies=1,
            maxReplies=1,
            responseArchiveDate = self.venue.get_edges_archive_date(),
            type='Edge',
            edit={
                'id': {
                    'param': {
                        'withInvitation': self.venue.get_preferred_emails_invitation_id(),
                        'optional': True
                    }
                },                
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },                
                'readers': [f'{venue_id}/Preferred_Emails_Readers', '${2/head}'],
                'nonreaders': [],
                'writers': [venue_id, '${2/head}'],
                'signatures': [venue_id],
                'head': {
                    'param': {
                        'type': 'profile'
                    }
                },
                'tail': {
                    'param': {
                        'type': 'group'
                    }
                }
            },
            date_processes=[{
                'dates': ["#{4/cdate} + 3000"],
                'script': self.get_process_content('process/preferred_emails_process.py')
            }, {
                'cron': '0 0 * * *',
                'script': self.get_process_content('process/preferred_emails_process.py')
            }]
        )

        self.save_invitation(invitation)


    def set_iThenticate_plagiarism_check_invitation(self):

        venue_id = self.venue_id

        if not self.venue.iThenticate_plagiarism_check:
            return

        if openreview.tools.get_invitation(self.client, self.venue.get_iThenticate_plagiarism_check_invitation_id()):
            return
        
        paper_number = '${{2/head}/number}'
        edge_readers = [venue_id]
        process_function = inspect.getsource(iThenticate_eula_process_function)
        
        for committee_name in self.venue.iThenticate_plagiarism_check_committee_readers:
            edge_readers.append(self.venue.get_committee_id(committee_name, number=paper_number))

        invitation = Invitation(
            id=self.venue.get_iThenticate_plagiarism_check_invitation_id(),
            invitees=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            minReplies=1,
            maxReplies=1,
            type='Edge',
            date_processes=[{
                'dates': ['#{4/cdate} + 10000'],
                'script': process_function
            }, 
            {
                'cron': "0 0 * * *",
                'script': process_function
            }],
            edit={
                'id': {
                    'param': {
                        'withInvitation': self.venue.get_iThenticate_plagiarism_check_invitation_id(),
                        'optional': True
                    }
                },                
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },                
                'readers': edge_readers,
                'nonreaders': [self.venue.get_authors_id(number=paper_number)],
                'writers': [venue_id],
                'signatures': [venue_id],
                'head': {
                    'param': {
                        'type': 'note',
                        'withInvitation': self.venue.get_submission_id()
                    }
                },
                'tail': {
                    'param': {
                        'type': 'string'
                    }
                },
                'weight': {
                    'param': {
                        'minimum': -1,
                        'maximum': 100,
                        'default': -1
                    }
                },
                'label': {
                    'param': {
                        'enum': [
                            {'prefix': 'Error'},
                            {'value': 'File Sent'},
                            {'value': 'File Uploaded'},
                            {'value': 'Similarity Requested'},
                            {'value': 'Similarity Complete'},
                            {'value': 'Created'},
                            {'value': 'Processing'},
                        ],
                        'default': "Created",
                    }
                },
            }
        )

        self.save_invitation(invitation)           

    def create_metric_invitation(self, metric_name, committee_id=None, readers=None):
        
        venue_id = self.venue_id
        reviewers_id = committee_id if committee_id else self.venue.get_reviewers_id()
        invitation_id = f'{reviewers_id}/-/{metric_name}'
        readers_group = f'{reviewers_id}/{metric_name}/Readers'
        nonreaders = f'{reviewers_id}/{metric_name}/NonReaders'
        invitation = openreview.api.Invitation(
            id=invitation_id,
            invitees=[],
            readers=[venue_id],
            writers=[],
            signatures=['~Super_User1'],
            minReplies=1,
            maxReplies=1,
            type='Tag',
            edit={
                'id': {
                    'param': {
                        'withInvitation': invitation_id,
                        'optional': True
                    }
                },
                'ddate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'cdate': {
                    'param': {
                        'range': [ 0, 9999999999999 ],
                        'optional': True,
                        'deletable': True
                    }
                },
                'readers': readers if readers else [venue_id, readers_group, '${2/profile}'],
                'nonreaders': [nonreaders],
                'writers': [venue_id],
                'signature': venue_id,
                'profile': {
                    'param': {
                        'inGroup' : reviewers_id
                    }
                },
                'weight': {
                    'param': {
                        'minimum': 0
                    }
                }
            }
        )  
        self.save_invitation(invitation=invitation)

        metric_group = f'{reviewers_id}/{metric_name}'
        group = openreview.tools.get_group(self.client, metric_group)
        if not group:
            self.client.post_group_edit(
                invitation=self.venue.get_meta_invitation_id(),
                signatures=[venue_id],
                group=openreview.api.Group(
                    id=metric_group,
                    readers=[venue_id],
                    writers=[venue_id],
                    signatures=[venue_id],
                    members=[]
                )
            )
        
        metric_group = f'{reviewers_id}/{metric_name}/Readers'
        group = openreview.tools.get_group(self.client, metric_group)
        if not group:
            self.client.post_group_edit(
                invitation=self.venue.get_meta_invitation_id(),
                signatures=[venue_id],
                group=openreview.api.Group(
                    id=metric_group,
                    readers=[venue_id],
                    writers=[venue_id],
                    signatures=[venue_id],
                    members=[]
                )
            )
        
        metric_group = f'{reviewers_id}/{metric_name}/NonReaders'
        group = openreview.tools.get_group(self.client, metric_group)
        if not group:
            self.client.post_group_edit(
                invitation=self.venue.get_meta_invitation_id(),
                signatures=[venue_id],
                group=openreview.api.Group(
                    id=metric_group,
                    readers=[venue_id],
                    writers=[venue_id],
                    signatures=[venue_id],
                    members=[]
                )
            )        

    def set_edit_venue_group_invitations(self):

        if not self.venue.is_template_related_workflow():
            return
        
        ## Create invitation to edit the venue group
        venue_id = self.venue_id
        self.client.post_invitation_edit(
            invitations=self.venue.get_meta_invitation_id(),
            signatures=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Venue_Information',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                invitees=[venue_id],
                edit={
                    'content': {
                        'title': {
                            'order': 2,
                            'description': 'Venue title',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 100
                                }
                            }
                        },
                        'subtitle': {
                            'order': 3,
                            'description': 'Venue subtitle',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 100
                                }
                            }
                        },
                        'website': {
                            'order': 4,
                            'description': 'Venue website',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 100
                                }
                            }
                        },
                        'location': {
                            'order': 5,
                            'description': 'Venue location',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 100
                                }
                            }
                        },
                        'start_date': {
                            'order': 6,
                            'description': 'Venue start date',
                            'value': {
                                'param': {
                                    'type': 'date',
                                    'range': [ 0, 9999999999999 ],
                                }
                            }
                        },
                        'contact': {
                            'order': 7,
                            'description': 'Venue contact',
                            'value': {
                                'param': {
                                    'type': 'string',
                                    'maxLength': 100
                                }
                            }
                        }
                    },                
                    'signatures' : {
                        'param': {
                            'items': [
                                { 'value': venue_id, 'optional': True },
                                #{ 'value': support_user, 'optional': True }
                            ]
                        }
                    },
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'group': {
                        'id': venue_id,
                        'content': { 
                            'title': { 'value': '${4/content/title/value}'},
                            'subtitle': { 'value': '${4/content/subtitle/value}'},
                            'website': { 'value': '${4/content/website/value}'},
                            'location': { 'value': '${4/content/location/value}'},
                            'start_date': { 'value': '${4/content/start_date/value}'},
                            'contact': { 'value': '${4/content/contact/value}'}                       
                        }
                    }
                }
            )
        )

        self.client.post_invitation_edit(
            invitations=self.venue.get_meta_invitation_id(),
            signatures=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Venue_Homepage',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                invitees=[venue_id],
                edit={
                    'content': {
                        'web': {
                            'order': 1,
                            'description': 'Venue home page',
                            'value': {
                                'param': {
                                    'type': 'script'
                                }
                            }
                        }
                    },                
                    'signatures' : {
                        'param': {
                            'items': [
                                { 'value': venue_id, 'optional': True },
                                #{ 'value': support_user, 'optional': True }
                            ]
                        }
                    },
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'group': {
                        'id': venue_id,
                        "web": "${2/content/web/value}"
                    }
                }
            )
        )

        self.client.post_invitation_edit(
            invitations=self.venue.get_meta_invitation_id(),
            signatures=[venue_id],
            readers=[venue_id],
            writers=[venue_id],
            invitation=openreview.api.Invitation(
                id=f'{venue_id}/-/Homepage_Tabs',
                readers=[venue_id],
                writers=[venue_id],
                signatures=[venue_id],
                invitees=[venue_id],
                edit={
                    'content': {
                        'show_active_submissions': {
                            'order': 1,
                            'description': 'Select whether to show active submissions on the homepage',
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [True, False],
                                    'input': 'radio'
                                }
                            }
                        },
                        'show_withdrawn_submissions': {
                            'order': 2,
                            'description': 'Select whether to show withdrawn submissions on the homepage',
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [True, False],
                                    'input': 'radio'
                                }
                            }
                        },
                        'show_desk_rejected_submissions': {
                            'order': 3,
                            'description': 'Select whether to show desk rejected submissions on the homepage',
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [True, False],
                                    'input': 'radio'
                                }
                            }
                        },
                        'show_recent_activity_tab': {
                            'order': 4,
                            'description': 'Select whether to show the recent activity tab on the homepage',
                            'value': {
                                'param': {
                                    'type': 'boolean',
                                    'enum': [True, False],
                                    'input': 'radio'
                                }
                            }
                        }
                    },
                    'signatures' : {
                        'param': {
                            'items': [
                                { 'value': venue_id, 'optional': True }
                            ]
                        }
                    },
                    'readers': [venue_id],
                    'writers': [venue_id],
                    'group': {
                        'id': venue_id,
                        'content': {
                            'show_active_submissions': { 'value': '${4/content/show_active_submissions/value}'},
                            'show_withdrawn_submissions': { 'value': '${4/content/show_withdrawn_submissions/value}'},
                            'show_desk_rejected_submissions': { 'value': '${4/content/show_desk_rejected_submissions/value}'},
                            'show_recent_activity_tab': { 'value': '${4/content/show_recent_activity_tab/value}'}
                        }
                    }
                }
            )
        )

    def set_submission_change_invitation(self, name, activation_date):

        venue_id = self.venue_id
        venue = self.venue
        submission_stage = venue.submission_stage

        content = {
            'authors': {
                'readers': [venue_id, venue.get_authors_id('${{4/id}/number}')]
            }
        }
        if not submission_stage.unified_authors:
            content['authorids'] = {
                'readers': [venue_id, venue.get_authors_id('${{4/id}/number}')]
            }

        include_assigned_committee = False
        if 'Change_Before_Bidding' in name:
            description = 'This step runs automatically at its "activation date", and prepares article submissions for bidding by Reviewers. It will give all Reviewers the ability to see all submissions. Here configure which fields should be hidden from Reviewers. (Author identities are hidden by default.)'
            number = None
            content['pdf'] = {
                'readers': [venue_id, venue.get_authors_id('${{4/id}/number}')]
            }
        else:
            description = 'This step runs automatically at its "activation date", and prepares article submissions for reviewing by Reviewers. It will give reviewers the ability to see their assigned article submissions. Here configure which fields should be hidden from Reviewers. (Author identities are hidden by default.)'
            number = '${{2/id}/number}'
            content['pdf'] = {
                'readers': { 'param': { 'const': { 'delete': True } } }
            }
            include_assigned_committee = True

        content['_bibtex'] = {
            'value': {
                'param': {
                    'type': 'string',
                    'maxLength': 200000,
                    'input': 'textarea',
                    'optional': True,
                    'deletable': True
                }
            }
        }

        readers = [venue_id]
        if venue.use_senior_area_chairs:
            readers.append(venue.get_senior_area_chairs_id(number))
        if venue.use_area_chairs:
            for ac_name in venue.submission_area_chair_roles:
                readers.append(venue.get_area_chairs_id(number, name=ac_name))
        if venue.use_reviewers:
            for reviewers_name in venue.submission_reviewer_roles:
                readers.append(venue.get_reviewers_id(number, name=reviewers_name))
        readers.append(venue.get_authors_id('${{2/id}/number}'))

        invitation = Invitation(
            id = f'{venue_id}/-/{name}',
            invitees = [f'{venue_id}/Automated_Administrator'],
            signatures = [venue_id],
            readers = [venue_id],
            writers = [venue_id],
            cdate = activation_date,
            description = description,
            content = {
                'source': {
                    'value': {
                        'venueid': [venue.get_submission_venue_id()]
                    }
                }
            },
            date_processes = [{
                'dates': ["#{4/cdate}", self.update_date_string],
                    'script': self.get_process_content('../venue/process/post_submission_process.py')
            }],
            edit = {
                'signatures': [venue_id],
                'readers': [venue_id, venue.get_authors_id('${{2/note/id}/number}')],
                'writers': [venue_id],
                'note': {
                    'id': {
                        'param': {
                            'withVenueid': f'{venue_id}/{submission_stage.name}'
                        }
                    },
                    'odate': {
                        'param': {
                            'range': [ 0, 9999999999999 ],
                            'optional': True,
                            'deletable': True
                        }
                    },
                    'signatures': [venue.get_authors_id('${{2/id}/number}')],
                    'readers': readers,
                    'writers': [venue_id, venue.get_authors_id('${{2/id}/number}')],
                    'content': content
                }
            }
        )

        self.save_invitation(invitation, replacement=False)

        edit_invitations_builder = openreview.workflows.EditInvitationsBuilder(self.client, venue_id)
        edit_invitations_builder.set_edit_submission_field_readers_invitation(invitation.id)
        edit_invitations_builder.set_edit_dates_one_level_invitation(invitation.id)
        edit_invitations_builder.set_edit_submission_readers_invitation(invitation.id, include_assigned_committee)

    def set_venue_template_invitations(self):

        super_id = self.venue.support_user.split('/')[0] 
        template_domain = f'{super_id}/Template'
        submission_deadline = self.venue.submission_stage.exp_date if self.venue.submission_stage.exp_date else datetime.datetime.now()
        activation_date = tools.datetime_millis(submission_deadline + datetime.timedelta(weeks=20)) ## make sure reviews are submitted before activating these invitations
        
        if self.venue.use_reviewers:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Reviewers_Review_Count',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'reviewers_id': {'value': self.venue.get_reviewers_id() },
                    'workflow_stage_name': { 'value': f'statistics - {self.venue.reviewers_name}' },
                    'activation_date': { 'value': activation_date },
                },
                await_process=True
            )

            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Reviewers_Review_Assignment_Count',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'reviewers_id': {'value': self.venue.get_reviewers_id() },
                    'workflow_stage_name': { 'value': f'statistics - {self.venue.reviewers_name}' },
                    'activation_date': { 'value': activation_date },
                },
                await_process=True
            )

            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Reviewers_Review_Days_Late_Sum',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'reviewers_id': {'value': self.venue.get_reviewers_id() },
                    'workflow_stage_name': { 'value': f'statistics - {self.venue.reviewers_name}' },
                    'activation_date': { 'value': activation_date },
                },
                await_process=True
            )

        self.client.post_invitation_edit(
            invitations=f'{super_id}/-/Article_Endorsement',
            signatures=[template_domain],
            content={
                'venue_id': {'value': self.venue_id},
                'submission_name': {'value': self.venue.submission_stage.name  },
            }
        ) 

        ## Only collect and publicly release role participation tags if the PC opted in
        if not self.venue.release_role_participation:
            return

        if self.venue.use_reviewers:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Reviewer_Role',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'committee_name': {'value': tools.singularize(self.venue.reviewers_name) },
                    'activation_date': { 'value': activation_date },
                }
            )

        if self.venue.use_ethics_reviewers:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Ethics_Reviewer_Role',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'committee_name': {'value': tools.singularize(self.venue.ethics_reviewers_name) },
                    'activation_date': { 'value': activation_date },
                }
            )

        if self.venue.use_area_chairs:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Meta_Reviewer_Role',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'committee_name': {'value': tools.singularize(self.venue.area_chairs_name) },
                    'activation_date': { 'value': activation_date },
                }
            )

        if self.venue.use_senior_area_chairs:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Senior_Meta_Reviewer_Role',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'committee_name': {'value': tools.singularize(self.venue.senior_area_chairs_name) },
                    'activation_date': { 'value': activation_date },
                }
            )

        self.client.post_invitation_edit(
            invitations=f'{super_id}/-/Program_Chair_Role',
            signatures=[template_domain],
            content={
                'venue_id': {'value': self.venue_id},
                'committee_name': {'value': tools.singularize(self.venue.program_chairs_name) },
                'activation_date': { 'value': activation_date },
            }
        )

        if self.venue.use_ethics_chairs:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Ethics_Chair_Role',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'committee_name': {'value': tools.singularize(self.venue.ethics_chairs_name) },
                    'activation_date': { 'value': activation_date },
                }
            )

        if self.venue.use_publication_chairs:
            self.client.post_invitation_edit(
                invitations=f'{super_id}/-/Publication_Chair_Role',
                signatures=[template_domain],
                content={
                    'venue_id': {'value': self.venue_id},
                    'committee_name': {'value': tools.singularize(self.venue.publication_chairs_name) },
                    'activation_date': { 'value': activation_date },
                }
            )
