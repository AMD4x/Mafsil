#!/usr/bin/env python3
"""Regression coverage for maintenance isolation, legal coverage and recovery."""
import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import licenses
import publish_dependencies as publish
import update_dependencies as update


class UpdateTests(unittest.TestCase):
    def test_stable_releases_only_and_no_downgrades(self):
        releases = [{"version": "go1.27.4", "stable": True},
                    {"version": "go1.28rc1", "stable": False},
                    {"version": "go1.29.0", "stable": False},
                    {"version": "go1.26.10", "stable": True}]
        self.assertEqual(update.select_go(releases, "1.27.3"), "1.27.4")
        self.assertEqual(update.select_go(releases, "1.28.1"), "1.28.1")
        with self.assertRaises(ValueError):
            update.select_go([], "1.27.3")

    def test_go_version_must_be_exact(self):
        for value in ("1.27", "1.27.x", "1.28rc1", "latest", "1.27.4\nother"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                update.version_key(value)

    def test_wrong_toolchain_does_not_modify_files(self):
        with mock.patch.object(sys, "argv", ["update", "--go-version", "1.27.4"]), \
                mock.patch.object(update, "current_go", return_value="1.27.3"), \
                mock.patch.object(update.subprocess, "check_output", return_value="go1.27.3"), \
                mock.patch.object(update, "run") as run, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                update.main()
            run.assert_not_called()

    def test_failed_update_cannot_generate_notices(self):
        calls = []
        def run(*args):
            calls.append(args)
            if args[:2] == ("go", "get"):
                raise subprocess.CalledProcessError(1, args)
        with mock.patch.object(sys, "argv", ["update", "--go-version", "1.27.4"]), \
                mock.patch.object(update, "current_go", return_value="1.27.3"), \
                mock.patch.object(update.subprocess, "check_output", return_value="go1.27.4"), \
                mock.patch.object(update, "run", side_effect=run):
            with self.assertRaises(subprocess.CalledProcessError):
                update.main()
        self.assertFalse(any("scripts/licenses.py" in call for call in calls))


class NoticeTests(unittest.TestCase):
    def test_union_of_platform_modules_and_exact_runtime(self):
        with tempfile.TemporaryDirectory(prefix="mafsil-notices-") as scratch:
            root = pathlib.Path(scratch)
            (root / "LICENSE").write_text("runtime legal text", encoding="utf-8")
            for name in ("windows", "linux"):
                (root / name).mkdir()
                (root / name / "LICENSE").write_text(name + " legal text", encoding="utf-8")
            targets = []
            def command(args, **kwargs):
                if args[:2] == ["go", "list"]:
                    target = kwargs["env"]["GOOS"]
                    targets.append(target + "/" + kwargs["env"]["GOARCH"])
                    return json.dumps({"Module": {"Path": "example.com/" + target,
                                                  "Dir": str(root / target), "Version": "v1.2.3"}})
                return str(root) if args[-1] == "GOROOT" else "go1.27.4"
            with mock.patch.object(licenses.subprocess, "check_output", side_effect=command):
                result = licenses.generate()
            self.assertEqual(targets, list(licenses.TARGETS))
            self.assertEqual(result.count("## example.com/linux v1.2.3"), 1)
            self.assertIn("windows legal text", result)
            self.assertIn("linux legal text", result)
            self.assertIn("Go standard library/runtime go1.27.4", result)

    def test_upstream_legal_text_is_literal(self):
        result = licenses.render_notices([("module", "", "a ``` b\n**literal**")])
        self.assertIn("````text\na ``` b\n**literal**\n````", result)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = tempfile.TemporaryDirectory(prefix="mafsil-maintenance-")
        self.addCleanup(self.fixture.cleanup)
        self.root = pathlib.Path(self.fixture.name)
        self.github_output = self.root / "github-output"
        self.artifact = self.root / "artifact"
        self.artifact.mkdir()
        for name in publish.FILES:
            (self.artifact / name).write_text("validated data", encoding="utf-8")
        self.base, self.head, self.previous = "a" * 40, "b" * 40, "c" * 40
        self.commands = []
        self.api = []
        self.pulls = []
        self.remote = ""
        self.remote_tree = "old-tree"
        self.author = publish.BOT
        self.remote_files = list(publish.FILES)
        self.runs = []
        self.main = self.base
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(publish, "ROOT", self.root).start()
        mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "owner/repo", "BASE_SHA": self.base,
                                   "UPDATE_DIR": str(self.artifact), "RUNNER_TEMP": str(self.root),
                                   "GITHUB_OUTPUT": str(self.github_output),
                                   "GH_TOKEN": "test-token"}).start()
        mock.patch.object(publish, "output", side_effect=self.output).start()
        mock.patch.object(publish, "gh_json", side_effect=self.gh_json).start()
        mock.patch.object(publish.subprocess, "run", side_effect=self.run_command).start()

    def output(self, *args, **kwargs):
        self.commands.append(args)
        if args[:2] == ("git", "rev-parse"):
            return "new-tree" if args[-1] == "HEAD^{tree}" else (self.head if self.committed else self.base)
        return ""

    committed = False

    def run_command(self, args, **kwargs):
        self.commands.append(tuple(args))
        if "commit" in args:
            self.committed = True
        if args[:2] == ["git", "push"]:
            self.assertIn("--force-with-lease=refs/heads/" + publish.BRANCH + ":" + self.remote, args)
            self.assertNotIn("test-token", " ".join(args))

    def gh_json(self, *args):
        self.api.append(args)
        if args[0] == "run":
            return self.runs
        path = next(arg for arg in args if arg.startswith("repos/"))
        if path.endswith("/pulls"):
            return [self.pulls]
        if "/matching-refs/" in path:
            return [{"ref": "refs/heads/" + publish.BRANCH, "object": {"sha": self.remote}}] if self.remote else []
        if "/commits/" in path:
            return {"author": {"login": self.author},
                    "commit": {"tree": {"sha": self.remote_tree}, "message": publish.MESSAGE},
                    "files": [{"filename": name} for name in self.remote_files]}
        return {"object": {"sha": self.main}}

    def existing(self):
        self.remote = self.previous
        self.pulls = [{"state": "open", "user": {"login": publish.BOT},
                       "head": {"repo": {"full_name": "owner/repo"}}}]

    def test_first_publication_pushes_one_branch_and_dispatches_ci(self):
        publish.main()
        self.assertEqual(self.github_output.read_text(encoding="utf-8"), f"head={self.head}\n")
        self.assertTrue(any(cmd[:3] == ("gh", "pr", "create") for cmd in self.commands))
        self.assertTrue(any(cmd[:4] == ("gh", "workflow", "run", "ci.yml") for cmd in self.commands))

    def test_identical_tree_recovers_missing_dispatch_without_duplicate_pr(self):
        self.existing()
        self.remote_tree = "new-tree"
        publish.main()
        self.assertEqual(self.github_output.read_text(encoding="utf-8"), f"head={self.previous}\n")
        self.assertFalse(any(cmd[:2] == ("git", "push") or cmd[:3] == ("gh", "pr", "create") for cmd in self.commands))
        self.assertTrue(any(cmd[:4] == ("gh", "workflow", "run", "ci.yml") for cmd in self.commands))
        self.assertIn(self.previous, next(args for args in self.api if args[0] == "run"))

    def test_successful_ci_is_not_dispatched_twice(self):
        self.existing()
        self.remote_tree = "new-tree"
        self.runs = [{"status": "completed", "conclusion": "success"}]
        publish.main()
        self.assertFalse(any(cmd[:3] == ("gh", "workflow", "run") for cmd in self.commands))

    def test_push_without_pr_recovers_pr_creation_and_ci_dispatch(self):
        self.existing()
        self.pulls = []
        self.remote_tree = "new-tree"
        publish.main()
        self.assertFalse(any(cmd[:2] == ("git", "push") for cmd in self.commands))
        self.assertTrue(any(cmd[:3] == ("gh", "pr", "create") for cmd in self.commands))
        self.assertTrue(any(cmd[:4] == ("gh", "workflow", "run", "ci.yml") for cmd in self.commands))

    def test_running_ci_is_not_dispatched_twice(self):
        self.existing()
        self.runs = [{"status": "in_progress", "conclusion": ""}]
        publish.main()
        self.assertFalse(any(cmd[:3] == ("gh", "workflow", "run") for cmd in self.commands))

    def test_failed_ci_can_be_retried(self):
        self.existing()
        self.remote_tree = "new-tree"
        self.runs = [{"status": "completed", "conclusion": "failure"}]
        publish.main()
        self.assertTrue(any(cmd[:4] == ("gh", "workflow", "run", "ci.yml") for cmd in self.commands))

    def test_foreign_author_and_unowned_branch_are_rejected(self):
        self.existing()
        self.author = "human"
        with self.assertRaises(ValueError):
            publish.main()
        self.pulls = []
        self.author = publish.BOT
        self.remote_files = [".github/workflows/ci.yml"]
        with self.assertRaises(ValueError):
            publish.main()
        self.assertFalse(any(cmd[:2] == ("git", "push") for cmd in self.commands))

    def test_lease_failure_never_creates_pr_or_dispatches_ci(self):
        self.existing()
        real_run = self.run_command
        def reject_push(args, **kwargs):
            if args[:2] == ["git", "push"]:
                raise subprocess.CalledProcessError(1, args)
            return real_run(args, **kwargs)
        with mock.patch.object(publish.subprocess, "run", side_effect=reject_push), self.assertRaises(subprocess.CalledProcessError):
            publish.main()
        self.assertFalse(any(cmd[:2] == ("gh", "pr") or cmd[:2] == ("gh", "workflow") for cmd in self.commands))

    def test_stale_base_never_pushes(self):
        self.main = "d" * 40
        with self.assertRaises(ValueError):
            publish.main()
        self.assertFalse(any(cmd[:2] == ("git", "push") for cmd in self.commands))

    def test_artifact_cannot_supply_executable_workflow_or_script(self):
        (self.artifact / "security.py").write_text("untrusted", encoding="utf-8")
        with self.assertRaises(ValueError):
            publish.main()
        self.assertEqual(self.commands, [("git", "rev-parse", "HEAD")])


if __name__ == "__main__":
    unittest.main()
