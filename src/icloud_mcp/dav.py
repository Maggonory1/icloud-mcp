from .config import InputError
import uuid
from datetime import datetime
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree as ET

import caldav
import requests
import vobject
from icalendar import vDatetime

from .mail import bounded

NS = {"d": "DAV:", "c": "urn:ietf:params:xml:ns:carddav"}


def timestamp(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise InputError("Use an ISO 8601 datetime with a timezone offset.")
    return dt


def apple_url(value: str, base="https://contacts.icloud.com/") -> str:
    url = urljoin(base, value)
    parsed = urlparse(url)
    if (parsed.scheme != "https" or not parsed.hostname or
            not parsed.hostname.endswith(".icloud.com") or parsed.port not in (None, 443) or
            parsed.username or parsed.password or parsed.fragment):
        raise InputError("Invalid Apple DAV URL.")
    return url


class Calendars:
    def __init__(self, settings):
        self.s = settings

    def client(self):
        self.s.require_dav()
        return caldav.DAVClient(url="https://caldav.icloud.com/", username=self.s.username,
                                password=self.s.app_password, timeout=30)

    @staticmethod
    def select(client, calendar_id):
        for calendar in client.principal().calendars():
            if str(calendar.url) == calendar_id:
                return calendar
        raise InputError("Calendar not found; obtain calendar_id from calendar_list.")

    def list(self):
        with self.client() as client:
            return [{"calendar_id": str(c.url), "name": c.name} for c in client.principal().calendars()]

    def events(self, calendar_id: str, start: str, end: str, limit: int = 50, offset: int = 0):
        bounded(limit, offset)
        a, b = timestamp(start), timestamp(end)
        if b <= a or (b - a).days > 366:
            raise InputError("Use an increasing range of at most 366 days.")
        with self.client() as client:
            events = self.select(client, calendar_id).search(start=a, end=b, event=True, expand=True)
            return {"events": [{"ical": e.data} for e in events[offset:offset + limit]],
                    "total": len(events), "next_offset": offset + limit if offset + limit < len(events) else None}

    def create(self, calendar_id: str, title: str, start: str, end: str, description: str = ""):
        self.s.require_write()
        a, b = timestamp(start), timestamp(end)
        if b <= a or not title.strip():
            raise InputError("Title and an increasing time range are required.")
        with self.client() as client:
            obj = self.select(client, calendar_id).add_event(dtstart=a, dtend=b, summary=title,
                                                          description=description, uid=str(uuid.uuid4()))
            return {"ical": obj.data}

    def update(self, calendar_id: str, uid: str, title: str | None = None, start: str | None = None, end: str | None = None, description: str | None = None):
        self.s.require_write()
        with self.client() as client:
            obj = self.select(client, calendar_id).get_event_by_uid(uid)
            component = obj.icalendar_component
            if title is not None and not title.strip():
                raise InputError("Title cannot be empty.")
            for key, value in (("SUMMARY", title), ("DESCRIPTION", description),
                               ("DTSTART", timestamp(start) if start else None),
                               ("DTEND", timestamp(end) if end else None)):
                if value is not None:
                    component[key] = value if key in ("SUMMARY", "DESCRIPTION") else vDatetime(value)
            if start or end:
                if "DTEND" not in component or component.decoded("DTEND") <= component.decoded("DTSTART"):
                    raise InputError("Event end must be after start.")
                component.pop("DURATION", None)
            obj.save()
            return {"ical": obj.data}

    def delete(self, calendar_id: str, uid: str):
        self.s.require_write()
        with self.client() as client:
            self.select(client, calendar_id).get_event_by_uid(uid).delete()
        return {"deleted": True}


class Contacts:
    def __init__(self, settings):
        self.s = settings

    def request(self, method, url, *, body=None, headers=None):
        self.s.require_dav()
        url = apple_url(url)
        for _ in range(5):
            with requests.request(method, url, auth=(self.s.username, self.s.app_password),
                                  data=body, headers=headers or {}, timeout=30, allow_redirects=False,
                                  stream=True) as response:
                if response.status_code in (301, 302, 307, 308):
                    url = apple_url(response.headers["Location"], url)
                    continue
                if response.status_code == 412:
                    raise InputError("Contact changed; read it again and use the latest ETag.")
                response.raise_for_status()
                data = bytearray()
                for block in response.iter_content(65536):
                    data.extend(block)
                    if len(data) > 5_000_000:
                        raise InputError("CardDAV response exceeds 5 MB; use a smaller address book.")
                return bytes(data), response.headers
        raise InputError("Too many CardDAV redirects.")

    def prop(self, url, property_name, depth="0"):
        body = f'<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav"><d:prop>{property_name}</d:prop></d:propfind>'
        raw, _ = self.request("PROPFIND", url, body=body.encode(),
                              headers={"Depth": depth, "Content-Type": "application/xml; charset=utf-8"})
        return ET.fromstring(raw)

    def books(self):
        initial = "https://contacts.icloud.com/"
        tree = self.prop(initial, "<d:current-user-principal/>")
        principal = tree.find(".//d:current-user-principal/d:href", NS)
        if principal is None or not principal.text:
            raise InputError("Apple CardDAV principal not found.")
        principal_url = apple_url(principal.text, initial)
        tree = self.prop(principal_url, "<c:addressbook-home-set/>")
        home = tree.find(".//c:addressbook-home-set/d:href", NS)
        if home is None or not home.text:
            raise InputError("Apple CardDAV address book home not found.")
        home_url = apple_url(home.text, principal_url)
        tree = self.prop(home_url, "<d:resourcetype/><d:displayname/>", "1")
        books = []
        for row in tree.findall("d:response", NS):
            if row.find(".//c:addressbook", NS) is not None:
                books.append({"addressbook_id": apple_url(row.findtext("d:href", namespaces=NS), home_url),
                              "name": row.findtext(".//d:displayname", default="", namespaces=NS)})
        return books

    def book(self, addressbook_id):
        if addressbook_id not in {b["addressbook_id"] for b in self.books()}:
            raise InputError("Unknown addressbook_id; use contacts_addressbooks.")
        return addressbook_id

    def list(self, addressbook_id: str, query: str = "", limit: int = 50, offset: int = 0):
        bounded(limit, offset)
        book = self.book(addressbook_id)
        body = ('<c:addressbook-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:carddav">'
                '<d:prop><d:getetag/><c:address-data/></d:prop><c:filter/></c:addressbook-query>')
        raw, _ = self.request("REPORT", book, body=body.encode(),
                              headers={"Depth": "1", "Content-Type": "application/xml"})
        rows = []
        for row in ET.fromstring(raw).findall("d:response", NS):
            card = row.findtext(".//c:address-data", default="", namespaces=NS)
            if card and query.casefold() in card.casefold():
                rows.append({"contact_id": apple_url(row.findtext("d:href", namespaces=NS), book),
                             "etag": row.findtext(".//d:getetag", default="", namespaces=NS), "vcard": card})
        rows.sort(key=lambda row: row["contact_id"])
        return {"contacts": rows[offset:offset + limit], "total": len(rows),
                "next_offset": offset + limit if offset + limit < len(rows) else None}

    def contact_url(self, book, contact_id):
        book = self.book(book)
        url = apple_url(contact_id)
        if not url.startswith(book.rstrip("/") + "/") or urlparse(url).query or any(x in url.lower() for x in ("..", "%2e", "%2f", "%5c")):
            raise InputError("contact_id must belong to the selected address book.")
        return url

    def get(self, addressbook_id: str, contact_id: str):
        url = self.contact_url(addressbook_id, contact_id)
        raw, headers = self.request("GET", url)
        return {"contact_id": url, "etag": headers.get("ETag", ""), "vcard": raw.decode("utf-8")}

    def put(self, addressbook_id: str, vcard: str, contact_id: str = "", etag: str = ""):
        self.s.require_write()
        if len(vcard.encode()) > 100_000:
            raise InputError("vCard is limited to 100 KB.")
        cards = list(vobject.readComponents(vcard))
        if len(cards) != 1 or cards[0].name != "VCARD" or not hasattr(cards[0], "fn"):
            raise InputError("Supply one valid VCARD containing FN.")
        card = cards[0]
        if not hasattr(card, "uid"):
            card.add("uid").value = str(uuid.uuid4())
        if contact_id:
            if not etag:
                raise InputError("An ETag from contacts_get is required for updates.")
            url = self.contact_url(addressbook_id, contact_id)
            conditional = {"If-Match": etag}
        else:
            url = self.book(addressbook_id).rstrip("/") + "/" + str(uuid.uuid4()) + ".vcf"
            conditional = {"If-None-Match": "*"}
        _, headers = self.request("PUT", url, body=card.serialize().encode(),
                                  headers={"Content-Type": "text/vcard; charset=utf-8", **conditional})
        return {"contact_id": url, "etag": headers.get("ETag", "")}

    def delete(self, addressbook_id: str, contact_id: str, etag: str):
        self.s.require_write()
        if not etag:
            raise InputError("An ETag from contacts_get is required.")
        self.request("DELETE", self.contact_url(addressbook_id, contact_id), headers={"If-Match": etag})
        return {"deleted": True}
