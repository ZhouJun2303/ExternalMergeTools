# -*- coding: utf-8 -*-
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime

from log_util import app_data_dir


TOOL_NAME = "ExternalMergeTools"
FORK_ARGS = '--fork-merge "$LOCAL" "$BASE" "$REMOTE" "$MERGED"'


class ForkRunningError(RuntimeError):
    pass


def fork_settings_path():
    override = os.environ.get("EXTERNAL_MERGE_TOOLS_FORK_SETTINGS")
    if override:
        return os.path.abspath(override)
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise EnvironmentError("无法读取 LOCALAPPDATA，不能定位 Fork settings.json")
    return os.path.join(local, "Fork", "settings.json")


def fork_state_path():
    return os.environ.get("EXTERNAL_MERGE_TOOLS_FORK_STATE") or os.path.join(app_data_dir(), "fork_state.json")


def _norm(path):
    return os.path.normcase(os.path.abspath(path or ""))


def _read_json(path):
    with open(path, "r", encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("配置文件根节点必须是 JSON 对象")
    return value


def _write_json(path, value):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix="fork-", suffix=".tmp", dir=parent or None)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_fork_state():
    try:
        return _read_json(fork_state_path())
    except (OSError, ValueError):
        return {}


def _save_fork_state(value):
    _write_json(fork_state_path(), value)


def fork_running():
    if os.name != "nt":
        return False
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Fork.exe", "/NH"],
            capture_output=True,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return result.returncode == 0 and "Fork.exe" in result.stdout
    except OSError:
        return False


def _is_dispatcher_selection(value, tool_path=None):
    return (
        isinstance(value, dict)
        and value.get("Type") == "Custom"
        and value.get("Arguments") == FORK_ARGS
        and (not tool_path or _norm(value.get("ApplicationPath")) == _norm(tool_path))
    )


def install_fork_integration(tool_path, settings_path=None, require_closed=True, running_check=None):
    tool_path = os.path.abspath(tool_path)
    if not os.path.isfile(tool_path):
        raise FileNotFoundError("ExternalMergeTools 启动程序不存在: %s" % tool_path)
    running_check = running_check or fork_running
    if require_closed and running_check():
        raise ForkRunningError("Fork 正在运行。请退出 Fork 后重试，避免退出时覆盖配置。")
    settings_path = os.path.abspath(settings_path or fork_settings_path())
    if not os.path.isfile(settings_path):
        raise FileNotFoundError("未找到 Fork 配置。请先启动并退出一次 Fork: %s" % settings_path)
    backup_path = "%s.ExternalMergeToolsBackup.%s" % (settings_path, datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    shutil.copy2(settings_path, backup_path)
    settings = _read_json(settings_path)
    state = load_fork_state()
    current = settings.get("MergeTool")
    if "previous_merge_tool" not in state and not _is_dispatcher_selection(current, tool_path):
        state["previous_merge_tool"] = current
    state["dispatcher_path"] = tool_path
    state["settings_path"] = settings_path

    result = []
    found = False
    for tool in settings.get("ExternalMergeTools") or []:
        if not isinstance(tool, dict):
            continue
        same = tool.get("Name") == TOOL_NAME or _norm(tool.get("Path")) == _norm(tool_path)
        if same:
            if found:
                continue
            tool.update({"Type": "Custom", "Name": TOOL_NAME, "Path": tool_path, "Arguments": FORK_ARGS, "IsPrimary": True})
            found = True
        elif "IsPrimary" in tool:
            tool["IsPrimary"] = False
        result.append(tool)
    if not found:
        result.append({"Type": "Custom", "Name": TOOL_NAME, "Path": tool_path, "Arguments": FORK_ARGS, "IsPrimary": True})
    settings["ExternalMergeTools"] = result
    settings["MergeTool"] = {"Type": "Custom", "ApplicationPath": tool_path, "Arguments": FORK_ARGS}
    _write_json(settings_path, settings)
    _save_fork_state(state)
    return integration_status(tool_path, settings_path=settings_path, backup_path=backup_path)


def uninstall_fork_integration(tool_path, settings_path=None, require_closed=True, running_check=None):
    tool_path = os.path.abspath(tool_path)
    running_check = running_check or fork_running
    if require_closed and running_check():
        raise ForkRunningError("Fork 正在运行。请退出 Fork 后重试，避免退出时覆盖配置。")
    settings_path = os.path.abspath(settings_path or fork_settings_path())
    if not os.path.isfile(settings_path):
        raise FileNotFoundError("未找到 Fork 配置: %s" % settings_path)
    backup_path = "%s.ExternalMergeToolsBackup.%s" % (settings_path, datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    shutil.copy2(settings_path, backup_path)
    settings = _read_json(settings_path)
    state = load_fork_state()
    settings["ExternalMergeTools"] = [
        tool for tool in settings.get("ExternalMergeTools") or []
        if not (isinstance(tool, dict) and (tool.get("Name") == TOOL_NAME or _norm(tool.get("Path")) == _norm(tool_path)))
    ]
    if _is_dispatcher_selection(settings.get("MergeTool"), tool_path):
        settings["MergeTool"] = state.get("previous_merge_tool")
    _write_json(settings_path, settings)
    _save_fork_state({})
    return integration_status(tool_path, settings_path=settings_path, backup_path=backup_path)


def integration_status(tool_path, settings_path=None, backup_path=""):
    settings_path = os.path.abspath(settings_path or fork_settings_path())
    result = {
        "installed": False,
        "settings_exists": os.path.isfile(settings_path),
        "tool_exists": os.path.isfile(tool_path),
        "tool_path": os.path.abspath(tool_path),
        "settings_path": settings_path,
        "backup_path": backup_path,
        "running": fork_running(),
    }
    if not result["settings_exists"]:
        return result
    try:
        settings = _read_json(settings_path)
        listed = any(
            isinstance(tool, dict)
            and tool.get("Name") == TOOL_NAME
            and _norm(tool.get("Path")) == _norm(tool_path)
            and tool.get("Arguments") == FORK_ARGS
            for tool in settings.get("ExternalMergeTools") or []
        )
        selected = _is_dispatcher_selection(settings.get("MergeTool"), tool_path)
        result.update({"listed": listed, "selected": selected, "installed": listed and selected})
    except Exception as error:
        result["error"] = str(error)
    return result
