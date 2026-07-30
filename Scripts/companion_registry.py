# -*- coding: utf-8 -*-
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import webbrowser
from datetime import datetime

from config import APP_REPO_URL, EXCEL_REPO_URL


APP_EXTERNAL = "external_merge_tools"
APP_EXCEL = "excel_merge_fork"


def registry_dir():
    override = os.environ.get("MERGE_TOOLS_HUB_DIR")
    if override:
        return os.path.abspath(override)
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "MergeToolsHub")


def registry_path():
    return os.path.join(registry_dir(), "registry.json")


def _read():
    try:
        with open(registry_path(), "r", encoding="utf-8-sig") as stream:
            data = json.load(stream)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(data):
    parent = registry_dir()
    os.makedirs(parent, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix="registry-", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, registry_path())
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class _RegistryLock:
    def __enter__(self):
        os.makedirs(registry_dir(), exist_ok=True)
        self.path = os.path.join(registry_dir(), "registry.lock")
        deadline = time.time() + 2.0
        while True:
            try:
                self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                if time.time() >= deadline:
                    raise RuntimeError("伴随工具登记文件正被占用")
                time.sleep(0.05)

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            os.close(self.fd)
        finally:
            try:
                os.unlink(self.path)
            except OSError:
                pass


def register_app(app_id, launcher_path, version):
    launcher_path = os.path.abspath(launcher_path)
    if not os.path.isfile(launcher_path):
        return False
    with _RegistryLock():
        data = _read()
        data["schema_version"] = 1
        apps = data.setdefault("apps", {})
        apps[app_id] = {
            "launcher_path": launcher_path,
            "version": version,
            "updated_at": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        }
        _write(data)
    return True


def registered_path(app_id):
    item = (_read().get("apps") or {}).get(app_id) or {}
    path = item.get("launcher_path") or ""
    return os.path.abspath(path) if path and os.path.isfile(path) else ""


def _fork_tool_paths(app_id):
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return []
    path = os.path.join(local, "Fork", "settings.json")
    try:
        with open(path, "r", encoding="utf-8-sig") as stream:
            settings = json.load(stream)
    except (OSError, ValueError):
        return []
    names = {APP_EXTERNAL: {"ExternalMergeTools"}, APP_EXCEL: {"ExcelMergeFork"}}[app_id]
    result = []
    for tool in settings.get("ExternalMergeTools") or []:
        if isinstance(tool, dict) and tool.get("Name") in names and tool.get("Path"):
            result.append(tool["Path"])
    selection = settings.get("MergeTool") or {}
    if isinstance(selection, dict) and selection.get("ApplicationPath"):
        selection_path = selection["ApplicationPath"]
        selection_name = os.path.basename(selection_path).lower()
        selection_args = selection.get("Arguments") or ""
        if app_id == APP_EXCEL and (
            selection_name in ("excelmergefork.exe", "excelmergefork-lite.exe", "excelmergefork-python.cmd")
            or selection_args == "$LOCAL,$BASE,$REMOTE,$MERGED"
        ):
            result.append(selection_path)
        elif app_id == APP_EXTERNAL and (
            selection_name in ("externalmergetools.exe", "externalmergetools-lite.exe", "externalmergetools-python.cmd")
            or selection_args.startswith("--fork-merge ")
        ):
            result.append(selection_path)
    return result


def _git_driver_excel_path():
    try:
        result = subprocess.run(
            ["git", "config", "--global", "--get", "merge.excelmergefork.driver"],
            capture_output=True,
            text=True,
        )
    except OSError:
        return ""
    if result.returncode != 0:
        return ""
    match = re.match(r'^\s*["\']([^"\']+ExcelMergeFork(?:-lite)?\.exe)["\']', result.stdout, re.IGNORECASE)
    return match.group(1) if match else ""


def _sibling_candidates(app_id, current_path):
    names = {
        APP_EXTERNAL: ("ExternalMergeTools.exe", "ExternalMergeTools-lite.exe", "ExternalMergeTools-python.cmd"),
        APP_EXCEL: ("ExcelMergeFork.exe", "ExcelMergeFork-lite.exe", "ExcelMergeFork-python.cmd"),
    }[app_id]
    current_dir = os.path.dirname(os.path.abspath(current_path or sys.executable))
    parent = os.path.dirname(current_dir)
    repo_name = "ExternalMergeTools" if app_id == APP_EXTERNAL else "ForkExcelMergeTool"
    roots = (current_dir, os.path.join(parent, repo_name))
    return [os.path.join(root, name) for root in roots for name in names]


def find_app(app_id, current_path=None, extra_paths=None):
    candidates = [registered_path(app_id)]
    candidates.extend(extra_paths or [])
    candidates.extend(_fork_tool_paths(app_id))
    if app_id == APP_EXCEL:
        candidates.append(_git_driver_excel_path())
    candidates.extend(_sibling_candidates(app_id, current_path))
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return ""


def launch_path(path, args=None):
    args = list(args or [])
    extension = os.path.splitext(path)[1].lower()
    command = [path] + args
    if extension == ".py":
        command.insert(0, sys.executable)
    elif extension in (".cmd", ".bat"):
        command = [os.environ.get("COMSPEC") or "cmd.exe", "/c"] + command
    subprocess.Popen(command, cwd=os.path.dirname(os.path.abspath(path)))


def launch_or_open_repo(app_id, current_path=None):
    path = find_app(app_id, current_path=current_path)
    if path:
        launch_path(path, ["--main"])
        return {"launched": True, "path": path, "url": ""}
    url = EXCEL_REPO_URL if app_id == APP_EXCEL else APP_REPO_URL
    webbrowser.open(url)
    return {"launched": False, "path": "", "url": url}
