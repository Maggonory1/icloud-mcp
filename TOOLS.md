# Reference for all 23 MCP tools

[Home](README.md) · [Connections and permissions](DEPLOYMENT.md) · [Troubleshooting](OPERATIONS.md)

In the tables below, `=` shows a default value and `?` marks an optional parameter. For paginated results, `limit` accepts 1 through 100 and `offset` starts at zero. Pass the returned `next_offset` as the next request’s `offset`. A value of `null` means you have reached the last page.

Use the read tools to locate the exact item first. Copy IDs from the results and keep them with the correct account, folder, or list. Tools marked **Write** are available only on the primary connection with `ICLOUD_ENABLE_WRITES=true`. Confirm the name and location of an item before deleting it.

## Mail

| Tool | Parameters | Result |
|---|---|---|
| `mail_folders` | None | Folders in IMAP LIST format |
| `mail_search` | `mailbox="INBOX"`, `subject=""`, `sender=""`, `unseen=false`, `limit=20`, `offset=0` | Message headers and UIDs, highest UID first |
| `mail_read` | `uid`, `mailbox="INBOX"` | Message body, content type, and attachment names |

To find the five most recent unread messages, call `mail_search` with these arguments.

```json
{"mailbox":"INBOX","unseen":true,"limit":5}
```

Choose a `uid` from the returned `messages` and call `mail_read` in the same folder. For example, if the UID is `123`, send `{"uid":"123","mailbox":"INBOX"}`.

- The `sender` and `subject` filters accept ASCII only. For other characters, page through the headers and filter them in the client.
- The server opens the IMAP folder in read-only mode and uses `BODY.PEEK` to preserve unread status.
- The full message must fit within 2,000,000 bytes. The response includes up to 100,000 body characters. Check `body_truncated` to see whether any text was omitted. HTML is returned as text. Attachment contents are unavailable.

## Calendar

| Tool | Parameters | Action |
|---|---|---|
| `calendar_list` | None | List calendar names and `calendar_id` values |
| `calendar_events` | `calendar_id`, `start`, `end`, `limit=50`, `offset=0` | Return events in the requested range as iCalendar data |
| `calendar_create` | `calendar_id`, `title`, `start`, `end`, `description=""` | **Write** · Create an event |
| `calendar_update` | `calendar_id`, `uid`, `title?`, `start?`, `end?`, `description?` | **Write** · Update the specified fields |
| `calendar_delete` | `calendar_id`, `uid` | **Write** · Delete an event |

Select a calendar from `calendar_list`. To request one day in Tashkent, replace the placeholder with the returned ID and call `calendar_events`.

```json
{
  "calendar_id":"<calendar_id from calendar_list>",
  "start":"2027-01-15T00:00:00+05:00",
  "end":"2027-01-16T00:00:00+05:00"
}
```

Use ISO 8601 timestamps with `Z` for UTC or an explicit time zone offset. The end must be later than the start. Keep each search within 366 days. For edits and deletions, take the `UID` from the event’s `ical` data. **Editing or deleting a recurring event affects the entire series.**

## Contacts

| Tool | Parameters | Action |
|---|---|---|
| `contacts_addressbooks` | None | List address books and `addressbook_id` values |
| `contacts_list` | `addressbook_id`, `query=""`, `limit=50`, `offset=0` | Search vCard text for a case-insensitive substring |
| `contacts_get` | `addressbook_id`, `contact_id` | Read a single vCard and its current `etag` |
| `contacts_put` | `addressbook_id`, `vcard`, `contact_id=""`, `etag=""` | **Write** · Create a contact or replace its entire vCard |
| `contacts_delete` | `addressbook_id`, `contact_id`, `etag` | **Write** · Delete one contact |

To create a contact, call `contacts_put` without `contact_id` or `etag`.

```json
{
  "addressbook_id":"<addressbook_id from contacts_addressbooks>",
  "vcard":"BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Test Contact\r\nEMAIL:test@example.com\r\nEND:VCARD\r\n"
}
```

Before an update, call `contacts_get`. Preserve the UID and any fields you want to keep. Submit the complete edited card with its `contact_id` and current `etag`. If the contact has changed, read it again before retrying. The `FN` field is required. A submitted vCard may contain up to 100,000 bytes. CardDAV responses are limited to 5 MB. Filtering and pagination happen after the server receives the CardDAV response.

## Drive

| Tool | Parameters | Action |
|---|---|---|
| `drive_list` | `path="/"`, `limit=50`, `offset=0` | List names in sorted order |
| `drive_read` | `path` | Return `name`, `size`, and `content_base64` |
| `drive_upload` | `path`, `content_base64` | **Write** · Upload a new file |
| `drive_mkdir` | `path` | **Write** · Create a folder |
| `drive_delete` | `path` | **Write** · Delete a file or a folder and its contents |

For example, call `drive_mkdir` with `{"path":"/MCP-Test"}`. Then upload a file containing the word “Hello” with `drive_upload`.

```json
{"path":"/MCP-Test/hello.txt","content_base64":"SGVsbG8="}
```

Verify the result with `drive_read` using `{"path":"/MCP-Test/hello.txt"}`. Files are limited to 1,000,000 bytes before Base64 encoding. Uploads cannot overwrite existing names. The parent folder must already exist. Use `/` as the path separator. The server rejects `..` segments and backslashes.

## Reminders

| Tool | Parameters | Action |
|---|---|---|
| `reminders_lists` | None | List IDs for personal and accessible shared lists |
| `reminders_list` | `list_id`, `completed=false`, `limit=50`, `offset=0` | Show open reminders. Set `completed=true` to include completed items too |
| `reminders_create` | `list_id`, `title`, `notes=""`, `due?` | **Write** · Create a reminder |
| `reminders_update` | `list_id`, `reminder_id`, `title?`, `notes?`, `completed?`, `due?`, `clear_due=false` | **Write** · Update a reminder |
| `reminders_delete` | `list_id`, `reminder_id` | **Write** · Delete a reminder |

Use the `id` returned by `reminders_lists` as `list_id`. Here is an example call to `reminders_create`.

```json
{"list_id":"<list ID>","title":"Check the filter","due":"2027-01-15T09:00:00+05:00"}
```

Use the reminder’s `id` from `reminders_list` as `reminder_id`. To mark it complete, pass both IDs and `completed=true` to `reminders_update`. To remove the due date, pass `clear_due=true` and omit `due`. If the same list ID appears in multiple shared zones, the server rejects the ambiguous request.
