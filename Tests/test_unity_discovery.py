# -*- coding: utf-8 -*-
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "Scripts"))

from unity_discovery import discover_unity_yaml_merge, read_project_version, select_for_project, version_key


class UnityDiscoveryTests(unittest.TestCase):
    def _editor(self, root, version):
        path = os.path.join(root, "Unity %s" % version, "Editor", "Data", "Tools", "UnityYAMLMerge.exe")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as stream:
            stream.write(b"tool")
        return path

    def test_hub_discovery_sorts_versions_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            hub = os.path.join(temp, "hub")
            old = self._editor(hub, "2021.3.45f1")
            latest = self._editor(hub, "2022.3.62f2")
            appdata = os.path.join(temp, "appdata")
            os.makedirs(os.path.join(appdata, "UnityHub"))
            with open(os.path.join(appdata, "UnityHub", "secondaryInstallPath.json"), "w", encoding="utf-8") as stream:
                json.dump(hub, stream)
            result = discover_unity_yaml_merge(extra_paths=[old], env={"APPDATA": appdata, "PATH": ""}, registry_roots=[])
            self.assertEqual(["2022.3.62f2", "2021.3.45f1"], [item["version"] for item in result])
            self.assertEqual(os.path.abspath(latest), result[0]["path"])

    def test_project_selection_exact_series_then_latest(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = [
                self._editor(temp, "2021.3.20f1"),
                self._editor(temp, "2021.3.45f1"),
                self._editor(temp, "2022.3.62f2"),
            ]
            installs = [{"path": path, "version": path.split("Unity ")[1].split(os.sep)[0], "source": "test"} for path in paths]
            installs.sort(key=lambda item: version_key(item["version"]), reverse=True)
            project = os.path.join(temp, "project")
            os.makedirs(os.path.join(project, "ProjectSettings"))
            version_file = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
            with open(version_file, "w", encoding="utf-8") as stream:
                stream.write("m_EditorVersion: 2021.3.20f1\n")
            selected, reason = select_for_project(installs, project)
            self.assertEqual("2021.3.20f1", selected["version"])
            self.assertEqual("exact", reason)
            with open(version_file, "w", encoding="utf-8") as stream:
                stream.write("m_EditorVersion: 2021.3.99f1\n")
            selected, reason = select_for_project(installs, project)
            self.assertEqual("2021.3.45f1", selected["version"])
            self.assertEqual("series", reason)
            self.assertEqual("2021.3.99f1", read_project_version(project))


if __name__ == "__main__":
    unittest.main()
