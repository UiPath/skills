#!/usr/bin/env node
/**
 * setup-admin-folder.mjs — Idempotent AdminDashboards folder provisioning
 *
 * Creates the folder and assigns Folder Administrator to the Administrators
 * group, keeping the group's other roles on that folder. Skips steps already done.
 *
 * Usage:
 *   node setup-admin-folder.mjs <FOLDER_PATH> [PROJECT_DIR] [--yes]
 *
 * FOLDER_PATH is the full folder path (`AdminDashboards` = the top-level folder,
 * `Shared/AdminDashboards` = nested). Without --yes the script only reads and
 * prints a `PLAN:` line, so the grant can be confirmed; --yes applies it.
 *
 * If PROJECT_DIR is provided, reads folderKey from .dashboard/state.json
 * first and exits immediately if already provisioned.
 */

import { execFileSync }                         from 'child_process'
import { existsSync, readFileSync, writeFileSync, renameSync } from 'fs'
import { join, resolve }                        from 'path'

const CONFIRMED   = process.argv.includes('--yes')
const [FOLDER_NAME, projectArg] = process.argv.slice(2).filter(a => a !== '--yes')
const PROJECT_DIR = projectArg ? resolve(projectArg) : null

if (!FOLDER_NAME) {
  process.stderr.write('Usage: node setup-admin-folder.mjs <FOLDER_PATH> [PROJECT_DIR] [--yes]\n')
  process.exit(1)
}

// Pass argv as an array (NOT a shell string) so values like FOLDER_NAME can never
// inject shell commands — execFileSync does not spawn a shell.
function uip(args) {
  return JSON.parse(execFileSync('uip', [...args, '--output', 'json'], { encoding: 'utf8' }))
}

// One page of rows; a full page means more may exist, so callers stop rather than guess.
const LIMIT = '1000'

function log(msg) { process.stdout.write(msg + '\n') }
function fail(msg) { process.stderr.write(`ERROR: ${msg}\n`); process.exit(1) }

function updateState(projectDir, folderKey, folderName) {
  const fp    = join(projectDir, '.dashboard', 'state.json')
  if (!existsSync(fp)) return
  const state = JSON.parse(readFileSync(fp, 'utf8'))
  state.deployment       = state.deployment ?? {}
  state.deployment.folderKey  = folderKey
  state.deployment.folderName = folderName
  const tmp = fp + '.tmp'
  writeFileSync(tmp, JSON.stringify(state, null, 2))
  renameSync(tmp, fp)
}

async function main() {
  // Fast-path: already provisioned
  if (PROJECT_DIR) {
    const statePath = join(PROJECT_DIR, '.dashboard', 'state.json')
    if (existsSync(statePath)) {
      const state = JSON.parse(readFileSync(statePath, 'utf8'))
      if (state.deployment?.folderKey) {
        log(`✓ Already provisioned (folderKey: ${state.deployment.folderKey})`)
        process.exit(0)
      }
    }
  }

  log(`\n[Phase 1] Looking up role, group, and folder in parallel…`)

  const [rolesResult, usersResult, foldersResult] = await Promise.all([
    Promise.resolve(uip(['or','roles','list','--sort-by','Id asc','--limit','500'])),
    Promise.resolve(uip(['or','users','list','--username','Administrators'])),
    Promise.resolve(uip(['or','folders','list','--all','--path',FOLDER_NAME,'--limit',LIMIT])),
  ]).catch(e => fail(e.message))

  // Extract Folder Administrator role key
  const adminRole = rolesResult.Data?.find(r => r.Name === 'Folder Administrator')
  if (!adminRole) fail('"Folder Administrator" role not found. Check: uip or roles list --output json')
  const roleKey = adminRole.Key
  log(`  ✓ Folder Administrator role: ${roleKey}`)

  // Extract Administrators group key (case-insensitive)
  const group = usersResult.Data?.find(u => {
    const name = (u.UserName ?? u.Name ?? '').toLowerCase()
    const type = (u.Type ?? u.type ?? '').toLowerCase()
    return name === 'administrators' && (type.includes('group') || type === '')
  })
  if (!group) {
    const available = (usersResult.Data ?? [])
      .filter(u => (u.Type ?? '').toLowerCase().includes('group'))
      .map(u => u.UserName ?? u.Name).join(', ')
    fail(`"Administrators" group not found. Available groups: ${available || '(none)'}`)
  }
  const groupKey = group.Key
  log(`  ✓ Administrators group: ${groupKey}`)

  // Match the full path, never a same-named folder elsewhere in the tree.
  let folderKey = foldersResult.Data?.find(f => (f.Path ?? '').toLowerCase() === FOLDER_NAME.toLowerCase())?.Key
  if (!folderKey && foldersResult.Data?.length >= Number(LIMIT)) {
    fail(`folders list returned a full page (${LIMIT}) under "${FOLDER_NAME}" without an exact match — cannot tell if it exists, not creating.`)
  }
  let existingRoleKeys = []

  if (folderKey) {
    log(`  ✓ Folder "${FOLDER_NAME}" already exists: ${folderKey}`)

    // `roles assign` REPLACES the group's roles on the folder, so read them by folder
    // key first. If that read fails or can't be mapped to role keys, stop: no assign.
    log(`\n[Phase 3] Reading the group's current roles on this folder…`)
    let inFolder
    try { inFolder = uip(['or','users','list-in-folder','--folder-key',folderKey,'--limit',LIMIT]) }
    catch (e) { fail(`Could not read current roles on folder ${folderKey} — not assigning, so no role is removed. ${e.message}`) }
    if (!Array.isArray(inFolder?.Data)) fail(`Unexpected users list-in-folder response for ${folderKey} — not assigning.`)
    if (inFolder.Data.length >= Number(LIMIT)) fail(`users list-in-folder returned a full page (${LIMIT}) for ${folderKey} — cannot prove the group's current roles, not assigning.`)
    const roleNames = (inFolder.Data.find(u => u.Key === groupKey)?.Roles ?? '')
      .split(',').map(n => n.trim()).filter(Boolean)
    if (roleNames.some(n => n.toLowerCase() === 'folder administrator')) {
      log(`  ✓ Folder Administrator already assigned — nothing to do.`)
      if (PROJECT_DIR) updateState(PROJECT_DIR, folderKey, FOLDER_NAME)
      log(`\n✓ ${FOLDER_NAME} ready (key: ${folderKey})`)
      return
    }
    existingRoleKeys = roleNames.map(n => rolesResult.Data.find(r => r.Name === n)?.Key)
    if (existingRoleKeys.some(k => !k)) fail(`Could not map current roles (${roleNames.join(', ')}) to role keys — not assigning.`)
    log(`  Role not yet assigned — proceeding. Keeping: ${roleNames.join(', ') || '(none)'}`)
  }

  const target = folderKey ? `folder "${FOLDER_NAME}" (key ${folderKey})` : `new folder "${FOLDER_NAME}"`
  if (!CONFIRMED) {
    log(`\nPLAN: grant "Folder Administrator" to group "Administrators" (key ${groupKey}) on ${target}. Re-run with --yes to apply.`)
    return
  }

  if (!folderKey) {
    log(`\n[Phase 2] Creating folder "${FOLDER_NAME}"…`)
    const i = FOLDER_NAME.lastIndexOf('/')
    const created = uip(['or','folders','create', ...(i < 0 ? [FOLDER_NAME] : [FOLDER_NAME.slice(i + 1), '--parent', FOLDER_NAME.slice(0, i)])])
    folderKey = created.Data?.Key ?? created.Key
    if (!folderKey) fail('Could not extract folder key from create response')
    log(`  ✓ Folder created: ${folderKey}`)
  }

  log(`\n[Phase 4] Assigning Folder Administrator to Administrators…`)
  const allRoleKeys = [...new Set([...existingRoleKeys, roleKey])].join(',')
  uip(['or','roles','assign','--user-key',groupKey,'--role-keys',allRoleKeys,'--folder-key',folderKey])
  log(`  ✓ Role assigned.`)

  if (PROJECT_DIR) updateState(PROJECT_DIR, folderKey, FOLDER_NAME)

  log(`\n✓ ${FOLDER_NAME} is ready (key: ${folderKey})`)
  log(`  Administrators group has Folder Administrator access.`)
}

main().catch(e => { process.stderr.write(`ERROR: ${e.message}\n`); process.exit(1) })
