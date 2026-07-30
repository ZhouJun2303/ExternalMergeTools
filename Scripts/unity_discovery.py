# -*- coding: utf-8 -*-
import json
import os
import re
import shutil

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows development
    winreg = None


UNITY_EXE = "UnityYAMLMerge.exe"
VERSION_RE = re.compile(r"(?P<version>\d+\.\d+\.\d+[abfp]\d+)", re.IGNORECASE)
PROJECT_VERSION_RE = re.compile(r"^\s*m_EditorVersion:\s*(\S+)", re.MULTILINE)
CHANNEL_RANK = {"a": 0, "b": 1, "f": 2, "p": 3}


def version_key(value):
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)([abfp])(\d+)", value or "", re.IGNORECASE)
    if not match:
        numbers = [int(item) for item in re.findall(r"\d+", value or "")]
        return tuple((numbers + [0, 0, 0, 0, 0])[:5])
    return (
        int(match.group(1)),
        int(match.group(2)),
        int(match.group(3)),
        CHANNEL_RANK.get(match.group(4).lower(), -1),
        int(match.group(5)),
    )


def version_from_path(path):
    match = VERSION_RE.search(path or "")
    return match.group("version") if match else "unknown"


def _candidate(path, source):
    if not path:
        return None
    path = os.path.abspath(os.path.expandvars(os.path.expanduser(path.strip().strip('"'))))
    if not os.path.isfile(path):
        return None
    return {"path": path, "version": version_from_path(path), "source": source}


def _hub_roots(env):
    roots = []
    appdata = env.get("APPDATA")
    if appdata:
        path = os.path.join(appdata, "UnityHub", "secondaryInstallPath.json")
        try:
            with open(path, "r", encoding="utf-8-sig") as stream:
                value = json.load(stream)
            if isinstance(value, str):
                roots.append(value)
            elif isinstance(value, dict):
                roots.extend(item for item in value.values() if isinstance(item, str))
        except (OSError, ValueError):
            pass
    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        if env.get(key):
            roots.append(os.path.join(env[key], "Unity", "Hub", "Editor"))
    return roots


def _registry_install_roots():
    if winreg is None:
        return []
    roots = []
    locations = (
        (winreg.HKEY_CURRENT_USER, r"Software\Unity Technologies\Installer"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Unity Technologies\Installer"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Unity Technologies\Installer"),
    )
    for hive, key_name in locations:
        try:
            parent = winreg.OpenKey(hive, key_name)
        except OSError:
            continue
        try:
            index = 0
            while True:
                try:
                    child_name = winreg.EnumKey(parent, index)
                    index += 1
                except OSError:
                    break
                try:
                    child = winreg.OpenKey(parent, child_name)
                except OSError:
                    continue
                try:
                    for value_name in ("Location x64", "Location"):
                        try:
                            roots.append(winreg.QueryValueEx(child, value_name)[0])
                            break
                        except OSError:
                            continue
                finally:
                    winreg.CloseKey(child)
        finally:
            winreg.CloseKey(parent)
    return roots


def _paths_from_root(root):
    paths = []
    if not root:
        return paths
    root = os.path.abspath(os.path.expandvars(os.path.expanduser(root)))
    direct = (
        os.path.join(root, "Editor", "Data", "Tools", UNITY_EXE),
        os.path.join(root, "Data", "Tools", UNITY_EXE),
    )
    paths.extend(direct)
    try:
        for name in os.listdir(root):
            child = os.path.join(root, name)
            if os.path.isdir(child):
                paths.append(os.path.join(child, "Editor", "Data", "Tools", UNITY_EXE))
    except OSError:
        pass
    return paths


def discover_unity_yaml_merge(extra_paths=None, env=None, registry_roots=None):
    env = dict(os.environ if env is None else env)
    raw = []
    for path in extra_paths or []:
        raw.append((path, "saved"))
    if env.get("UNITY_YAML_MERGE"):
        raw.append((env["UNITY_YAML_MERGE"], "environment"))
    for root in _hub_roots(env):
        raw.extend((path, "unity-hub") for path in _paths_from_root(root))
    effective_registry_roots = registry_roots
    if effective_registry_roots is None:
        effective_registry_roots = [] if env.get("EXTERNAL_MERGE_TOOLS_SKIP_REGISTRY") == "1" else _registry_install_roots()
    for root in effective_registry_roots:
        raw.extend((path, "registry") for path in _paths_from_root(root))
    found_in_path = shutil.which(UNITY_EXE, path=env.get("PATH"))
    if found_in_path:
        raw.append((found_in_path, "PATH"))

    result = []
    seen = set()
    for path, source in raw:
        item = _candidate(path, source)
        if not item:
            continue
        key = os.path.normcase(os.path.realpath(item["path"]))
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    result.sort(key=lambda item: (version_key(item["version"]), item["path"].lower()), reverse=True)
    return result


def read_project_version(repo_path):
    path = os.path.join(os.path.abspath(repo_path), "ProjectSettings", "ProjectVersion.txt")
    try:
        with open(path, "r", encoding="utf-8-sig") as stream:
            match = PROJECT_VERSION_RE.search(stream.read())
        return match.group(1) if match else ""
    except OSError:
        return ""


def select_for_project(installations, repo_path):
    if not installations:
        return None, "missing"
    project_version = read_project_version(repo_path)
    if project_version:
        for item in installations:
            if item["version"].lower() == project_version.lower():
                return item, "exact"
        parts = version_key(project_version)
        same_series = [item for item in installations if version_key(item["version"])[:2] == parts[:2]]
        if same_series:
            return same_series[0], "series"
    return installations[0], "latest"
