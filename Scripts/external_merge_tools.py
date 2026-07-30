# -*- coding: utf-8 -*-
import argparse
import csv
import json
import os
import sys

from app_settings import selected_unity_path, update_settings
from companion_registry import APP_EXTERNAL, register_app
from fork_integration import ForkRunningError, install_fork_integration, uninstall_fork_integration
from git_integration import install_integration, uninstall_integration
from log_util import log
from merge_dispatcher import DispatchError, dispatch_merge
from unity_discovery import discover_unity_yaml_merge, select_for_project
from version import __version__


def current_launcher_path():
    launcher = os.environ.get("EXTERNAL_MERGE_TOOLS_LAUNCHER_EXE")
    if launcher and os.path.isfile(launcher):
        return os.path.abspath(launcher)
    if getattr(sys, "frozen", False):
        return os.path.abspath(sys.executable)
    root = os.environ.get("EXTERNAL_MERGE_TOOLS_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("ExternalMergeTools.exe", "ExternalMergeTools-lite.exe", "ExternalMergeTools-python.cmd", "ExternalMergeTools.py"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            return os.path.abspath(path)
    return os.path.abspath(os.path.join(root, "ExternalMergeTools.py"))


def choose_unity(repo=None, requested=None):
    extra = [item for item in (requested, selected_unity_path()) if item]
    installations = discover_unity_yaml_merge(extra_paths=extra)
    if requested:
        requested_norm = os.path.normcase(os.path.abspath(requested))
        for item in installations:
            if os.path.normcase(item["path"]) == requested_norm:
                return item, "requested"
        raise FileNotFoundError("UnityYAMLMerge.exe 不存在: %s" % requested)
    if repo:
        return select_for_project(installations, repo)
    return (installations[0], "latest") if installations else (None, "missing")


def install_all(unity_path=None):
    selected, reason = choose_unity(requested=unity_path)
    if not selected:
        raise FileNotFoundError("未检测到 UnityYAMLMerge.exe")
    update_settings(selected_unity_path=selected["path"])
    result = {"unity": selected, "selection_reason": reason}
    result["git"] = install_integration(selected["path"], scope="global")
    try:
        result["fork"] = install_fork_integration(current_launcher_path())
    except (FileNotFoundError, ForkRunningError) as error:
        result["fork"] = {"installed": False, "skipped": True, "error": str(error)}
    return result


def _parser():
    parser = argparse.ArgumentParser(description="Configure UnityYAMLMerge for Git, Fork and GitHub Desktop")
    parser.add_argument("--main", action="store_true")
    parser.add_argument("--install-all", action="store_true")
    parser.add_argument("--uninstall-all", action="store_true")
    parser.add_argument("--install-global", action="store_true")
    parser.add_argument("--uninstall-global", action="store_true")
    parser.add_argument("--install-repo", metavar="REPO")
    parser.add_argument("--uninstall-repo", metavar="REPO")
    parser.add_argument("--attributes", choices=("tracked", "local"), default="tracked")
    parser.add_argument("--unity-path")
    parser.add_argument("--fork-merge", nargs=4, metavar=("LOCAL", "BASE", "REMOTE", "MERGED"))
    return parser


def _show_gui():
    from main_gui import MainWindow
    MainWindow().run()


def main(argv=None):
    launcher = current_launcher_path()
    register_app(APP_EXTERNAL, launcher, __version__)
    raw = list(sys.argv[1:] if argv is None else argv)
    if len(raw) == 4 and all(not item.startswith("--") for item in raw):
        raw = ["--fork-merge"] + raw
    elif len(raw) == 1 and "," in raw[0]:
        try:
            packed = [item.strip().strip('"').strip("'") for item in next(csv.reader([raw[0]], skipinitialspace=True))]
        except Exception:
            packed = [item.strip().strip('"').strip("'") for item in raw[0].split(",")]
        if len(packed) == 4:
            raw = ["--fork-merge"] + packed
    args = _parser().parse_args(raw)
    try:
        if args.fork_merge:
            code = dispatch_merge(*args.fork_merge, current_launcher=launcher)
            raise SystemExit(code)
        if args.install_all:
            result = install_all(args.unity_path)
        elif args.uninstall_all:
            result = {"git": uninstall_integration(scope="global")}
            try:
                result["fork"] = uninstall_fork_integration(launcher)
            except (FileNotFoundError, ForkRunningError) as error:
                result["fork"] = {"installed": False, "skipped": True, "error": str(error)}
        elif args.install_global:
            selected, _ = choose_unity(requested=args.unity_path)
            if not selected:
                raise FileNotFoundError("未检测到 UnityYAMLMerge.exe")
            update_settings(selected_unity_path=selected["path"])
            result = install_integration(selected["path"], scope="global")
        elif args.uninstall_global:
            result = uninstall_integration(scope="global")
        elif args.install_repo:
            selected, reason = choose_unity(repo=args.install_repo, requested=args.unity_path)
            if not selected:
                raise FileNotFoundError("未检测到 UnityYAMLMerge.exe")
            result = install_integration(selected["path"], scope="repo", repo_path=args.install_repo, attributes_mode=args.attributes)
            result["selection_reason"] = reason
        elif args.uninstall_repo:
            result = uninstall_integration(scope="repo", repo_path=args.uninstall_repo, attributes_mode=args.attributes)
        else:
            _show_gui()
            return
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except DispatchError as error:
        log(str(error), is_error=True)
        try:
            from tkinter import messagebox
            messagebox.showerror("合并工具错误", str(error))
        except Exception:
            pass
        raise SystemExit(2)
    except Exception as error:
        log(str(error), is_error=True)
        print("ERROR: %s" % error, file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
