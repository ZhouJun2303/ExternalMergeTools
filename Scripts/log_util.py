# -*- coding: utf-8 -*-
import os
from datetime import datetime


def app_data_dir():
    override = os.environ.get("EXTERNAL_MERGE_TOOLS_DATA_DIR")
    if override:
        return os.path.abspath(override)
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "ExternalMergeTools")


def log_dir():
    path = app_data_dir()
    os.makedirs(path, exist_ok=True)
    return path


def log_path():
    return os.path.join(log_dir(), "ExternalMergeTools.log")


def log(message, is_error=False):
    try:
        with open(log_path(), "a", encoding="utf-8") as stream:
            level = "ERROR" if is_error else "INFO"
            stream.write("%s [%s] %s\n" % (datetime.now().isoformat(timespec="seconds"), level, message))
    except Exception:
        pass
