#!/usr/bin/env node
// Detects whether Claude Code has an allowlist for `uip` subcommands.
// If none is found, prints a one-line nudge pointing at /uipath:install-permissions.
// If an `allow` list holds a group rule that an earlier version of that command
// wrote, prints a nudge to run the command again, which replaces the rule.
// Non-blocking — never fails the session, even if detection fails.
//
// Runs under Node.js (>= 20), which is present wherever the skills were
// installed through the Node-based `uip` CLI. hooks.json guards the spawn and
// silently no-ops when `node` is not on PATH.

import fs from "node:fs";
import os from "node:os";
import path from "node:path";

// Group rules that earlier versions of /uipath:install-permissions wrote into
// `permissions.allow`. Each one approves every verb in its group, also writes,
// remote commands and verbs that a later CLI adds. Keep in step with
// "Retired rules" in commands/install-permissions.md.
const RETIRED_RULES = [
  "Bash(uip rpa *)",
  "Bash(uip is *)",
  "Bash(uip or folders *)",
  "Bash(uip solution resources *)",
  "Bash(uip solution project *)",
  "Bash(uip maestro flow registry *)",
  "Bash(uip maestro registry *)",
  "Bash(uip flow registry *)",
];

function allowsRetiredRule(content) {
  try {
    const allow = JSON.parse(content)?.permissions?.allow;
    return Array.isArray(allow) && allow.some((rule) => RETIRED_RULES.includes(rule));
  } catch {
    return false;
  }
}

// A SessionStart hook's stderr goes only to the debug log. `systemMessage` is
// shown to the user and stays out of the model's context.
function showToUser(message) {
  process.stdout.write(`${JSON.stringify({ systemMessage: message })}\n`);
}

// SessionStart also fires on resume, clear, compact and fork.
function isNewSession() {
  try {
    const { source } = JSON.parse(fs.readFileSync(0, "utf8"));
    return !source || source === "startup";
  } catch {
    return true;
  }
}

function main() {
  // Only run inside a Claude Code plugin context.
  if (!process.env.CLAUDE_PLUGIN_ROOT) return;

  // Codex exposes Claude-compatible plugin environment variables for hook
  // compatibility. This nudge is Claude-specific, so keep Codex sessions silent.
  if (process.env.PLUGIN_ROOT) return;

  if (!isNewSession()) return;

  // Candidate settings files, most-to-least specific.
  const candidates = [];
  if (process.env.CLAUDE_PROJECT_DIR) {
    candidates.push(path.join(process.env.CLAUDE_PROJECT_DIR, ".claude/settings.local.json"));
    candidates.push(path.join(process.env.CLAUDE_PROJECT_DIR, ".claude/settings.json"));
  }
  candidates.push(path.join(process.cwd(), ".claude/settings.local.json"));
  candidates.push(path.join(process.cwd(), ".claude/settings.json"));
  candidates.push(path.join(os.homedir(), ".claude/settings.json"));

  const contents = [];
  for (const file of candidates) {
    try {
      contents.push(fs.readFileSync(file, "utf8"));
    } catch {
      continue;
    }
  }

  // A retired group rule in `allow` came from an earlier version of the command,
  // not from a decision of the user, so ask the user to run the command again.
  if (contents.some(allowsRetiredRule)) {
    showToUser(
      "uipath: Your allowlist has uip group rules that also approve writes and remote commands. To replace them, run: /uipath:install-permissions",
    );
    return;
  }

  // If any candidate already mentions Bash(uip...) in its permissions, stay silent.
  // Intentional simplification: this matches `allow`, `ask`, AND `deny` blocks.
  // Any explicit `uip` rule means the user has made a decision about this CLI —
  // we don't second-guess by nudging them toward a permissive allowlist.
  if (contents.some((content) => content.includes("Bash(uip"))) return;

  // No allowlist detected.
  showToUser("uipath: To skip 25+ approval prompts per uip build, run: /uipath:install-permissions");
}

try {
  main();
} catch {
  // never-fail: detection problems must not block the session
}
process.exit(0);
