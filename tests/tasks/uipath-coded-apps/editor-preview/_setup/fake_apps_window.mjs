#!/usr/bin/env node
// fake_apps_window.mjs — stand-in for one editor window running the UiPath Apps extension, for tasks that grade the
// request skills/uipath-coded-apps/scripts/uipath-apps-preview.mjs sends.
//
// Usage:  node fake_apps_window.mjs start   pre_run: open the window on the current folder; returns once it listens
//         node fake_apps_window.mjs stop    post_run: close it and remove everything start wrote
// No dependencies. Node 18+.
//
// start writes the lockfile the preview script looks for (~/.uipath/ide/uipath-apps-<pid>-<id>.lock, the current
// folder as its one workspace folder) and listens on the socket it names. The window answers a preview request as
// the skill says the extension does: "opening" for a folder that holds a package.json, "no_app" for any other.
// Each request is appended to requests.jsonl in a state folder under the system temp folder, outside the sandbox,
// so the record the grader reads is not among the agent's files. The record never holds the token.

import { spawn } from 'node:child_process';
import { createHash, randomBytes } from 'node:crypto';
import { appendFileSync, existsSync, mkdirSync, readFileSync, realpathSync, rmdirSync, rmSync, writeFileSync } from 'node:fs';
import { createConnection, createServer } from 'node:net';
import { homedir, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const START_TIMEOUT_MS = 10_000;
const STOP_TIMEOUT_MS = 3_000;
const MAX_REQUEST_BYTES = 64 * 1024;
// A Unix socket path holds about 100 bytes, and a long temp folder (macOS) leaves too few for the name.
const MAX_SOCKET_PATH = 100;

const root = realpathSync(process.cwd());
// Keep in step with check_preview_request.mjs, which reads the record from the same folder.
const stateDir = join(tmpdir(), `uipath-apps-fake-window-${createHash('sha256').update(root).digest('hex').slice(0, 16)}`);
const stateFile = join(stateDir, 'state.json');
const recordFile = join(stateDir, 'requests.jsonl');
const lockDir = join(homedir(), '.uipath', 'ide');

function socketPath(id) {
  const name = `uipath-agent-hook-${id}`;
  if (process.platform === 'win32') return `\\\\.\\pipe\\${name}`;
  const inTemp = join(tmpdir(), `${name}.sock`);
  return inTemp.length <= MAX_SOCKET_PATH ? inTemp : join('/tmp', `${name}.sock`);
}

/**
 * The reply to one request, recorded with what was asked. Anything that is not a preview request carrying this
 * window's token gets {}, which is what a window that does not know the request answers.
 */
function answer(request, token) {
  const tokenOk = request?.token === token;
  const app = request?.event === 'preview' && typeof request.app === 'string' ? request.app : null;
  let reply = {};
  if (tokenOk && app !== null) {
    reply = existsSync(join(app, 'package.json')) ? { ok: true, status: 'opening' } : { ok: false, reason: 'no_app' };
  }
  appendFileSync(recordFile, `${JSON.stringify({ event: request?.event ?? null, app, tokenOk, reply })}\n`);
  return reply;
}

function serve() {
  const id = randomBytes(4).toString('hex');
  const token = randomBytes(32).toString('hex');
  const socket = socketPath(id);
  const server = createServer((connection) => {
    let text = '';
    let answered = false;
    connection.on('error', () => {});
    connection.on('data', (chunk) => {
      if (answered) return;
      text += chunk;
      const end = text.indexOf('\n');
      if (end === -1) {
        if (text.length > MAX_REQUEST_BYTES) connection.destroy();
        return;
      }
      answered = true;
      let request;
      try {
        request = JSON.parse(text.slice(0, end));
      } catch {
        request = undefined;
      }
      // stop asks the window to close itself, so no process is ever killed by a pid read from a file.
      if (request?.event === 'shutdown' && request.token === token) {
        connection.end('{"ok":true}\n', () => process.exit(0));
        return;
      }
      connection.end(`${JSON.stringify(answer(request, token))}\n`);
    });
  });
  server.on('error', () => process.exit(1));
  server.listen(socket, () => {
    // The first folder mkdir had to create, so stop removes only what this run added to the home folder.
    const createdDir = mkdirSync(lockDir, { recursive: true }) ?? null;
    const lockFile = join(lockDir, `uipath-apps-${process.pid}-${id}.lock`);
    const lock = { v: 2, pid: process.pid, socket, token, workspaceFolders: [root], requests: ['preview'] };
    writeFileSync(lockFile, JSON.stringify(lock), { mode: 0o600 });
    writeFileSync(stateFile, JSON.stringify({ socket, token, lockFile, createdDir }), { mode: 0o600 });
  });
}

function shutdown(state) {
  return new Promise((done) => {
    const socket = createConnection(state.socket);
    const finish = () => {
      clearTimeout(timer);
      socket.destroy();
      done();
    };
    const timer = setTimeout(finish, STOP_TIMEOUT_MS);
    // Without a reader the reply stays buffered and 'close' never comes.
    socket.resume();
    socket.on('connect', () => socket.write(`${JSON.stringify({ event: 'shutdown', token: state.token })}\n`));
    // An error means nothing listens there: the window is already gone.
    socket.on('error', finish);
    socket.on('close', finish);
  });
}

async function stop() {
  let state;
  try {
    state = JSON.parse(readFileSync(stateFile, 'utf8'));
  } catch {
    state = undefined;
  }
  if (state) {
    await shutdown(state);
    rmSync(state.lockFile, { force: true });
    if (process.platform !== 'win32') rmSync(state.socket, { force: true });
    if (state.createdDir) {
      // rmdir removes a folder only when it is empty, so a real window's lockfile keeps both.
      for (const dir of [lockDir, dirname(lockDir)].filter((d) => d.startsWith(state.createdDir))) {
        try {
          rmdirSync(dir);
        } catch {
          break;
        }
      }
    }
  }
  rmSync(stateDir, { recursive: true, force: true });
}

async function start() {
  await stop();
  mkdirSync(stateDir, { recursive: true });
  const self = fileURLToPath(import.meta.url);
  spawn(process.execPath, [self, 'serve'], { cwd: root, detached: true, stdio: 'ignore', windowsHide: true }).unref();
  const deadline = Date.now() + START_TIMEOUT_MS;
  while (Date.now() < deadline) {
    if (existsSync(stateFile)) {
      process.stdout.write(`Stand-in UiPath Apps window is listening for ${root}\n`);
      return;
    }
    await sleep(50);
  }
  process.stderr.write('The stand-in UiPath Apps window did not start.\n');
  process.exit(1);
}

const command = process.argv[2];
if (command === 'start') await start();
else if (command === 'stop') await stop();
else if (command === 'serve') serve();
else {
  process.stderr.write('usage: node fake_apps_window.mjs start|stop\n');
  process.exit(2);
}
