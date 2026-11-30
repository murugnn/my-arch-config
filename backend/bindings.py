"""Normalize read-only Hyprland runtime binding data."""
import re

MODIFIERS = ("SHIFT", "CAPS", "CTRL", "ALT", "MOD2", "MOD3", "SUPER", "MOD5")
FLAGS = ("locked", "mouse", "release", "repeat", "longPress", "non_consuming",
         "auto_consuming", "allow_input_capture", "catch_all")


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
    }


def normalized_baseline(rows):
    return sorted((normalize_live(row) for row in rows), key=lambda row: (
        row["submap"], row["mask"], row["key"], row["description"], row["dispatcher"],
        row["argument"], tuple(row["flags"]),
    ))
