import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const WORKFLOWS = join(REPO_ROOT, ".github", "workflows");
const PUBLISH = readFileSync(join(WORKFLOWS, "publish.yml"), "utf8");

/** Text of one top-level job, up to the next job key at two-space indent. */
function job(name) {
  const start = PUBLISH.indexOf(`\n  ${name}:\n`);
  assert.notEqual(start, -1, `no ${name} job in publish.yml`);
  const rest = PUBLISH.slice(start + 1);
  const end = rest.slice(1).search(/\n {2}[a-z][a-z0-9-]*:\n/);
  return end === -1 ? rest : rest.slice(0, end + 1);
}

/** The `if:` expression of a job, normalized to one line. */
function gate(name) {
  const match = job(name).match(/^\s{4}if: >-\n([\s\S]*?)\n\s{4}[a-z]/m);
  assert.ok(match, `no multi-line if: on ${name}`);
  return match[1].replace(/\s+/g, " ").trim();
}

test("publishing to npmjs cannot start without the release gate", () => {
  assert.match(job("publish-npmjs"), /needs: \[guard, release-gate\]/);
});

// Drift here is the failure that matters: a channel that reaches npmjs
// without a gate run would publish without the blocking FOSSA scan, and a
// gate run for a channel that never reaches npmjs burns an agent for nothing.
test("the release gate and the npmjs gate are the same condition", () => {
  assert.equal(gate("release-gate"), gate("publish-npmjs"));
});

// dev publishes on every push to main. Gating each one buys nothing for a
// channel no end user installs, and would queue an ADO run per merge.
test("the dev channel does not depend on the release gate", () => {
  assert.match(job("publish-dev"), /needs: \[guard\]/);
});

test("the packed tarball is the tarball that gets published", () => {
  assert.match(PUBLISH, /TARBALL=\$\(ls uipath-skills-\*\.tgz\)/);
  assert.match(PUBLISH, /TARBALL: \$\{\{ steps\.pack\.outputs\.tarball \}\}/);
  assert.match(PUBLISH, /npm publish "\$TARBALL"/);
});

test("gate failure has no ungated fallback", () => {
  assert.match(PUBLISH, /^\s*run: node scripts\/run-release-gate\.mjs\s*$/m);
  assert.doesNotMatch(PUBLISH, /REQUIRE_HOOK_SIGNING|REQUIRE_SIGNING|REQUIRE_GATE/);
  assert.doesNotMatch(PUBLISH, /publishing ungated|publishing unsigned/i);
});

test("the gate job pins its OIDC subject through an environment", () => {
  const gateJob = job("release-gate");
  assert.match(gateJob, /^\s*environment: release-gate\s*$/m);
  assert.match(gateJob, /^\s*id-token: write\s*$/m);
});

// The hooks are Node scripts; nothing in the publish path may resurrect the
// retired PowerShell signing seam (overlay/verify steps, .ps1 artifacts).
test("no signing remnants survive in the publish path", () => {
  assert.doesNotMatch(PUBLISH, /signed-hooks|check-hook-signatures|fetch-signed-hooks|\.ps1/);
});

// The npmjs trusted publisher names one workflow file. A second workflow
// publishing to npmjs cannot authenticate, so there is exactly one.
test("publish.yml is the only publish workflow", () => {
  assert.ok(!existsSync(join(WORKFLOWS, "publish-signed.yml")));
});

test("the flavor publisher scans with its own copy of the gate, not the built commit's", () => {
  // A stable build re-cuts a commit that may predate the sensitive-content
  // gate (added 23 Oct 2026), and the gate's rules must be today's anyway.
  const flavorPublish = readFileSync(join(WORKFLOWS, "publish-skill-flavor.yml"), "utf8");
  // Fixed indentation on purpose: `\s` would span lines and backtrack for ages.
  const gateCheckout = flavorPublish.match(
    /^ {6}- uses: actions\/checkout@v4\n {8}with:\n(?: {10}[^\n]*\n)*? {10}path: \.publisher\n/m,
  );
  assert.ok(gateCheckout, "no second checkout of the publisher's own ref into .publisher");
  assert.doesNotMatch(gateCheckout[0], /^\s*ref:/m, "the gate checkout takes the triggering ref, never inputs.commit");
  assert.match(
    flavorPublish,
    /^\s*run: python3 \.publisher\/scripts\/check-sensitive-content\.py "\$TARBALL"\s*$/m,
  );
  assert.doesNotMatch(flavorPublish, /python3 scripts\/check-sensitive-content\.py/);
});

// A dispatch runs the workflow file from the chosen ref, so the ref checks are
// what keep `latest` on a release line and `dev` on main.
test("latest publishes only from a release line, preview from main or a release line, dev only from main", () => {
  assert.match(gate("publish-npmjs"), /channel == 'latest' && startsWith\(github\.ref, 'refs\/heads\/release\/'\)/);
  const previewRefs = /channel == 'preview' && \(github\.ref == 'refs\/heads\/main' \|\| startsWith\(github\.ref, 'refs\/heads\/release\/'\)\)/;
  assert.match(gate("publish-npmjs"), previewRefs);
  assert.match(gate("publish-studioweb-preview"), previewRefs);
  assert.match(gate("publish-dev"), /github\.ref == 'refs\/heads\/main'/);
  assert.match(gate("publish-studioweb-dev"), /github\.ref == 'refs\/heads\/main'/);
});

// A skipped publish leaves the run green, so a mismatched dispatch must fail instead.
test("a dispatch on a ref its channel cannot publish from fails the run", () => {
  const step = job("guard").match(/case "\$CHANNEL:\$PUBLISH_REF" in\n\s*(\S+)\) ;;/)?.[1];
  assert.ok(step, "guard checks the dispatch channel against the ref");
  assert.deepEqual(step.split("|").sort(), [
    "dev:refs/heads/main",
    "latest:refs/heads/release/*",
    "preview:refs/heads/main",
    "preview:refs/heads/release/*",
  ]);
});

test("the npmjs job runs in the npm-publish environment", () => {
  assert.match(job("publish-npmjs"), /^\s*environment: npm-publish\s*$/m);
});

// Failing open handed `preview` to whichever line published during an outage.
test("dist-tag resolution fails closed and never moves latest backwards", () => {
  assert.doesNotMatch(PUBLISH, /npm view[^\n]*\|\| true/);
  assert.match(PUBLISH, /would not move it forward/);
  assert.match(PUBLISH, /TAG="latest-v\$\{BASE%\.\*\}"/, "an older stable line publishes under its own tag");
});

// npm 12 prints `npm view --json` as an array; `.preview` on it fails the publish.
// Any other shape must stop the publish, not read as "no tags".
test("dist-tag lookup reads npm 11 and npm 12 output and fails closed on anything else", () => {
  const filter = PUBLISH.match(/TAGS=\$\(echo "\$TAGS" \| jq -cn '([^']+)'\)/)?.[1];
  assert.ok(filter, "publish.yml normalizes the npm view output");
  const tags = (out) =>
    JSON.parse(execFileSync("jq", ["-cn", filter], { input: out, stdio: ["pipe", "pipe", "ignore"] }).toString());
  const expected = { latest: "1.206.1", preview: "1.207.0-preview.1" };
  assert.deepEqual(tags(JSON.stringify(expected)), expected);
  assert.deepEqual(tags(JSON.stringify([expected])), expected);
  for (const bad of ["", "[]", "null", '""', JSON.stringify([expected, expected])]) {
    assert.throws(() => tags(bad), `${JSON.stringify(bad)} is refused`);
  }
});

// The directory lists what it finds on the branch. A push from any channel but
// stable would put an unreleased tree in front of directory users.
test("the Claude directory edition follows the stable npmjs publish", () => {
  assert.match(job("build-claude-directory"), /needs: \[publish-npmjs\]/);
  assert.match(
    gate("build-claude-directory"),
    /github\.event_name == 'workflow_dispatch' && github\.event\.inputs\.channel == 'latest' && needs\.publish-npmjs\.outputs\.tag == 'latest'$/,
  );
  assert.match(job("publish-npmjs"), /outputs:\n\s+tag: \$\{\{ steps\.dist\.outputs\.tag \}\}/);
  assert.match(job("publish-claude-directory"), /needs: \[build-claude-directory\]/);
});

// `release/*` rulesets require a pull request, so a generated commit pushed
// there is refused; and no other job needs to write repository contents.
test("only the two push jobs write contents, and never to a release branch", () => {
  assert.equal(PUBLISH.match(/contents: write/g)?.length, 2);
  const push = job("publish-claude-directory");
  assert.match(push, /contents: write/);
  assert.match(push, /BRANCH: dist\/claude-directory/);
  const bump = job("open-release-bump");
  assert.match(bump, /contents: write/);
  assert.match(bump, /PR_BRANCH: auto\/release-bump-/);
  assert.match(bump, /git push --force origin "\$COMMIT:refs\/heads\/\$PR_BRANCH"/);
  assert.equal(bump.match(/git push/g)?.length, 1);
});

// The edition is public the moment it is pushed, so it passes the npmjs
// customer gate first. Repository code can plant hooks, git config, or
// $GITHUB_ENV entries for later steps of its own job, so the job holding the
// write token checks nothing out and runs none.
test("the directory edition is scanned, and the write token never meets repository code", () => {
  const build = job("build-claude-directory");
  assert.match(build, /contents: read/);
  assert.match(build, /persist-credentials: false/);
  assert.match(build, /include-hidden-files: true/);
  const order = [
    "node scripts/build-claude-directory.mjs build/claude-directory",
    "python3 scripts/check-sensitive-content.py build/claude-directory",
    "actions/upload-artifact@",
  ].map((step) => build.indexOf(step));
  assert.ok(order[0] !== -1 && order[0] < order[1] && order[1] < order[2], "build, scan, then upload");
  assert.doesNotMatch(build, /github\.token|secrets\.GITHUB_TOKEN/);

  const push = job("publish-claude-directory");
  assert.match(push, /actions\/download-artifact@/);
  assert.doesNotMatch(push, /actions\/checkout@|\b(node|python3|npm|npx)\s/);
  assert.equal(push.match(/github\.token|secrets\.GITHUB_TOKEN/g)?.length, 1);
});

// npm never accepts a version twice. A release line left at the version it
// just published fails its next stable publish at `npm publish`, after the
// gate and the pack have already run.
test("a stable publish from a release branch opens the next patch bump", () => {
  assert.match(job("build-release-bump"), /needs: \[publish-npmjs\]/);
  assert.match(
    gate("build-release-bump"),
    /github\.event_name == 'workflow_dispatch' && github\.event\.inputs\.channel == 'latest' && startsWith\(github\.ref, 'refs\/heads\/release\/'\)$/,
  );
  assert.match(job("open-release-bump"), /needs: \[build-release-bump\]/);
});

// Same split as the directory edition: sync-version.mjs is repository code, so
// it runs under a read-only token and hands the manifests over as an artifact.
test("the bump is built without a write token and pushed without repository code", () => {
  const build = job("build-release-bump");
  assert.match(build, /contents: read/);
  assert.match(build, /persist-credentials: false/);
  assert.match(build, /include-hidden-files: true/);
  const order = [
    "npm version patch --no-git-tag-version",
    "node scripts/sync-version.mjs --list-paths",
    "actions/upload-artifact@",
  ].map((step) => build.indexOf(step));
  assert.ok(order[0] !== -1 && order[0] < order[1] && order[1] < order[2], "bump, list, then upload");
  assert.doesNotMatch(build, /github\.token|secrets\.GITHUB_TOKEN/);

  const push = job("open-release-bump");
  assert.match(push, /actions\/download-artifact@/);
  assert.match(push, /pull-requests: write/);
  assert.doesNotMatch(push, /actions\/checkout@|\b(node|python3|npm|npx)\s/);
  assert.equal(push.match(/github\.token|secrets\.GITHUB_TOKEN/g)?.length, 1);
});
