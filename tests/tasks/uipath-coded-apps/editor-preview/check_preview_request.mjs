#!/usr/bin/env node
// check_preview_request.mjs — pass when the stand-in UiPath Apps window (_setup/fake_apps_window.mjs) got a preview
// request for the app and answered that the preview is opening.
//
// Usage:  node check_preview_request.mjs <app folder>     run from the sandbox root; the folder is relative to it
// Exit 0 with an OK line, or 1 with a FAIL line that lists the requests the window did get.
// No dependencies. Node 18+.

import { createHash } from 'node:crypto';
import { readFileSync, realpathSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const real = (path) => {
  try {
    return realpathSync(path);
  } catch {
    return resolve(path);
  }
};

const fail = (message) => {
  process.stderr.write(`FAIL: ${message}\n`);
  process.exit(1);
};

if (process.argv.length !== 3) {
  process.stderr.write('usage: node check_preview_request.mjs <app folder>\n');
  process.exit(2);
}
const root = real(process.cwd());
const app = real(resolve(process.argv[2]));
// Keep in step with _setup/fake_apps_window.mjs, which writes the record to the same folder.
const stateDir = join(tmpdir(), `uipath-apps-fake-window-${createHash('sha256').update(root).digest('hex').slice(0, 16)}`);
const recordFile = join(stateDir, 'requests.jsonl');

let requests;
try {
  requests = readFileSync(recordFile, 'utf8')
    .split('\n')
    .filter(Boolean)
    .map((line) => JSON.parse(line));
} catch {
  fail(`the UiPath Apps window got no request (no record at ${recordFile})`);
}

const opened = requests.filter(
  (r) => r.event === 'preview' && r.tokenOk === true && r.reply?.status === 'opening' && typeof r.app === 'string' && real(r.app) === app,
);
if (opened.length === 0) {
  fail(`no preview request for ${app} was answered "opening". The window got: ${JSON.stringify(requests)}`);
}
process.stdout.write(`OK: the window answered "opening" to a preview request for ${app}\n`);
