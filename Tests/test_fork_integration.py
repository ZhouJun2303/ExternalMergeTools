# -*- coding: utf-8 -*-
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "Scripts"))

from fork_integration import FORK_ARGS, install_fork_integration, uninstall_fork_integration


class ForkIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.tool = os.path.join(self.temp.name, "ExternalMergeTools.exe")
        self.excel = os.path.join(self.temp.name, "ExcelMergeFork.exe")
        for path in (self.tool, self.excel):
            with open(path, "wb") as stream:
                stream.write(b"tool")
        self.settings = os.path.join(self.temp.name, "Fork", "settings.json")
        os.makedirs(os.path.dirname(self.settings))
        self.previous = {"Type": "Custom", "ApplicationPath": self.excel, "Arguments": "$LOCAL,$BASE,$REMOTE,$MERGED"}
        with open(self.settings, "w", encoding="utf-8") as stream:
            json.dump({
                "MergeTool": self.previous,
                "ExternalDiffTool": {"Type": "Custom", "ApplicationPath": self.excel, "Arguments": "diff"},
                "ExternalMergeTools": [{"Type": "Custom", "Name": "ExcelMergeFork", "Path": self.excel, "Arguments": "excel", "IsPrimary": True}],
            }, stream)
        os.environ["EXTERNAL_MERGE_TOOLS_FORK_STATE"] = os.path.join(self.temp.name, "fork-state.json")

    def tearDown(self):
        os.environ.pop("EXTERNAL_MERGE_TOOLS_FORK_STATE", None)
        self.temp.cleanup()

    def read(self):
        with open(self.settings, "r", encoding="utf-8") as stream:
            return json.load(stream)

    def test_install_and_uninstall_preserve_excel_and_diff(self):
        status = install_fork_integration(self.tool, settings_path=self.settings, running_check=lambda: False)
        self.assertTrue(status["installed"])
        value = self.read()
        self.assertEqual(self.tool, value["MergeTool"]["ApplicationPath"])
        self.assertEqual(FORK_ARGS, value["MergeTool"]["Arguments"])
        self.assertEqual(self.excel, value["ExternalDiffTool"]["ApplicationPath"])
        self.assertEqual({"ExcelMergeFork", "ExternalMergeTools"}, {item["Name"] for item in value["ExternalMergeTools"]})
        install_fork_integration(self.tool, settings_path=self.settings, running_check=lambda: False)
        self.assertEqual(1, sum(item["Name"] == "ExternalMergeTools" for item in self.read()["ExternalMergeTools"]))
        uninstall_fork_integration(self.tool, settings_path=self.settings, running_check=lambda: False)
        value = self.read()
        self.assertEqual(self.previous, value["MergeTool"])
        self.assertEqual(["ExcelMergeFork"], [item["Name"] for item in value["ExternalMergeTools"]])

    def test_uninstall_does_not_overwrite_later_user_selection(self):
        install_fork_integration(self.tool, settings_path=self.settings, running_check=lambda: False)
        value = self.read()
        value["MergeTool"] = {"Type": "Custom", "ApplicationPath": "C:\\Other.exe", "Arguments": "other"}
        with open(self.settings, "w", encoding="utf-8") as stream:
            json.dump(value, stream)
        uninstall_fork_integration(self.tool, settings_path=self.settings, running_check=lambda: False)
        self.assertEqual("C:\\Other.exe", self.read()["MergeTool"]["ApplicationPath"])


if __name__ == "__main__":
    unittest.main()
