"""Run with python3 -m unittest discover -s tests after installing repo-ansible."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml
from jsonschema import Draft7Validator


ROOT = Path(__file__).resolve().parents[1]


class ReleasePathsTest(unittest.TestCase):
    def test_only_default_branch_push_is_filtered(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            workflows = project / ".github/workflows"
            workflows.mkdir(parents=True)
            (workflows / "31-deploy.yaml").write_text("on: workflow_call\n")
            config = {
                "name": "example",
                "description": "Release filter fixture",
                "type": "php-web",
                "codeowners": [{"pattern": "*", "owners": ["@example"]}],
                "github": {"default_branch": "master", "features": {"sdlc_workflows": True}},
            }

            def generate():
                (project / "repo.yaml").write_text(yaml.safe_dump(config))
                result = subprocess.run(
                    ["ansible-playbook", "-i", "localhost,", str(ROOT / "apply.yaml")],
                    cwd=project, env={**os.environ, "PWD": str(project)},
                    capture_output=True, text=True,
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                # BaseLoader keeps the GitHub Actions key "on" as a string.
                workflow = workflows / "30-release-and-build.yaml"
                return yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)

            original = generate()
            self.assertEqual({"branches": ["master"]}, original["on"]["push"])
            self.assertIn("workflow_dispatch", original["on"])
            self.assertEqual("build", original["jobs"]["deploy-followup"]["needs"])

            # Adopting the release filter also regenerates Docker and devcontainer files.
            local_files = [".dockerignore", ".devcontainer/docker-compose.yml", ".devcontainer/devcontainer.json"]
            for path in local_files:
                self.assertTrue((project / path).is_file())
                (project / path).write_text("local changes\n")
            config["omit_files"] = local_files
            patterns = ["tests/**", "phpunit.xml.dist", "**/test files/*.yml", "true"]
            config["github_workflows"] = {"release": {"ignore_paths": patterns}}
            filtered = generate()
            self.assertEqual(patterns, filtered["on"]["push"].pop("paths-ignore"))
            self.assertEqual(original, filtered)
            for path in local_files:
                self.assertEqual("local changes\n", (project / path).read_text())

            config["github_workflows"]["release"]["ignore_paths"] = []
            self.assertEqual(original, generate())

    def test_invalid_filters(self):
        schema = yaml.safe_load((ROOT / "repo.schema.yaml").read_text())
        release = schema["properties"]["github_workflows"]["properties"]["release"]
        validator = Draft7Validator(release)
        for value in ("tests/**", [False], [""], ["/tests/**"], ["!src/**"], ["a\nb"]):
            with self.subTest(value=value):
                self.assertFalse(validator.is_valid({"ignore_paths": value}))
