"""Journal narrowly scoped file changes before deployment, including symlinks."""
import base64
import os
import stat
import uuid
from pathlib import Path

from .common import atomic_write, read_json, sync_dir, write_json


def snapshot(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISLNK(info.st_mode):
        return {"link": os.readlink(path), "owner": [info.st_uid, info.st_gid]}
    if not stat.S_ISREG(info.st_mode):
        raise RuntimeError(f"Expected a file or symlink at {path}")
    return image(path.read_bytes(), stat.S_IMODE(info.st_mode), [info.st_uid, info.st_gid])


def image(content, mode=0o600, owner=None):
    return {
        "data": base64.b64encode(content).decode("ascii"), "mode": mode,
        "owner": owner if owner is not None else [os.geteuid(), os.getegid()],
    }


def restore(path, value):
    if value is None:
        path.unlink(missing_ok=True)
        sync_dir(path.parent)
    elif "link" in value:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}")
        try:
            temp.symlink_to(value["link"])
            uid, gid = value["owner"]
            if (uid, gid) != (os.geteuid(), os.getegid()):
                os.chown(temp, uid, gid, follow_symlinks=False)
            os.replace(temp, path)
            sync_dir(path.parent)
        finally:
            temp.unlink(missing_ok=True)
    else:
        atomic_write(path, base64.b64decode(value["data"]), value["mode"], tuple(value["owner"]))


def entries(changes):
    return [
        {"path": str(path), "before": snapshot(path), "after": after}
        for path, after in changes.items()
    ]


def rollback(journal):
    records = read_json(journal)
    if records is None:
        return False
    conflicts = []
    for record in reversed(records):
        path = Path(record["path"])
        current = snapshot(path)
        if current == record["before"]:
            continue
        if current != record["after"]:
            conflicts.append(str(path))
            continue
        restore(path, record["before"])
    if conflicts:
        raise RuntimeError(f"Files changed during the transaction. Backups remain in {journal}: " + ", ".join(conflicts))
    journal.unlink()
    sync_dir(journal.parent)
    return True


def transact(journal, changes, validate=lambda: None, prepare=lambda: None, records=None, final=None):
    if journal.exists():
        raise RuntimeError(f"Recover the interrupted transaction first: {journal}")
    records = records if records is not None else entries(changes)
    write_json(journal, [*records, final] if final else records)
    try:
        prepare()
        for record in records:
            path = Path(record["path"])
            if snapshot(path) != record["before"]:
                raise RuntimeError(f"File changed after staging: {path}")
            if record["before"] != record["after"]:
                restore(path, record["after"])
        validate()
        if final:
            path = Path(final["path"])
            if snapshot(path) != final["before"]:
                raise RuntimeError(f"Installation state changed after staging: {path}")
            restore(path, final["after"])
    except BaseException:
        rollback(journal)
        raise
    journal.unlink()
    sync_dir(journal.parent)
