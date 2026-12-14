#!/usr/bin/python
# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function, unicode_literals
import inspect
import itertools

import io
import json
import os
import shutil
import sys
import zipfile

import openreview
import re
import datetime
import csv
from pylatexenc.latexencode import utf8tolatex, unicode_to_latex, UnicodeToLatexConversionRule, UnicodeToLatexEncoder, RULE_REGEX
import unicodedata
from Crypto.Hash import HMAC, SHA256
from multiprocessing import Pool, cpu_count
from tqdm import tqdm
import tld
import urllib.parse as urlparse
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor
import random
import string
from deprecated.sphinx import deprecated
import jwt

# --- URL Constants ---
PROD_API_V1 = 'https://api.openreview.net'
PROD_API_V2 = 'https://api2.openreview.net'
PROD_SITE   = 'https://openreview.net'

DEV_API_V1 = 'https://api.dev.openreview.net'
DEV_API_V2 = 'https://api2.dev.openreview.net'
DEV_SITE   = 'https://dev.openreview.net'

LOCAL_API_V1 = os.environ.get('OPENREVIEW_API_V1_URL', 'http://localhost:3000')
LOCAL_API_V2 = os.environ.get('OPENREVIEW_API_V2_URL', 'http://localhost:3001')
LOCAL_SITE   = os.environ.get('OPENREVIEW_WEB_URL', 'http://localhost:3030')

# Remote-only lists (exclude localhost) used by client guards
V1_REMOTE_URLS = [PROD_API_V1, DEV_API_V1]
V2_REMOTE_URLS = [PROD_API_V2, DEV_API_V2]

# Default rate limit applied to submission (and publication import) invitations
# to prevent a user from posting too many edits/notes in a short window
DEFAULT_HUMAN_VERIFICATION = { 'limit': 15, 'windowMs': 3600000 }

# Edge and tag invitations get a higher limit: bidding and expertise selection are
# one click per paper, so a single legitimate session posts far more than a submission does
DEFAULT_EDGE_TAG_HUMAN_VERIFICATION = { 'limit': 100, 'windowMs': 3600000 }

MAX_PROCESS_TIMEOUT = 86400000
CONFLICT_PUBLICATION_FIELDS = 'id,pdate,cdate,tcdate,content.year,content.venueid'

def _identify_environment(baseurl):
    """Return 'dev', 'prod', or 'local' based on baseurl."""
    if any(url in baseurl for url in [DEV_API_V1, DEV_API_V2]):
        return 'dev'
    if any(url in baseurl for url in [PROD_API_V1, PROD_API_V2]):
        return 'prod'
    return 'local'

def decision_to_venue(venue_id, decision_option, accept_options=None):
    """
    Returns the venue for a submission based on its decision

    :param venue_id: venue's short name (i.e., ICLR 2022)
    :type venue_id: string
    :param decision_option: paper decision (i.e., Accept, Reject)
    :type decision_option: string
    :param accept_options: accept decisions (i.e., [ Accept (Best Paper), Invite to Archive ])
    :type accept_options: list
    """
    venue = venue_id
    if is_accept_decision(decision_option, accept_options):
        decision = decision_option.replace('Accept', '') if 'Accept' in decision_option else decision_option
        decision = re.sub(r'[()\W]+', '', decision)
        if decision: 
            venue += ' ' + decision.strip()
    else:
        venue = f'Submitted to {venue}'
    return venue

def is_accept_decision(decision, accept_options=None):
    """
    Checks if decision is an accept decision

    :param decision: paper decision (i.e., Accept, Reject)
    :type decision: string
    :param accept_options: accept decisions (i.e., [ Accept (Best Paper), Invite to Archive ])
    :type accept_options: list
    """
    if (accept_options and decision in accept_options) or (not accept_options and 'Accept' in decision):
        return True
    return False

def decision_option_to_id(decision_option):
    """
    Slugifies a decision option into an id-safe token for use in invitation ids
    (i.e. "Accept (Oral)" -> "Accept_Oral")

    :param decision_option: paper decision (i.e., Accept (Oral), Reject)
    :type decision_option: string
    """
    return re.sub(r'[^A-Za-z0-9]+', '_', decision_option).strip('_')

def run_once(f):
    """
    Decorator to run a function only once and return its output for any subsequent call to the function without running
    it again
    """
    def wrapper(*args, **kwargs):
        if not wrapper.has_run:
            wrapper.has_run = True
            wrapper.to_return = f(*args, **kwargs)
        return wrapper.to_return
    wrapper.has_run = False
    return wrapper

def format_params(params):
    if isinstance(params, dict):
        formatted_params = {}
        for key, value in params.items():
            formatted_params[key] = format_params(value)
        return formatted_params

    if isinstance(params, list):
        formatted_params = []
        for value in params:
            formatted_params.append(format_params(value))
        return formatted_params

    if isinstance(params, bool):
        return json.dumps(params)

    return params

class PercentageProgress(tqdm):
    """
    tqdm progress bar that prints a full line each time the progress passes a multiple of ``step`` percent, instead of redrawing the bar with carriage returns. When the total is unknown, it prints the count at most once a minute. It also prints the last count when it is closed.

    :param step: percentage between two printed lines.
    :type step: int
    """
    def __init__(self, *args, step=10, **kwargs):
        self.step = step
        self.closing = False
        self.last_bucket = None
        self.last_n = None
        kwargs.setdefault('file', sys.stdout)
        kwargs['leave'] = False
        super().__init__(*args, **kwargs)

    def close(self):
        self.closing = True
        super().close()

    def display(self, msg=None, pos=None):
        format_dict = self.format_dict
        if self.total:
            bucket = int(self.n * 100 // self.total) // self.step
            bar_format = '{desc}: {percentage:3.0f}% {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]'
        else:
            bucket = int(format_dict['elapsed'] // 60)
            bar_format = '{desc}: {n_fmt} [{elapsed}, {rate_fmt}]'
        if bucket != self.last_bucket or (self.closing and self.n != self.last_n):
            self.last_bucket = bucket
            self.last_n = self.n
            print(self.format_meter(**{**format_dict, 'bar_format': bar_format}), file=self.fp, flush=True)

def progress_bar(iterable=None, **kwargs):
    """
    Returns a tqdm progress bar when the output is interactive, a terminal or a Jupyter kernel. Otherwise, such as in Cloud Run, in process functions or when the output is redirected to a file, it returns a PercentageProgress that prints one line every 10 percent, since logs do not render carriage returns.

    :param iterable: iterable to decorate with the progress bar.
    :type iterable: iterable, optional

    :return: the progress bar, which also accepts every tqdm keyword argument.
    :rtype: tqdm
    """
    if 'ipykernel' in sys.modules or (sys.stderr and sys.stderr.isatty()):
        return tqdm(iterable, **kwargs)
    return PercentageProgress(iterable, **kwargs)

def concurrent_requests(request_func, params, desc='Gathering Responses', max_workers=None, return_exceptions=False, retries=0, retry_max_workers=None):
    """
    Returns a list of results given for each request_func param execution. It shows a progress bar to know the progress of the task.

    :param request_func: a function to execute for each value of the list.
    :type request_func: function
    :param params: a list of values to be executed by request_func.
    :type params: list
    :param desc: description to show in the progress bar.
    :type desc: str
    :param max_workers: number of workers to use in the ThreadPoolExecutor, default value is min(16, cpu_count() * 5).
    :type max_workers: int
    :param return_exceptions: when True, an execution that still fails after all retries contributes its exception object to the results instead of raising.
    :type return_exceptions: bool
    :param retries: number of extra passes over the executions that raised, running only the failed values again. Executions that keep failing after all passes raise (or are returned when return_exceptions is True).
    :type retries: int
    :param retry_max_workers: number of workers for the retry passes, default value is max(1, max_workers // 4) to give a struggling server room to recover.
    :type retry_max_workers: int

    :return: A list of results for each params value, in the same order as params
    :rtype: list
    """
    if max_workers is None:
        max_workers = min(16, (cpu_count() or 1) * 5)
    if retry_max_workers is None:
        retry_max_workers = max(1, max_workers // 4)

    params = list(params)

    def run_batch(batch_params, workers, batch_desc):
        futures = []
        gathering_responses = progress_bar(total=len(batch_params), desc=batch_desc)
        batch_results = []

        with ThreadPoolExecutor(max_workers=workers) as executor:
            for param in batch_params:
                futures.append(executor.submit(request_func, param))

            for future in futures:
                gathering_responses.update(1)
                try:
                    batch_results.append(future.result())
                except Exception as e:
                    batch_results.append(e)

            gathering_responses.close()

        return batch_results

    results = run_batch(params, max_workers, desc)

    for attempt in range(retries):
        failed_indexes = [index for index, result in enumerate(results) if isinstance(result, Exception)]
        if not failed_indexes:
            break
        retry_results = run_batch([params[index] for index in failed_indexes], retry_max_workers, f'{desc} (retry {attempt + 1})')
        for index, result in zip(failed_indexes, retry_results):
            results[index] = result

    if not return_exceptions:
        for result in results:
            if isinstance(result, Exception):
                raise result

    return results

def get_profile(client, value, with_publications=False):
    """
    Get a single profile (a note) by id, if available

    :param client: User that will retrieve the profile
    :type client: Client
    :param value: e-mail or id of the profile
    :type value: str

    :return: Profile with that matches the value passed as parameter
    :rtype: Profile
    """
    profile = None
    try:
        profile = client.get_profile(value)
        if with_publications:
            baseurl_v1, baseurl_v2 = get_base_urls(client)

            client_v1 = openreview.Client(baseurl=baseurl_v1, token=client.token)
            #client_v2 = openreview.api.OpenReviewClient(baseurl=baseurl_v2, token=client.token)
            notes_v1 = list(iterget_notes(client_v1, content={'authorids': profile.id}))
            #notes_v2 = list(iterget_notes(client_v2, content={'authorids': profile.id}))
            profile.content['publications'] = notes_v1 #+ notes_v2
    except openreview.OpenReviewException as e:
        # throw an error if it is something other than "not found"
        if 'Profile Not Found' not in e.args[0]:
            raise e
    return profile


def get_profiles(client, ids_or_emails, with_publications=False, with_relations=False, with_preferred_emails=None, as_dict=False, publications_select=None):
    '''
    Helper function that repeatedly queries for profiles, given IDs and emails.
    Useful for getting more Profiles than the server will return by default (1000)

    :param with_preferred_emails: invitation id to get the edges where the preferred emails are stored
    :type with_preferred_emails: str
    :param publications_select: comma separated publication fields to fetch when ``with_publications`` is True, e.g. :data:`CONFLICT_PUBLICATION_FIELDS`. Fetching only the fields a caller reads keeps the memory of large profile lists low. Default: all fields.
    :type publications_select: str, optional
    '''
    ids = []
    emails = []
    for member in ids_or_emails:
        if '~' in member:
            ids.append(member)
        else:
            emails.append(member)

    profile_by_id = {}
    profile_by_id_or_email = {}

    def process_profile(profile, email=None):
        profile = profile_by_id.setdefault(profile.id, profile)
        for name in profile.content.get("names", []):
            if name.get("username"):
                profile_by_id_or_email[name.get("username")] = profile
        if email:
            profile_by_id_or_email[email] = profile        

    batch_size = 1000
    ## Get profiles by id and add them to the profiles list
    for i in range(0, len(ids), batch_size):
        batch_ids = ids[i:i+batch_size]
        batch_profiles = client.search_profiles(ids=batch_ids)
        for profile in batch_profiles:
            process_profile(profile)

    ## Get profiles by email and add them to the profiles list
    for j in range(0, len(emails), batch_size):
        batch_emails = emails[j:j+batch_size]
        batch_profile_by_email = client.search_profiles(confirmedEmails=batch_emails)
        for email, profile in batch_profile_by_email.items():
            process_profile(profile, email)            

    for email in emails:
        if email not in profile_by_id_or_email:
            profile = openreview.Profile(
                id=email,
                content={
                    'emails': [email],
                    'preferredEmail': email,
                    'emailsConfirmed': [email],
                    'names': []
                })
            profile_by_id[profile.id] = profile
            profile_by_id_or_email[email] = profile
 

    ## Get publications for all the profiles
    profiles = list(profile_by_id.values())
    if with_publications:
        baseurl_v1, baseurl_v2 = get_base_urls(client)

        client_v1 = openreview.Client(baseurl=baseurl_v1, token=client.token)
        client_v2 = openreview.api.OpenReviewClient(baseurl=baseurl_v2, token=client.token)

        # Fetch publications from both APIs in parallel per profile
        from concurrent.futures import ThreadPoolExecutor

        def get_publications(profile):
            with ThreadPoolExecutor(max_workers=2) as executor:
                future_v1 = executor.submit(client_v1.get_all_notes, content={'authorids': profile.id}, select=publications_select)
                future_v2 = executor.submit(client_v2.get_all_notes, content={'authorids': profile.id}, select=publications_select)
                pubs_v1 = future_v1.result()
                pubs_v2 = future_v2.result()
                return pubs_v1 + pubs_v2

        publications_all = concurrent_requests(get_publications, profiles, desc='Loading publications from both APIs')
        for idx, publications in enumerate(publications_all):
            profiles[idx].content['publications'] = publications

    if with_relations:

        relation_profile_ids = set()
        for profile in profiles:
            relation_usernames = [relation.get('username') for relation in profile.content.get('relations', []) if relation.get('username')]
            relation_emails = [relation.get('email') for relation in profile.content.get('relations', []) if relation.get('email')]
            relation_profile_ids.update(relation_usernames)
            relation_profile_ids.update(relation_emails)

        relation_profiles_by_id = get_profiles(client, list(relation_profile_ids), as_dict=True)

        for profile in profiles:
            for relation in profile.content.get('relations', []):
                relation_profile = relation_profiles_by_id.get(relation.get('username')) or relation_profiles_by_id.get(relation.get('email'))
                if relation_profile:
                    relation['profile_id'] = relation_profile.id

    if with_preferred_emails is not None:

        preferred_email_by_id = { g['id']['head']: g['values'][0]['tail'] for g in client.get_grouped_edges(invitation=with_preferred_emails, groupby='head', select='tail')}

        for profile in profiles:
            preferred_email = preferred_email_by_id.get(profile.id)
            if preferred_email:
                profile.content['preferredEmail'] = preferred_email
    
    if as_dict:
        profiles_as_dict = {}
        for id in ids:
            profiles_as_dict[id] = profile_by_id_or_email.get(id)

        for email in emails:
            profiles_as_dict[email] = profile_by_id_or_email.get(email)

        return profiles_as_dict

    return profiles


def get_group(client, id):
    """
    Get a single Group by id if available

    :param client: User that will retrieve the group
    :type client: Client
    :param id: id of the group
    :type id: str

    :return: Group that matches the passed id
    :rtype: Group
    """
    group = None
    try:
        group = client.get_group(id = id)
    except openreview.OpenReviewException as e:
        # throw an error if it is something other than "not found"
        error =  e.args[0]
        if error.get('name') == 'NotFoundError' or error.get('message').startswith('Group Not Found'):
            return None
        else:
            raise e
    return group

def get_note(client, id):
    """
    Get a single Note by id if available

    :param client: User that will retrieve the note
    :type client: Client
    :param id: id of the note
    :type id: str

    :return: Note that matches the passed id
    :rtype: Note
    """
    note = None
    try:
        note = client.get_note(id = id)
    except openreview.OpenReviewException as e:
        # throw an error if it is something other than "not found"
        error =  e.args[0]
        if error.get('name') == 'NotFoundError' or error.get('message').startswith('Note Not Found'):
            return None
        else:
            raise e
    return note

def get_invitation(client, id):
    """
    Get a single Invitation by id if available

    :param client: User that will retrieve the invitation
    :type client: Client
    :param id: id of the invitation
    :type id: str

    :return: Invitation that matches the passed id or None if it does not exist or it is expired
    :rtype: Invitation
    """
    invitation = None
    try:
        invitation = client.get_invitation(id = id)
    except openreview.OpenReviewException as e:
        print('Can not retrieve invitation', e)
    return invitation

def create_profile(client, email, fullname, super_user='openreview.net'):

    """
    Given email, first name, last name, and middle name (optional), creates a new profile.

    :param client: User that will create the Profile
    :type client: Client
    :param email: Preferred e-mail in the Profile
    :type email: str
    :param fullname: Full name of the user
    :type fullname: str
    :param super_user: Super user of the system
    :type super_user: str

    :return: The created Profile
    :rtype: Profile
    """

    profile = get_profile(client, email)

    if profile:
        raise openreview.OpenReviewException('There is already a profile with this email address: {}'.format(email))

    username_response = client.get_tildeusername(fullname)

    tilde_id = username_response['username']

    tilde_group = openreview.api.Group(id=tilde_id, signatures=[client.profile.id], signatories=[tilde_id], readers=[tilde_id], writers=[client.profile.id], members=[email])
    email_group = openreview.api.Group(id=email, signatures=[client.profile.id], signatories=[email], readers=[email], writers=[client.profile.id], members=[tilde_id])
    profile_content = {
        'emails': [email],
        'preferredEmail': email,
        'names': [
            {
                'fullname': fullname,
                'username': tilde_id
            }
        ],
    }
    client.post_group_edit(
        f'{super_user}/-/Username',
        signatures=[super_user],
        readers=[tilde_id],
        writers=[super_user],
        group=tilde_group
    )
    client.post_group_edit(
        f'{super_user}/-/Email',
        signatures=[super_user],
        readers=[tilde_id],
        writers=[super_user],
        group=email_group
    )

    profile = client.post_profile(openreview.Profile(id=tilde_id, content=profile_content, signatures=[tilde_id]))

    return profile

def create_authorid_profiles(client, note):
    # for all submissions get authorids, if in form of email address, try to find associated profile
    # if profile doesn't exist, create one
    created_profiles = []

    if not 'authors' in note.content or not 'authorids' in note.content:
        return created_profiles

    author_names = [a.replace('*', '') for a in note.content['authors']['value']]
    author_emails = [e for e in note.content['authorids']['value']]

    if len(author_names) != len(author_emails):
        print('{}: length mismatch. authors ({}), authorids ({})'.format(
            note.id,
            len(author_names),
            len(author_emails)
        ))
        return created_profiles

    # iterate through authorids and authors at the same time
    for (author_id, author_name) in zip(author_emails, author_names):
        author_id = author_id.strip()
        author_name = author_name.strip()

        if '@' in author_id:
            try:
                profile = create_profile(client=client, email=author_id, fullname=author_name)
                created_profiles.append(profile)
                print('{}: profile created with id {}'.format(note.id, profile.id))
            except openreview.OpenReviewException as e:
                print('Error while creating profile for note id {note_id}, author {author_id}, '.format(note_id=note.id, author_id=author_id), e)

    return created_profiles

def get_preferred_name(profile, last_name_only=False):
    """
    Accepts openreview.Profile object

    :param profile: Profile from which the preferred name will be retrieved
    :type profile: Profile

    :return: User's preferred name, if available, or the first listed name if not available.
    :rtype: str
    """

    names = profile.content['names']
    preferred_names = [n for n in names if n.get('preferred', False)]
    if preferred_names:
        primary_preferred_name = preferred_names[0]
    else:
        primary_preferred_name = names[0]

    if last_name_only:
        return primary_preferred_name['fullname'].split(' ')[-1]    

    return primary_preferred_name['fullname']

def generate_bibtex(note, venue_fullname, year, url_forum=None, paper_status='under review', anonymous=True, names_reversed=False, baseurl='https://openreview.net', editor=None):
    """
    Generates a bibtex field for a given Note.

    :param note: Note from which the bibtex is generated
    :type note: Note
    :param venue_fullname: Full name of the venue to be placed in the book title field
    :type venue_fullname: str
    :param year: Note year
    :type year: str
    :param url_forum: Forum id, if none is provided, it is obtained from the note parameter: note.forum
    :type url_forum: str, optional
    :param paper_status: Used to indicate the status of a paper: ["accepted", "rejected" or "under review"]
    :type paper_status: string, optional
    :param anonymous: Used to indicate whether or not the paper's authors should be revealed
    :type anonymous: bool, optional
    :param names_reversed: If true, it indicates that the last name is written before the first name
    :type names_reversed: bool, optional
    :param baseurl: Base url where the bibtex is from. Default https://openreview.net
    :type baseurl: str, optional

    :return: Note bibtex
    :rtype: str
    """

    note_title = note.content['title'] if isinstance(note.content['title'], str) else note.content['title']['value']

    first_word = re.sub('[^a-zA-Z]', '', note_title.split(' ')[0].lower())

    forum = note.forum if not url_forum else url_forum

    if anonymous:
        first_author_last_name = 'anonymous'
        authors = 'Anonymous'
    else:
        note_author_list = note.authors
        first_author_last_name = note_author_list[0].split(' ')[-1].lower()
        if names_reversed:
            # last, first
            author_list = []
            for name in note_author_list:
                last = name.split(' ')[-1]
                rest = (' ').join(name.split(' ')[:-1])
                author_list.append(last+', '+rest)
            authors = ' and '.join(author_list)
        else:
            authors = ' and '.join(note_author_list)

    u = UnicodeToLatexEncoder(
        conversion_rules=[
            UnicodeToLatexConversionRule(
                rule_type=RULE_REGEX,
                rule=[
                    (re.compile(r'[A-Z]{2,}'), r'{\g<0>}')
                ]),
            'defaults'
        ]
    )


    bibtex_title = u.unicode_to_latex(note_title)
    bibtex_key = unicodedata.normalize('NFKD',first_author_last_name + year + first_word + ',').encode("ascii", "ignore").decode("ascii")

    if paper_status == 'under review':

        under_review_bibtex = [
            '@inproceedings{',
            bibtex_key,
            'title={' + bibtex_title + '},',
            'author={' + utf8tolatex(authors) + '},',
            'booktitle={Submitted to ' + utf8tolatex(venue_fullname) + '},',
            'year={' + year + '},',
            'url={'+baseurl+'/forum?id=' + forum + '},',
            'note={under review}',
            '}'
        ]
        return '\n'.join(under_review_bibtex)
    
    if paper_status == 'accepted':

        accepted_bibtex = [
            '@inproceedings{',
             bibtex_key,
            'title={' + bibtex_title + '},',
            'author={' + utf8tolatex(authors) + '},',
            'booktitle={' + utf8tolatex(venue_fullname) + '},'
        ]
        if editor:
            accepted_bibtex.append('editor={' + utf8tolatex(editor) + '},')

        accepted_bibtex = accepted_bibtex + [
            'year={' + year + '},',
            'url={'+baseurl+'/forum?id=' + forum + '}',
            '}'
        ]
        return '\n'.join(accepted_bibtex)

    if paper_status == 'rejected':

        rejected_bibtex = [
            '@misc{',
            bibtex_key,
            'title={' + bibtex_title + '},',
            'author={' + utf8tolatex(authors) + '},',
            'year={' + year + '},',
            'url={'+baseurl+'/forum?id=' + forum + '}',
            '}'
        ]
        return '\n'.join(rejected_bibtex)

@run_once
def load_duplicate_domains():
    dir_path = os.path.dirname(os.path.realpath(__file__))
    with open(os.path.join(dir_path, 'duplicate_domains.json')) as f:
        duplicate_domains = json.load(f)

    f.close()
    return duplicate_domains


def subdomains(domain):
    """
    Given an email address, returns a list with the domains and subdomains.

    :param domain: e-mail address or domain of the e-mail address
    :type domain: str

    :return: List of domains and subdomains
    :rtype: list[str]

    Example:

    >>> subdomains('johnsmith@iesl.cs.umass.edu')
    [u'iesl.cs.umass.edu', u'cs.umass.edu', u'umass.edu']
    """

    duplicate_domains: dict = load_duplicate_domains()
    domain_components = [c for c in domain.split('.') if c and not c.isspace()]
    domains = ['.'.join(domain_components[index:len(domain_components)]) for index, path in enumerate(domain_components)]
    valid_domains = set()
    for d in domains:
        if not tld.is_tld(d):
            valid_domains.add(duplicate_domains.get(d, d))

    return sorted(valid_domains)

def get_paperhash(first_author, title):
    """
    Returns the paperhash of a paper, given the title and first author.

    :param first_author: First author that appears on the paper
    :type first_author: str
    :param title: Title of the paper
    :type title: str

    :return: paperhash, see example
    :rtype: str

    Example:

    >>> get_paperhash('David Soergel', 'Open Scholarship and Peer Review: a Time for Experimentation')
    u'soergel|open_scholarship_and_peer_review_a_time_for_experimentation'

    """

    title = title.strip()
    strip_punctuation = r'[^A-zÀ-ÿ\d\s]'
    title = re.sub(strip_punctuation, '', title)
    first_author = re.sub(strip_punctuation, '', first_author)
    first_author = first_author.split(' ').pop()
    title = re.sub(strip_punctuation, '', title)
    title = re.sub('\r|\n', '', title)
    title = re.sub(r'\s+', '_', title)
    first_author = re.sub(strip_punctuation, '', first_author)
    return (first_author + '|' + title).lower()


def replace_members_with_ids(client, group):
    """
    Given a Group object, iterates through the Group's members and, for any member represented by an email address, attempts to find a profile associated with that email address. If a profile is found, replaces the email with the profile id.

    :param client: Client used to get the Profiles and to post the new Group
    :type client: Client
    :param group: Group for which the profiles will be updated
    :type group: Group

    :return: Group with the emails replaced by Profile ids
    :rtype: Group
    """
    updated_members = []
    without_profile_ids = []

    member_profiles = get_profiles(client, group.members, as_dict=True)

    for member in group.members:
        profile = member_profiles.get(member)
        if profile is not None:
            updated_members.append(profile.id)
        elif member.startswith('~'):
            without_profile_ids.append(member)
        else:
            updated_members.append(member)

    if without_profile_ids:
        raise openreview.OpenReviewException(f"Profile Not Found for {without_profile_ids}")
    group.members = updated_members

    if getattr(client, 'post_group', None):
        return client.post_group(group)

    if getattr(client, 'post_group_edit', None):
        client.post_group_edit(
            invitation = group.domain + '/-/Edit',
            readers = [group.domain],
            writers = [group.domain],
            signatures = [group.domain],
            group = openreview.api.Group(
                id = group.id, 
                members = list(set(group.members))
            ),
            flush_members_cache=False
        )
        return client.get_group(group.id)

def concurrent_get(client, get_function, **params):
    """
    Given a function that takes a single parameter, returns a list of results.

    :param client: Client used to make requests
    :param get_function: Function that takes a that performs the request
    :type get_function: function
    :param params: Parameters to pass to the get_function
    :type params: dict

    :return: List of results
    :rtype: list
    """
    max_workers = min(16, (cpu_count() or 1) * 5)

    if (params.get('limit') or float('inf')) <= client.limit:
        docs = get_function(**params)
        return docs
    else:
        get_count_params = params.copy()
        if get_count_params.get('offset') is not None:
            get_count_params.pop('offset')
        get_count_params['with_count'] = True
        get_count_params['limit'] = 1
        _, count = get_function(**get_count_params)

    params['with_count'] = False

    limit = params.get('limit')
    if (limit or client.limit) > client.limit:
        params.pop('limit')
    docs = get_function(**params)

    offset = params.get('offset') or 0

    if (count - offset) <= client.limit:
        return docs

    start = offset + client.limit

    if limit is None:
        end = count
    else:
        end = min(offset + limit, count)

    offset_list = list(range(start, end, client.limit))

    futures = []
    gathering_responses = tqdm(total=len(offset_list), desc='Gathering Responses')

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for count, offset in enumerate(offset_list):
            params['offset'] = offset
            if (count + 1) == len(offset_list) and (end - offset) > 0:
                params['limit'] = end - offset
            futures.append(executor.submit(get_function, **params))

        for future in futures:
            gathering_responses.update(1)
            docs.extend(future.result())

        gathering_responses.close()

        return docs

class iterget:
    """
    This class can create an iterator from a getter method that returns a list. Below all the iterators that can be created from a getter method:

    :meth:`openreview.Client.get_tags` --> :func:`tools.iterget_tags`

    :meth:`openreview.Client.get_notes` --> :func:`tools.iterget_notes`

    :meth:`openreview.Client.get_references` --> :func:`tools.iterget_references`

    :meth:`openreview.Client.get_invitations` --> :func:`tools.iterget_invitations`

    :meth:`openreview.Client.get_groups` --> :func:`tools.iterget_groups`

    :param get_function: Any of the aforementioned methods
    :type get_function: function
    :param params: Dictionary containing parameters for the corresponding method. Refer to the passed method documentation for details
    :type params: dict
    """
    def __init__(self, get_function, **params):
        self.offset = 0

        self.last_batch = False
        self.batch_finished = False
        self.obj_index = 0

        self.params = params
        self.params.update({
            'offset': self.offset,
            'limit': params.get('limit') or 1000
        })

        self.get_function = get_function
        self.current_batch = self.get_function(**self.params)

    def update_batch(self):
        self.offset += self.params['limit']
        self.params['offset'] = self.offset
        next_batch = self.get_function(**self.params)
        if next_batch:
            self.current_batch = next_batch
        else:
            self.current_batch = []

    def __iter__(self):
        return self

    def __next__(self):
        if len(self.current_batch) == 0:
            raise StopIteration
        else:
            next_obj = self.current_batch[self.obj_index]
            if (self.obj_index + 1) == len(self.current_batch):
                self.update_batch()
                self.obj_index = 0
            else:
                self.obj_index += 1
            return next_obj

    next = __next__

class efficient_iterget:
    """
    This class can create an iterator from a getter method that returns a list. Below all the iterators that can be created from a getter method:

    :meth:`openreview.Client.get_tags` --> :func:`tools.iterget_tags`

    :meth:`openreview.Client.get_notes` --> :func:`tools.iterget_notes`

    :meth:`openreview.Client.get_references` --> :func:`tools.iterget_references`

    :meth:`openreview.Client.get_invitations` --> :func:`tools.iterget_invitations`

    :meth:`openreview.Client.get_groups` --> :func:`tools.iterget_groups`

    :param get_function: Any of the aforementioned methods
    :type get_function: function
    :param params: Dictionary containing parameters for the corresponding method. Refer to the passed method documentation for details. A ``select`` without ``id`` gets ``id`` added, since the id of the last object of each batch is the cursor for the next one.
    :type params: dict
    """
    def __init__(self, get_function, desc='Gathering Responses', **params):
        self.obj_index = 0

        self.params = params
        select = params.get('select')
        if select and 'id' not in [field.strip() for field in select.split(',')]:
            self.params['select'] = 'id,' + select
        self.params.update({
            'with_count': True,
            'sort': params.get('sort') or 'id',
            'limit': params.get('limit') or 1000
        })

        self.get_function = get_function
        self.current_batch, total = self.get_function(**self.params)

        self.gathering_responses = tqdm(total=total, desc=desc) if total > self.params['limit'] else None

    def update_batch(self):
        # getters such as get_messages return plain dicts rather than objects, so read the id either way
        last_obj = self.current_batch[-1]
        after = last_obj['id'] if isinstance(last_obj, dict) else last_obj.id
        self.params['after'] = after
        self.params['with_count'] = False
        next_batch = self.get_function(**self.params)
        if next_batch:
            self.current_batch = next_batch
        else:
            self.current_batch = []

    def __iter__(self):
        return self

    def __next__(self):
        if len(self.current_batch) == 0:
            if self.gathering_responses:
                self.gathering_responses.close()
            raise StopIteration
        else:
            next_obj = self.current_batch[self.obj_index]
            if (self.obj_index + 1) == len(self.current_batch):
                self.update_batch()
                self.obj_index = 0
            else:
                if self.gathering_responses:
                    self.gathering_responses.update(1)
                self.obj_index += 1
            return next_obj

    next = __next__


def iterget_messages(client, to = None, subject = None, status = None):
    """
    Returns an iterator over Messages ignoring API limit.

    Example:

    >>> iterget_messages(client, to='melisa@mail.com')

    :return: Iterator over Messages filtered by the provided parameters
    :rtype: iterget
    """
    params = {
        'to': to,
        'subject': subject,
        'status': status
    }

    return iterget(client.get_messages, **params)

def iterget_tags(client, id = None, invitation = None, forum = None, signature = None, tag = None):
    """
    Returns an iterator over Tags ignoring API limit.

    Example:

    >>> iterget_tags(client, invitation='MyConference.org/-/Bid_Tags')

    :param client: Client used to get the Tags
    :type client: Client
    :param id: a Tag ID. If provided, returns Tags whose ID matches the given ID.
    :type id: str, optional
    :param forum: a Note ID. If provided, returns Tags whose forum matches the given ID.
    :type forum: str, optional
    :param invitation: an Invitation ID. If provided, returns Tags whose "invitation" field is this Invitation ID.
    :type invitation: str, optional

    :return: Iterator over Tags filtered by the provided parameters
    :rtype: iterget
    """
    params = {}

    if id is not None:
        params['id'] = id
    if forum is not None:
        params['forum'] = forum
    if invitation is not None:
        params['invitation'] = invitation
    if signature is not None:
        params['signature'] = signature
    if tag is not None:
        params['tag'] = tag

    return iterget(client.get_tags, **params)

def iterget_edges (client,
                   invitation = None,
                   head = None,
                   tail = None,
                   label = None,
                   limit = None,
                   trash = None):
    """Return an iterator over Edges, bypassing API pagination limits.

    Fetches all matching edges across multiple API pages transparently. Use this
    instead of ``client.get_edges()`` when the result set may exceed the single-request limit.

    :param client: Client used to get the Edges.
    :type client: Client
    :param invitation: An Invitation ID. If provided, returns Edges whose invitation field matches.
    :type invitation: str, optional
    :param head: A head entity ID. If provided, returns Edges whose head field matches.
    :type head: str, optional
    :param tail: A tail entity ID. If provided, returns Edges whose tail field matches.
    :type tail: str, optional
    :param label: If provided, returns Edges whose label field matches.
    :type label: str, optional
    :param limit: Maximum number of Edges to return. If None, returns all matching Edges.
    :type limit: int, optional
    :param trash: If True, includes Edges that have been deleted.
    :type trash: bool, optional

    :return: Iterator over Edge objects matching the provided filters.
    :rtype: iterget
    """
    params = {}
    if invitation is not None:
        params['invitation'] = invitation
    if head is not None:
        params['head'] = head
    if tail is not None:
        params['tail'] = tail
    if label is not None:
        params['label'] = label
    if limit is not None:
        params['limit'] = limit
    if trash == True:
        params['trash']=True
    return iterget(client.get_edges, **params)

def iterget_grouped_edges(
        client,
        invitation=None,
        groupby='head',
        select='id,tail,label,weight',
        logger=None
    ):
    '''Helper function for retrieving and parsing all edges in bulk'''

    ## Backend has pagination temporally disabled, it returns all the groups now so we need to do one iteration.
    grouped_edges_iterator = client.get_grouped_edges(invitation=invitation, groupby=groupby, select=select)

    for group in grouped_edges_iterator:
        group_edges = []

        for group_values in group['values']:
            edge_params = {
                'readers': [],
                'writers': [],
                'signatures': [],
                'invitation': invitation
            }
            edge_params.update(group_values)
            edge_params.update(group['id'])
            group_edges.append(openreview.Edge(**edge_params))

        yield group_edges

@deprecated(version='1.52.6', reason="Use client.get_all_notes() instead")
def iterget_notes(client,
    id = None,
    paperhash = None,
    forum = None,
    invitation = None,
    replyto = None,
    tauthor = None,
    signature = None,
    writer = None,
    trash = None,
    number = None,
    mintcdate = None,
    content = None,
    details = None,
    sort = None):
    """
    Returns an iterator over Notes filtered by the provided parameters ignoring API limit.

    :param client: Client used to get the Notes
    :type client: Client
    :param id: a Note ID. If provided, returns Notes whose ID matches the given ID.
    :type id: str, optional
    :param paperhash: a "paperhash" for a note. If provided, returns Notes whose paperhash matches this argument. (A paperhash is a human-interpretable string built from the Note's title and list of authors to uniquely identify the Note)
    :type paperhash: str, optional
    :param forum: a Note ID. If provided, returns Notes whose forum matches the given ID.
    :type forum: str, optional
    :param invitation: an Invitation ID. If provided, returns Notes whose "invitation" field is this Invitation ID.
    :type invitation: str, optional
    :param replyto: a Note ID. If provided, returns Notes whose replyto field matches the given ID.
    :type replyto: str, optional
    :param tauthor: a Group ID. If provided, returns Notes whose tauthor field ("true author") matches the given ID, or is a transitive member of the Group represented by the given ID.
    :type tauthor: str, optional
    :param signature: a Group ID. If provided, returns Notes whose signatures field contains the given Group ID.
    :type signature: str, optional
    :param writer: a Group ID. If provided, returns Notes whose writers field contains the given Group ID.
    :type writer: str, optional
    :param trash: If True, includes Notes that have been deleted (i.e. the ddate field is less than the current date)
    :type trash: bool, optional
    :param number: If present, includes Notes whose number field equals the given integer.
    :type number: int, optional
    :param mintcdate: Represents an Epoch time timestamp in milliseconds. If provided, returns Notes whose "true creation date" (tcdate) is at least equal to the value of mintcdate.
    :type mintcdate: int, optional
    :param content: If present, includes Notes whose each key is present in the content field and it is equals the given value.
    :type content: dict, optional
    :param details: TODO: What is a valid value for this field?
    :type details: str, optional

    :return: Iterator over Notes filtered by the provided parameters
    :rtype: iterget
    """
    params = {}
    if id is not None:
        params['id'] = id
    if paperhash is not None:
        params['paperhash'] = paperhash
    if forum is not None:
        params['forum'] = forum
    if invitation is not None:
        params['invitation'] = invitation
    if replyto is not None:
        params['replyto'] = replyto
    if tauthor is not None:
        params['tauthor'] = tauthor
    if signature is not None:
        params['signature'] = signature
    if writer is not None:
        params['writer'] = writer
    if trash == True:
        params['trash']=True
    if number is not None:
        params['number'] = number
    if mintcdate is not None:
        params['mintcdate'] = mintcdate
    if content is not None:
        params['content'] = content
    if details is not None:
        params['details'] = details
    params['sort'] = sort

    return efficient_iterget(client.get_notes, desc='Getting Notes', **params)

@deprecated(version='1.52.6', reason="Use client.get_all_references() instead")
def iterget_references(client, referent = None, invitation = None, mintcdate = None):
    """
    Returns an iterator over references filtered by the provided parameters ignoring API limit.

    :param client: Client used to get the references
    :type client: Client
    :param referent: a Note ID. If provided, returns references whose "referent" value is this Note ID.
    :type referent: str, optional
    :param invitation: an Invitation ID. If provided, returns references whose "invitation" field is this Invitation ID.
    :type invitation: str, optional
    :param mintcdate: Represents an Epoch time timestamp in milliseconds. If provided, returns references whose "true creation date" (tcdate) is at least equal to the value of mintcdate.
    :type mintcdate: int, optional

    :return: Iterator over references filtered by the provided parameters
    :rtype: iterget
    """

    params = {}
    if referent is not None:
        params['referent'] = referent
    if invitation is not None:
        params['invitation'] = invitation
    if mintcdate is not None:
        params['mintcdate'] = mintcdate

    return iterget(client.get_references, **params)

@deprecated(version='1.52.6', reason="Use client.get_all_invitations() instead")
def iterget_invitations(client, id=None, ids=None, invitee=None, regex=None, tags=None, minduedate=None, duedate=None, pastdue=None, replytoNote=None, replyForum=None, signature=None, note=None, replyto=None, details=None, expired=None, super=None, sort=None):
    """
    Returns an iterator over invitations, filtered by the provided parameters, ignoring API limit.

    :param client: Client used to get the Invitations
    :type client: Client
    :param id: an Invitation ID. If provided, returns invitations whose "id" value is this Invitation ID.
    :type id: str, optional
    :param ids: Comma separated Invitation IDs. If provided, returns invitations whose "id" value is any of the passed Invitation IDs.
    :type ids: str, optional
    :param invitee: Essentially, invitees field in an Invitation object contains Group Ids being invited using the invitation. If provided, returns invitations whose "invitee" field contains the given string.
    :type invitee: str, optional
    :param regex: a regular expression string to match Invitation IDs. If provided, returns invitations whose "id" value matches the given regex.
    :type regex: str, optional
    :param tags: If provided, returns Invitations whose Tags field contains the given Tag IDs.
    :type tags: list[str], optional
    :param minduedate: Represents an Epoch time timestamp in milliseconds. If provided, returns Invitations whose duedate is at least equal to the value of minduedate.
    :type minduedate: int, optional
    :param duedate: Represents an Epoch time timestamp in milliseconds. If provided, returns Invitations whose duedate field matches the given duedate.
    :type duedate: int, optional
    :param pastdue:
    :type pastdue: bool, optional
    :param replytoNote: a Note ID. If provided, returns Invitations whose replytoNote field contains the given Note ID.
    :type replytoNote: str, optional
    :param replyForum: a forum ID. If provided, returns Invitations whose forum field contains the given forum ID.
    :type replyForum: str, optional
    :param signature: a Group ID. If provided, returns Invitations whose signature field contains the given Group ID.
    :type signature: str, optional
    :param note: a Note ID. If provided, returns Invitations whose note field contains the given Note ID.
    :type note: str, optional
    :param replyto: a Note ID. If provided, returns Invitations whose replyto field matches the given Note ID.
    :type replyto: str, optional
    :param details:
    :type details: str, optional
    :param expired: get also expired invitions, by default returns 'active' invitations.
    :type expired: bool, optional

    :return: Iterator over Invitations filtered by the provided parameters
    :rtype: iterget
    """

    params = {}
    if id is not None:
        params['id'] = id
    if ids is not None:
        params['ids'] = ids
    if invitee is not None:
        params['invitee'] = invitee
    if regex is not None:
        params['regex'] = regex
    if tags is not None:
        params['tags'] = tags
    if minduedate is not None:
        params['minduedate'] = minduedate
    if duedate is not None:
        params['duedate'] = duedate
    if pastdue is not None:
        params['pastdue'] = pastdue
    if details is not None:
        params['details'] = details
    if replytoNote is not None:
        params['replytoNote'] = replytoNote
    if replyForum is not None:
        params['replyForum'] = replyForum
    if signature is not None:
        params['signature'] = signature
    if note is not None:
        params['note'] = note
    if replyto is not None:
        params['replyto'] = replyto
    if super is not None:
        params['super'] = super
    if expired is not None:
        params['expired'] = expired
    if sort is not None:
        params['sort'] = sort


    return efficient_iterget(client.get_invitations, desc='Getting Invitations', **params)

@deprecated(version='1.52.6', reason="Use client.get_all_groups() instead")
def iterget_groups(client, id = None, regex = None, member = None, host = None, signatory = None, web = None):
    """
    Returns an iterator over groups filtered by the provided parameters ignoring API limit.

    :param client: Client used to get the Groups
    :type client: Client
    :param id: a Note ID. If provided, returns groups whose "id" value is this Group ID.
    :type id: str, optional
    :param regex: a regular expression string to match Group IDs. If provided, returns groups whose "id" value matches the given regex.
    :type regex: str, optional
    :param member: Essentially, members field contains Group Ids that are members of this Group object. If provided, returns groups whose "members" field contains the given string.
    :type member: str, optional
    :param host:
    :type host: str, optional
    :param signatory: a Group ID. If provided, returns Groups whose signatory field contains the given Group ID.
    :type signatory: str, optional
    :param web: Groups that contain a web field value
    :type web: bool, optional

    :return: Iterator over Groups filtered by the provided parameters
    :rtype: iterget
    """

    params = {}
    if id is not None:
        params['id'] = id
    if regex is not None:
        params['regex'] = regex
    if member is not None:
        params['member'] = member
    if host is not None:
        params['host'] = host
    if signatory is not None:
        params['signatory'] = signatory
    if web is not None:
        params['web'] = web

    return efficient_iterget(client.get_groups, desc='Getting Groups', **params)

def timestamp_GMT(year, month, day, hour=0, minute=0, second=0):
    """
    Given year, month, day, and (optionally) hour, minute, second in GMT time zone:
    returns the number of milliseconds between this date and Epoch Time (Jan 1, 1970).

    :param year: year >= 1970
    :type year: int
    :param month: value from 1 to 12
    :type month: int
    :param day: value from 1 to 28, 29, 30, or 31; depending on the month value.
    :type day: int
    :param hour: value from 0 to 23
    :type hour: int, optional
    :param minute: value from 0 to 59
    :type minute: int, optional
    :param second: value from 0 to 59
    :type second: int, optional

    :return: Number of milliseconds between the passed date and Epoch Time (Jan 1, 1970)
    :rtype: int

    >>> timestamp_GMT(1990, 12, 20, hour=12, minute=30, second=24)
    661696224000

    """
    return datetime_millis(datetime.datetime(year, month, day, hour, minute, second))

def datetime_millis(dt):
    """
    Converts a datetime to milliseconds.

    :param dt: A date that want to be converted to milliseconds
    :type dt: datetime

    :return: The time from Jan 1, 1970 to the passed date in milliseconds
    :rtype: int
    """
    if isinstance(dt, datetime.datetime):
        return int(dt.timestamp() * 1000)

    return dt

def recruit_reviewer(client, user, first,
    hash_seed,
    recruit_reviewers_id,
    recruit_message,
    recruit_message_subj,
    reviewers_invited_id,
    contact_info='info@openreview.net',
    verbose=True,
    replyTo=None,
    invitation=None,
    signature=None):
    """
    Recruit a reviewer. Sends an email to the reviewer with a link to accept or
    reject the recruitment invitation.

    :param client: Client used to send the e-mail
    :type client: Client
    :param user: User to whom the e-mail will be sent
    :type user: str
    :param first: First name of the person to whom e-mail will be sent
    :type first: str
    :param hash_seed: a random number for seeding the hash.
    :type hash_seed: int
    :param recruit_message: a formattable string containing the following string variables: (name, accept_url, decline_url)
    :type recruit_message: str
    :param recruit_message_subj: subject line for the recruitment email
    :type recruit_message_subj: str
    :param reviewers_invited_id: group ID for the "Reviewers Invited" group, often used to keep track of which reviewers have already been emailed. str
    :type reviewers_invited_id: str
    :param contact_info: The information used to contact support for questions
    :type contact_info: str
    :param verbose: Shows response of :meth:`openreview.Client.post_message` and shows the body of the message sent
    :type verbose: bool, optional
    :param baseurl: Use this baseUrl instead of client.baseurl to create recruitment links
    :type baseurl: str, optional
    """

    # the HMAC.new() function only accepts bytestrings, not unicode.
    # In Python 3, all strings are treated as unicode by default, so we must call encode on
    # these unicode strings to convert them to bytestrings. This behavior is the same in
    # Python 2, because we imported unicode_literals from __future__.
    hashkey = HMAC.new(hash_seed.encode('utf-8'), msg=user.encode('utf-8'), digestmod=SHA256).hexdigest()
    baseurl = 'https://openreview.net' #Always pointing to the live site so we don't send more invitations with localhost

    # build the URL to send in the message
    url = '{baseurl}/invitation?id={recruitment_inv}&user={user}&key={hashkey}'.format(
        baseurl = baseurl if baseurl else client.baseurl,
        recruitment_inv = recruit_reviewers_id,
        user = urlparse.quote(user),
        hashkey = hashkey
    )

    # format the message defined above
    personalized_message = recruit_message.replace("{{fullname}}", first) if first else recruit_message
    personalized_message = personalized_message.replace("{{accept_url}}", url + "&response=Yes")
    personalized_message = personalized_message.replace("{{decline_url}}", url + "&response=No")
    personalized_message = personalized_message.replace("{{invitation_url}}", url)
    personalized_message = personalized_message.replace("{{contact_info}}", contact_info)

    personalized_message.format()

    try:
        client.add_members_to_group(reviewers_invited_id, [user])
    except openreview.OpenReviewException as e:
        raise e

    # send the email through openreview
    if invitation is not None:
        response = client.post_message(recruit_message_subj, [user], personalized_message, parentGroup=reviewers_invited_id, replyTo=replyTo, invitation=invitation, signature=signature)
    else:
        response = client.post_message(recruit_message_subj, [user], personalized_message, parentGroup=reviewers_invited_id, replyTo=replyTo)

    if verbose:
        print("Sent to the following: ", response)
        print(personalized_message)

def recruit_user(client, user,
    hash_seed,
    recruitment_message_subject,
    recruitment_message_content,
    recruitment_invitation_id,
    comittee_invited_id,
    contact_email,
    message_invitation,
    message_signature,
    name=None):
    """Send a recruitment email to a user with a personalized acceptance link.

    Generates an HMAC-based hash key for the user, builds a unique recruitment
    URL, personalizes the message template by replacing ``{{fullname}}``,
    ``{{invitation_url}}``, and ``{{contact_info}}`` placeholders, and sends
    the email via ``client.post_message()``.

    :param client: Client used to send the recruitment email.
    :type client: Client
    :param user: Email address or profile ID of the user to recruit.
    :type user: str
    :param hash_seed: Secret seed used to generate the HMAC hash key for the recruitment link.
    :type hash_seed: str
    :param recruitment_message_subject: Subject line for the recruitment email.
    :type recruitment_message_subject: str
    :param recruitment_message_content: Message body template. Supports ``{{fullname}}``, ``{{invitation_url}}``, and ``{{contact_info}}`` placeholders.
    :type recruitment_message_content: str
    :param recruitment_invitation_id: Invitation ID used in the recruitment URL.
    :type recruitment_invitation_id: str
    :param comittee_invited_id: Group ID for the invited committee group, used as parentGroup for the message. (Note: parameter name is a legacy misspelling of "committee".)
    :type comittee_invited_id: str
    :param contact_email: Contact email address substituted into ``{{contact_info}}`` and used as the replyTo address.
    :type contact_email: str
    :param message_invitation: Invitation ID for the message invitation.
    :type message_invitation: str
    :param message_signature: Signature used when posting the message.
    :type message_signature: str
    :param name: Full name of the user, used to replace ``{{fullname}}`` in the message.
    :type name: str, optional
    """

    hashkey = HMAC.new(hash_seed.encode('utf-8'), msg=user.encode('utf-8'), digestmod=SHA256).hexdigest()

    url = f'https://openreview.net/invitation?id={recruitment_invitation_id}&user={urlparse.quote(user)}&key={hashkey}'

    personalized_message = recruitment_message_content.replace("{{fullname}}", name) if name else recruitment_message_content
    personalized_message = personalized_message.replace("{{invitation_url}}", url)
    personalized_message = personalized_message.replace("{{contact_info}}", contact_email)

    personalized_message.format()

    client.post_message(recruitment_message_subject, [user], personalized_message, parentGroup=comittee_invited_id, replyTo=contact_email, invitation=message_invitation, signature=message_signature)

def get_user_hash_key(user, hash_seed, invitation=None):
    """Generate a hash key for a user's recruitment or authentication link.

    When ``invitation`` is provided, returns a JWT token encoding the user and
    invitation. Otherwise, returns an HMAC-SHA256 hex digest keyed by ``hash_seed``.

    :param user: Email address or group ID of the user.
    :type user: str
    :param hash_seed: Secret seed used for HMAC hashing or JWT signing.
    :type hash_seed: str
    :param invitation: Invitation ID. If provided, a JWT is returned instead of an HMAC hash.
    :type invitation: str, optional

    :return: JWT token string (if invitation is given) or HMAC-SHA256 hex digest.
    :rtype: str
    """
    if invitation is not None:
        jwt_payload = {
            "group": user,
            "invitation": invitation,
        }
        return jwt.encode(jwt_payload, hash_seed, algorithm="HS256")
    hashkey = HMAC.new(hash_seed.encode('utf-8'), msg=user.encode('utf-8'), digestmod=SHA256).hexdigest()
    return hashkey

def get_user_parse(user, quote=True):
    if quote:
        return urlparse.quote(user)
    return urlparse.unquote(user)

def create_hash_seed():
    characters = string.ascii_letters + string.digits  # Includes uppercase, lowercase letters, and digits
    return ''.join(random.choices(characters, k=16))

def get_all_venues(client):
    """
    Returns a list of all the venues

    :param client: Client used to get all the venues
    :type client: Client

    :return: List of all the venues represented by a their corresponding Group id
    :rtype: list[str]
    """
    return client.get_group("host").members

def info_function_builder(policy_function):
    def inner(profile, n_years=None, submission_venueid=None):
        common_domains = ['gmail.com', 'qq.com', '126.com', '163.com',
                    'outlook.com', 'hotmail.com', 'yahoo.com', 'foxmail.com', 'aol.com', 'msn.com', 'ymail.com', 'googlemail.com', 'live.com',
                    'independent-researcher.org']
        argspec = inspect.getfullargspec(policy_function)
        if 'submission_venueid' in argspec.args:
            result = policy_function(profile, n_years, submission_venueid)
        else:
            result = policy_function(profile, n_years)
        domains = set()
        subdomains_dict = {}
        for domain in result['domains']:
            if domain not in subdomains_dict:
                subdomains = openreview.tools.subdomains(domain)
                subdomains_dict[domain] = subdomains
            domains.update(subdomains_dict[domain])

        # Filter common domains
        for common_domain in common_domains:
            domains.discard(common_domain)

        result['domains'] = list(domains)
        return result
    return inner

def get_profiles_info(client, ids_or_emails, policy=None, n_years=None, submission_venueid=None, publications_select=CONFLICT_PUBLICATION_FIELDS, batch_size=1000):
    """
    Gets the conflict information (id, domains, relations and publications) of many users without keeping their Profiles in memory.

    Profiles are loaded ``batch_size`` at a time with their publications and relations, each Profile is turned into its
    conflict information by ``policy`` once, and the batch is dropped before the next one is loaded.

    :param client: Client used to get the Profiles and their publications
    :type client: Client
    :param ids_or_emails: Profile ids or emails
    :type ids_or_emails: list[str]
    :param policy: Function that returns the domains, relations and publications of a Profile. Default: :func:`get_profile_info`
    :type policy: function, optional
    :param n_years: Number of years of history and publications to consider
    :type n_years: int, optional
    :param submission_venueid: Submission venue id, passed to policies that accept it
    :type submission_venueid: str, optional
    :param publications_select: Publication fields to fetch. The default covers the policies in this module; pass None to fetch every field for a policy that reads others.
    :type publications_select: str, optional
    :param batch_size: Number of Profiles loaded at a time. Default: 1000.
    :type batch_size: int, optional

    :return: Conflict information keyed by each id or email that has a Profile. An email without a Profile gets the information of its email domain. Ids and emails of the same Profile share one entry.
    :rtype: dict
    """
    info_function = info_function_builder(policy or get_profile_info)
    ids_or_emails = list(dict.fromkeys(ids_or_emails))
    print(f'Getting the conflict info of {len(ids_or_emails)} ids and emails in batches of {batch_size}')
    info_by_profile_id = {}
    info_by_id_or_email = {}
    for i in range(0, len(ids_or_emails), batch_size):
        print(f'Loading profiles {i + 1} to {min(i + batch_size, len(ids_or_emails))} of {len(ids_or_emails)}')
        profiles = get_profiles(client, ids_or_emails[i:i+batch_size], with_publications=True, with_relations=True, as_dict=True, publications_select=publications_select)
        for id_or_email, profile in profiles.items():
            if profile:
                if profile.id not in info_by_profile_id:
                    info_by_profile_id[profile.id] = info_function(profile, n_years, submission_venueid)
                info_by_id_or_email[id_or_email] = info_by_profile_id[profile.id]
        profiles = profile = None
    print(f'Got the conflict info of {len(info_by_profile_id)} profiles, {len(ids_or_emails) - len(info_by_id_or_email)} ids not found')
    return info_by_id_or_email

def get_conflicts(author_profiles, user_profile, policy='default', n_years=None):
    """
    Finds conflicts between the passed user Profile and the author Profiles passed as arguments

    :param author_profiles: List of Profiles for which an association is to be found
    :type author_profiles: list[Profile]
    :param user_profile: Profile for which the conflicts will be found
    :type user_profile: Profile
    :param policy: Policy can be either a function or a string. If it is a function, it will be called with the user Profile and the author Profile as arguments. If it is a string, it will be used to find the corresponding function in the default policy dictionary. If no policy is passed, the default policy will be used.
    :type policy: str or function, optional
    :param n_years: Number of years to be considered for conflict detection.
    :type n_years: int, optional

    :return: List containing all the conflicts between the user Profile and the author Profiles
    :rtype: list[str]
    """

    author_ids = set()
    author_domains = set()
    author_relations = set()
    author_publications = set()

    if callable(policy):
        info_function = info_function_builder(policy)
    elif policy == 'NeurIPS':
        info_function = info_function_builder(get_neurips_profile_info)
    elif policy == 'Comprehensive':
        info_function = info_function_builder(get_comprehensive_profile_info)
    else:
        info_function = info_function_builder(get_profile_info)

    for profile in author_profiles:
        author_info = info_function(profile, n_years)
        author_ids.add(author_info['id'])
        author_domains.update(author_info['domains'])
        author_relations.update(author_info['relations'])
        author_publications.update(author_info['publications'])

    user_info = info_function(user_profile, n_years)

    conflicts = set()
    conflicts.update(author_ids.intersection(set([user_info['id']])))
    conflicts.update(author_domains.intersection(user_info['domains']))
    conflicts.update(author_relations.intersection([user_info['id']]))
    conflicts.update(author_ids.intersection(user_info['relations']))
    conflicts.update(author_publications.intersection(user_info['publications']))

    return list(conflicts)

def get_profile_info(profile, n_years=None):
    """
    Gets all the domains, relations and publications associated with a Profile.
    Domains come from the institution history; profile emails are not used. A member without a profile,
    whose id is an email, gets the domain of that email.

    :param profile: Profile from which all the relations will be obtained
    :type profile: Profile
    :param n_years: Number of years to consider when getting the profile information
    :type n_years: int, optional

    :return: Dictionary with the domains, relations and publications associated with the passed Profile
    :rtype: dict
    """
    domains = set()
    relations = set()
    publications = set()

    if n_years:
        cut_off_date = datetime.datetime.now()
        cut_off_date = cut_off_date - datetime.timedelta(days=365 * n_years)
        cut_off_year = cut_off_date.year
    else:
        cut_off_year = -1

    ## Institution section
    for history in profile.content.get('history', []):
        try:
            end = int(history.get('end', 0) or 0)
        except:
            end = 0
        if not end or (int(end) > cut_off_year):
            domain = history.get('institution', {}).get('domain', '')
            domains.add(domain)

    ## A member without a profile is identified by an email, so the domain of that email id is used
    if '@' in profile.id:
        domains.add(profile.id.split('@')[1])

    ## Relations section
    relations = filter_relations_by_year(profile.content.get('relations', []), cut_off_year)

    ## Publications section: get publications within last n years, default is all publications from previous years
    publications = filter_publications_by_year(profile.content.get('publications', []), cut_off_year)

    return {
        'id': profile.id,
        'domains': domains,
        'relations': relations,
        'publications': publications
    }

def get_neurips_profile_info(profile, n_years=None):
    """
    Gets all the domains, relations and publications associated with a Profile.
    Domains come from the institution history, excluding internships; profile emails are not used. A member
    without a profile, whose id is an email, gets the domain of that email.

    :param profile: Profile from which all the relations will be obtained
    :type profile: Profile
    :param n_years: Number of years to consider when getting the profile information
    :type n_years: int, optional

    :return: Dictionary with the domains, relations and publications associated with the passed Profile
    :rtype: dict
    """
    domains = set()
    relations = set()
    publications = set()

    if n_years:
        cut_off_date = datetime.datetime.now()
        cut_off_date = cut_off_date - datetime.timedelta(days=365 * n_years)
        cut_off_year = cut_off_date.year
    else:
        cut_off_year = -1

    ## Institution section, get history within the last n years, excluding internships
    for h in profile.content.get('history', []):
        position = h.get('position')
        if not position or (isinstance(position, str) and 'intern' not in position.lower()):
            try:
                end = int(h.get('end', 0) or 0)
            except:
                end = 0
            if not end or (int(end) > cut_off_year):
                domain = h.get('institution', {}).get('domain', '')
                domains.add(domain)

    ## A member without a profile is identified by an email, so the domain of that email id is used
    if '@' in profile.id:
        domains.add(profile.id.split('@')[1])

    ## Relations section, get coauthor/coworker relations within the last n years + all the other relations
    relations = filter_relations_by_year(profile.content.get('relations', []), cut_off_year, ['Coauthor','Coworker'])

    ## Publications section: get publications within last n years
    publications = filter_publications_by_year(profile.content.get('publications', []), cut_off_year)

    return {
        'id': profile.id,
        'domains': domains,
        'relations': relations,
        'publications': publications
    }

def get_comprehensive_profile_info(profile, n_years=None):
    """
    Gets all the domains, relations and publications associated with a Profile.
    Domains come from the institution history, including internships; profile emails are not used. A member
    without a profile, whose id is an email, gets the domain of that email.

    :param profile: Profile from which all the relations will be obtained
    :type profile: Profile
    :param n_years: Number of years to consider when getting the profile information
    :type n_years: int, optional

    :return: Dictionary with the domains, relations and publications associated with the passed Profile
    :rtype: dict
    """
    domains = set()
    relations = set()
    publications = set()

    if n_years:
        cut_off_date = datetime.datetime.now()
        cut_off_date = cut_off_date - datetime.timedelta(days=365 * n_years)
        cut_off_year = cut_off_date.year
    else:
        cut_off_year = -1

    ## Institution section, get history within the last n years
    for h in profile.content.get('history', []):
        position = h.get('position')
        if not position or isinstance(position, str):
            try:
                end = int(h.get('end', 0) or 0)
            except:
                end = 0
            if not end or (int(end) > cut_off_year):
                domain = h.get('institution', {}).get('domain', '')
                domains.add(domain)

    ## A member without a profile is identified by an email, so the domain of that email id is used
    if '@' in profile.id:
        domains.add(profile.id.split('@')[1])

    ## Relations section, get all relations within the last n years
    relations = filter_relations_by_year(profile.content.get('relations', []), cut_off_year, ['Coauthor','Coworker'])

    ## Publications section: get publications within last n years
    publications = filter_publications_by_year(profile.content.get('publications', []), cut_off_year)

    return {
        'id': profile.id,
        'domains': domains,
        'relations': relations,
        'publications': publications
    }

def get_current_submissions_profile_info(profile, n_years=None, submission_venueid=None):
    """
    Gets only submissions submitted to the current venue

    :param profile: Profile from which all publications will be obtained
    :type profile: Profile
    :param submission_venue_id: venue_id of submissions we want to obtain
    :type submission_venue_id: str

    :return: Dictionary with the current publications associated with the passed Profile
    :rtype: dict
    """
    domains = set()
    relations = set()
    publications = set()

    if n_years is not None:
        cut_off_date = datetime.datetime.now()
        cut_off_date = cut_off_date - datetime.timedelta(days=365 * n_years)
        cut_off_year = cut_off_date.year
    else:
        cut_off_year = -1

    ## Institution section, get history within the last n years, excluding internships
    for h in profile.content.get('history', []):
        position = h.get('position')
        if not position or (isinstance(position, str) and 'intern' not in position.lower()):
            try:
                end = int(h.get('end', 0) or 0)
            except:
                end = 0
            if not end or (int(end) > cut_off_year):
                domain = h.get('institution', {}).get('domain', '')
                domains.add(domain)

    ## Relations section, get coauthor/coworker relations within the last n years + all the other relations
    relations = filter_relations_by_year(profile.content.get('relations', []), cut_off_year, ['Coauthor','Coworker'])

    ## Get publications
    for publication in profile.content.get('publications', []):
        venueid = (publication.content or {}).get('venueid')
        if isinstance(venueid, dict) and venueid['value'] == submission_venueid:
            publications.add(publication.id)

    return {
        'id': profile.id,
        'domains': domains,
        'relations': relations,
        'publications': publications
    }

def filter_publications_by_year(publications, cut_off_year):
    
    def extract_year(publication_id, timestamp):
        try:
            return int(datetime.datetime.fromtimestamp(timestamp/1000).year)
        except:
            print('Error extracting the date for publication: ', publication_id)       
            return None
    
    ## Publications section: get publications within last n years
    ## 1. try to get the year from the publication date
    ## 2. if not available, try to get the year from the content year field
    ## 3. if not available, try to get the year from the creation date
    filtered_publications = set()
    current_year = datetime.datetime.now().year
    for publication in publications:
        year = None
        if publication.pdate:
            year = extract_year(publication.id, publication.pdate)

        content = publication.content or {}
        if not year and 'year' in content:
            unformatted_year = None
            if isinstance(content['year'], dict) and 'value' in content['year']:
                unformatted_year = content['year']['value']
            elif isinstance(content['year'], str):
                unformatted_year = content['year']

            try:
                converted_year = int(unformatted_year)
                if converted_year <= current_year:
                    year = converted_year
            except Exception as e:
                year = None
        if not year:
            year = extract_year(publication.id, publication.cdate if publication.cdate else publication.tcdate)

        if year and year > cut_off_year:
            filtered_publications.add(publication.id)

    return filtered_publications    

def filter_relations_by_year(relations, cut_off_year, only_relations=None):

    filtered_relations = set()
    for r in relations:
        relation_id = r.get('profile_id', r.get('username', r.get('email')))
        if relation_id:
            end = None
            try:
                end = int(r.get('end'))
            except:
                end = None            
            if only_relations is None or r.get('relation', '') in only_relations:
                if end is None or end > cut_off_year:
                    filtered_relations.add(relation_id)
            else:
                filtered_relations.add(relation_id)

    return filtered_relations

def post_bulk_edges(client, edges, batch_size = 50000):
    """Post a large list of Edges in batches with a progress bar.

    Splits the edge list into chunks of ``batch_size`` and posts each chunk
    via ``client.post_edges()``. The posted Edges are not kept, so very large
    uploads do not hold a second copy of every Edge in memory.

    :param client: Client used to post the Edges.
    :type client: Client
    :param edges: List of Edge objects to post.
    :type edges: list[Edge]
    :param batch_size: Number of edges per batch. Default: 50000.
    :type batch_size: int, optional
    """
    num_edges = len(edges)
    for i in tqdm(range(0, num_edges, batch_size), total=(num_edges // batch_size + 1)):
        end = min(i + batch_size, num_edges)
        client.post_edges(edges[i:end])

def post_bulk_edges_from_iterator(client, edges, batch_size = 50000, total = None):
    """Post Edges from an iterator in batches with a progress bar.

    Takes ``batch_size`` Edges at a time from ``edges`` and posts each chunk
    via ``client.post_edges()``. Pass a generator that builds the Edges
    lazily so that very large uploads only hold one batch in memory instead
    of the full list.

    :param client: Client used to post the Edges.
    :type client: Client
    :param edges: Iterator or generator of Edge objects to post.
    :type edges: Iterable[Edge]
    :param batch_size: Number of edges per batch. Default: 50000.
    :type batch_size: int, optional
    :param total: Number of Edges the iterator yields, used to show the percentage in the progress bar.
    :type total: int, optional
    """
    edges_iterator = iter(edges)
    with progress_bar(total=total, unit='edges', desc='Posting edges') as progress:
        while batch := list(itertools.islice(edges_iterator, batch_size)):
            client.post_edges(batch)
            progress.update(len(batch))

def post_bulk_tags(client, tags, batch_size = 50000):
    """Post a large list of Tags in batches with a progress bar.

    Splits the tag list into chunks of ``batch_size`` and posts each chunk
    via ``client.post_tags()``. Returns all posted Tag objects.

    :param client: Client used to post the Tags.
    :type client: Client
    :param tags: List of Tag objects to post.
    :type tags: list[Tag]
    :param batch_size: Number of tags per batch. Default: 50000.
    :type batch_size: int, optional

    :return: List of all posted Tag objects across all batches.
    :rtype: list[Tag]
    """
    num_tags = len(tags)
    result = []
    for i in tqdm(range(0, num_tags, batch_size), total=(num_tags // batch_size + 1)):
        end = min(i + batch_size, num_tags)
        batch = client.post_tags(tags[i:end])
        result += batch
    return result

def overwrite_pdf(client, note_id, file_path):
    """
    Overwrite all the references of a note with the new pdf file.
    If the note has an original note then update original references
    """
    note = client.get_note(id=note_id)
    original_note = note

    if note.original:
        original_note = client.get_note(id=note.original)

    references = client.get_references(referent=original_note.id)
    invitaiton_id = original_note.invitation

    updated_references = []

    if references:
        pdf_url = client.put_attachment(file_path, invitaiton_id, 'pdf')

        for reference in references:
            if 'pdf' in reference.content:
                reference.content['pdf'] = pdf_url
                updated_references.append(client.post_note(reference))

    return updated_references

def pretty_id(group_id):

    if not group_id:
        return ''

    if group_id.startswith('~') and len(group_id):
        return re.sub('[0-9]+', '', group_id.replace('~', '').replace('_', ' '))

    if group_id in ['everyone', '(anonymous)', '(guest)', '~']:
        return group_id

    tokens = group_id.split('/')

    transformed_tokens = []

    for token in tokens:
        transformed_token=re.sub(r'\..+', '', token).replace('-', '').replace('_', ' ')
        letters_only=re.sub(r'\d|\W', '', transformed_token)
        has_no_ascii=not re.search(r'[a-zA-Z0-9]', transformed_token)

        if letters_only != transformed_token.lower() or (has_no_ascii and transformed_token):
            transformed_tokens.append(transformed_token)


    return ' '.join(transformed_tokens)

def export_committee(client, committee_id, file_name):
    members=client.get_group(committee_id).members
    profiles=get_profiles(client, members)
    with open(file_name, 'w') as outfile:
        csvwriter = csv.writer(outfile, delimiter=',')
        for profile in tqdm(profiles):
            s = csvwriter.writerow([profile.get_preferred_email(), profile.get_preferred_name(pretty=True)])

def get_own_reviews(client):
    baseurl_v1, baseurl_v2 = get_base_urls(client)
    client_v1 = openreview.Client(baseurl=baseurl_v1, token=client.token)
    client_v2 = openreview.api.OpenReviewClient(baseurl=baseurl_v2, token=client.token)

    # Get all the reviews from v1
    notes_v1 = client_v1.get_all_notes(tauthor=True)

    submissions_and_official_reviews = []

    # Filter Official Reviews
    for note in notes_v1:
        # Make sure that the Official Review is public
        if 'Official_Review' not in note.invitation or 'everyone' not in note.readers:
            continue
        submission_id = note.forum
        # Make sure that the submission is public
        submission = client_v1.get_note(submission_id)
        if 'everyone' not in submission.readers:
            continue
        # Add both submission and note
        submissions_and_official_reviews.append((submission, note, 1))

    # Get all the reviews from v2
    profile_id = 'Guest' if not getattr(client, 'profile') else getattr(getattr(client, 'profile'), 'id')
    if profile_id == 'Guest':
        notes_v2 = []
    else:
        notes_v2 = client_v2.get_all_notes(signature=profile_id, transitive_members=True)

    # TMLR was created before the invitation names were added to the
    # group content, so we need to hardcode it
    domain_to_reviewer_invitation_suffix = {
        'TMLR': '/-/Review'
    }

    # Filter Official Reviews
    for note in notes_v2:
        # Get review invitation name from domain group content
        if domain_to_reviewer_invitation_suffix.get(note.domain) is None:
            domain = note.domain
            group = client_v2.get_group(domain)
            reviewer_invitation_suffix = getattr(group, 'content', None)
            if group and reviewer_invitation_suffix:
                reviewer_invitation_suffix = group.content.get('review_name', {}).get('value', None)
            if reviewer_invitation_suffix is None:
                continue
            domain_to_reviewer_invitation_suffix[domain] = '/-/' + reviewer_invitation_suffix
        
        reviewer_invitation_suffix = domain_to_reviewer_invitation_suffix[note.domain]

        # Make sure that the Official Review is public
        official_review = None
        for invitation in note.invitations:
            if reviewer_invitation_suffix in invitation:
                official_review = note
        if official_review is None or 'everyone' not in note.readers:
            continue
        submission_id = official_review.forum
        # Make sure that the submission is public
        submission = client_v2.get_note(submission_id)
        if 'everyone' not in submission.readers:
            continue
        # Add both submission and note
        submissions_and_official_reviews.append((submission, official_review, 2))

    links = []
    for submission, official_review, version in submissions_and_official_reviews:
        submission_link = f'https://openreview.net/forum?id={submission.id}'
        review_link = f'https://openreview.net/forum?id={submission.id}&noteId={official_review.id}'
        submission_title = ''
        if version == 1:
            submission_title = submission.content.get('title', '')
        else:
            submission_title = submission.content.get('title', {}).get('value', '')
        links.append({
            'submission_title': submission_title,
            'submission_link': submission_link,
            'review_link': review_link
        })
    
    return links

def get_base_urls(client):
    env = _identify_environment(client.baseurl)
    if env == 'dev':
        return [DEV_API_V1, DEV_API_V2]
    if env == 'prod':
        return [PROD_API_V1, PROD_API_V2]
    return [LOCAL_API_V1, LOCAL_API_V2]

def get_site_url(client):
    env = _identify_environment(client.baseurl)
    if env == 'dev':
        return DEV_SITE
    if env == 'prod':
        return PROD_SITE
    return LOCAL_SITE

def resend_emails(client, request_id, groups):
    message_requests = client.get_message_requests(id=request_id)
    assert len(message_requests) == 1, 'Request not found'
    message_request = message_requests[0]

    message_request_optional_params = {
        'sender': {}
    }
    if 'signature' in message_request:
        message_request_optional_params['signature'] = message_request['signature']
    if 'invitation' in message_request:
        message_request_optional_params['invitation'] = message_request['invitation']
    if 'ignoreRecipients' in message_request:
        message_request_optional_params['ignoreRecipients'] = message_request['ignoreRecipients']
    if 'fromName' in message_request:
        message_request_optional_params['sender']['fromName'] = message_request['fromName']
    if 'fromEmail' in message_request:
        message_request_optional_params['sender']['fromEmail'] = message_request['fromEmail']
    if 'replyTo' in message_request:
        message_request_optional_params['replyTo'] = message_request['replyTo']
    if 'parentGroup' in message_request:
        message_request_optional_params['parentGroup'] = message_request['parentGroup']

    client.post_message_request(message_request['subject'], groups, message_request['message'], **message_request_optional_params)

def get_invitation_source(invitation, domain):

    submission_venue_id = domain.content.get('submission_venue_id', {}).get('value', None)
    venue_id = domain.id
    review_name = domain.content.get('review_name', {}).get('value', None)
    meta_review_name = domain.content.get('meta_review_name', {}).get('value', None)
    rebuttal_name = domain.content.get('rebuttal_name', {}).get('value', None)

    source = invitation.content.get('source', { 'value': { 'venueid': [submission_venue_id] } }).get('value', { 'venueid': [submission_venue_id] }) if invitation.content else {}

    ## Deprecated, user source as dictionary
    if isinstance(source, str):
        if source == 'all_submissions':
            source = { 'venueid': [submission_venue_id] }
        elif source == 'accepted_submissions':
            source = { 'venueid': [venue_id, submission_venue_id], 'with_decision_accept': True }
        elif source == 'public_submissions':
            source = { 'venueid': [submission_venue_id], 'readers': ['everyone'] }
        elif source == 'flagged_for_ethics_review':
            source = { 'venueid': [submission_venue_id], 'content': { 'flagged_for_ethics_review': True } }

    ## Deprecated, use source instead
    reply_to = invitation.content.get('reply_to', {}).get('value', 'forum') if invitation.content else False
    if isinstance(reply_to, str):
        if reply_to == 'reviews':
            source['reply_to'] = review_name
        elif reply_to == 'metareviews':
            source['reply_to'] = meta_review_name
        elif reply_to == 'rebuttals':
            source['reply_to'] = rebuttal_name
        elif not (reply_to == 'forum' or reply_to == 'withForum'):
            source['reply_to'] = reply_to
    ##

    ## Depreated, use source instead
    source_submissions_query = invitation.content.get('source_submissions_query', {}).get('value', {}) if invitation.content else {}
    for key, value in source_submissions_query.items():
        if 'content' not in source:
            source['content'] = {}
        source['content'][key] = value
    ##

    ## venueid may be stored as a string in older invitations, normalize it to a list
    ## so membership checks don't fall back to substring matching
    if isinstance(source.get('venueid'), str):
        source['venueid'] = [source['venueid']]

    return source

def should_match_invitation_source(client, invitation, submission, note=None, domain=None, compute_note_readers=False, check_edit=True):
    """
    Checks if the invitation source matches the submission and note.

    By default it also checks that the edit of the invitation creates an invitation per submission or per reply, from
    the content its edit declares. Pass check_edit=False for an invitation whose edit has content but posts edits of
    existing notes instead, such as the ethics releases of reviews and meta reviews, whose edit has the noteNumber content.
    """

    if domain is None:
        domain = client.get_group(submission.domain)

    source = get_invitation_source(invitation, domain)

    if not source:
        return False

    if submission.content['venueid']['value'] not in source.get('venueid', []):
        return False

    if 'reply_to' in source and not note:
        return False
    
    if 'reply_to' in source and note and not note.invitations[0].endswith(f'/-/{source.get("reply_to")}'):
        return False
    
    if 'reply_to' not in source and note:
        return False

    if 'readers' in source and not set(source['readers']).issubset(set(submission.readers)):
        return False

    if 'content' in source:
        for key, value in source.get('content', {}).items():
            if value != submission.content.get(key, {}).get('value'):
                return False

    if 'with_decision_accept' in source or 'decision_options' in source:
        decision_invitation_id = f'{domain.id}/{domain.content["submission_name"]["value"]}{submission.number}/-/{domain.content.get("decision_name", {}).get("value", "Decision")}'
        replies = submission.details.get('replies', submission.details.get('directReplies'))
        if replies is None:
            decision_notes = client.get_notes(forum=submission.id, invitation=decision_invitation_id)
        else:
            decision_notes = [openreview.api.Note.from_json(note) for note in replies if note['invitations'][0] == decision_invitation_id]

        if not decision_notes:
            return False

        decision_value = decision_notes[0].content[domain.content.get('decision_field_name', {}).get('value', 'decision')]['value']

        if 'decision_options' in source:
            decision_options = source.get('decision_options')
            if decision_value not in decision_options:
                return False
        elif 'with_decision_accept' in source:
            with_decision_accept = source.get('with_decision_accept')
            print('checking decision accept for submission', submission.id, 'with_decision_accept', with_decision_accept)
            accept_options = domain.content.get('accept_decision_options', {}).get('value')
            if is_accept_decision(decision_value, accept_options) != with_decision_accept:
                return False

    if check_edit and invitation.edit:
        content_keys = invitation.edit.get('content', {}).keys()

        if 'withdrawalId' in content_keys:
            return False

        if 'deskRejectionId' in content_keys:
            return False

        if 'noteReaders' in content_keys and not compute_note_readers:
            return False

        if content_keys and 'noteId' not in content_keys:
            return False

        if content_keys and 'noteNumber' not in content_keys:
            return False

        if note and 'replyto' not in content_keys:
            return False

    return True

def add_ethics_committee_to_paper_invitation(client, participation_invitation, paper_invitation, number, domain):
    """
    Lets the ethics committee of a submission flagged for ethics review participate in a reply invitation of the
    submission, such as its official comment invitation, with an edit of the ethics participation step of the reply
    invitations.

    The edit adds the ethics chairs and the ethics reviewers of the submission to the readers and invitees of
    the paper invitation, and to the options of its signatures and of the readers of its notes. Those options are
    param items, which an edit replaces as a whole, so the edit sends the options the paper invitation already has
    with the ethics committee added to them.

    :param client: Client used to post the edit
    :type client: openreview.api.OpenReviewClient
    :param participation_invitation: Ethics participation step of the reply invitations, e.g. Official_Comment_Ethics_Participation
    :type participation_invitation: openreview.api.Invitation
    :param paper_invitation: Reply invitation of the flagged submission, e.g. Submission1/-/Official_Comment
    :type paper_invitation: openreview.api.Invitation
    :param number: Number of the flagged submission
    :type number: int
    :param domain: Venue group
    :type domain: openreview.api.Group
    :return: The posted edit
    :rtype: dict
    """
    venue_id = domain.id
    paper_group_prefix = f'{venue_id}/{domain.get_content_value("submission_name")}{number}'
    ethics_chairs_id = domain.get_content_value('ethics_chairs_id')
    ethics_reviewers_id = f'{paper_group_prefix}/{domain.get_content_value("ethics_reviewers_name")}'
    anon_ethics_reviewers_prefix = f'{paper_group_prefix}/{domain.get_content_value("anon_ethics_reviewer_name")}.*'

    def add_items(items, new_items):
        return items + [item for item in new_items if item not in items]

    # the ethics reviewers sign with their anonymous ids, the ethics chairs with the ethics chairs group
    signature_items = add_items(paper_invitation.edit['signatures']['param']['items'], [
        { 'prefix': anon_ethics_reviewers_prefix, 'optional': True },
        { 'value': ethics_chairs_id, 'optional': True }
    ])
    reader_items = add_items(paper_invitation.edit['note']['readers']['param']['items'], [
        { 'value': ethics_chairs_id, 'optional': True },
        { 'value': ethics_reviewers_id, 'optional': True }
    ])

    return client.post_invitation_edit(
        invitations=participation_invitation.id,
        signatures=[venue_id],
        content={
            'noteNumber': { 'value': number },
            'signatureItems': { 'value': signature_items },
            'readerItems': { 'value': reader_items }
        },
        invitation=openreview.api.Invitation()
    )

def is_forum_invitation(invitation):
    """
    Checks if the invitation creates one invitation per submission forum.

    Its edit must declare the ``noteId`` and ``noteNumber`` content fields that
    ``create_forum_invitations`` passes in, and must not declare ``replyto``, which
    belongs to the invitations created by ``create_replyto_invitations``.
    """

    content_keys = invitation.edit.get('content', {}).keys() if invitation.edit else []

    if 'noteId' not in content_keys:
        return False

    if 'noteNumber' not in content_keys:
        return False

    if 'replyto' in content_keys:
        return False

    return True


def create_replyto_invitations(client, submission, note):

    venue_invitations = [i for i in client.get_all_invitations(prefix=note.domain + '/-/', type='invitation', domain=note.domain) if i.is_active()]

    for invitation in venue_invitations:
        print('processing invitation: ', invitation.id)

        if should_match_invitation_source(client, invitation, submission, note):
            print('create invitation: ', invitation.id)
            content  = {
                'noteId': { 'value': note.forum },
                'noteNumber': { 'value': submission.number },
                'replyto': { 'value': note.id }
            }
            content_keys = invitation.edit.get('content', {}).keys()
            if 'replytoSignatures' in content_keys:
                content['replytoSignatures'] = { 'value': note.signatures[0] }
            if 'replyNumber' in content_keys:
                content['replyNumber'] = { 'value': note.number }
            if 'invitationPrefix' in content_keys:
                content['invitationPrefix'] = { 'value': note.invitations[0].replace('/-/', '/') + str(note.number) }
            if 'replytoReplytoSignatures' in content_keys:
                content['replytoReplytoSignatures'] = { 'value': client.get_note(note.replyto).signatures[0] }                 
            client.post_invitation_edit(invitations=invitation.id,
                content=content,
                invitation=openreview.api.Invitation()
            )
        else:
            print('skipping invitation: ', invitation.id, ' - does not match source')             

def create_forum_invitations(client, submission):

    domain = client.get_group(submission.domain)
    venue_id = domain.id
    submission_name = domain.get_content_value('submission_name')
    meta_review_name = domain.get_content_value('meta_review_name')
    ethics_chairs_id = domain.get_content_value('ethics_chairs_id')
    ethics_reviewers_name = domain.get_content_value('ethics_reviewers_name')
    release_to_ethics_chairs = domain.get_content_value('release_submissions_to_ethics_chairs')

    ## Only invitations that declare the noteId/noteNumber content fields can create a per forum
    ## invitation, the rest of the invitations do not accept the content posted below.
    invitation_invitations = [i for i in client.get_all_invitations(prefix=submission.domain + '/-/', type='invitation', domain=submission.domain) if i.is_active() and i.date_processes and is_forum_invitation(i)]

    for invitation in invitation_invitations:
        print('processing invitation: ', invitation.id)

        if should_match_invitation_source(client, invitation, submission, domain=domain, compute_note_readers=True):
            ## The process function runs as the venue user, so skip invitations it can not sign for,
            ## like the ARR revision invitations signed by the super user
            invitation_signatures = invitation.edit.get('invitation', {}).get('signatures') if invitation.edit else None
            if isinstance(invitation_signatures, list) and invitation_signatures != [venue_id]:
                print('skipping invitation: ', invitation.id, ' - venue can not sign the created invitation')
                continue
            print('create invitation: ', invitation.id)
            content = {
                'noteId': { 'value': submission.id },
                'noteNumber': { 'value': submission.number }
            }
            content_keys = invitation.edit.get('content', {}).keys() if invitation.edit else []
            if 'noteReaders' in content_keys:
                paper_readers = invitation.content.get('review_readers',{}).get('value') or invitation.content.get('comment_readers',{}).get('value')
                final_readers = []
                final_readers.extend(paper_readers)
                final_readers = [reader.replace('{number}', str(submission.number)) for reader in final_readers]
                if '{signatures}' in final_readers:
                    final_readers.remove('{signatures}')
                if submission.content.get('flagged_for_ethics_review', {}).get('value', False):
                    if 'everyone' not in final_readers or invitation.content.get('reader_selection',{}).get('value'):
                        is_meta_review_invitation = meta_review_name and invitation.id == f'{venue_id}/-/{meta_review_name}'
                        if not is_meta_review_invitation:
                            final_readers.append(f'{venue_id}/{submission_name}{submission.number}/{ethics_reviewers_name}')
                        if release_to_ethics_chairs:
                            final_readers.append(ethics_chairs_id)
                content['noteReaders'] = { 'value': final_readers }
            client.post_invitation_edit(invitations=invitation.id,
                content=content,
                invitation=openreview.api.Invitation()
            )
        else:
            print('skipping invitation: ', invitation.id, ' - does not match source')
            if is_forum_invitation(invitation):
                forum_invitations = client.get_invitations(replyForum=submission.id, invitation=invitation.id)
                for forum_invitation in forum_invitations:
                    print('delete invitation: ', forum_invitation.id)
                    client.post_invitation_edit(
                        invitations=f'{submission.domain}/-/Edit',
                        signatures=[submission.domain],
                        invitation=openreview.api.Invitation(id=forum_invitation.id,
                            ddate=openreview.tools.datetime_millis(datetime.datetime.now())
                        )
                    )

def create_committee_member_invitations(client, submission, committee_id, anon_group_id):
    """
    Creates the invitations of a member of a submission committee, given its anonymous group, e.g. the AI chat of a
    reviewer of the submission, from the super invitations of the committee that take the ``anonGroupId``,
    ``noteId`` and ``noteNumber`` params.
    It is to a new committee member what :func:`create_forum_invitations` is to a new submission: the assignment
    process calls it for the member it assigns once the super invitations are active. The members assigned before
    get their invitations from the date process of each super invitation.

    The edit of each invitation gets ``noteId``, ``noteNumber`` and ``anonGroupId``, and each one of its other params,
    all of them required, gets the value of the content field of the super invitation with the same name, e.g. the
    model of the chats. A super invitation without the value of one of its params is skipped. A member assigned
    again to the same submission keeps their anonymous group, so their invitations exist already. The ones that are
    not deleted are not posted again, so they keep what was changed in them, e.g. the model of a chat. The ones
    deleted by :func:`delete_committee_member_invitations` are created again through their super invitation, whose
    edits must be replacements, so they get what changed in it since they were deleted, e.g. the expiration date. Each of their params gets the value of their own content field with the same
    name, if they have one, so they keep what was changed in them too.

    :param client: Client of the venue, that signs the edits
    :type client: openreview.api.OpenReviewClient
    :param submission: Submission of the committee
    :type submission: openreview.api.Note
    :param committee_id: Committee whose super invitations are used, the ones with the prefix ``<committee_id>/-/``,
        e.g. ``<venue_id>/Reviewers`` for the members of ``<venue_id>/Submission1/Reviewers``
    :type committee_id: str
    :param anon_group_id: Anonymous group of the member, e.g. ``<venue_id>/Submission1/Reviewer_abcd``
    :type anon_group_id: str
    """

    venue_id = submission.domain

    def get_param(field):
        value = field.get('value') if isinstance(field, dict) else None
        return value.get('param') if isinstance(value, dict) else None

    def has_member_params(invitation):
        params = (invitation.edit or {}).get('content', {})
        return all(get_param(params.get(name)) for name in ['anonGroupId', 'noteId', 'noteNumber'])

    ## The process functions run as the venue, so only the invitations it can sign for are created
    def venue_can_sign(invitation):
        invitation_signatures = (invitation.edit or {}).get('invitation', {}).get('signatures')
        return not isinstance(invitation_signatures, list) or invitation_signatures == [venue_id]

    invitations = [
        invitation for invitation in client.get_all_invitations(prefix=f'{committee_id}/-/', type='invitation', domain=venue_id)
        if invitation.is_active() and invitation.date_processes and has_member_params(invitation) and venue_can_sign(invitation)
    ]
    if not invitations:
        return

    ## The invitations of the member, the expired and the deleted ones included, by super invitation
    existing_invitations = {
        invitation.invitations[0]: invitation
        for invitation in client.get_all_invitations(prefix=f'{anon_group_id}/-/', expired=True, trash=True, domain=venue_id)
        if invitation.invitations
    }

    for invitation in invitations:
        existing_invitation = existing_invitations.get(invitation.id)
        if existing_invitation and not existing_invitation.ddate:
            continue

        content = {
            'noteId': { 'value': submission.id },
            'noteNumber': { 'value': submission.number },
            'anonGroupId': { 'value': anon_group_id }
        }
        ## The other params, all of them required, take the value of the content field with the same name of the
        ## deleted invitation, if it has one, or else of the super invitation
        missing_params = []
        for name in invitation.edit.get('content', {}):
            if name in content:
                continue
            value = existing_invitation.get_content_value(name) if existing_invitation else None
            if value is None:
                value = invitation.get_content_value(name)
            if value is None:
                missing_params.append(name)
            content[name] = { 'value': value }
        if missing_params:
            print('skipping invitation: ', invitation.id, ' - no value for the params ', missing_params)
            continue

        print('create invitation: ', invitation.id, anon_group_id)
        client.post_invitation_edit(
            invitations=invitation.id,
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            content=content
        )

def delete_committee_member_invitations(client, venue_id, committee_id, anon_group_id):
    """
    Deletes the invitations of a member removed from a submission committee that were created from the super
    invitations of the committee, e.g. their AI chat, so they can not be used any more. Nothing else changes in them,
    e.g. their expiration date. :func:`create_committee_member_invitations` creates them again when the member is
    assigned again. The member keeps their anonymous group, so they still read what they posted.

    :param client: Client of the venue, that signs the edits
    :type client: openreview.api.OpenReviewClient
    :param venue_id: Id of the venue
    :type venue_id: str
    :param committee_id: Id of the committee, e.g. ``<venue_id>/Reviewers``
    :type committee_id: str
    :param anon_group_id: Anonymous group of the member, e.g. ``<venue_id>/Submission1/Reviewer_abcd``
    :type anon_group_id: str
    """

    ## The invitations that are not deleted yet, the expired ones included
    invitations = [
        invitation for invitation in client.get_all_invitations(prefix=f'{anon_group_id}/-/', expired=True, domain=venue_id)
        if invitation.invitations and invitation.invitations[0].startswith(f'{committee_id}/-/')
    ]
    if not invitations:
        return

    meta_invitation_id = client.get_group(venue_id).get_content_value('meta_invitation_id', f'{venue_id}/-/Edit')
    for invitation in invitations:
        print('delete invitation: ', invitation.id)
        client.post_invitation_edit(
            invitations=meta_invitation_id,
            readers=[venue_id],
            writers=[venue_id],
            signatures=[venue_id],
            invitation=openreview.api.Invitation(id=invitation.id, ddate=datetime_millis(datetime.datetime.now()))
        )

def singularize(word):
    if word.endswith('ies'):
        return word[:-3] + 'y'
    elif word.endswith('es'):
        return word[:-2]
    elif word.endswith('s'):
        return word[:-1]
    return word

def get_all_attachments(client, venueid, field_name, output_dir=None):
    """
    Downloads the attachments of all the notes with the given ``venueid`` and extracts them into a directory.

    The files are requested sequentially in batches of 50 ids, the max number of ids supported by the API,
    and each batch is returned as a zip file that gets extracted into ``output_dir``.
    Notes that don't have a file in ``field_name`` are skipped.

    :param client: Client used to get the submissions and the attachments
    :type client: openreview.api.OpenReviewClient
    :param venueid: Value of the ``venueid`` content field, like ``auai.org/UAI/2026/Conference``
    :type venueid: str
    :param field_name: Name of the content field that contains the attachment, like ``pdf`` or ``latex_source_zip``
    :type field_name: str
    :param output_dir: Directory where the files are extracted, it gets created if it doesn't exist.
        Defaults to a directory named after ``field_name``
    :type output_dir: str, optional

    :return: Paths of the downloaded files
    :rtype: list[str]

    Example:

    >>> files = openreview.tools.get_all_attachments(client, venueid='auai.org/UAI/2026/Conference', field_name='latex_source_zip')

    """
    output_dir = output_dir or field_name

    submissions = client.get_all_notes(content={ 'venueid': venueid }, sort='number:asc')
    notes = [s for s in submissions if s.content.get(field_name, {}).get('value')]

    print(f'{len(notes)} submissions out of {len(submissions)} have a file in {field_name}')

    if not notes:
        return []

    os.makedirs(output_dir, exist_ok=True)

    ## The API returns the file itself instead of a zip file when only one id is requested
    if len(notes) == 1:
        note = notes[0]
        extension = note.content[field_name]['value'].split('.')[-1]
        file_path = os.path.join(output_dir, f'{note.number}_{field_name}.{extension}')
        with open(file_path, 'wb') as f:
            f.write(client.get_attachment(id=note.id, field_name=field_name))
        return [file_path]

    batch_size = 50
    batches = [notes[i:i + batch_size] for i in range(0, len(notes), batch_size)]

    ## Avoid leaving a single note in the last batch, it would not return a zip file either
    if len(batches[-1]) == 1:
        batches[-1].insert(0, batches[-2].pop())

    file_paths = []
    for batch in tqdm(batches, desc='Downloading attachments'):
        archive_content = client.get_attachment(ids=[note.id for note in batch], field_name=field_name)
        with zipfile.ZipFile(io.BytesIO(archive_content)) as archive:
            for member in archive.infolist():
                file_path = os.path.join(output_dir, member.filename)
                with archive.open(member) as source, open(file_path, 'wb') as target:
                    shutil.copyfileobj(source, target)

                file_paths.append(file_path)

    return file_paths

def percentile(data, percent):
    """Return the percentile value from *data* using linear interpolation,
    matching the behaviour of numpy.percentile with the default 'linear' method.

    *percent* may be an int or float in [0, 100].
    *data* must be a non-empty sequence of numbers.
    """
    if not data:
        raise ValueError("data must be non-empty")
    sorted_data = sorted(data)
    n = len(sorted_data)
    if n == 1:
        return sorted_data[0]
    # NumPy linear interpolation: index = percent/100 * (n - 1)
    idx = percent / 100.0 * (n - 1)
    lo = int(idx)
    hi = lo + 1
    if hi >= n:
        return sorted_data[-1]
    frac = idx - lo
    return sorted_data[lo] + frac * (sorted_data[hi] - sorted_data[lo])