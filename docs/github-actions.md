# Github Actions

What Github permissions to set and how to configure auth for github actions.
Plus some tips and tricks.  Well, some tips at least.

Note: "repo" hereinafter refers to the repo in which the action is run.


## Workflows

### Git Checkout (actions/checkout)

Generated checkouts use a full commit SHA and disable persisted credentials.
Commit checks use the pull request API without checking out code. Workflows that
inspect proposed changes run on `pull_request`. Reserve [`pull_request_target`](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)
for metadata operations such as labels. Never fetch or execute a PR revision
with the base repository's credentials.

### Preview and apply repo-ansible

Changes to `repo.yaml` or `docs/partials/*.md` trigger a read-only preview.
Open the **preview** job log for the generated diff, including new and deleted
files. The job no longer posts a PR comment. It uses the published container,
so release generator changes before merging dependent repository updates.

Only a push to the configured default branch or a manual dispatch on the
actual default branch can commit generated changes. The token is supplied
to the commit step only. If any workflows would change, the job stops before
pushing anything. Regenerate locally and review those changes in a PR.

### Optional default branch rulesets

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

### Semantic Release (codfish/semantic-release-action)

Reads from and writes to the repo.

Set the step's `env.GITHUB_TOKEN` to `secrets.GITHUB_TOKEN` as in the
[action's doc][semantic-release-action-doc]

### PR Labeler

Inspects the commits in a pull-request, and applies a series of labels based on conventional-commits nouns.

The tokens are defined in the `.github/settings.yml` file, with the repo-ansible
template located at `templates/.github/settings.yml.j2`.

### Login to Container Registry ghcr.io (docker/login-action)

Logs in to ghcr, ready for subsequent actions to push and pull container
images.

Set the step's registry, username and password inputs to ghcr.io,
`github.actor` and `secrets.GITHUB_TOKEN` as described in the [action's
doc][checkout-action-doc]

### Build and push (docker/build-push-action)

Builds container images and pushes them to the logged-in container registry.

No auth config needed, but when building PHP app containers don't forget to set
build-args like `PACKAGIST_TOKEN` set to `secrets.PACKAGIST_TOKEN`.  The repo
needs access to (and most likely already has access to) the secret set at the
Organisation level.  See it at the repo Settings > Secrets & Variables >
Actions > Secrets (tab) > Organization secrets section.

### Cleanup packages (actions/delete-package-versions)

Deletes old versions of packages (container images) from ghcr.io

No auth config needed - uses [Automatic token authentication][auto-token-auth]
to login to the Container Registry - just ensure the repo has Admin role for
the package it wants to delete.


## Follow-up workflows

The generated parent workflows call your own workflows by file name
(`.yaml` or `.yml`):

| Your file | Called from                 | When                                | Parent generated when                    |
|-----------|-----------------------------|-------------------------------------|------------------------------------------|
| `1x-*`    | `10-review.yaml`            | after `commit-conventions` succeeds | `github.workflows.review` (default on) or `github.features.sdlc_workflows` |
| `3x-*`    | `30-release-and-build.yaml` | after `build` succeeds              | `github.features.sdlc_workflows`         |
| `9x-*`    | `90-cleanup.yaml`           | after `cleanup` succeeds            | `github.features.sdlc_workflows`         |

`sdlc_workflows` applies to application, library, symfony-bundle, PHP and
Node.js repos.

A numbered file is called only if its `on:` includes `workflow_call` (a
**sub-workflow**). It runs with the parent's trigger and secrets
(`secrets: inherit`) and receives no inputs, so it must not declare required
inputs without defaults. A file that also declares its own triggers runs
twice: once on its own and once as a follow-up. Any other numbered file is
**standalone**: repo-ansible leaves it alone and it runs on its own triggers.

Review follow-ups that inherit secrets are skipped on fork and Dependabot
PRs, including maintainer reruns. Choose a standalone `pull_request` workflow
with read-only permissions for checks that can run without secrets or should
run only for certain paths. Keep write-token and secret sharing disabled for
private fork PRs.


## Permissions

This section shows what github permissions to change when using particular
authentication tokens in actions.

### `secrets.GITHUB_TOKEN` and `github.token`

Actions accessing the repo: When using this token, no permissions need be set
for actions accessing the repo.  The privileges are [documented
here][auto-token-auth].

Actions accessing the ghcr Container registry: The token can be used to login
to ghcr.io (say, with username=$github.actor), but package permissions
determine what the login is permitted to access.

In the "Manage Actions access" section of the package settings, add the repo
and give it one of the Roles:
    - Read: can pull the package
    - Write: can pull and push the package
    - Admin: can pull, push and delete versions of the package A common scheme
      is to give the repo the Admin role over its own package and Read over
other packages it uses (e.g. php-docker-base).


## Tips

### Workflow

- Conditionally run steps: set job-level environment variables and use them
  with the step "if:" ([source][using-encrypted-secrets-in-a-workflow]).

### Github Permissions

- Minimal `GITHUB_TOKEN` privileges: Use the privileges key at workflow or job
  level to set minimal set of privs (priv not set = no access; except metadata
which = read)

- Pull the php-docker-base container image:  In actions that build container
  images based on php-docker-base, add the repo to the "Manage Actions access"
section of the [php-docker-base package settings][php-docker-base-pkg-settings]
and give it the Read role.


[using-encrypted-secrets-in-a-workflow]: <https://docs.github.com/en/actions/security-guides/encrypted-secrets#using-encrypted-secrets-in-a-workflow>
[auto-token-auth]: <https://docs.github.com/en/actions/security-guides/automatic-token-authentication>
[php-docker-base-pkg-settings]: <https://github.com/orgs/linkorb/packages/container/php-docker-base/settings>
[semantic-release-action-doc]: <https://github.com/codfish/semantic-release-action/tree/main#basic-usage>
[checkout-action-doc]: <https://github.com/docker/login-action#github-container-registry>
