import { test, before } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, writeFileSync, mkdirSync, readFileSync } from 'node:fs'
import { resolve, dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { tmpdir } from 'node:os'
import { spawnSync } from 'node:child_process'
import { installFakeTools, fakeEnv, readFakeLog } from './support/coded-apps-dashboards-fake-tools.mjs'

const __dirname = dirname(fileURLToPath(import.meta.url))
const SCRIPT = resolve(__dirname, '../../skills/uipath-coded-apps/assets/scripts/dashboards/setup-admin-folder.mjs')

// execFileSync('uip') cannot resolve a .cmd shim on Windows; the fake `uip` is a POSIX launcher.
const skip = process.platform === 'win32' ? 'fake uip launcher is POSIX-only' : false

let fakeDir
before(() => { fakeDir = installFakeTools() })

const ROLES = 'or roles list --sort-by Id asc --limit 500'
const USERS = 'or users list --username Administrators'
const folders = name => `or folders list --all --path ${name} --limit 1000`
const IN_FOLDER = key => `or users list-in-folder --folder-key ${key} --limit 1000`
const ASSIGN = (group, roles, folder) => `or roles assign --user-key ${group} --role-keys ${roles} --folder-key ${folder}`

const roleList = { Data: [{ Name: 'Viewer', Key: 'role-view' }, { Name: 'Folder Administrator', Key: 'role-admin' }] }
const groupList = { Data: [{ UserName: 'Someone', Type: 'User', Key: 'u-1' }, { UserName: 'ADMINISTRATORS', Type: 'DirectoryGroup', Key: 'grp-1' }] }

/** Run the script with the given fake uip responses; returns { r, calls, state }. */
function run(args, responses, { state } = {}) {
  const work = mkdtempSync(join(tmpdir(), 'saf-'))
  const respFile = join(work, 'responses.json')
  const logFile = join(work, 'calls.log')
  writeFileSync(respFile, JSON.stringify(responses))
  let projectDir = null
  if (state !== undefined) {
    projectDir = join(work, 'proj')
    mkdirSync(join(projectDir, '.dashboard'), { recursive: true })
    writeFileSync(join(projectDir, '.dashboard', 'state.json'), JSON.stringify(state))
  }
  const argv = [SCRIPT, ...args]
  if (projectDir) argv.push(projectDir)
  const r = spawnSync(process.execPath, argv, {
    encoding: 'utf8',
    env: fakeEnv(fakeDir, { FAKE_UIP_RESPONSES: respFile, FAKE_LOG: logFile }),
  })
  const statePath = projectDir && join(projectDir, '.dashboard', 'state.json')
  return {
    r,
    calls: readFakeLog(logFile).map(l => l.replace(/^uip /, '').replace(/ --output json$/, '')),
    readState: () => JSON.parse(readFileSync(statePath, 'utf8')),
  }
}

test('without a folder name it prints usage and exits 1', () => {
  const { r, calls } = run([], {})
  assert.equal(r.status, 1)
  assert.equal(r.stderr, 'Usage: node setup-admin-folder.mjs <FOLDER_PATH> [PROJECT_DIR] [--yes]\n')
  assert.deepEqual(calls, [])
})

test('an already-provisioned project exits 0 without calling uip', { skip }, () => {
  const { r, calls } = run(['AdminDashboards'], {}, { state: { deployment: { folderKey: 'fk-9' } } })
  assert.equal(r.status, 0)
  assert.match(r.stdout, /✓ Already provisioned \(folderKey: fk-9\)/)
  assert.deepEqual(calls, [])
})

test('creates a missing folder, assigns Folder Administrator to the group and records the key in state.json', { skip }, () => {
  const { r, calls, readState } = run(['AdminDashboards', '--yes'], {
    [ROLES]: roleList,
    [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [] },
    'or folders create AdminDashboards': { Data: { Key: 'fk-new' } },
    [ASSIGN('grp-1', 'role-admin', 'fk-new')]: {},
  }, { state: { app: { name: 'x' } } })
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /Folder Administrator role: role-admin/)
  assert.match(r.stdout, /Administrators group: grp-1/)
  assert.match(r.stdout, /Folder created: fk-new/)
  assert.match(r.stdout, /✓ AdminDashboards is ready \(key: fk-new\)/)
  assert.ok(calls.includes('or folders create AdminDashboards'))
  assert.ok(calls.includes(ASSIGN('grp-1', 'role-admin', 'fk-new')))
  assert.deepEqual(readState().deployment, { folderKey: 'fk-new', folderName: 'AdminDashboards' })
})

test('accepts a create response that carries the key at the top level', { skip }, () => {
  const { r } = run(['F1', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList, [folders('F1')]: {},
    'or folders create F1': { Key: 'fk-top' },
    [ASSIGN('grp-1', 'role-admin', 'fk-top')]: {},
  })
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /Folder created: fk-top/)
})

test('an existing folder whose role is already assigned does nothing and still records state', { skip }, () => {
  const { r, calls, readState } = run(['AdminDashboards'], {
    [ROLES]: roleList,
    [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'AdminDashboards', Key: 'fk-old' }] },
    [IN_FOLDER('fk-old')]: { Data: [{ Key: 'grp-1', UserName: 'Administrators', Roles: 'Viewer, Folder Administrator' }] },
  }, { state: { deployment: { folderKey: null } } })
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /already exists: fk-old/)
  assert.match(r.stdout, /Folder Administrator already assigned — nothing to do/)
  assert.match(r.stdout, /✓ AdminDashboards ready \(key: fk-old\)/)
  assert.doesNotMatch(r.stdout, /PLAN:/)
  assert.ok(!calls.some(c => c.startsWith('or roles assign')))
  assert.equal(readState().deployment.folderKey, 'fk-old')
})

test('an existing folder with other roles keeps them: the assign call carries the union of role keys', { skip }, () => {
  const { r, calls } = run(['AdminDashboards', '--yes'], {
    [ROLES]: { Data: [...roleList.Data, { Name: 'Auditor', Key: 'role-audit' }] },
    [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'AdminDashboards', Key: 'fk-old' }] },
    [IN_FOLDER('fk-old')]: { Data: [
      { Key: 'u-1', UserName: 'Someone', Roles: 'Folder Administrator' },
      { Key: 'grp-1', UserName: 'Administrators', Roles: 'Viewer, Auditor' },
    ] },
    [ASSIGN('grp-1', 'role-view,role-audit,role-admin', 'fk-old')]: {},
  })
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /Role not yet assigned — proceeding\. Keeping: Viewer, Auditor/)
  assert.ok(calls.includes(ASSIGN('grp-1', 'role-view,role-audit,role-admin', 'fk-old')))
  assert.match(r.stdout, /Administrators group has Folder Administrator access/)
})

test('a missing Folder Administrator role is a fatal error', { skip }, () => {
  const { r } = run(['F'], { [ROLES]: { Data: [{ Name: 'Viewer', Key: 'v' }] }, [USERS]: groupList, [folders('F')]: { Data: [] } })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /^ERROR: "Folder Administrator" role not found/)
})

test('a missing Administrators group lists the groups that do exist', { skip }, () => {
  const { r } = run(['F'], {
    [ROLES]: roleList,
    [USERS]: { Data: [{ UserName: 'Ops', Type: 'DirectoryGroup', Key: 'g' }, { UserName: 'bob', Type: 'User', Key: 'u' }] },
    [folders('F')]: { Data: [] },
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /"Administrators" group not found\. Available groups: Ops\n$/)
})

test('with no groups at all the error says (none)', { skip }, () => {
  const { r } = run(['F'], { [ROLES]: roleList, [USERS]: {}, [folders('F')]: {} })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /Available groups: \(none\)/)
})

test('a create response without a key is a fatal error', { skip }, () => {
  const { r } = run(['F', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList, [folders('F')]: { Data: [] },
    'or folders create F': { Data: {} },
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /Could not extract folder key from create response/)
})

test('a failing uip call surfaces as ERROR on stderr with exit 1', { skip }, () => {
  const { r } = run(['F'], { [ROLES]: { __fail: true } })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /^ERROR: Command failed: uip or roles list/m)
})

// ── IN-14159: right folder, no silent role wipe, confirm before granting ─────

test('a same-named nested folder is not the target: only the exact path matches', { skip }, () => {
  const { r, calls } = run(['AdminDashboards', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [
      { Name: 'AdminDashboards', Path: 'Finance/AdminDashboards', Key: 'fk-nested' },
    ] },
    'or folders create AdminDashboards': { Data: { Key: 'fk-root' } },
    [ASSIGN('grp-1', 'role-admin', 'fk-root')]: {},
  })
  assert.equal(r.status, 0, r.stderr)
  assert.ok(!calls.some(c => c.includes('fk-nested')), 'touched the nested folder')
  assert.ok(calls.includes(ASSIGN('grp-1', 'role-admin', 'fk-root')))
})

test('a nested path resolves by full path and creates under its parent', { skip }, () => {
  const { r, calls } = run(['Finance/AdminDashboards', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList,
    // The path filter returns only the path itself and its children, never the parent.
    [folders('Finance/AdminDashboards')]: { Data: [] },
    'or folders create AdminDashboards --parent Finance': { Data: { Key: 'fk-child' } },
    [ASSIGN('grp-1', 'role-admin', 'fk-child')]: {},
  })
  assert.equal(r.status, 0, r.stderr)
  assert.ok(calls.includes(ASSIGN('grp-1', 'role-admin', 'fk-child')))
})

test('a failed read of the current roles stops before any assign', { skip }, () => {
  const { r, calls } = run(['Finance/AdminDashboards', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('Finance/AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'Finance/AdminDashboards', Key: 'fk-nested' }] },
    [IN_FOLDER('fk-nested')]: { __fail: true },
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /Could not read current roles on folder fk-nested — not assigning/)
  assert.ok(!calls.some(c => c.startsWith('or roles assign')))
})

// The guide treats "exit 0, no PLAN" as ready, so a failed plan run must exit non-zero.
test('a failed plan run exits non-zero with no PLAN line', { skip }, () => {
  const { r, calls } = run(['AdminDashboards'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'AdminDashboards', Key: 'fk-old' }] },
    [IN_FOLDER('fk-old')]: { __fail: true },
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /^ERROR: Could not read current roles/m)
  assert.doesNotMatch(r.stdout, /PLAN:|\bready\b/)
  assert.ok(!calls.some(c => c.startsWith('or roles assign') || c.startsWith('or folders create')))
})

test('a current role that cannot be mapped to a key stops before any assign', { skip }, () => {
  const { r, calls } = run(['AdminDashboards', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'AdminDashboards', Key: 'fk-old' }] },
    [IN_FOLDER('fk-old')]: { Data: [{ Key: 'grp-1', Roles: 'Mystery Role' }] },
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /Could not map current roles \(Mystery Role\)/)
  assert.ok(!calls.some(c => c.startsWith('or roles assign')))
})

test('without --yes it only prints the plan: no create, no assign, no state write', { skip }, () => {
  const { r, calls, readState } = run(['AdminDashboards'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'AdminDashboards', Key: 'fk-old' }] },
    [IN_FOLDER('fk-old')]: { Data: [] },
  }, { state: { app: { name: 'x' } } })
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /PLAN: grant "Folder Administrator" to group "Administrators" \(key grp-1\) on folder "AdminDashboards" \(key fk-old\)\. Re-run with --yes/)
  assert.ok(!calls.some(c => c.startsWith('or roles assign') || c.startsWith('or folders create')))
  assert.equal(readState().deployment, undefined)
})

test('without --yes a missing folder prints a "new folder" plan and creates nothing', { skip }, () => {
  const { r, calls } = run(['AdminDashboards'], {
    [ROLES]: roleList, [USERS]: groupList, [folders('AdminDashboards')]: { Data: [] },
  })
  assert.equal(r.status, 0, r.stderr)
  assert.match(r.stdout, /PLAN: grant "Folder Administrator" to group "Administrators" \(key grp-1\) on new folder "AdminDashboards"\./)
  assert.ok(!calls.some(c => c.startsWith('or folders create') || c.startsWith('or roles assign')))
})

const fullPage = row => ({ Data: Array.from({ length: 1000 }, (_, i) => row(i)) })

test('a full page of folder users stops before any assign: the group\'s roles cannot be proven', { skip }, () => {
  const { r, calls } = run(['AdminDashboards', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('AdminDashboards')]: { Data: [{ Name: 'AdminDashboards', Path: 'AdminDashboards', Key: 'fk-old' }] },
    [IN_FOLDER('fk-old')]: fullPage(i => ({ Key: `u-${i}`, Roles: 'Viewer' })),
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /users list-in-folder returned a full page \(1000\) for fk-old — cannot prove the group's current roles, not assigning/)
  assert.ok(!calls.some(c => c.startsWith('or roles assign')))
})

test('a full page of folders without an exact match stops before any create', { skip }, () => {
  const { r, calls } = run(['Shared', '--yes'], {
    [ROLES]: roleList, [USERS]: groupList,
    [folders('Shared')]: fullPage(i => ({ Path: `Shared/F${i}`, Key: `fk-${i}` })),
  })
  assert.equal(r.status, 1)
  assert.match(r.stderr, /folders list returned a full page \(1000\) under "Shared" without an exact match/)
  assert.ok(!calls.some(c => c.startsWith('or folders create') || c.startsWith('or roles assign')))
})
