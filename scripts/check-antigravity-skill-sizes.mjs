import { globSync, readFileSync } from "node:fs";
import { join } from "node:path";

const MAX_BODY_BYTES = 24_000;
const FRONTMATTER = /^\uFEFF?---[ \t]*\r?\n(?:[^\n]*\n)*?---[ \t]*(?:\r?\n|$)/;
const BODY_PADDING = /^\p{White_Space}+|\p{White_Space}+$/gu;

const pluginRoot = process.argv[2];
if (!pluginRoot) {
  console.error("Usage: node scripts/check-antigravity-skill-sizes.mjs <built-plugin-directory>");
  process.exit(1);
}

const skills = globSync("skills/*/SKILL.md", { cwd: pluginRoot }).sort();
if (!skills.length) {
  console.error(`No skills/*/SKILL.md files found in ${pluginRoot}.`);
  process.exit(1);
}

for (const skill of skills) {
  const contents = readFileSync(join(pluginRoot, skill), "utf8");
  const body = contents.replace(FRONTMATTER, "").replace(BODY_PADDING, "");
  const bytes = Buffer.byteLength(body);
  if (bytes <= MAX_BODY_BYTES) continue;

  console.error(`${skill}: body is ${bytes} bytes, over the ${MAX_BODY_BYTES}-byte limit. Move detail into references/.`);
  process.exitCode = 1;
}
