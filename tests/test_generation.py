"""Run the real playbook against disposable repositories without contacting GitHub."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class GenerationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.github = self.repo / ".github"
        self.config = {"name": "sample", "description": "CI fixture", "type": "other", "codeowners": []}

    def generate(self):
        (self.repo / "repo.yaml").write_text(yaml.safe_dump(self.config))
        run = subprocess.run(
            ["ansible-playbook", "-i", "localhost,", str(ROOT / "apply.yaml")],
            cwd=self.repo, env={**os.environ, "PWD": str(self.repo)},
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        self.assertEqual(run.returncode, 0, run.stdout)

    def test_default_preview_has_no_write_access(self):
        self.generate()
        text = (self.github / "workflows/auto-run-repo-ansible.yaml").read_text()
        workflow = yaml.safe_load(text)
        triggers = workflow[True]  # PyYAML reads the unquoted 'on' key as True.
        self.assertIn("pull_request", triggers)
        self.assertNotIn("pull_request_target", triggers)
        self.assertEqual(triggers["push"]["branches"], ["main"])
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        preview = workflow["jobs"]["preview"]
        self.assertNotIn("permissions", preview)
        self.assertEqual(preview["if"], "github.event_name == 'pull_request'")
        self.assertFalse(preview["steps"][0]["with"]["persist-credentials"])
        self.assertNotIn("github.token", str(preview))
        apply = workflow["jobs"]["apply"]
        self.assertEqual(apply["permissions"], {"contents": "write"})
        self.assertEqual(apply["if"], "github.event_name != 'pull_request'")

    def test_secret_inheriting_followups_exclude_forks(self):
        workflows = self.github / "workflows"
        workflows.mkdir(parents=True)
        (workflows / "11-tests.yaml").write_text("on: workflow_call\n")
        self.generate()
        review = yaml.safe_load((workflows / "10-review.yaml").read_text())
        self.assertIn("pull_request", review[True])
        self.assertNotIn("pull_request_target", review[True])
        followup = review["jobs"]["tests-followup"]
        self.assertEqual(followup["secrets"], "inherit")
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", followup["if"])
