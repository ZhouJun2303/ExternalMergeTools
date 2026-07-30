# -*- coding: utf-8 -*-
import json
import os
import tempfile

from log_util import app_data_dir


def settings_path():
    return os.environ.get("EXTERNAL_MERGE_TOOLS_SETTINGS") or os.path.join(app_data_dir(), "settings.json")


def load_settings():
    try:
        with open(settings_path(), "r", encoding="utf-8-sig") as stream:
            value = json.load(stream)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(value):
    path = settings_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix="settings-", suffix=".tmp", dir=parent or None)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def update_settings(**changes):
    value = load_settings()
    value.update(changes)
    save_settings(value)
    return value


def selected_unity_path():
    return load_settings().get("selected_unity_path") or ""
