# Community submission

## Check the destination

Use `gh` signed in to GitHub and check [the index contribution rules](https://github.com/UiPath/uipath-extensions/blob/main/docs/CONTRIBUTING.md#check-then-submit). Push access allows a branch on the upstream repository. For a public index without push access, let `uip extension submit` plan a PR from the author's GitHub fork. A private repository requires appropriate access. The `uipath` publisher requires upstream write access. External PRs remain subject to the [outside submission policy](https://github.com/UiPath/uipath-extensions/blob/main/docs/REVIEW.md#submissions-from-outside-uipath). UiPath does not merge or list outside nodes until it announces that outside submissions are open, so an outside author's PR waits.

For a first registration, obtain the security contact email. Only for `uipath.<name>` use `maestro-dlg-team@uipath.com` automatically. Explain that the signed-in GitHub account normally becomes the sole initial maintainer. Inspect `Data.Maintainers` and `Data.MaintainersNote`. Later versions keep the default branch's list and require a listed maintainer or upstream writer.

## Preview and approve

```bash
uip extension submit --security-contact "<SECURITY_CONTACT_EMAIL>" --dry-run --output json
```

Omit the contact on later versions unless required. Check `Data.Index`, `Data.Id`, `Data.Version`, `Data.Action`, branch, `Data.Fork` (including any fork creation), registration path, files, removals, skipped paths and reasons, maintainers, warnings and `Data.Checks`. If a required file is missing or the destination differs, stop. Show the plan and wait for explicit approval. Only then repeat the same command without `--dry-run`. A changed plan needs new approval. Verify the resulting PR URL.

For JS/TS the version comes from `package.json`. When `uip extension submit --help` lists `--bump`, preview `--bump patch`, `--bump minor` or `--bump major` with the same dry-run flags. A bare `--bump` is invalid. Patch and minor use the current major line and major uses the newest indexed version. Check the actual proposed version, especially on a first registration or open PR. For Python set `[project].version` in `pyproject.toml` and run `uv lock` before previewing without `--bump`. Resolve downgrades by choosing a valid higher version. Check the local diff after failed or preview runs.

## Maintainers and branches

Use `Data.RegistrationPath` from the dry run. Expect `nodes/<publisher>/<kind>/<name>/registration.yaml`, where kind is `functions`, `agents` or `connectors`. If a client proposes the old layout without a kind, upgrade it and preview again. After the first PR merges, a maintainer may add people by a separately approved PR. Before merge a repeat submit can regenerate the initial list.

Use `gh api users/<GITHUB_LOGIN> --jq .id` for each id. Keep up to 20 lowercase logins.

```yaml
maintainers:
  - login: <GITHUB_LOGIN>
    id: <GITHUB_USER_ID>
```

Never delete or force-push `register/<publisher>__<name>` to resolve a conflict. If a branch exists without an open PR, ask the owner to open it. If someone else owns the PR, have that author update it. For the same author's open PR, preview the update and obtain approval as above. Never tell the user to close a PR to fix a conflict, because closing leaves the `register/<publisher>__<name>` branch in place.
