# -*- coding: utf-8 -*-
import os
import shlex
import subprocess

from app_settings import selected_unity_path
from companion_registry import APP_EXCEL, find_app
from config import EXCEL_REPO_URL
from fork_integration import load_fork_state
from git_integration import UNITY_EXTENSIONS
from unity_discovery import discover_unity_yaml_merge, select_for_project


EXCEL_EXTENSIONS = {
    ".xls", ".xlsx", ".xlsm", ".xlsb", ".xlt", ".xltx", ".xltm", ".xla", ".xlam", ".xlw"
}
UNITY_EXTENSION_SET = {item.lower() for item in UNITY_EXTENSIONS}


class DispatchError(RuntimeError):
    pass


def _project_root(path):
    current = os.path.abspath(os.path.dirname(path))
    while True:
        if os.path.isfile(os.path.join(current, "ProjectSettings", "ProjectVersion.txt")):
            return current
        parent = os.path.dirname(current)
        if parent == current:
            return os.path.abspath(os.path.dirname(path))
        current = parent


def _run(command, runner=None):
    runner = runner or subprocess.run
    result = runner(command)
    return result.returncode if hasattr(result, "returncode") else int(result)


def _launcher_command(path, arguments):
    extension = os.path.splitext(path)[1].lower()
    command = [path] + list(arguments)
    if extension == ".py":
        import sys
        command.insert(0, sys.executable)
    elif extension in (".cmd", ".bat"):
        command = [os.environ.get("COMSPEC") or "cmd.exe", "/c"] + command
    return command


def _fallback_command(tool, local, base, remote, merged):
    if not isinstance(tool, dict) or tool.get("Type") != "Custom":
        raise DispatchError("此文件类型没有可用的原 Fork 合并工具")
    path = tool.get("ApplicationPath") or tool.get("Path")
    if not path or not os.path.isfile(path):
        raise DispatchError("原 Fork 合并工具不存在: %s" % (path or "未配置"))
    values = {"$LOCAL": local, "$BASE": base, "$REMOTE": remote, "$MERGED": merged}
    arguments = tool.get("Arguments") or ""
    for name, value in values.items():
        arguments = arguments.replace(name, value)
    tokens = [item[1:-1] if len(item) >= 2 and item[0] == item[-1] and item[0] in "\"'" else item for item in shlex.split(arguments, posix=False)]
    return _launcher_command(path, tokens)


def dispatch_merge(local, base, remote, merged, current_launcher=None, runner=None, browser_open=None):
    extension = os.path.splitext(merged or local)[1].lower()
    if extension in UNITY_EXTENSION_SET:
        configured = selected_unity_path()
        installations = discover_unity_yaml_merge(extra_paths=[configured] if configured else [])
        selected, _reason = select_for_project(installations, _project_root(merged or local))
        if not selected:
            raise DispatchError("未找到 UnityYAMLMerge.exe，请先打开 ExternalMergeTools 完成配置")
        command = [selected["path"], "merge", "-p", base, remote, local, merged]
        return _run(command, runner=runner)
    if extension in EXCEL_EXTENSIONS:
        excel = find_app(APP_EXCEL, current_path=current_launcher)
        if not excel:
            if browser_open:
                browser_open(EXCEL_REPO_URL)
            else:
                import webbrowser
                webbrowser.open(EXCEL_REPO_URL)
            raise DispatchError("未找到 ExcelMergeFork，已打开对应仓库")
        return _run(_launcher_command(excel, [local, base, remote, merged]), runner=runner)
    previous = load_fork_state().get("previous_merge_tool")
    return _run(_fallback_command(previous, local, base, remote, merged), runner=runner)
