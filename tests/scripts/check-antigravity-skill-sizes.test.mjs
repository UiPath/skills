import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

test("enforces the UTF-8 byte limit on the trimmed skill body", (t) => {
  const root = mkdtempSync(join(tmpdir(), "antigravity-plugin-"));
  t.after(() => rmSync(root, { force: true, recursive: true }));
  const folder = join(root, "skills", "sample");
  mkdirSync(folder, { recursive: true });
  const skill = join(folder, "SKILL.md");
  const frontmatter = "---\r\nname: sample\r\ndescription: Check skill sizes.\r\n---\r\n\r\n";
  const atLimit = "é".repeat(12_000);

  for (const [body, status] of [[atLimit, 0], [`${atLimit}x`, 1]]) {
    writeFileSync(skill, `${frontmatter}${body}\r\n`);
    const result = spawnSync(process.execPath, ["scripts/check-antigravity-skill-sizes.mjs", root], {
      encoding: "utf8",
    });
    assert.equal(result.status, status, result.stderr);
    if (status) assert.match(result.stderr, /sample[\\/]SKILL\.md: body is 24001 bytes/);
  }
});
