# -*- coding: utf-8 -*-
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "Scripts"))

from companion_registry import APP_EXCEL, find_app, register_app, registered_path
from merge_dispatcher import DispatchError, _launcher_command, dispatch_merge


class DispatcherRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_env = {key: os.environ.get(key) for key in ("MERGE_TOOLS_HUB_DIR", "EXTERNAL_MERGE_TOOLS_SETTINGS", "EXTERNAL_MERGE_TOOLS_FORK_STATE", "LOCALAPPDATA", "APPDATA", "UNITY_YAML_MERGE", "EXTERNAL_MERGE_TOOLS_SKIP_REGISTRY")}
        os.environ["MERGE_TOOLS_HUB_DIR"] = os.path.join(self.temp.name, "hub")
        os.environ["EXTERNAL_MERGE_TOOLS_SETTINGS"] = os.path.join(self.temp.name, "settings.json")
        os.environ["EXTERNAL_MERGE_TOOLS_FORK_STATE"] = os.path.join(self.temp.name, "fork-state.json")
        os.environ["LOCALAPPDATA"] = os.path.join(self.temp.name, "local")
        os.environ["APPDATA"] = os.path.join(self.temp.name, "roaming")
        os.environ["EXTERNAL_MERGE_TOOLS_SKIP_REGISTRY"] = "1"
        os.environ.pop("UNITY_YAML_MERGE", None)
        self.launcher = self.file("apps/ExternalMergeTools.exe")
        self.calls = []

    def tearDown(self):
        for key, value in self.old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.temp.cleanup()

    def file(self, relative):
        path = os.path.join(self.temp.name, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as stream:
            stream.write(b"tool")
        return path

    def runner(self, command):
        self.calls.append(command)
        return SimpleNamespace(returncode=7)

    def test_registry_round_trip_and_excel_dispatch(self):
        excel = self.file("apps/ExcelMergeFork.exe")
        self.assertTrue(register_app(APP_EXCEL, excel, "2.80"))
        self.assertEqual(os.path.abspath(excel), registered_path(APP_EXCEL))
        self.assertEqual(os.path.abspath(excel), find_app(APP_EXCEL, current_path=self.launcher))
        code = dispatch_merge("local.xlsx", "base.xlsx", "remote.xlsx", "merged.xlsx", current_launcher=self.launcher, runner=self.runner)
        self.assertEqual(7, code)
        self.assertEqual([os.path.abspath(excel), "local.xlsx", "base.xlsx", "remote.xlsx", "merged.xlsx"], self.calls[0])

    def test_unity_dispatch_matches_project_version_and_argument_order(self):
        unity = self.file("Unity 2021.3.20f1/Editor/Data/Tools/UnityYAMLMerge.exe")
        with open(os.environ["EXTERNAL_MERGE_TOOLS_SETTINGS"], "w", encoding="utf-8") as stream:
            json.dump({"selected_unity_path": unity}, stream)
        project = os.path.join(self.temp.name, "project")
        os.makedirs(os.path.join(project, "ProjectSettings"))
        with open(os.path.join(project, "ProjectSettings", "ProjectVersion.txt"), "w", encoding="utf-8") as stream:
            stream.write("m_EditorVersion: 2021.3.20f1\n")
        paths = [os.path.join(project, name) for name in ("local.prefab", "base.prefab", "remote.prefab", "merged.prefab")]
        code = dispatch_merge(paths[0], paths[1], paths[2], paths[3], runner=self.runner)
        self.assertEqual(7, code)
        self.assertEqual([os.path.abspath(unity), "merge", "-p", paths[1], paths[2], paths[0], paths[3]], self.calls[0])

    def test_unknown_extension_uses_previous_custom_tool(self):
        fallback = self.file("apps/Fallback.exe")
        with open(os.environ["EXTERNAL_MERGE_TOOLS_FORK_STATE"], "w", encoding="utf-8") as stream:
            json.dump({"previous_merge_tool": {"Type": "Custom", "ApplicationPath": fallback, "Arguments": '"$BASE" "$REMOTE" "$LOCAL" "$MERGED"'}}, stream)
        code = dispatch_merge("local.txt", "base.txt", "remote.txt", "merged.txt", runner=self.runner)
        self.assertEqual(7, code)
        self.assertEqual([fallback, "base.txt", "remote.txt", "local.txt", "merged.txt"], self.calls[0])

    def test_missing_excel_opens_repository_and_errors(self):
        opened = []
        with self.assertRaises(DispatchError):
            dispatch_merge("local.xlsx", "base.xlsx", "remote.xlsx", "merged.xlsx", current_launcher=self.launcher, runner=self.runner, browser_open=opened.append)
        self.assertEqual(1, len(opened))
        self.assertIn("ForkExcelMergeTool", opened[0])

    def test_fork_dispatcher_is_not_mistaken_for_excel(self):
        fork_dir = os.path.join(os.environ["LOCALAPPDATA"], "Fork")
        os.makedirs(fork_dir, exist_ok=True)
        with open(os.path.join(fork_dir, "settings.json"), "w", encoding="utf-8") as stream:
            json.dump({"MergeTool": {"Type": "Custom", "ApplicationPath": self.launcher, "Arguments": '--fork-merge "$LOCAL" "$BASE" "$REMOTE" "$MERGED"'}}, stream)
        self.assertEqual("", find_app(APP_EXCEL, current_path=self.launcher))

    def test_cmd_launcher_uses_comspec(self):
        command = _launcher_command("C:\\Tools\\ExcelMergeFork-python.cmd", ["a", "b"])
        self.assertEqual("/c", command[1])
        self.assertEqual("C:\\Tools\\ExcelMergeFork-python.cmd", command[2])


if __name__ == "__main__":
    unittest.main()
