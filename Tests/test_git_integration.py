# -*- coding: utf-8 -*-
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "Scripts"))

from git_integration import (
    ATTR_BEGIN,
    ATTR_END,
    ATTR_LINES,
    driver_command,
    install_integration,
    integration_status,
    find_github_desktop_git,
    uninstall_integration,
)


class GitIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = self.temp.name
        self.env = dict(os.environ)
        self.env.update({
            "HOME": os.path.join(root, "home"),
            "USERPROFILE": os.path.join(root, "home"),
            "GIT_CONFIG_GLOBAL": os.path.join(root, "global.gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "EXTERNAL_MERGE_TOOLS_INTEGRATION_STATE": os.path.join(root, "state.json"),
        })
        os.makedirs(self.env["HOME"])
        self.unity = os.path.join(root, "Unity 2022.3.62f2", "Editor", "Data", "Tools", "UnityYAMLMerge.exe")
        os.makedirs(os.path.dirname(self.unity))
        with open(self.unity, "wb") as stream:
            stream.write(b"tool")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args, cwd=None):
        return subprocess.run(["git"] + list(args), cwd=cwd, env=self.env, capture_output=True, text=True, check=True).stdout.strip()

    def test_global_install_is_idempotent_and_restores_previous_driver(self):
        self.git("config", "--global", "merge.unityyamlmerge.driver", "previous-driver")
        attrs = os.path.join(self.env["HOME"], ".config", "git", "attributes")
        os.makedirs(os.path.dirname(attrs))
        with open(attrs, "w", encoding="utf-8") as stream:
            stream.write("*.txt text\n")
        first = install_integration(self.unity, env=self.env)
        second = install_integration(self.unity, env=self.env)
        self.assertTrue(first["installed"])
        self.assertTrue(second["installed"])
        self.assertEqual(driver_command(self.unity), self.git("config", "--global", "--get", "merge.unityyamlmerge.driver"))
        with open(attrs, "r", encoding="utf-8") as stream:
            text = stream.read()
        self.assertEqual(1, text.count(ATTR_BEGIN))
        self.assertEqual(1, text.count(ATTR_END))
        self.assertIn("*.txt text", text)
        uninstall_integration(env=self.env)
        self.assertEqual("previous-driver", self.git("config", "--global", "--get", "merge.unityyamlmerge.driver"))
        with open(attrs, "r", encoding="utf-8") as stream:
            text = stream.read()
        self.assertNotIn(ATTR_BEGIN, text)
        self.assertIn("*.txt text", text)

    def test_repo_tracked_and_local_modes(self):
        repo = os.path.join(self.temp.name, "repo")
        os.makedirs(repo)
        self.git("init", repo)
        tracked = install_integration(self.unity, scope="repo", repo_path=repo, attributes_mode="tracked", env=self.env)
        self.assertTrue(tracked["installed"])
        with open(os.path.join(repo, ".gitattributes"), "r", encoding="utf-8") as stream:
            text = stream.read()
        self.assertTrue(all(line in text for line in ATTR_LINES))
        uninstall_integration(scope="repo", repo_path=repo, attributes_mode="tracked", env=self.env)
        local = install_integration(self.unity, scope="repo", repo_path=repo, attributes_mode="local", env=self.env)
        self.assertTrue(local["installed"])
        with open(os.path.join(repo, ".gitattributes"), "r", encoding="utf-8") as stream:
            self.assertNotIn(ATTR_BEGIN, stream.read())
        self.assertIn(os.path.join("info", "attributes"), local["attributes_file"])
        self.assertTrue(integration_status(self.unity, scope="repo", repo_path=repo, attributes_mode="local", env=self.env)["installed"])
        self.assertEqual("scene.unity: merge: unityyamlmerge", self.git("check-attr", "merge", "--", "scene.unity", cwd=repo))

    def test_github_desktop_uses_highest_semantic_version(self):
        local = os.path.join(self.temp.name, "local")
        env = dict(self.env, LOCALAPPDATA=local)
        for version in ("3.5.2", "3.5.12"):
            path = os.path.join(local, "GitHubDesktop", "app-%s" % version, "resources", "app", "git", "cmd", "git.exe")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as stream:
                stream.write(b"git")
        self.assertIn("app-3.5.12", find_github_desktop_git(env))


if __name__ == "__main__":
    unittest.main()
