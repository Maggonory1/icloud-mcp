from .config import InputError
import base64
import io
import threading
from pathlib import PurePosixPath

from pyicloud import PyiCloudService

from .dav import timestamp
from .mail import bounded

MAX_FILE = 1_000_000


def parts(path):
    if "\\" in path or "\x00" in path or any(x == ".." for x in path.split("/")):
        raise InputError("Use an iCloud-relative path without '..' or backslashes.")
    return [p for p in PurePosixPath(path).parts if p not in ("/", ".")]


def reminder_json(reminder):
    return {"id": reminder.id, "list_id": reminder.list_id, "title": reminder.title,
            "notes": reminder.desc, "completed": reminder.completed,
            "due": reminder.due_date.isoformat() if reminder.due_date else None,
            "priority": reminder.priority}


class Web:
    def __init__(self, settings):
        self.s = settings
        self.lock = threading.RLock()
        self.api = None

    def connect(self):
        if not self.s.username:
            raise InputError("Configure ICLOUD_USERNAME on the server.")
        if self.api is None:
            api = PyiCloudService(self.s.username, cookie_directory=self.s.state, authenticate=False,
                                 refresh_interval=None)
            if not api.session.data.get("session_token"):
                raise InputError("Drive/Reminders need login: stop the service, run the login command, then restart.")
            try:
                # With authenticate=False and no password, expired sessions cannot trigger a password login.
                api.authenticate()
                if api.requires_2fa or not api.is_trusted_session:
                    raise InputError("Trusted iCloud session required; run login again.")
            except Exception:
                api.session.close()
                raise InputError("iCloud web session could not be resumed. Run login again or retry after an Apple outage.") from None
            self.api = api
        return self.api

    def node(self, path):
        node = self.connect().drive
        for part in parts(path):
            node = node[part]
        return node

    def drive_list(self, path: str = "/", limit: int = 50, offset: int = 0):
        bounded(limit, offset)
        with self.lock:
            names = sorted(self.node(path).dir())
            return {"names": names[offset:offset + limit], "total": len(names),
                    "next_offset": offset + limit if offset + limit < len(names) else None}

    def drive_read(self, path: str):
        with self.lock:
            node = self.node(path)
            if node.type not in ("file", "document"):
                raise InputError("Path is not a file.")
            if node.size and node.size > MAX_FILE:
                raise InputError("File exceeds the 1 MB MCP read limit.")
            content = bytearray()
            with node.open(stream=True) as response:
                response.raise_for_status()
                for block in response.iter_content(65536):
                    content.extend(block)
                    if len(content) > MAX_FILE:
                        raise InputError("File exceeds the 1 MB MCP read limit.")
            return {"name": node.name, "size": len(content),
                    "content_base64": base64.b64encode(content).decode()}

    def drive_write(self, path: str, content_base64: str):
        self.s.require_write()
        path_parts = parts(path)
        if not path_parts:
            raise InputError("A filename is required.")
        if len(content_base64) > 1_333_336:
            raise InputError("File exceeds the 1 MB upload limit.")
        data = base64.b64decode(content_base64, validate=True)
        if len(data) > MAX_FILE:
            raise InputError("File exceeds the 1 MB upload limit.")
        with self.lock:
            folder = self.node("/".join(path_parts[:-1]))
            if path_parts[-1] in folder.dir():
                raise InputError("A file with that name exists. Upload under a new name.")
            stream = io.BytesIO(data)
            stream.name = path_parts[-1]
            folder.upload(stream)
            return {"created": True, "path": path}

    def drive_mkdir(self, path: str):
        self.s.require_write()
        path_parts = parts(path)
        if not path_parts:
            raise InputError("A folder name is required.")
        with self.lock:
            folder = self.node("/".join(path_parts[:-1]))
            if path_parts[-1] in folder.dir():
                raise InputError("That name already exists.")
            folder.mkdir(path_parts[-1])
            return {"created": True, "path": path}

    def drive_delete(self, path: str):
        self.s.require_write()
        if not parts(path):
            raise InputError("The Drive root cannot be deleted.")
        with self.lock:
            self.node(path).delete()
            return {"deleted": True, "path": path}

    def reminder_lists(self):
        with self.lock:
            return [{"id": item.id, "title": item.title, "scope": item.scope,
                     "zone_name": item.zone_name, "zone_owner": item.zone_owner}
                    for item in self.connect().reminders.lists()]

    def select_list(self, service, list_id):
        matches = [item for item in service.lists() if item.id == list_id]
        if len(matches) != 1:
            raise InputError("List missing or ambiguous across shared zones. Use a uniquely identified list.")
        return matches[0]

    def reminders(self, list_id: str, completed: bool = False, limit: int = 50, offset: int = 0):
        bounded(limit, offset)
        with self.lock:
            service = self.connect().reminders
            target = self.select_list(service, list_id)
            rows = [reminder_json(r) for r in service.reminders(list_id=target) if completed or not r.completed]
            rows.sort(key=lambda row: row["id"])
            return {"reminders": rows[offset:offset + limit], "total": len(rows),
                    "next_offset": offset + limit if offset + limit < len(rows) else None}

    def reminder_create(self, list_id: str, title: str, notes: str = "", due: str | None = None):
        self.s.require_write()
        if not title.strip():
            raise InputError("Title is required.")
        with self.lock:
            service = self.connect().reminders
            result = service.create(list_id=self.select_list(service, list_id), title=title, desc=notes,
                                    due_date=timestamp(due) if due else None)
            return reminder_json(result)

    def reminder_update(self, list_id: str, reminder_id: str, title: str | None = None, notes: str | None = None, completed: bool | None = None, due: str | None = None, clear_due: bool = False):
        self.s.require_write()
        if due and clear_due:
            raise InputError("Supply due or clear_due, not both.")
        if title is not None and not title.strip():
            raise InputError("Title cannot be empty.")
        with self.lock:
            service = self.connect().reminders
            obj = service.get(reminder_id, list_context=self.select_list(service, list_id))
            for key, value in (("title", title), ("desc", notes), ("completed", completed)):
                if value is not None:
                    setattr(obj, key, value)
            if due or clear_due:
                obj.due_date = timestamp(due) if due else None
            service.update(obj)
            return reminder_json(obj)

    def reminder_delete(self, list_id: str, reminder_id: str):
        self.s.require_write()
        with self.lock:
            service = self.connect().reminders
            obj = service.get(reminder_id, list_context=self.select_list(service, list_id))
            service.delete(obj)
            return {"deleted": True}
