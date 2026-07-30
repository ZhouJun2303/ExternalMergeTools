# -*- coding: utf-8 -*-
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime

DRIVER_NAME = "unityyamlmerge"
DRIVER_DISPLAY_NAME = "Unity SmartMerge"
ATTR_BEGIN = "# ExternalMergeTools UnityYAMLMerge begin"
ATTR_END = "# ExternalMergeTools UnityYAMLMerge end"
UNITY_EXTENSIONS = (
    ".meta", ".unity", ".asset", ".prefab", ".mat", ".anim", ".controller",
    ".overrideController", ".physicMaterial", ".physicsMaterial2D", ".playable",
    ".mask", ".brush", ".flare", ".fontsettings", ".guiskin", ".giparams",
    ".renderTexture", ".spriteatlas", ".terrainlayer", ".mixer", ".shadervariants",
)
ATTR_LINES = ["*%s -text merge=%s diff" % (extension, DRIVER_NAME) for extension in UNITY_EXTENSIONS]


class GitIntegrationError(RuntimeError):
    pass


def _run_git(args, cwd=None, env=None, check=False, git_exe="git"):
    result = subprocess.run(
        [git_exe] + list(args),
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        raise GitIntegrationError((result.stderr or result.stdout or "Git 命令失败").strip())
    return result


def git_available(env=None, git_exe="git"):
    try:
        return _run_git(["--version"], env=env, git_exe=git_exe).returncode == 0
    except OSError:
        return False


def driver_command(unity_path):
    path = os.path.abspath(unity_path).replace("\\", "/")
    return '"%s" merge -p %%O %%B %%A %%A' % path


def _scope_args(scope):
    return ["--global"] if scope == "global" else ["--local"]


def _home(env):
    env = env or os.environ
    return env.get("HOME") or env.get("USERPROFILE") or os.path.expanduser("~")


def repository_root(repo_path, env=None, git_exe="git"):
    result = _run_git(["-C", os.path.abspath(repo_path), "rev-parse", "--show-toplevel"], env=env, git_exe=git_exe)
    if result.returncode != 0:
        raise GitIntegrationError("所选目录不是 Git 仓库: %s" % repo_path)
    return os.path.abspath(result.stdout.strip())


def attributes_path(scope="global", repo_path=None, attributes_mode="tracked", env=None, git_exe="git"):
    if scope == "global":
        result = _run_git(["config", "--global", "--get", "core.attributesFile"], env=env, git_exe=git_exe)
        if result.returncode == 0 and result.stdout.strip():
            value = os.path.expandvars(result.stdout.strip())
            if value.startswith("~/") or value.startswith("~\\"):
                value = os.path.join(_home(env), value[2:])
            return os.path.abspath(value)
        return os.path.join(_home(env), ".config", "git", "attributes")

    root = repository_root(repo_path, env=env, git_exe=git_exe)
    if attributes_mode == "tracked":
        return os.path.join(root, ".gitattributes")
    result = _run_git(["-C", root, "rev-parse", "--git-path", "info/attributes"], env=env, check=True, git_exe=git_exe)
    value = result.stdout.strip()
    return os.path.abspath(value if os.path.isabs(value) else os.path.join(root, value))


def _read_text(path):
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8-sig") as stream:
            return stream.read()
    except UnicodeDecodeError:
        with open(path, "r") as stream:
            return stream.read()


def _atomic_write(path, text, backup=True):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    backup_path = ""
    if backup and os.path.isfile(path):
        backup_path = "%s.ExternalMergeToolsBackup.%s" % (path, datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
        shutil.copy2(path, backup_path)
    handle, temporary = tempfile.mkstemp(prefix="attributes-", suffix=".tmp", dir=parent or None)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return backup_path


def _without_managed_block(text):
    lines = text.splitlines()
    result = []
    inside = False
    for line in lines:
        if line.strip() == ATTR_BEGIN:
            inside = True
            continue
        if inside and line.strip() == ATTR_END:
            inside = False
            continue
        if not inside:
            result.append(line)
    while result and not result[-1].strip():
        result.pop()
    return result


def install_attributes(path):
    lines = _without_managed_block(_read_text(path))
    if lines:
        lines.append("")
    lines.extend([ATTR_BEGIN] + ATTR_LINES + [ATTR_END])
    return _atomic_write(path, "\n".join(lines) + "\n")


def uninstall_attributes(path):
    if not os.path.isfile(path):
        return ""
    original = _read_text(path)
    lines = _without_managed_block(original)
    text = "\n".join(lines)
    if text:
        text += "\n"
    if text == original:
        return ""
    return _atomic_write(path, text)


def _state_path(env=None):
    env = env or os.environ
    override = env.get("EXTERNAL_MERGE_TOOLS_INTEGRATION_STATE")
    if override:
        return override
    base = env.get("EXTERNAL_MERGE_TOOLS_DATA_DIR") or os.path.join(env.get("LOCALAPPDATA") or _home(env), "ExternalMergeTools")
    return os.path.join(base, "integration_state.json")


def _load_state(env=None):
    try:
        with open(_state_path(env), "r", encoding="utf-8-sig") as stream:
            value = json.load(stream)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(value, env=None):
    path = _state_path(env)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix="integration-", suffix=".tmp", dir=parent or None)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _state_key(scope, repo_root=None):
    return "global" if scope == "global" else "repo:%s" % os.path.normcase(os.path.abspath(repo_root))


def _get_config(scope, key, cwd=None, env=None, git_exe="git"):
    result = _run_git(["config"] + _scope_args(scope) + ["--get", key], cwd=cwd, env=env, git_exe=git_exe)
    return result.stdout.strip() if result.returncode == 0 else None


def _set_config(scope, key, value, cwd=None, env=None, git_exe="git"):
    _run_git(["config"] + _scope_args(scope) + [key, value], cwd=cwd, env=env, check=True, git_exe=git_exe)


def _unset_config(scope, key, cwd=None, env=None, git_exe="git"):
    _run_git(["config"] + _scope_args(scope) + ["--unset-all", key], cwd=cwd, env=env, git_exe=git_exe)


def install_integration(unity_path, scope="global", repo_path=None, attributes_mode="tracked", env=None, git_exe="git"):
    unity_path = os.path.abspath(unity_path)
    if not os.path.isfile(unity_path):
        raise FileNotFoundError("UnityYAMLMerge.exe 不存在: %s" % unity_path)
    if not git_available(env=env, git_exe=git_exe):
        raise GitIntegrationError("未找到可用的 Git")
    root = None if scope == "global" else repository_root(repo_path, env=env, git_exe=git_exe)
    cwd = root
    key = _state_key(scope, root)
    state = _load_state(env)
    entries = state.setdefault("git_integrations", {})
    config_keys = [
        "merge.%s.name" % DRIVER_NAME,
        "merge.%s.driver" % DRIVER_NAME,
        "merge.%s.recursive" % DRIVER_NAME,
    ]
    installed = {
        config_keys[0]: DRIVER_DISPLAY_NAME,
        config_keys[1]: driver_command(unity_path),
        config_keys[2]: "binary",
    }
    if key not in entries:
        entries[key] = {
            "previous": {item: _get_config(scope, item, cwd=cwd, env=env, git_exe=git_exe) for item in config_keys}
        }
    attrs = attributes_path(scope, root, attributes_mode, env=env, git_exe=git_exe)
    previous_attrs = entries[key].get("attributes_path")
    if previous_attrs and os.path.normcase(os.path.abspath(previous_attrs)) != os.path.normcase(os.path.abspath(attrs)):
        uninstall_attributes(previous_attrs)
    entries[key].update({
        "installed": installed,
        "attributes_path": attrs,
        "attributes_mode": attributes_mode,
        "unity_path": unity_path,
    })
    for config_key, value in installed.items():
        _set_config(scope, config_key, value, cwd=cwd, env=env, git_exe=git_exe)
    backup_path = install_attributes(attrs)
    _save_state(state, env)
    return integration_status(unity_path, scope, root, attributes_mode, env=env, git_exe=git_exe, backup_path=backup_path)


def uninstall_integration(scope="global", repo_path=None, attributes_mode="tracked", env=None, git_exe="git"):
    root = None if scope == "global" else repository_root(repo_path, env=env, git_exe=git_exe)
    cwd = root
    key = _state_key(scope, root)
    state = _load_state(env)
    entry = (state.get("git_integrations") or {}).get(key) or {}
    attrs = entry.get("attributes_path") or attributes_path(scope, root, attributes_mode, env=env, git_exe=git_exe)
    backup_path = uninstall_attributes(attrs)
    for config_key, installed_value in (entry.get("installed") or {}).items():
        current = _get_config(scope, config_key, cwd=cwd, env=env, git_exe=git_exe)
        if current != installed_value:
            continue
        previous = (entry.get("previous") or {}).get(config_key)
        if previous is None:
            _unset_config(scope, config_key, cwd=cwd, env=env, git_exe=git_exe)
        else:
            _set_config(scope, config_key, previous, cwd=cwd, env=env, git_exe=git_exe)
    if key in (state.get("git_integrations") or {}):
        del state["git_integrations"][key]
        _save_state(state, env)
    return {
        "installed": False,
        "scope": scope,
        "repo_root": root,
        "attributes_file": attrs,
        "backup_path": backup_path,
    }


def integration_status(unity_path=None, scope="global", repo_path=None, attributes_mode="tracked", env=None, git_exe="git", backup_path=""):
    try:
        root = None if scope == "global" else repository_root(repo_path, env=env, git_exe=git_exe)
        cwd = root
        attrs = attributes_path(scope, root, attributes_mode, env=env, git_exe=git_exe)
        text = _read_text(attrs)
        driver = _get_config(scope, "merge.%s.driver" % DRIVER_NAME, cwd=cwd, env=env, git_exe=git_exe) or ""
        expected = driver_command(unity_path) if unity_path else driver
        attributes_installed = ATTR_BEGIN in text and ATTR_END in text and all(line in text.splitlines() for line in ATTR_LINES)
        return {
            "installed": bool(driver and driver == expected and attributes_installed),
            "git_available": git_available(env=env, git_exe=git_exe),
            "scope": scope,
            "repo_root": root,
            "unity_path": unity_path or "",
            "driver": driver,
            "expected_driver": expected,
            "attributes_file": attrs,
            "attributes_installed": attributes_installed,
            "backup_path": backup_path,
        }
    except Exception as error:
        return {"installed": False, "scope": scope, "error": str(error), "git_available": git_available(env=env, git_exe=git_exe)}


def find_github_desktop_git(env=None):
    env = env or os.environ
    root = os.path.join(env.get("LOCALAPPDATA") or "", "GitHubDesktop")
    if not os.path.isdir(root):
        return ""
    versions = []
    try:
        versions = [name for name in os.listdir(root) if name.lower().startswith("app-")]
    except OSError:
        return ""
    versions.sort(key=lambda name: tuple(int(item) for item in re.findall(r"\d+", name)), reverse=True)
    for version in versions:
        for relative in (os.path.join("resources", "app", "git", "cmd", "git.exe"), os.path.join("resources", "app", "git", "mingw64", "bin", "git.exe")):
            path = os.path.join(root, version, relative)
            if os.path.isfile(path):
                return path
    return ""


def github_desktop_status(unity_path, env=None):
    git_exe = find_github_desktop_git(env)
    if not git_exe:
        return {"installed": False, "configured": False, "git_path": ""}
    status = integration_status(unity_path, env=env, git_exe=git_exe)
    return {"installed": True, "configured": status.get("installed", False), "git_path": git_exe, "detail": status}
