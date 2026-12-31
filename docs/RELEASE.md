# Releasing the skills packages

The complete default tree is published as **`@uipath/skills`**, versioned in lockstep with **`@uipath/cli`** so a given CLI release always resolves to a compatible skills package. Every directory under `skill-flavors/` also builds a marker-free package at the same version. Flavor publication is deliberately separate from the established default-package release path.

> **Release gate.** Every npmjs publish (`preview`, `latest`) waits for the
> Azure DevOps release gate (`.pipelines/release-gate.yml`), which runs the
> per-release FOSSA scan (blocking for `latest`) and the sensitive-content scan
> of the packed tarball (blocking for every channel; same
> `scripts/check-sensitive-content.py` as the PR check). A gate failure stops the publish — there is
> no ungated fallback. `dev` builds on GitHub Packages skip the gate, and
> flavor packages ship no `hooks/` at all. Package integrity on npmjs is the
> `--provenance` attestation; the hooks are Node scripts (`hooks/*.mjs`) and
> carry no per-file signature (the retired PowerShell hooks were
> Authenticode-signed by this same gate). To exercise the whole path, publish
> a `preview`: those versions are disposable and no un-tagged install ever
> resolves them.

## Version model

`package.json` `version` is the **single source of truth** for every generated npm package. `scripts/sync-version.mjs` derives these manifests from it (do not edit by hand):

| File | Field | Purpose |
|------|-------|---------|
| `version-manifest.json` | `skillsVersion`, `targetCli` | CLI↔skills pairing record |
| `.claude-plugin/plugin.json` | `version` | Claude Code plugin version — always equals `package.json`'s base `M.N.P` (pre-release suffix stripped) — the canonical plugin version |
| `.claude-plugin/marketplace.json` | `plugins[0].version` | Always equals `plugin.json` `version` |
| `.codex-plugin/plugin.json` | `version` | Codex plugin version — always equals `plugin.json` `version` |
| `.agents/plugins/marketplace.json` | `plugins[0].version` | Codex marketplace index — always equals `plugin.json` `version` |
| `.cursor-plugin/plugin.json` | `version` | Cursor plugin version — always equals `plugin.json` `version` |
| `gemini-extension.json` | `version` | Gemini CLI extension version — always equals `plugin.json` `version`. Gemini detects updates from git commits or GitHub Releases; this field is shown in the gallery and `gemini extensions list` |

### One version line

All channels carry `package.json`'s version; the pre-release channels (`dev`, `preview`) add a stamp that is never committed:

| Package or manifest | Channel | Registry | Version | Cadence |
|---------------------|---------|----------|---------|---------|
| `@uipath/skills` | `latest` | npmjs | `M.N.<release>` | per stable release — what the CLI pins |
| `@uipath/skills` | `preview` | npmjs | `M.N.<release>-preview.<run>` | per push to `release/v*`, or preview dispatch |
| `@uipath/skills` | `dev` | GitHub Packages | `M.N.<release>-dev.<run>` | per push to `main`, or dev dispatch |
| `@uipath/skills-studioweb` | `stable` | GitHub Packages | `M.N.<release>-stable.<sprint>` | per Autopilot sprint cut, from the commit Autopilot alpha validated |
| `@uipath/skills-studioweb` | `preview` | GitHub Packages | `M.N.<release>-preview.<run>` | per push to `release/v*`, or preview dispatch |
| `@uipath/skills-studioweb` | `dev` | GitHub Packages | `M.N.<release>-dev.<run>` | per push to `main`, or dev dispatch |
| plugin manifests (`.claude-plugin/plugin.json`, `marketplace.json`, `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `.cursor-plugin/plugin.json`, `gemini-extension.json`) | — | — | `M.N.<release>` (base version, no pre-release suffix) | per `package.json` bump — drives Claude Code / Codex / Cursor plugin auto-update |

`sync-version.mjs` enforces the line: the plugin version always equals `package.json`'s base `M.N.P` — there is **no independent plugin patch counter**. It **refuses to downgrade** (plugin auto-update never goes backwards, so a reverted `package.json` would freeze users), and it strips pre-release suffixes so the `dev`/`preview` stamps from `publish.yml` never land in the plugin manifests. Both marketplace indexes (`.claude-plugin/marketplace.json` for Claude Code, `.agents/plugins/marketplace.json` for Codex), the Codex plugin, the Cursor plugin, and the Gemini extension versions must always equal the plugin version exactly. `--check` fails on any violation, so a hand-bumped plugin manifest cannot drift the line. To bump the plugin version, bump `package.json` and run the sync — that is the only lever.

Run after any version change:

```bash
npm run version:sync      # rewrite derived manifests from package.json
npm run version:check     # CI guard — non-zero exit if drifted
node scripts/sync-version.mjs --list-paths   # the file set this script owns
```

`--list-paths` prints `package.json` plus every derived manifest, one
repo-relative path per line. `sprint-release-cut.yml` stages exactly that set
when it commits a bump, so adding a channel to `PATHS` is picked up by release
automation with no second edit — a hardcoded `git add` list is what dropped
`.cursor-plugin/plugin.json` from the 1.201 cut.

`version:check` runs in two places. The `Validate version sync` job (`fast-checks.yml`) runs it on every
pull request, so drift fails pre-merge. The `guard` job in `publish.yml` runs it
again on merge; because every publish job declares `needs: [guard]`, a single
stale manifest blocks `dev`, `preview`, and every flavor package at once — with
no failure louder than nothing shipping. **A PR that adds a new derived manifest
to `PATHS` in `sync-version.mjs` must run `npm run version:sync` as its last
step before merge**, or it lands the stale value together with the check that
rejects it. Staging in release automation needs no matching edit — it reads
`--list-paths`.

### Why lockstep with the CLI

The version line mirrors the CLI's `MAJOR.MINOR` (e.g. CLI `1.197.x` → skills `1.197.x`). `version-manifest.json.targetCli` records the matching line as `^MAJOR.MINOR.0`. The CLI pins this line, so it never pulls a skills package from a different minor.

> **The CLI resolves `@uipath/skills` from npm, matched to its own minor line.** `uip skills install` lists the published versions and picks the one matching the CLI's `MAJOR.MINOR` (`packages/cli/src/commands/skills/contentStore.ts` → `fetchMatchingSkillsPackageInfo` / `pickMatchingSkillsVersion`, registry `registry.npmjs.org`), then fetches that tarball into the content store. So a given CLI release always resolves a compatible skills package and the loop this section describes is closed — for the `uip skills install` **content** path. The Claude Code / Codex plugin marketplace is a **separate** channel (a git ref, not the npm package); its manifests carry the package version, so bumping `package.json` (plus `version:sync`) is what drives plugin auto-update.

### Flavor package convention

There is no package registry file. The source directory is the package identity:

| Source | npm package |
|--------|-------------|
| canonical `skills/` | `@uipath/skills` |
| `skill-flavors/studioweb/` | `@uipath/skills-studioweb` |
| `skill-flavors/<flavor>/` | `@uipath/skills-<flavor>` |

`npm run skills:pack` discovers every flavor, builds complete files first, stages the packages under `build/packages/`, and creates verified tarballs under `build/npm/`. The default package preserves the existing hooks, commands, plugin metadata, and assets, but its `skills/` directory comes from the marker-free `build/skills/default` tree. Every custom package contains the complete canonical skill catalog with its sparse flavor replacements applied, plus minimal package/legal metadata and `assets/skill-status.json`, the lifecycle status hosts read per skill (the rest of `assets/` stays default-only). Custom manifests omit `package.json.repository` and pin both the default and `@uipath` scoped registry to `https://npm.pkg.github.com/`; the scoped pin prevents an ambient `@uipath` npmjs setting from redirecting an ordinary publish. The default manifest and root publishing behavior remain unchanged.

The established repository-root commands remain supported. Normal `npm pack` builds exactly one marker-free `@uipath/skills` default tarball, and normal `npm publish` publishes that default package using the caller's registry, tag, access, and provenance flags. A `prepack`/`postpack` transaction temporarily activates the composed default tree and restores the exact canonical `skills/` source afterward. If npm fails or is interrupted between those steps and `build/.root-pack-transaction` remains, confirm the original npm process has ended, run `npm run skills:recover`, and retry. Recovery restores canonical sources; unexpected overlay edits are preserved under `build/.root-pack-recovery-*` and make recovery exit nonzero for explicit review. Do not use `--ignore-scripts` for source-repository packaging because that npm option deliberately bypasses composition. The default jobs in `publish.yml` retain these root `npm publish` commands and never run the all-flavor package loop.

All generated packages use the root `package.json` version. Adding a valid `skill-flavors/<new-flavor>/` directory with at least one sparse override therefore makes `@uipath/skills-<new-flavor>` buildable without changing composer code, npm scripts, or validation CI. It does **not** publish the new package automatically. Each published flavor needs an explicit caller and reviewed registry/channel policy; GitHub Packages `dev`/`preview` callers reuse the generic flavor publisher.

Studio Web is the first explicit caller of the generic flavor publisher. `publish.yml` calls `.github/workflows/publish-skill-flavor.yml` with `flavor: studioweb` in the same workflow run so both paths derive the same stamped version from `github.run_number`. The reusable workflow accepts a flavor and channel, validates the flavor, derives `@uipath/skills-<flavor>` through the composer package-name contract, builds all packages, and selects exactly one tarball with the expected name, flavor, and version. It scans that exact archive for flavor markers and publishes only the selected path. Every flavor publish records the built commit as `gitHead` in the package manifest. The reusable workflow is GitHub Packages-only and accepts `dev`, `preview`, or `stable`. Studio Web also gets a `stable` channel on GitHub Packages, named `<base>-stable.<sprint>`: the Autopilot sprint cut triggers `.github/workflows/publish-studioweb-stable.yml` with the commit behind the dev build Autopilot alpha validated (`gh workflow run publish-studioweb-stable.yml --ref main -f commit=<sha> -f version=<base>-stable.<sprint>`). That run builds exactly that commit, which must be on `main`, publishes the given version without stamping, and requires `<base>` to be that commit's `package.json` version. A second cut in the same sprint, while `package.json` is still on the same base, appends a counter (`<base>-stable.<sprint>.1`, which semver sorts above `<base>-stable.<sprint>`); npm versions are immutable, so the first name cannot be reused. The dispatch runs only from `main`. Studio Web still never reaches npmjs or `latest`. To evaluate or debug what Studio Web ships rather than `main`, start from the commit the stable records: `npm view @uipath/skills-studioweb@<version> gitHead --registry https://npm.pkg.github.com` gives the `skillsRef` for the coder-eval Studio Web harness. Its only job is skipped unless the repository variable `ENABLE_SKILL_FLAVOR_PUBLISH` equals exactly `true`; this leaves every default-package job unchanged.

### One-time Internal package bootstrap

Registry routing does not set GitHub package visibility. Keep `ENABLE_SKILL_FLAVOR_PUBLISH` absent or false until an organization owner or package administrator completes this sequence for every flavor with an explicit publish caller:

1. Build the hardened artifacts with `npm run skills:pack`. Confirm the selected custom tarball pins both `publishConfig.registry` and `publishConfig["@uipath:registry"]` to GitHub Packages and has no `repository` field.
2. Authenticate locally with a classic GitHub PAT that has `read:packages` and `write:packages` (and UiPath SSO authorization when required):
   ```bash
   npm login --scope=@uipath --auth-type=legacy --registry=https://npm.pkg.github.com
   ```
3. Create the package with one explicitly routed bootstrap publication. Use the exact filename printed by `skills:pack`, never a wildcard:
   ```bash
   npm publish ./build/npm/uipath-skills-studioweb-<version>.tgz \
     --registry=https://npm.pkg.github.com \
     --tag bootstrap \
     --access restricted
   ```
4. In the UiPath organization package settings, change `@uipath/skills-studioweb` to **Internal** and add `UiPath/skills` under **Manage Actions access** with **Write** access. Confirm that access is not inherited from the public source repository; if the package is linked and the inheritance control is present, disable inheritance or unlink the repository.
5. Only after verifying those settings, set the repository Actions variable `ENABLE_SKILL_FLAVOR_PUBLISH=true`. Normal `dev` and `preview` flavor jobs may then run with `GITHUB_TOKEN`. Log out of the local registry session when finished.

The variable is a global, operator-controlled fail-closed switch for custom flavor publication; it does not query or enforce live GitHub visibility. Before merging a caller for another new flavor, unset or set it to false, bootstrap every newly called package as Internal, and then re-enable it. Never use the existing automatic action for first creation from this public repository, and never set a custom flavor package to Public.

## Publishing tracks (`.github/workflows/publish.yml`)

Registry follows channel — you pick a channel, not a registry.

| Package | Trigger | Channel | Registry | dist-tag | Version | Provenance |
|---------|---------|---------|----------|----------|---------|------------|
| default | push to `main` (normally a merge) | `dev` | GitHub Packages | `dev` | `<base>-dev.<run_number>` | no¹ |
| default | push to `release/v*` (normally a merge) | `preview` | npmjs | `preview`² | `<base>-preview.<run_number>` | yes |
| default | `workflow_dispatch` (channel: `dev`) | `dev` | GitHub Packages | `dev` | `<base>-dev.<run_number>` | no¹ |
| default | `workflow_dispatch` (channel: `preview`) | `preview` | npmjs | `preview`² | `<base>-preview.<run_number>` | yes |
| default | `workflow_dispatch` (channel: `latest`) | `latest` | npmjs | `latest`³ | `package.json` version | yes |
| Studio Web | push to `main` or dispatch `dev` | `dev` | GitHub Packages | `dev` | `<base>-dev.<run_number>` | no¹ |
| Studio Web | dispatch `publish-studioweb-stable.yml` (commit, version) | `stable` | GitHub Packages | `stable` | `<base>-stable.<sprint>` | no¹ |
| Studio Web | push to `release/v*`, or dispatch `preview` from `main` or `release/*` | `preview` | GitHub Packages | `preview` | `<base>-preview.<run_number>` | no¹ |

¹ GitHub Packages does not support npm provenance attestations; only the npmjs channels are signed.

² Only the **highest** release line takes the bare `preview` tag. A lower line publishes to `preview-v<M.N>` instead — see [Which line owns `preview`](#which-line-owns-preview).

³ Only the **highest** stable line takes `latest`. A stable hotfix on an older line publishes to `latest-v<M.N>` instead.

**Two default-package channels publish automatically** (mirroring `UiPath/cli`): every push to `main` (normally a merge) publishes a default `dev` build to GitHub Packages, and every push to a `release/v*` branch publishes a default `preview` build to npmjs. When the custom-package gate is enabled after bootstrap, the same run invokes the isolated Studio Web publisher for its GitHub Packages `dev` or `preview` counterpart. `latest` (stable) is published **only** for the default package by an explicit `channel=latest` dispatch — there is no `release:` trigger, so creating a GitHub Release does not publish anything. `npm install @uipath/skills` (no tag, from npmjs) always resolves the last stable release. The `preview`/`dev` version suffix (`<base>-preview.<run_number>` / `<base>-dev.<run_number>`) matches the CLI's stamping scheme exactly.

### Cutting a preview

**Every push to a `release/v*` branch auto-publishes a preview** (normally after a merge; see the tracks table) — this is the normal path, mirroring `UiPath/cli`. To cut one ad hoc from `main` or a `release/*` branch, dispatch with channel `preview`:

```bash
gh workflow run publish.yml --ref release/v<minor> -f channel=preview
```

Either way the default job stamps `<base>-preview.<run_number>` (never committed), runs `sync-version.mjs`, and publishes to npmjs with `--provenance` via the same OIDC job as `latest`. When the custom-package gate is enabled, the isolated Studio Web job derives the identical version and publishes it to the GitHub Packages `preview` tag without provenance. Each run gets a unique version from `run_number`.

#### Which line owns `preview`

Two release lines are live whenever one is stabilizing and the next has been cut. `publish.yml` gives the bare `preview` tag to the **highest** line only; a lower line publishes to `preview-v<M.N>`:

| Publishing line | vs. current `preview` | dist-tag | Consume with |
|---|---|---|---|
| `release/v1.202` | higher or equal | `preview` | `npm install @uipath/skills@preview` |
| `release/v1.201` | lower | `preview-v1.201` | `npm install @uipath/skills@preview-v1.201` |

The tag is chosen at publish time by comparing `package.json`'s base version against whatever `preview` currently resolves to, so `npm publish --tag` never has to be undone. If the package has never been published (E404) the job takes `preview`. If the registry is unreachable the job **fails**: falling back to `preview` handed the tag to whichever line published during the outage.

> Without this, the tag followed **publish order** rather than version. On 2026-09-06 run 637 (`release/v1.201`) landed after run 635 (`release/v1.202`) and pointed `preview` at the older line. A promoted line makes it routine: every `M.N.x` hotfix push would take `preview` off the newer line.

Studio Web's GitHub Packages `preview` tag is still unconditional — it has the same ordering exposure between two live lines.

`latest` follows the same rule: a `channel=latest` publish on an older line than the current `latest` publishes to `latest-v<M.N>`, so a stable hotfix on that line ships (the CLI on `M.N` resolves it by version) without pointing untagged installs back at it. A version not higher than its tag's current one is refused.

### The `dev` channel (GitHub Packages)

Every push to `main` (normally a merge) publishes `@uipath/skills@<base>-dev.<run_number>` to **GitHub Packages** under the `dev` dist-tag. `dev` publishes from `main` only, so the tag never moves back to a release line. After the custom-package gate is enabled, it also publishes `@uipath/skills-studioweb@<base>-dev.<run_number>` through the isolated called workflow. Both paths use the built-in `GITHUB_TOKEN` (`packages: write`) and carry no provenance because GitHub Packages does not support it. Consume the default from GitHub Packages with `npm install @uipath/skills@dev`. Publishes are serialized by effective channel: a `main` push and manual `dev` dispatch share `publish-dev`, a `release/v*` push and manual `preview` dispatch share `publish-preview`, and manual `latest` uses `publish-latest`. Equivalent automatic and manual runs therefore cannot race on the same dist-tag. A newer run in a group cancels the one queued behind it; because `dev` is `main`-only and the sprint cut dispatches only `preview`, a push to `main` cannot cancel the cut's run. Start a new publish with `gh workflow run publish.yml --ref main -f channel=dev` after enabling the gate.

### Registry routing

Both released packages are under the **`@uipath` scope**. There is no committed root `.npmrc`: the established default jobs continue to configure their scoped registry dynamically so `dev` can target GitHub Packages while `preview` and `latest` target npmjs. Generated custom manifests instead pin both `publishConfig.registry` and `publishConfig["@uipath:registry"]` to `https://npm.pkg.github.com/` and omit `package.json.repository`. The flavor workflow adds defense in depth by configuring and validating the same scoped registry, passing the GitHub registry explicitly, and publishing only the selected tarball. It deliberately omits `--access` after bootstrap so later versions preserve the administrator-configured Internal visibility. Explicit command-line overrides can still supersede package defaults, which is why the workflow preflight remains mandatory.

| Job | registry | Auth |
|-----|----------|------|
| `publish-dev` | GitHub Packages (`npm.pkg.github.com`) | built-in `GITHUB_TOKEN` |
| `publish-npmjs` | npmjs (`registry.npmjs.org`) | **OIDC trusted publishing** (no token) + signed `--provenance` |
| `publish-skill-flavor.yml` / `publish` | GitHub Packages (`npm.pkg.github.com`) only | built-in `GITHUB_TOKEN` |

## Promoting a line to stable (manual)

Stable (`latest`) is **not** published automatically — the sprint cut publishes only a prerelease `preview` build (below). When a release line has been validated via its preview builds, promote it to stable manually:

1. Dispatch the stable publish on the release branch (or its tag):
   ```bash
   gh workflow run publish.yml --ref release/v<minor> -f channel=latest
   ```
   This publishes the exact committed `package.json` version to npm `latest` via OIDC + `--provenance`. `latest` publishes only from a `release/*` branch. A version older than the current `latest` goes to `latest-v<M.N>` instead; a version not higher than its tag's current one is refused. A dispatch on a ref its channel cannot publish from (`latest` off `release/*`, `dev` off `main`, `preview` off both) fails the run rather than skipping every job. The run then waits until npmjs actually serves the version (`npm publish` returns as soon as the registry *accepts* the tarball; availability follows minutes later, or never if held for review) and posts the "Published to npm (stable)" announcement to `#team-coding-agents` as Skills Buddy (`announce-stable.yml`, skill list in the thread). A red `Announce stable publish` job means the version is still not installable — check npmjs before telling anyone. To (re)announce a line by hand: `gh workflow run announce-stable.yml --ref main -f ref=release/v<minor>` (the committed `package.json` at that ref is the version; once the patch bump of step 2 is merged, the branch is one patch ahead, so pass the published commit as `ref` instead). When the publish takes `latest`, the same run updates the Claude plugin directory edition ([below](#claude-plugin-directory-edition)); a `latest-v<M.N>` hotfix leaves it alone.
2. Merge the patch-bump pull request the run opens. npm never accepts a version twice, so a line left at the version it just published fails its next stable publish at `npm publish`. After a stable publish from a `release/v*` branch, the run opens `chore(release): bump skills to <M.N.P+1>` against that branch from `auto/release-bump-<M.N.P+1>` (jobs `build-release-bump` and `open-release-bump`), moving `package.json` and the manifests `sync-version.mjs` owns. The pull request is opened with the built-in token, so its required checks do not start: close and reopen it to run them, then merge. Previews from the line are then stamped `<M.N.P+1>-preview.<run>`. No bump is opened for a publish dispatched from a tag, or when the branch has already moved off the published version. On a line cut before this job existed, bump by hand: `npm version patch --no-git-tag-version && npm run version:sync`.
3. (Optional) Create a GitHub Release tagged `v<version>` as a durable changelog record. This is **just a record** — there is no `release:` trigger, so it does **not** publish anything to npm; the dispatch in step 1 is what publishes.

> **Lockstep note.** The CLI resolves `@uipath/skills` from npm `latest` for its own minor line. Because stable is now manual, **promote the matching skills line to stable before the CLI cuts that minor**, or the CLI will resolve the previous skills minor.

### Automated sprint cut (`sprint-release-cut.yml`)

`main` carries the line **currently in development** (`M.N.0`). The cut runs **Sunday 06:00 UTC**, gated to the **14-day cadence** anchored at `2026-06-14` — the same cadence as `UiPath/cli`, 6 hours earlier. It never reads the CLI version (skills lead, never follow), so no cross-repo secret is required. On a release Sunday it:

1. cuts `release/v<M.N>` from `main` at the version **already in `main`** (`M.N.0`) — the release branch matches main; it is **not** bumped (no off-by-one);
2. publishes a **preview**, and waits for the workflow run — dispatches `publish.yml` with `channel=preview` on the release branch, which publishes the default `M.N.0-preview.<run>` package to npmjs with provenance. When the custom-package gate is enabled, that run also publishes the Studio Web preview at the matching version to GitHub Packages without provenance. There is no `dev` build: `main` already published one for the same commit, and `dev` tracks `main` only. The cut finds its run by a `request_id` it passes and `publish.yml` puts in the run name, so a manual dispatch on the same branch cannot be mistaken for it. The dispatch is explicit because the bot's own branch push can't trigger `publish.yml` (`GITHUB_TOKEN` recursion guard). A failed publish keeps the cut run red and is recorded in the bump PR warning. **Stable is not published here** — promote it manually (above);
3. **opens a PR** bumping `main` to the **next** line (`M.(N+1).0`) whenever the release branch was cut successfully, even if publication failed. A publish failure adds an explicit warning so a maintainer can verify or retry it before approving the bump; merging the PR advances `main` while `release/v<M.N>` stabilizes.

Off-cadence or ad-hoc cut: dispatch manually with `minor_override` (e.g. `1.198`) to cut exactly that line (not below `main`'s line: the branch is cut from `main`, and the manifests never go backwards), or `dry_run` to print the plan without pushing, publishing, or opening a PR.

> **Line alignment is manual.** The cut does **not** compare itself to the CLI: it publishes a preview, and the preview line legitimately runs 1–2 minors ahead of the CLI's published stable during the RC window (stable is promoted by hand). Alignment between the skills and CLI minor lines is therefore a manual decision made at **stable-promotion** time, not at cut time. If a line ever needs to be cut out of the normal sequence, `minor_override=<M.N>` cuts exactly that line.

> **Idempotent resume.** The line to cut is read from `main`'s `package.json`; `main` advances only when the bump PR (step 3) is merged, so once merged the next sprint's `main` line is a fresh line. If a run fails after cutting the branch, the next run finds `release/v<M.N>` already on line `M.N` (at `M.N.0`, or a hotfix `M.N.P`) and **resumes** (re-publishes, re-opens the bump PR) — no new line is cut. (If the branch exists on a *different* line, the cut stops loudly with `already exists at version <X> (expected <M.N>.x)` for manual resolution.) A bump branch left by a closed, unmerged bump PR is replaced. **Merge the bump PR before the next cut** — until it merges, `main` stays on the old line and the cut keeps re-targeting it.

> **Repo setup:** branch protection must allow the Actions identity (`github-actions[bot]`) to push `release/v*` branches. `main` is intentionally **not** pushable by the bot — the cut opens a PR for it (below).

> **Automating the bump (optional).** `main` is protected (PR + 1 approval + smoke-test checks) on a public repo, so the cut opens a bump PR that a maintainer merges — no bypass credential is introduced. A PR opened by the built-in `GITHUB_TOKEN` does **not** trigger the required check workflows, so a maintainer may need to reopen/re-run them before merge. To make the bump fully hands-off, create a scoped **GitHub App**, add it to the `main` ruleset bypass, and have step 3 mint a short-lived token (`actions/create-github-app-token`) to open the PR (its checks run) and `gh pr merge --auto` it — App tokens are short-lived and repo-scoped, unlike a personal PAT. This is the only safe route to full automation; do **not** store a long-lived PAT for it.

## Claude plugin directory edition

The Claude plugin directory tracks the generated branch `dist/claude-directory`, never `main`: `main` exceeds the directory's 10,000-entry archive limit and holds repository tooling the directory reads as plugin content. After every `channel=latest` publish that takes `latest` (not an older line's `latest-v<M.N>` hotfix), two jobs in `publish.yml` run:

1. `build-claude-directory` (read-only token) runs `scripts/build-claude-directory.mjs` on the release ref, scans the result with `scripts/check-sensitive-content.py` (the same gate as the npmjs tarball), and uploads it as an artifact.
2. `publish-claude-directory` (write token) checks nothing out and runs no repository code. It commits the artifact in a fresh git directory on top of the previous edition and pushes it. A re-run of the same release pushes nothing.

Never edit the branch by hand; the next stable release replaces it.

The edition is the default plugin reduced to what the directory accepts from an organization that is not Verified:

| Default plugin | Directory edition |
|---|---|
| Every skill | Skills marked `stable` in `assets/skill-status.json` |
| `hooks/` (telemetry, session env, permission suggestion) | None |
| `allowed-tools` grants | Read, Grep, Glob, LS only; an empty line is removed |
| Refused file types under `examples/` or `templates/` | Same content as `<name>.md` with one fenced block; citations gain `.md` |
| Refused file types under `scripts/` or `fixtures/` | Omitted; skill steps that run them do not work |
| Other repository files | None. The root is `.claude-plugin/plugin.json`, `commands/`, `README.md`, `LICENSE` |

A refused file type anywhere else in a stable skill fails the build, and `npm run skills:test` builds this repository, so the PR that adds the file fails. Move the file under one of those directories, or extend the rule in `scripts/build-claude-directory.mjs`.

The branch sits outside `release/*` because the rulesets there require a pull request. Build locally with `npm run skills:build-claude-directory` (writes `build/claude-directory`).

## Required setup

- [x] **npmjs Trusted Publishing for the default package** — configure a GitHub Actions trusted publisher on `@uipath/skills` (npmjs → package → Settings → Trusted Publisher): repository `UiPath/skills`, workflow `publish.yml`, environment `npm-publish`. No `NPM_TOKEN` secret is used — the default `publish-npmjs` job authenticates via OIDC (`id-token: write`). Do **not** set `NODE_AUTH_TOKEN`; a token makes npm bypass OIDC and (with 2FA) fail `EOTP`.
- [ ] **`npm-publish` environment** — `publish-npmjs` runs in it. In repo Settings → Environments, give `npm-publish` a deployment-branch policy of `main` and `release/*`, then add the environment to the npmjs trusted publisher (above). Once both are set, an OIDC token minted from any other branch, or from a copy of `publish.yml` without the environment, is refused.
- [x] **Studio Web registry isolation in code** — the explicit Studio Web jobs call `publish-skill-flavor.yml` with `flavor: studioweb`; generated custom manifests and the reusable workflow target only GitHub Packages. It requires no npmjs package, trusted publisher, OIDC permission, or provenance configuration.
- [ ] **Studio Web Internal package bootstrap** — manually create `@uipath/skills-studioweb`, set it to Internal, confirm it does not inherit access from the public source repository, grant `UiPath/skills` Actions write access, and only then set `ENABLE_SKILL_FLAVOR_PUBLISH=true` as described above.
- [x] Package name/scope confirmed: **`@uipath/skills`** (published).
- [x] **Version source confirmed** — `package.json` and `version-manifest.json` are authoritative for the current CLI minor line; do not copy a volatile version number into this checklist. The ongoing CLI↔skills lockstep is automated by `sprint-release-cut.yml` (Sunday 06:00 UTC, 6 h before the CLI's own cut, on the same 14-day cadence anchored at `2026-06-14`).
- [ ] **`dist/claude-directory` push restriction** — add a ruleset on `refs/heads/dist/claude-directory` that blocks updates, deletion, and force pushes, with GitHub Actions as the only bypass actor, so only the `publish-claude-directory` job can write it.
- [ ] **Claude directory submission** — connect GitHub in the Claude organization with an account that can push to `UiPath/skills`, then submit the plugin with branch `dist/claude-directory` and an empty plugin path.

> The `dev` channel also needs no secret — `publish-dev` uses the built-in `GITHUB_TOKEN` with `packages: write`.
