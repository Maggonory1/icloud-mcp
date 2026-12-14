"""Input descriptions shared by the tools exposed through MCP discovery."""
from typing import Annotated

from pydantic import Field


COMMON = {
    "mailbox": "Exact IMAP folder name from mail_folders. A UID is valid only within its mailbox.",
    "subject": "ASCII substring to match in the Subject header. Leave empty for any subject.",
    "sender": "ASCII substring to match in the From header. Leave empty for any sender.",
    "unseen": "True restricts results to unread mail. False includes both read and unread mail.",
    "limit": "Number of results per page, from 1 to 100.",
    "offset": "Zero-based starting index. Continue with next_offset until it is null.",
    "uid": "Event UID from the ical field of calendar_events in the selected calendar.",
    "calendar_id": "Exact calendar_id from calendar_list for this account.",
    "start": "Event start as an ISO 8601 timestamp with Z or an explicit UTC offset.",
    "end": "Event end after start, as an ISO 8601 timestamp with Z or a UTC offset.",
    "title": "Nonempty title displayed in iCloud.",
    "description": "Plain-text event details. An empty string clears existing details on update.",
    "addressbook_id": "Exact addressbook_id returned by contacts_addressbooks.",
    "query": "Case-insensitive substring of vCard text. Leave empty to list all contacts.",
    "contact_id": "Exact contact_id from contacts_list in the selected address book.",
    "etag": "Current revision from contacts_get, including any surrounding quotes.",
    "vcard": "One complete VCARD with an FN field, at most 100,000 UTF-8 bytes.",
    "path": "iCloud Drive path from the root using forward slashes. Parent traversal is forbidden.",
    "content_base64": "Standard Base64 file data without a data URL prefix. Maximum 1 MB decoded.",
    "list_id": "Unique id from reminders_lists. Check scope and owner for shared lists.",
    "reminder_id": "Task id from reminders_list for this list_id.",
    "notes": "Plain-text task details. Supply an empty string to remove the notes on update.",
    "due": "Deadline as an ISO 8601 timestamp with Z or an explicit UTC offset.",
    "clear_due": "True removes the deadline. Omit due when using this option.",
    "completed": "True marks the task complete. False reopens it. Omit to keep the current state.",
    "folder_id": "Destination folder_id from notes_folders.",
    "note_id": "ID of an unlocked note from notes_list.",
    "text": "Plain-text note body of up to 100,000 characters.",
    "album_id": "Album ID from photos_albums. Leave empty for All Photos.",
    "photo_id": "Asset ID from photos_list that is accessible through All Photos.",
    "version": "Exact key in the asset's versions map, with a known size of 1 MB or less.",
    "name": "Nonempty album name of up to 128 characters.",
    "to": "One email address without a display name.",
    "body": "Nonempty plain-text message up to 100,000 characters.",
    "attachments": "Up to five filename and content_base64 pairs totaling at most 1 MB decoded.",
}

SPECIFIC = {
    "mail_read": {"uid": "Positive numeric UID string from mail_search in the same mailbox."},
    "mail_prepare_send": {"subject": "Nonempty email subject up to 250 characters on one line."},
    "calendar_events": {
        "start": "Range start in ISO 8601 with Z or an explicit UTC offset.",
        "end": "Range end after start and within 366 days, in ISO 8601 with Z or a UTC offset.",
    },
    "contacts_put": {
        "contact_id": "Omit for creation. For replacement use the contact_id from contacts_get.",
        "etag": "Required for replacement. Copy the latest etag from contacts_get verbatim.",
    },
    "drive_list": {"path": "Folder path from the Drive root, e.g. /Documents. Use / for the root."},
    "drive_upload": {"path": "New file path including the filename, e.g. /Documents/report.pdf."},
    "drive_mkdir": {"path": "New folder path under an existing parent, e.g. /Documents/Archive."},
    "reminders_list": {"completed": "True includes finished tasks alongside open tasks."},
    "notes_create": {"title": "Nonempty note title up to 256 characters."},
    "notes_list": {"folder_id": "ID from notes_folders. Leave empty for recent notes across folders."},
}


def document_inputs(signature, tool):
    """Preserve callable types and defaults while supplying JSON Schema descriptions."""
    params = []
    for key, param in signature.parameters.items():
        description = SPECIFIC.get(tool, {}).get(key) or COMMON[key]
        if key == "offset" and tool in ("notes_list", "photos_list"):
            description += " Maximum 5,000."
        params.append(param.replace(annotation=Annotated[param.annotation, Field(description=description)]))
    return signature.replace(parameters=params)
