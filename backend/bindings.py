"""Normalize compositor bindings and edit project-owned shortcut definitions."""
import re

MODIFIERS = ("SHIFT", "CAPS", "CTRL", "ALT", "MOD2", "MOD3", "SUPER", "MOD5")
ALIASES = {"CONTROL": "CTRL", "MOD1": "ALT", "MOD4": "SUPER", "WIN": "SUPER"}
FLAGS = ("locked", "mouse", "release", "repeat", "longPress", "non_consuming",
         "auto_consuming", "allow_input_capture", "catch_all")
PROTECTED = {(65, "e"), (64, "return")}
CUSTOM_LABEL = "cerelac-rice · "


def parse(value):
    if not isinstance(value, str):
        raise ValueError("Enter a shortcut such as SUPER + SHIFT + A")
    parts = [piece.strip() for piece in value.split("+")]
    key = parts.pop()
    if not re.fullmatch(r"(?:[A-Za-z0-9_]+|(?:code|mouse):[1-9][0-9]{0,3}|mouse_(?:up|down|left|right))", key):
        raise ValueError("Enter an XKB key name, code:N or mouse:N")
    mods = {ALIASES.get(part.upper(), part.upper()) for part in parts}
    if not mods.issubset(MODIFIERS):
        raise ValueError("Unrecognized modifier")
    mask = sum(1 << i for i, mod in enumerate(MODIFIERS) if mod in mods)
    return mask, key


def show(mask, key):
    return " + ".join([mod for i, mod in enumerate(MODIFIERS) if mask & (1 << i)] + [key])


def normalize_live(row):
    key = row.get("key") or (f"code:{row['keycode']}" if row.get("keycode") else "")
    submap = row.get("submap") or ""
    label = row.get("description") or ""
    dispatcher = row.get("dispatcher", "")
    argument = row.get("arg", "")
    anonymous = re.fullmatch(r"function: 0x[0-9a-fA-F]+", dispatcher) is not None
    if anonymous:
        dispatcher = "Lua callback"
    opaque = anonymous or dispatcher.startswith("HL.") and str(argument).isdigit()
    return {
        "chord": show(row["modmask"], key), "key": key, "mask": row["modmask"],
        "submap": submap, "universal": str(row.get("submap_universal", False)).lower() == "true",
        "description": label, "dispatcher": dispatcher,
        "argument": "" if opaque else argument, "opaque": opaque,
        "flags": [flag for flag in FLAGS if row.get(flag) is True],
        "source": "cerelac-rice override" if label.startswith(CUSTOM_LABEL) else "Hyprland runtime",
        "enabled": True,
    }


def validate(record):
    if not isinstance(record, dict) or set(record) != {"id", "chord", "command", "description", "enabled", "duplicate"}:
        raise ValueError("Invalid shortcut definition")
    mask, key = parse(record["chord"])
    if (mask, key.lower()) in PROTECTED:
        raise ValueError("The settings and terminal shortcuts are reserved for recovery")
    for field, limit in (("id", 40), ("command", 2048), ("description", 100)):
        value = record[field]
        if not isinstance(value, str) or not value.strip() or len(value) > limit or any(ord(c) < 32 for c in value):
            raise ValueError(f"Invalid shortcut {field}")
    if not re.fullmatch("[a-z0-9-]+", record["id"]):
        raise ValueError("Invalid shortcut ID")
    if type(record["enabled"]) is not bool or type(record["duplicate"]) is not bool:
        raise ValueError("Shortcut flags must be Boolean")
    return {**record, "chord": show(mask, key)}


def conflicts(records, runtime):
    taken = {}
    for row in runtime:
        if row["source"] == "cerelac-rice override" or (
                row["submap"] and not row["universal"]) or (
                "release" in row["flags"] or "longPress" in row["flags"]):
            continue
        taken.setdefault((row["mask"], row["key"].lower()), []).append(row["description"] or row["dispatcher"])
    for record in records:
        if not record["enabled"]:
            continue
        mask, key = parse(record["chord"])
        name = (mask, key.lower())
        if name in taken and not record["duplicate"]:
            raise ValueError(f"{record['chord']} is assigned to {', '.join(taken[name])}")
        taken.setdefault(name, []).append(record["description"])


def normalized_baseline(rows):
    return sorted((normalize_live(row) for row in rows), key=lambda row: (
        row["submap"], row["mask"], row["key"], row["description"], row["dispatcher"],
        row["argument"], tuple(row["flags"]),
    ))
