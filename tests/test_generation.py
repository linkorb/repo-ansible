"""Run the real playbook against disposable repositories without contacting GitHub."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import jsonschema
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

    def rules(self, kind):
        path = self.github / "rulesets" / f"repo-ansible-{kind}.json"
        return json.loads(path.read_text())

    def test_default_preview_has_no_write_access(self):
        self.generate()
        self.assertFalse((self.github / "rulesets").exists())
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
        self.assertIn("github.event.repository.default_branch", apply["if"])
        self.assertNotIn("pull_request", apply["if"])

    def test_custom_branch_with_required_checks(self):
        self.config["github"] = {"default_branch": "master"}
        names = ["Unit tests", 'Check "data"']
        self.config["$meta"] = {"ruleset_templates": {"enabled": True, "required_checks": names}}
        self.generate()
        settings = yaml.safe_load((self.github / "settings.yml").read_text())
        self.assertNotIn("rulesets", settings)
        for kind in ("history", "review"):
            ruleset = self.rules(kind)
            self.assertEqual(ruleset["enforcement"], "disabled")
            self.assertEqual(ruleset["bypass_actors"], [])
            self.assertEqual(ruleset["conditions"]["ref_name"]["include"], ["refs/heads/master"])
        review, checks = self.rules("review")["rules"]
        self.assertEqual(review["parameters"]["required_approving_review_count"], 1)
        self.assertTrue(review["parameters"]["dismiss_stale_reviews_on_push"])
        self.assertEqual(checks["parameters"]["required_status_checks"],
                         [{"context": name, "integration_id": 15368} for name in names])

    def test_automation_cannot_bypass_history_protection(self):
        self.config["$meta"] = {"ruleset_templates": {"enabled": True, "automation_app_id": 123456}}
        self.generate()
        self.assertEqual(self.rules("review")["bypass_actors"],
                         [{"actor_type": "Integration", "actor_id": 123456, "bypass_mode": "always"}])
        self.assertEqual([rule["type"] for rule in self.rules("review")["rules"]], ["pull_request"])
        self.assertEqual(self.rules("history")["bypass_actors"], [])
        self.assertEqual({rule["type"] for rule in self.rules("history")["rules"]},
                         {"deletion", "non_fast_forward"})

    def test_reject_invalid_options(self):
        schema = yaml.safe_load((ROOT / "repo.schema.yaml").read_text())
        for invalid in ({"automation_app_id": 15368}, {"automation_app_id": 0},
                        {"required_checks": [" "]}, {"required_checks": ["CI", "CI"]},
                        {"enforcement": "active"}):
            with self.subTest(invalid=invalid), self.assertRaises(jsonschema.ValidationError):
                self.config["$meta"] = {"ruleset_templates": {"enabled": True, **invalid}}
                jsonschema.Draft7Validator(schema).validate(self.config)
