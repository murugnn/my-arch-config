"""Named local checkpoints in addition to the transaction journal."""
import datetime
import re
import uuid
from pathlib import Path

from backend.common import read_json, state_home, write_json
from backend.transaction import snapshot


def make_backup(rows, package_inventory, reason):
    directory = state_home() / "backups"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    identifier = f"{stamp}-{uuid.uuid4().hex[:8]}"
    path = directory / f"{identifier}.json"
    write_json(path, {
        "id": identifier, "reason": reason, "packageInventory": package_inventory,
        "files": {row["path"]: row["before"] for row in rows},
    })
    return path


def read_backup(identifier):
    if not re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{8}", identifier):
        raise ValueError("Invalid backup ID")
    path = state_home() / "backups" / f"{identifier}.json"
    value = read_json(path)
    if not value:
        raise RuntimeError(f"Backup not found: {identifier}")
    return value


def list_backups():
    return [path.stem for path in sorted((state_home() / "backups").glob("*.json"), reverse=True)]


def managed_rows(manifest, installed):
    paths = [Path(path) for path in installed["files"]] + [manifest]
    return [{"path": str(path), "before": snapshot(path)} for path in paths]
