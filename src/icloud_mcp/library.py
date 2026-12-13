"""Optional Notes and Photos tools, serialized by the existing web-session lock."""
from base64 import b64encode
from itertools import islice

from .config import InputError
from .mail import bounded


def page(items, limit, offset, render):
    bounded(limit, offset)
    if offset > 5000:
        raise InputError("Choose a narrower album or folder. Maximum offset is 5000.")
    rows = list(islice(items, offset, offset + limit + 1))
    return {"items": [render(x) for x in rows[:limit]],
            "next_offset": offset + limit if len(rows) > limit else None}


def summary(note):
    return {"note_id": note.id, "title": None if note.is_locked else note.title,
            "folder_id": note.folder_id, "locked": note.is_locked,
            "modified": note.modified_at.isoformat() if note.modified_at else None}


def asset(photo):
    return {"photo_id": photo.id, "filename": photo.filename, "type": photo.item_type,
            "date": photo.asset_date.isoformat(), "dimensions": photo.dimensions,
            "versions": {k: v.size for k, v in photo.resources.items() if v.url}}


class Library:
    def __init__(self, web):
        self.web = web

    def folders(self):
        with self.web.lock:
            return [{"folder_id": f.id, "name": f.name, "count": f.count}
                    for f in self.web.connect().notes.folders()]

    def notes(self, folder_id: str = "", limit: int = 20, offset: int = 0):
        bounded(limit, offset)
        with self.web.lock:
            service = self.web.connect().notes
            rows = (service.in_folder(folder_id, limit=offset + limit + 1) if folder_id
                    else service.recents(limit=offset + limit + 1))
            return page(rows, limit, offset, summary)

    def read_note(self, note_id: str):
        with self.web.lock:
            item = self.web.connect().notes.get(note_id)
            if item.is_locked or item.is_deleted:
                raise InputError("Only unlocked, active notes are available.")
            text = item.text or ""
            return {**summary(item), "text": text[:100_000], "truncated": len(text) > 100_000}

    def create_note(self, folder_id: str, title: str, text: str = ""):
        self.web.s.require_write()
        if not folder_id.strip() or not title.strip() or len(title) > 256 or len(text) > 100_000:
            raise InputError("Choose a folder, title (1-256 characters) and up to 100000 text characters.")
        with self.web.lock:
            item = self.web.connect().notes.create_note(title, text, folder_id=folder_id)
            return {"note_id": item.id}

    def albums(self):
        with self.web.lock:
            return [{"album_id": a.id, "name": a.name} for a in self.web.connect().photos.albums]

    def photos(self, album_id: str = "", limit: int = 20, offset: int = 0):
        with self.web.lock:
            service = self.web.connect().photos
            album = service.all if not album_id else next(
                (a for a in service.albums if a.id == album_id), None)
            if album is None:
                raise InputError("Unknown album. Use photos_albums.")
            return page(iter(album), limit, offset, asset)

    def read_photo(self, photo_id: str, version: str = "original"):
        with self.web.lock:
            photo = self.web.connect().photos.all.get(photo_id)
            if photo is None or photo.id != photo_id:
                raise InputError("Photo not found in All Photos.")
            resource = photo.resources.get(version)
            if not resource or not resource.url or not resource.size or not 0 < resource.size <= 1_000_000:
                raise InputError("Choose a version with a known size of 1 MB or less from photos_list.")
            data = photo.download(version)
            if not data or len(data) > 1_000_000:
                raise InputError("Photo unavailable or over 1 MB.")
            return {"filename": resource.filename, "version": version, "size": len(data),
                    "content_base64": b64encode(data).decode("ascii")}

    def create_album(self, name: str):
        self.web.s.require_write()
        if not name.strip() or len(name) > 128:
            raise InputError("Album name must be 1-128 characters.")
        with self.web.lock:
            album = self.web.connect().photos.create_album(name)
            if album is None:
                raise InputError("Could not confirm creation. Check photos_albums before retrying.")
            return {"album_id": album.id, "name": album.name}
