def process(client, edit, invitation):

    journal = openreview.journal.Journal()

    ## On update or delete return
    note = client.get_note(edit.note.id)
    if note.tcdate != note.tmdate:
        return

    submission = client.get_note(note.forum)

    ## Authors and EICs each have their own de-anonymization invitation, so the authors may
    ## already be released by the other one; release_authors does nothing in that case
    journal.release_authors(submission)