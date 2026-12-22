# Automatic default branch protection

The [Settings app](https://github.com/repository-settings/app) applies
[repository rulesets](https://github.com/repository-settings/app/blob/master/docs/plugins/rulesets.md)
from `.github/settings.yml`. Its ruleset support is still under development.
Repositories opt in individually. The generator needs no GitHub administration token.

## Before opting in

- **Account for every existing repository ruleset and bypass.** The app
  [matches rulesets by name](https://github.com/repository-settings/app/blob/master/lib/plugins/rulesets.js)
  and [removes unlisted entries](https://github.com/repository-settings/app/blob/master/lib/plugins/diffable.js).
  This option manages the full list, including branch and tag rulesets.
  Use it only where the two generated rulesets can own that list. Keep an
  independent copy of the current configuration and exceptions.
- Keep mandatory organization protections outside repository control. Anyone
  who can land a settings change can influence the controls on future merges.
  Require trusted review of the configuration, generated settings, workflows
  and code ownership. An automated review may miss a policy change.
- Verify the installed app supports rulesets and has the required repository
  permissions. Rehearse initial sync, updates, rollback and automated releases
  in a disposable repository before changing the default branch.
- Move direct writers such as release and generation jobs to bot PRs, or
  switch them to a dedicated GitHub App restricted to trusted jobs. In the
  latter case set `automation_app_id` to its numeric ID under `branch_protection`.
  This exempts the app from review and checks only. It does not provision
  credentials. The shared GitHub Actions app cannot be exempted.

## Opt in

After releasing the generator, set the following in `repo.yaml`:

```yaml
$meta:
  branch_protection:
    manage_all_repository_rulesets: true
    required_checks:
      - Unit tests
      - Static analysis
```

Omit `required_checks` for review alone. Use exact GitHub Actions job names.
Verify that each job runs on the intended PRs and that a failed job blocks
the merge. A missing job can block every PR. A [skipped job](https://docs.github.com/en/pull-requests/reference/status-checks)
can satisfy a required check.

A PR previews generated files. Review and commit the generated settings in
the same PR when direct bot pushes are restricted. Once the settings change
lands on the default branch, either in the merge or in a subsequent generator
commit, the app syncs two active rulesets automatically:

- Require a PR, an independent approval after the latest push, resolved
  conversations and any configured checks on an up-to-date branch.
- Block deletion and force pushes, with no exemptions.

Both rules follow the default branch. No JSON import is needed.
Verify the effective rules in GitHub after sync, including exceptions.
Generation alone does not confirm that the app applied the changes.

## Maintenance and rollback

Change the inputs in `repo.yaml` and review the generated diff. Add project
guidance in `docs/partials/branch-protection.md`. The generator updates its
own `docs/branch-protection.md` and preserves a hand-written guide.

To roll back a change, restore the last reviewed configuration and generated
settings, then verify the sync. Turning off the option omits the `rulesets`
section. It does not delete live rules or the guide. Have an administrator
reconcile remaining rules and exceptions before removing the guide.
