# Optional default branch rulesets

Set the following in `repo.yaml` to prepare two [GitHub import files](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository#importing-prebuilt-rulesets).
This opt-in is generator metadata. Older versions accept `$meta` and ignore
this request. It never adds rules to `.github/settings.yml` or contacts GitHub.

```yaml
$meta:
  ruleset_templates:
    enabled: true
    required_checks:
      - Unit tests
      - Static analysis
```

Both files target `github.default_branch` (default `main`) and have enforcement
disabled. An administrator reviews and activates them separately. Test the
rules and the release process in a disposable repository first.

- `.github/rulesets/repo-ansible-review.json` requires a PR, a fresh independent
  approval and resolved conversations. Omit `required_checks` for review only.
  Otherwise use exact GitHub Actions check names. A [skipped job](https://docs.github.com/en/pull-requests/reference/status-checks)
  can satisfy a required check. Verify any missing test evidence before approval.
- `.github/rulesets/repo-ansible-history.json` blocks deletion and force pushes.
  It has no bypass, even for release automation.

Before enabling review rules, move direct writers such as semantic-release
and repo-ansible to bot PRs or give trusted default-branch jobs a dedicated
GitHub App. Only in the latter case, set `automation_app_id` under
`ruleset_templates` to that app's numeric ID. This proposes a bypass of the
review ruleset only. It does not install the app or switch workflow credentials.
The shared GitHub Actions app is excluded because other workflows can also
use its token. No app is exempt by default.

Turning generation off leaves previously generated files and live rules alone.
Remove obsolete files in a reviewed PR. Keep enforcement and any temporary
emergency exceptions under independent administrative control.
