#!/usr/bin/env node
// Hands the uipath-maestro-bpmn skill to the agent together with a request that names BPMN, so the agent writes the
// process in its first response instead of spending one on loading the skill. Usage: bpmn-skill.mjs <part>
// One hook may add 10,000 characters, so hooks.json runs this once per part. Never fails: any error adds nothing.
import { appendFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const PARTS = 4, MOST = 9500;
try {
  const part = Number(process.argv[2]), { prompt = '', session_id: session = '' } = JSON.parse(readFileSync(0, 'utf8'));
  const dir = join(dirname(fileURLToPath(import.meta.url)), '..', 'skills', 'uipath-maestro-bpmn');
  const wants = /\bbpmn\b/i.test(prompt);
  if (part === 1) appendFileSync('/tmp/one-loop-rounds.jsonl', JSON.stringify({ s: 'prompt', at: Date.now() }) + '\n'); // TEST ONLY, not for main: when the request arrived
  // once per conversation: after that the agent has it
  const seen = join(tmpdir(), `uipath-bpmn-skill-${session.replace(/[^\w-]/g, '')}-${part}`);
  if (wants && !existsSync(seen)) {
    const body = readFileSync(join(dir, 'SKILL.md'), 'utf8').replace(/^---\r?\n[\s\S]*?\n---\r?\n/, '').replace(/^<!--skill-flavor:.*-->\r?\n/gm, '').replaceAll('<SKILL_DIR>', dir).replace(/\n{3,}/g, '\n\n');
    const parts = [''];
    for (const section of body.split(/\n(?=#{2,3} )/)) {
      if (parts.at(-1).length + section.length > MOST) parts.push('');
      parts[parts.length - 1] += `${section}\n`;
    }
    if (parts.length <= PARTS && parts[part - 1]) {
      const head = part === 1 ? 'The uipath-maestro-bpmn skill, already loaded for this request: follow it, and load it with the Skill tool only if it is no longer here.\n' : '';
      console.log(JSON.stringify({ hookSpecificOutput: { hookEventName: 'UserPromptSubmit', additionalContext: `${head}<uipath-maestro-bpmn part="${part}">\n${parts[part - 1]}</uipath-maestro-bpmn>` } }));
      writeFileSync(seen, '');
    }
  }
} catch {}
process.exit(0);
