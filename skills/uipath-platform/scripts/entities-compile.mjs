#!/usr/bin/env node
// Compiles an approved entity schema (entities.json) into Data Fabric creates, and runs them.
//
//   node entities-compile.mjs plan  --schema entities.json --out plan.json [--local] [--ledger ledger.json]
//   node entities-compile.mjs apply --plan plan.json --state state.json --out result.json \
//     (--folder-key <key> [--profile <p>] | --local --solution <dir>)
//
// plan reads the schema, and the ledger when one is named, and touches no network. An exception id (E<n>) in
// any decisions list is refused unless the ledger holds a resolution that closes it. apply runs `uip df` in the plan's order.
// Exit codes: 0 ok; 1 the platform failed or stored something other than what was sent; 2 refused.
// The format, the gates and both responses: references/data-fabric/entities-from-schema-guide.md.

import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export const FIELD_TYPES = [
  'STRING', 'MULTILINE_TEXT', 'DECIMAL', 'BOOLEAN', 'DATE', 'DATETIME_WITH_TZ',
  'CHOICE_SET_SINGLE', 'CHOICE_SET_MULTIPLE', 'RELATIONSHIP',
];
export const MAX_SOURCES = 6;
// Longest length the platform stores per text type.
export const LENGTH_MAX = { STRING: 4000, MULTILINE_TEXT: 10000 };
export const KINDS = ['native', 'federated', 'review'];
export const ROLES = ['owner', 'part', 'copy', 'junction', 'view', 'extension'];
const TOP_KEYS = ['version', 'model', 'namespace', 'choiceSets', 'entities'];
const ENTITY_KEYS = ['kind', 'displayName', 'description', 'decisions', 'realizes', 'fields', 'primary', 'sources'];
const FIELD_KEYS = [
  'type', 'displayName', 'description', 'decisions', 'length', 'precision',
  'required', 'unique', 'choiceSet', 'target', 'display', 'property',
];
const NATIVE_SOURCE_KEYS = ['entity', 'fields', 'join'];
const CONNECTOR_SOURCE_KEYS = ['connection', 'connector', 'object', 'fields', 'properties', 'join', 'primaryKey'];
const DECISION_ID = /^[DER][0-9]+$/;
// Fields every entity already has.
const SYSTEM_FIELDS = ['Id', 'CreateTime', 'UpdateTime', 'CreatedBy', 'UpdatedBy', 'RecordOwner'];
// Data Fabric refuses C# and VB keywords as entity and field names, in any letter case (RESERVED_LANGUAGE_KEYWORDS).
export const LANGUAGE_KEYWORDS = new Set(`abstract as base bool break byte case catch char checked class const continue decimal default
delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is
lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof
stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using virtual void volatile while
addhandler addressof alias and andalso ansi auto boolean byref byval call cbool cbyte cchar cdate cdbl cdec cint clng cobj csbyte cshort
csng cstr ctype cuint culng cushort date declare dim directcast each elseif end endif erase error exit friend function get gettype
getxmlnamespace global gosub handles implements imports inherits integer let lib like loop me mod module mustinherit mustoverride mybase
myclass narrowing next not nothing notinheritable notoverridable of on option optional or orelse overloads overridable overrides
paramarray partial property raiseevent redim rem removehandler resume select set shadows shared single step stop sub synclock then to
trycast until variant wend when widening with withevents writeonly xor`.split(/\s+/));
const FIELD_NAME = /^[A-Za-z][A-Za-z0-9_]{0,99}$/;
// The platform's own refusal: "Entity name must start with a letter, use only letters and numbers, and be 3-100 characters."
const ENTITY_NAME = /^[A-Za-z][A-Za-z0-9]{2,99}$/;
// The platform refuses a reserved SQL word as an entity or field name ("'order' is a reserved SQL word"). This is the
// Transact-SQL reserved keyword list; any letter case.
export const SQL_RESERVED = new Set(`add all alter and any as asc authorization backup begin between break browse bulk by cascade case check
checkpoint close clustered coalesce collate column commit compute constraint contains containstable continue convert create cross
current current_date current_time current_timestamp current_user cursor database dbcc deallocate declare default delete deny desc disk
distinct distributed double drop dump else end errlvl escape except exec execute exists exit external fetch file fillfactor for foreign
freetext freetexttable from full function goto grant group having holdlock identity identity_insert identitycol if in index inner insert
intersect into is join key kill left like lineno load merge national nocheck nonclustered not null nullif of off offsets on open
opendatasource openquery openrowset openxml option or order outer over percent pivot plan precision primary print proc procedure public
raiserror read readtext reconfigure references replication restore restrict return revert revoke right rollback rowcount rowguidcol rule
save schema securityaudit select semantickeyphrasetable semanticsimilaritydetailstable semanticsimilaritytable session_user set setuser
shutdown some statistics system_user table tablesample textsize then to top tran transaction trigger truncate try_convert tsequal union
unique unpivot update updatetext use user values varying view waitfor when where while with within writetext`.split(/\s+/));
const CHOICE_SET_NAME = /^[A-Za-z0-9]+$/;
const VALUE_NAME = /^[A-Za-z][A-Za-z0-9]*$/;

const hash = (text) => createHash('sha256').update(text).digest('hex').slice(0, 16);
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const names = (o) => Object.keys(o).sort();
const sortedSet = (xs) => [...new Set(xs)].sort();
const lower = (s) => s.toLowerCase();
const isChoiceSet = (type) => type === 'CHOICE_SET_SINGLE' || type === 'CHOICE_SET_MULTIPLE';

// A federated entity's parts: the primary, then its sources in file order.
const sourcesOf = (e) => (Array.isArray(e.sources) ? e.sources : []);
const partsOf = (e) => [e.primary, ...sourcesOf(e)];
const isConnector = (p) => p.connection !== undefined;
const labelOf = (p) => (isConnector(p) ? `${p.connection}/${p.object}` : p.entity);
// A source selects a field by its name: the map key of a native source, the entry of a connector source's fields.
const selects = (p, name) => {
  if (!isObj(p)) return false;
  return isConnector(p) ? Array.isArray(p.fields) && p.fields.includes(name) : isObj(p.fields) && name in p.fields;
};
/** The join of a source as { primaryField, field }, whether written as a string or as an object. */
const joinOf = (s) => (typeof s.join === 'string' ? { primaryField: s.join, field: s.join } : s.join);

// ---- check ------------------------------------------------------------------------------------------------

/** Checks a parsed entities.json. Returns the reasons it is refused; empty when it can be compiled. */
export function check(schema) {
  if (!isObj(schema)) return ['the file is not a JSON object'];
  const why = [];
  checkTop(schema, why);
  const sets = schema.choiceSets ?? {};
  const ents = schema.entities;
  if (!isObj(sets)) why.push('choiceSets must be an object');
  if (!isObj(ents) || !Object.keys(ents).length) return [...why, 'entities must be an object with at least one entity'];
  const ctx = { ents, sets: isObj(sets) ? sets : {} };
  for (const [name, cs] of Object.entries(ctx.sets)) checkChoiceSet(name, cs, why);
  for (const [name, e] of Object.entries(ents)) checkEntity(name, e, ctx, why);
  // A choice set is stored as an entity: both are rows of one table, with one unique index on the name and one
  // on the display name per folder. Deploy refuses a clash ("An entity with the same name 'ZipCodeType' or
  // display name 'Type' already exists"), though local create and validate accept it.
  uniqueFolderNames(ctx.sets, ents, why);
  const cycle = findCycle(ents);
  if (cycle) {
    why.push(`relationships form a cycle (${cycle.join(' → ')}): each target must exist before the field that points at it`);
  }
  return why;
}

/** Refuses two resources of the folder, entity or choice set, that share a name or a display name in any letter case. */
function uniqueFolderNames(choiceSets, entities, why) {
  const resources = [
    ...Object.entries(choiceSets).map(([name, item]) => ({ kind: 'choice set', name, item })),
    ...Object.entries(entities).map(([name, item]) => ({ kind: 'entity', name, item })),
  ].filter(({ item }) => isObj(item));
  const takenName = new Map();
  const takenDisplayName = new Map();
  for (const resource of resources) {
    const label = `${resource.kind} ${resource.name}`;
    const displayName = typeof resource.item.displayName === 'string' ? resource.item.displayName : resource.name;
    const nameOwner = takenName.get(lower(resource.name));
    if (nameOwner) why.push(`${label}: name "${resource.name}" is already ${nameOwner}'s, in any letter case; entities and choice sets share one namespace per folder`);
    else takenName.set(lower(resource.name), label);
    const displayOwner = takenDisplayName.get(lower(displayName));
    if (displayOwner) why.push(`${label}: display name "${displayName}" is already ${displayOwner}'s, in any letter case; entities and choice sets share one namespace per folder`);
    else takenDisplayName.set(lower(displayName), label);
  }
}

function checkTop(schema, why) {
  for (const k of Object.keys(schema)) if (!TOP_KEYS.includes(k)) why.push(`unknown key "${k}"`);
  if (schema.version === 1) why.push('version 1 is no longer accepted; move entities.json to version 2');
  else if (schema.version !== 2) why.push('version must be 2');
  if (schema.model !== undefined && typeof schema.model !== 'string') why.push('model must be a string');
  const ns = schema.namespace;
  if (ns !== undefined && !(typeof ns === 'string' && /[#/]$/.test(ns))) why.push('namespace must be a string ending in # or /');
}

function checkDecisions(at, decisions, why) {
  if (decisions === undefined) return;
  if (!Array.isArray(decisions) || decisions.some((d) => typeof d !== 'string' || !DECISION_ID.test(d))) {
    why.push(`${at}: decisions is an array of ledger ids like D1, E2, R3`);
  }
}

function checkChoiceSet(name, cs, why) {
  const at = `choice set ${name}`;
  if (!CHOICE_SET_NAME.test(name)) why.push(`${at}: a choice-set name is letters and digits only`);
  if (!isObj(cs) || !Array.isArray(cs.values) || !cs.values.length) {
    why.push(`${at}: needs values`);
    return;
  }
  for (const k of Object.keys(cs)) if (!['displayName', 'values'].includes(k)) why.push(`${at}: unknown key "${k}"`);
  const seen = new Set();
  for (const v of cs.values) {
    if (!isObj(v) || typeof v.name !== 'string') {
      why.push(`${at}: each value needs a name`);
      continue;
    }
    if (!VALUE_NAME.test(v.name)) why.push(`${at}.${v.name}: a value name is letters and digits, starting with a letter`);
    // The platform refuses a C# or VB keyword as a value name, matched in its own letter case ("'true' is a reserved
    // C# keyword"); a suffix or another case passes, and the label keeps the model's word.
    if (LANGUAGE_KEYWORDS.has(v.name)) why.push(`${at}.${v.name}: a C# or VB keyword, not a usable value name; keep it as displayName`);
    if (seen.has(lower(v.name))) why.push(`${at}.${v.name}: the value is listed twice`);
    seen.add(lower(v.name));
  }
}

function checkEntity(name, e, ctx, why) {
  const at = `entity ${name}`;
  if (!ENTITY_NAME.test(name)) {
    why.push(`${at}: an entity name starts with a letter and holds only letters and digits, 3-100 characters`);
  }
  if (SQL_RESERVED.has(lower(name))) why.push(`${at}: a reserved SQL word, not a usable entity name`);
  // Create refuses it in any letter case: "NAME_RESERVED: Entity name 'Event' is a reserved C# or VB keyword".
  if (LANGUAGE_KEYWORDS.has(lower(name))) why.push(`${at}: a C# or VB keyword, not a usable entity name`);
  if (!isObj(e)) {
    why.push(`${at}: must be an object`);
    return;
  }
  for (const k of Object.keys(e)) if (!ENTITY_KEYS.includes(k)) why.push(`${at}: unknown key "${k}"`);
  if (!KINDS.includes(e.kind)) {
    why.push(`${at}: kind must be one of ${KINDS.join(', ')}`);
    return;
  }
  if (e.kind === 'review') {
    why.push(`${at}: kind is still "review"; the review settles native or federated before anything is created`);
  }
  if (e.description !== undefined && typeof e.description !== 'string') why.push(`${at}: description must be a string`);
  checkDecisions(at, e.decisions, why);
  checkRealizes(name, e, why);
  if (e.kind === 'federated') checkFederated(name, e, ctx.ents, why);
  else checkNative(name, e, ctx, why);
}

function checkRealizes(name, e, why) {
  const at = `entity ${name}`;
  const realizes = Array.isArray(e.realizes) ? e.realizes : [];
  if (!realizes.length) why.push(`${at}: realizes names no class`);
  for (const r of realizes) {
    if (!isObj(r) || typeof r.class !== 'string' || !ROLES.includes(r.role)) {
      why.push(`${at}: each realizes entry needs a class and a role (${ROLES.join(', ')})`);
    } else if (r.role === 'extension') {
      if (e.kind !== 'native') why.push(`${at}: the extension role belongs to a native entity`);
      else if (typeof r.key !== 'string') why.push(`${at}: an extension of ${r.class} needs key: its field holding the external key value`);
      else if (!(isObj(e.fields) && r.key in e.fields)) why.push(`${at}: the extension key "${r.key}" is not a field of ${name}`);
    }
  }
}

// ---- check: native entities ---------------------------------------------------------------------------------

function checkNative(name, e, ctx, why) {
  const at = `entity ${name}`;
  if (e.primary !== undefined || e.sources !== undefined) why.push(`${at}: primary and sources belong to a federated entity`);
  if (!isObj(e.fields) || !Object.keys(e.fields).length) {
    why.push(`${at}: has no fields`);
    return;
  }
  for (const [fname, f] of Object.entries(e.fields)) {
    if (lower(fname) === lower(name)) why.push(`${at}.${fname}: a field cannot share its entity's name, in any letter case`);
    checkField(`${name}.${fname}`, fname, f, ctx, why);
  }
  const junction = Array.isArray(e.realizes) && e.realizes.some((r) => r?.role === 'junction');
  const relationships = Object.values(e.fields).filter((f) => isObj(f) && f.type === 'RELATIONSHIP').length;
  if (junction && relationships < 2) why.push(`${at}: a junction holds a relationship to each side; it has ${relationships}`);
}

function checkField(at, fname, f, ctx, why) {
  if (!FIELD_NAME.test(fname)) why.push(`${at}: a field name starts with a letter and holds letters, digits and _`);
  if (SYSTEM_FIELDS.includes(fname)) why.push(`${at}: every entity already has a field of this name`);
  if (LANGUAGE_KEYWORDS.has(lower(fname))) why.push(`${at}: a C# or VB keyword, not a usable field name`);
  if (SQL_RESERVED.has(lower(fname))) why.push(`${at}: a reserved SQL word, not a usable field name`);
  if (!isObj(f)) {
    why.push(`${at}: must be an object`);
    return;
  }
  for (const k of Object.keys(f)) if (!FIELD_KEYS.includes(k)) why.push(`${at}: unknown key "${k}"`);
  if (f.description !== undefined && typeof f.description !== 'string') why.push(`${at}: description must be a string`);
  checkDecisions(at, f.decisions, why);
  if (!FIELD_TYPES.includes(f.type)) {
    why.push(`${at}: type must be one of ${FIELD_TYPES.join(', ')}`);
    return;
  }
  checkSize(at, f, why);
  checkChoiceSetField(at, f, ctx.sets, why);
  checkRelationship(at, f, ctx.ents, why);
  for (const b of ['required', 'unique']) {
    if (f[b] !== undefined && typeof f[b] !== 'boolean') why.push(`${at}: ${b} is true or false`);
  }
}

function checkSize(at, f, why) {
  const max = LENGTH_MAX[f.type];
  if (max === undefined) {
    if (f.length !== undefined) why.push(`${at}: length belongs to a STRING or MULTILINE_TEXT`);
  } else if (f.length === undefined) {
    why.push(`${at}: a ${f.type} needs a length; none is defaulted`);
  } else if (!(Number.isInteger(f.length) && f.length >= 1 && f.length <= max)) {
    why.push(`${at}: a ${f.type} length is 1-${max}`);
  }
  if (f.type !== 'DECIMAL') {
    if (f.precision !== undefined) why.push(`${at}: precision belongs to a DECIMAL`);
  } else if (!(Number.isInteger(f.precision) && f.precision >= 0)) {
    why.push(`${at}: a DECIMAL needs a precision; none is defaulted`);
  }
}

function checkChoiceSetField(at, f, sets, why) {
  if (!isChoiceSet(f.type)) {
    if (f.choiceSet !== undefined) why.push(`${at}: choiceSet belongs to a CHOICE_SET_SINGLE or CHOICE_SET_MULTIPLE`);
  } else if (typeof f.choiceSet !== 'string' || !Object.hasOwn(sets, f.choiceSet)) {
    why.push(`${at}: choice set "${f.choiceSet}" is not in choiceSets`);
  }
}

function checkRelationship(at, f, ents, why) {
  if (f.type !== 'RELATIONSHIP') {
    if (f.target !== undefined) why.push(`${at}: target belongs to a RELATIONSHIP`);
    if (f.display !== undefined) why.push(`${at}: display belongs to a RELATIONSHIP`);
    return;
  }
  const target = isObj(ents[f.target]) ? ents[f.target] : undefined;
  if (target?.kind !== 'native') {
    const is = target?.kind ? `a ${target.kind} entity` : 'not in the file';
    why.push(`${at}: a relationship must point at a native entity of this file; "${f.target}" is ${is}`);
  } else if (typeof f.display !== 'string') {
    why.push(`${at}: a RELATIONSHIP needs display: the field of ${f.target} shown for the related record; the Developer chooses it`);
  } else if (f.display !== 'Id' && !(isObj(target.fields) && f.display in target.fields)) {
    why.push(`${at}: display "${f.display}" is not a field of ${f.target}`);
  }
}

function findCycle(ents) {
  const edges = (e) => Object.values(isObj(ents[e]?.fields) ? ents[e].fields : {})
    .filter((f) => f?.type === 'RELATIONSHIP' && ents[f.target])
    .map((f) => f.target)
    .sort();
  const state = {};
  const visit = (e, path) => {
    if (state[e] === 'done') return null;
    if (state[e] === 'open') return [...path.slice(path.indexOf(e)), e];
    state[e] = 'open';
    for (const t of edges(e)) {
      const cycle = visit(t, [...path, e]);
      if (cycle) return cycle;
    }
    state[e] = 'done';
    return null;
  };
  for (const e of names(ents)) {
    const cycle = visit(e, []);
    if (cycle) return cycle;
  }
  return null;
}

// ---- check: federated entities ------------------------------------------------------------------------------

function checkFederated(name, e, ents, why) {
  const at = `entity ${name}`;
  if (e.fields !== undefined) why.push(`${at}: a federated entity selects fields from its sources; it has no fields of its own`);
  const parts = [];
  if (isObj(e.primary)) parts.push({ p: e.primary, role: 'primary' });
  else why.push(`${at}: needs primary: a native { entity, fields } or a connector { connection, connector, object, fields }`);
  // One connector object is a federated entity of its own (no joins); one native entity alone is not worth a view.
  if (e.sources !== undefined && !Array.isArray(e.sources)) {
    why.push(`${at}: sources must be a list`);
  } else if (!sourcesOf(e).length && !(isObj(e.primary) && isConnector(e.primary))) {
    why.push(`${at}: a view over one native entity adds nothing; give it at least one source`);
  } else {
    parts.push(...sourcesOf(e).map((p) => ({ p, role: 'source' })));
  }
  if (parts.length > MAX_SOURCES) why.push(`${at}: ${parts.length} sources counting the primary; at most ${MAX_SOURCES}`);
  const seen = { natives: new Set(), pairs: new Set(), selected: new Map() };
  for (const { p, role } of parts) checkSource(at, p, role, { name, primary: e.primary, ents, seen }, why);
}

function checkSource(at, p, role, ctx, why) {
  if (!isObj(p)) {
    why.push(`${at}: each source must be an object`);
    return;
  }
  const native = p.entity !== undefined;
  if (native === isConnector(p)) {
    const has = native ? 'both' : 'neither';
    why.push(`${at}: a source is either a native (entity) or a connector (connection, connector, object); this one has ${has}`);
    return;
  }
  const allowed = native ? NATIVE_SOURCE_KEYS : CONNECTOR_SOURCE_KEYS;
  for (const k of Object.keys(p)) if (!allowed.includes(k)) why.push(`${at}: source ${labelOf(p)}: unknown key "${k}"`);
  if (role === 'primary' && p.join !== undefined) why.push(`${at}: the primary takes no join`);
  const usable = native ? checkNativeSource(at, p, ctx, why) : checkConnectorSource(at, p, ctx, why);
  if (usable && role === 'source') checkJoin(at, p, ctx.primary, why);
}

/** Returns false when the source is too broken for its join to be checked. */
function checkNativeSource(at, p, { name, ents, seen }, why) {
  const src = ents[p.entity];
  if (!isObj(src) || src.kind !== 'native') {
    why.push(`${at}: source "${p.entity}" is not a native entity of this file`);
    return false;
  }
  if (seen.natives.has(p.entity)) why.push(`${at}: native ${p.entity} is a source twice`);
  seen.natives.add(p.entity);
  if (!isObj(p.fields) || !Object.keys(p.fields).length) {
    why.push(`${at}: selects no fields from ${p.entity}`);
    return false;
  }
  for (const [from, as] of Object.entries(p.fields)) {
    if (!(isObj(src.fields) && from in src.fields)) why.push(`${at}: ${p.entity} has no field "${from}"`);
    if (typeof as !== 'string' || !FIELD_NAME.test(as)) why.push(`${at}: ${p.entity}.${from} needs a usable name in the view`);
    else if (lower(as) === lower(name)) why.push(`${at}: ${p.entity}.${from} is selected as "${as}"; a field cannot share its entity's name, in any letter case`);
    // The tenant refuses a view where two native sources select a field under one name. The CLI renames a
    // connector column that collides, so only native names are checked here.
    if (seen.selected.has(as)) why.push(`${at}: "${as}" is selected from both ${seen.selected.get(as)} and ${p.entity}; rename one`);
    seen.selected.set(as, p.entity);
  }
  return true;
}

/** Returns false when the source is too broken for its join to be checked. */
function checkConnectorSource(at, p, { name, seen }, why) {
  const label = labelOf(p);
  for (const k of ['connection', 'connector', 'object']) {
    if (typeof p[k] !== 'string' || !p[k]) why.push(`${at}: a connector source needs ${k}, a non-empty string`);
  }
  const pair = `${p.connection}\u0000${p.object}`;
  if (seen.pairs.has(pair)) why.push(`${at}: ${label} is a source twice`);
  seen.pairs.add(pair);
  if (!Array.isArray(p.fields) || !p.fields.length || p.fields.some((f) => typeof f !== 'string' || !f)) {
    why.push(`${at}: source ${label} needs fields: the external field names selected, non-empty strings`);
    return false;
  }
  if (new Set(p.fields).size !== p.fields.length) why.push(`${at}: source ${label} selects a field twice`);
  for (const fld of p.fields) {
    if (lower(fld) === lower(name)) why.push(`${at}: source ${label} selects "${fld}"; a field cannot share its entity's name, in any letter case`);
  }
  checkPrimaryKey(at, p, label, why);
  if (p.properties === undefined) return true;
  if (!isObj(p.properties)) {
    why.push(`${at}: source ${label}: properties maps a selected field to a Class.prop`);
    return true;
  }
  for (const [f, prop] of Object.entries(p.properties)) {
    if (!p.fields.includes(f)) why.push(`${at}: source ${label}: properties names "${f}", which is not in fields`);
    if (typeof prop !== 'string' || !prop) why.push(`${at}: source ${label}: properties.${f} must be a Class.prop string`);
  }
  return true;
}

// A key named for a source whose connector reports none (Snowflake, JDBC). The CLI checks it against the
// source's fields and refuses one that contradicts a reported key; here each part must be a selected field.
function checkPrimaryKey(at, p, label, why) {
  if (p.primaryKey === undefined) return;
  if (typeof p.primaryKey !== 'string' || !p.primaryKey.trim()) {
    why.push(`${at}: source ${label}: primaryKey is an external field name, or several joined by commas`);
    return;
  }
  for (const part of p.primaryKey.split(',').map((x) => x.trim())) {
    if (!p.fields.includes(part)) why.push(`${at}: source ${label}: primaryKey names "${part}", which is not in fields`);
  }
}

function checkJoin(at, p, primary, why) {
  const label = labelOf(p);
  if (p.join === undefined) {
    why.push(`${at}: source ${label} needs join: the field it shares with the primary`);
    return;
  }
  if (isObj(p.join)) {
    for (const k of Object.keys(p.join)) {
      if (!['primaryField', 'field'].includes(k)) why.push(`${at}: source ${label}: join has unknown key "${k}"`);
    }
  }
  const { primaryField, field } = joinOf(p) ?? {};
  if (typeof primaryField !== 'string' || typeof field !== 'string') {
    why.push(`${at}: source ${label} needs join: a field name, or { primaryField, field }`);
    return;
  }
  // The CLI adds an unselected join field to the entity on its own; requiring it keeps every column in the manifest.
  if (!selects(p, field)) why.push(`${at}: ${label} must select its join field "${field}"`);
  if (!selects(primary, primaryField)) why.push(`${at}: the primary must select the join field "${primaryField}"`);
}

// ---- plan -------------------------------------------------------------------------------------------------

/** Choice sets by name, natives with each relationship target first, federated entities last. */
export function createOrder(schema) {
  const ents = schema.entities;
  const natives = [];
  const seen = new Set();
  const visit = (e) => {
    if (seen.has(e)) return;
    seen.add(e);
    for (const f of Object.values(ents[e].fields)) if (f.type === 'RELATIONSHIP') visit(f.target);
    natives.push(e);
  };
  names(ents).filter((e) => ents[e].kind === 'native').forEach(visit);
  return [
    ...names(schema.choiceSets ?? {}).map((n) => `choiceSet ${n}`),
    ...natives.map((n) => `entity ${n}`),
    ...names(ents).filter((e) => ents[e].kind === 'federated').map((n) => `entity ${n}`),
  ];
}

/** Compiles entities.json text into the plan response. Never throws on bad input: refusals come back in `refused`. */
/** The exception ids the schema rests on that no resolution closes, as refusals. The ledger is the parsed
 *  ledger file, or undefined when none was named: then every cited exception is unproven and refused. */
export function openExceptions(schema, ledger) {
  const cited = new Map();
  const cite = (at, decisions) => {
    for (const id of Array.isArray(decisions) ? decisions : []) {
      if (typeof id === 'string' && id.startsWith('E')) cited.set(id, [...(cited.get(id) ?? []), at]);
    }
  };
  for (const [name, cs] of Object.entries(isObj(schema.choiceSets) ? schema.choiceSets : {})) cite(`choice set ${name}`, cs?.decisions);
  for (const [name, e] of Object.entries(schema.entities)) {
    cite(`entity ${name}`, e.decisions);
    if (isObj(e.fields)) for (const [fname, f] of Object.entries(e.fields)) cite(`${name}.${fname}`, f?.decisions);
  }
  if (!cited.size) return [];
  const rows = Array.isArray(ledger?.rows) ? ledger.rows : null;
  if (ledger !== undefined && !rows) return ['the ledger has no rows array'];
  const known = new Set((rows ?? []).map((r) => r?.id));
  const closed = new Set((rows ?? []).filter((r) => r?.kind === 'resolution').map((r) => r.closes));
  const ids = [...cited.keys()].sort((a, b) => Number(a.slice(1)) - Number(b.slice(1)));
  return ids.filter((id) => !closed.has(id)).map((id) => {
    const where = cited.get(id).join(', ');
    if (!rows) return `${id} (cited by ${where}): no ledger was named, so nothing shows it is resolved; pass --ledger`;
    if (!known.has(id)) return `${id} (cited by ${where}): not in the ledger`;
    return `${id} (cited by ${where}): still open, no resolution closes it; the value written is its recommendation, not a decision`;
  });
}

export function plan(text, { local = false, ledger } = {}) {
  const target = local ? 'local' : 'folder';
  const response = { schemaHash: hash(text), target, order: [], steps: [], trace: [], refused: [] };
  let schema;
  try {
    schema = JSON.parse(text);
  } catch (err) {
    response.refused.push(`not JSON: ${err.message}`);
    return response;
  }
  response.refused = check(schema);
  if (!response.refused.length && !local) response.refused = folderRefusals(schema);
  // Open exceptions are reported beside every other refusal, so one plan shows the review all of its questions.
  if (isObj(schema) && isObj(schema.entities)) response.refused.push(...openExceptions(schema, ledger));
  if (response.refused.length) return response;
  response.order = createOrder(schema);
  response.connections = connectionsOf(schema);
  response.steps = response.order.map((id) => stepOf(id, schema, local));
  response.trace = traceOf(schema);
  return response;
}

const federatedEntries = (schema) => Object.entries(schema.entities).filter(([, e]) => e.kind === 'federated');

function folderRefusals(schema) {
  return federatedEntries(schema)
    .filter(([, e]) => partsOf(e).some(isConnector))
    .map(([name]) => `entity ${name}: a federated entity over a connection is compiled for --local only`);
}

function connectionsOf(schema) {
  const connectors = federatedEntries(schema).flatMap(([, e]) => partsOf(e).filter(isConnector));
  return sortedSet(connectors.map((p) => p.connection));
}

function stepOf(id, schema, local) {
  const [kind, name] = id.split(' ');
  if (kind === 'choiceSet') {
    const cs = schema.choiceSets[name];
    const values = cs.values.map((v) => [v.name, v.displayName ?? v.name]);
    return { id, kind, name, displayName: cs.displayName ?? name, values };
  }
  const e = schema.entities[name];
  const body = e.kind === 'native' ? nativeBody(name, e, local) : federatedBody(name, e, local);
  return { id, kind: 'entity', entityKind: e.kind, name, dependsOn: dependsOnOf(e), decisions: decisionsOf(e), body };
}

function dependsOnOf(e) {
  if (e.kind !== 'native') return sortedSet(partsOf(e).filter((p) => !isConnector(p)).map((p) => `entity ${p.entity}`));
  return sortedSet(Object.values(e.fields).flatMap((f) => {
    if (f.type === 'RELATIONSHIP') return [`entity ${f.target}`];
    return isChoiceSet(f.type) ? [`choiceSet ${f.choiceSet}`] : [];
  }));
}

/** The ledger ids an entity rests on: its own and, for a native, its fields'. Listed beside the body, never in it. */
function decisionsOf(e) {
  const fields = e.kind === 'native' ? Object.values(e.fields).flatMap((f) => f.decisions ?? []) : [];
  return sortedSet([...(e.decisions ?? []), ...fields]);
}

// ---- plan: bodies -------------------------------------------------------------------------------------------
// On --local a body names what it references; on a folder it carries {{…}} placeholders that apply fills with ids.

const realizesText = (e) => sortedSet(e.realizes.map((r) => `:${r.class}`)).join(', ');

function nativeBody(name, e, local) {
  return {
    displayName: e.displayName ?? name,
    description: e.description ?? `Realizes ${realizesText(e)} (native).`,
    fields: Object.entries(e.fields).map(([f, d]) => fieldBody(f, d, local)),
  };
}

function fieldBody(name, f, local) {
  const b = { name, type: f.type, displayName: f.displayName ?? name, isRequired: f.required === true };
  if (f.description !== undefined) b.description = f.description;
  if (f.unique) b.isUnique = true;
  if (f.type in LENGTH_MAX) b.lengthLimit = f.length;
  if (f.type === 'DECIMAL') b.decimalPrecision = f.precision;
  if (isChoiceSet(f.type)) {
    Object.assign(b, local ? { choiceSetName: f.choiceSet } : { choiceSetId: `{{choiceSet ${f.choiceSet}.id}}` });
  }
  if (f.type === 'RELATIONSHIP') {
    Object.assign(b, local
      ? { referenceEntityName: f.target, referenceFieldName: f.display }
      : {
        referenceEntityId: `{{entity ${f.target}.id}}`,
        referenceFieldId: `{{entity ${f.target}.field ${f.display}}}`,
        referenceFolderKey: '{{folderKey}}',
      });
  }
  return b;
}

function federatedBody(name, e, local) {
  const body = {
    displayName: e.displayName ?? name,
    description: e.description ?? `Federated view over ${partsOf(e).map(labelOf).join(', ')}.`,
    externalFields: partsOf(e).map((p) => externalFieldsOf(p, local)),
  };
  // A federated entity over one connector object has no joins at all.
  if (sourcesOf(e).length) body.joins = sourcesOf(e).map((s) => joinBody(e.primary, s, local));
  return body;
}

// A connector source is compiled for --local only (plan refuses it on a folder).
function externalFieldsOf(p, local) {
  if (isConnector(p)) {
    const key = p.primaryKey === undefined ? {} : { primaryKey: p.primaryKey };
    return { connectionName: p.connection, object: p.object, ...key, fields: [...p.fields] };
  }
  const fields = Object.entries(p.fields).map(([from, as]) => (from === as ? from : { source: from, name: as }));
  if (local) return { entityName: p.entity, fields };
  return { entityId: `{{entity ${p.entity}.id}}`, folderKey: '{{folderKey}}', fields };
}

// A join side is an object and its connection. A native side's object is its entity, and its connection is the
// entity too: its name on --local, its id on a folder (the CLI: "the source's connection id, or entity id for a
// native source").
function joinSide(p, local) {
  if (isConnector(p)) return { object: p.object, connection: p.connection };
  return { object: p.entity, connection: local ? p.entity : `{{entity ${p.entity}.id}}` };
}

function joinBody(primary, source, local) {
  const { primaryField, field } = joinOf(source);
  const from = joinSide(primary, local);
  const to = joinSide(source, local);
  const connections = local
    ? { sourceConnectionName: from.connection, relatedConnectionName: to.connection }
    : { sourceConnectionId: from.connection, relatedConnectionId: to.connection };
  return {
    source: from.object,
    relatedSource: to.object,
    sourceField: primaryField,
    relatedField: field,
    ...connections,
  };
}

// ---- plan: trace --------------------------------------------------------------------------------------------

function traceOf(schema) {
  const ents = schema.entities;
  const iri = (property) => (schema.namespace === undefined ? {} : { iri: schema.namespace + property });
  return names(ents).flatMap((name) => {
    const e = ents[name];
    if (e.kind === 'native') return nativeTrace(name, e, iri);
    return partsOf(e).flatMap((p) => (isConnector(p) ? connectorTrace(name, p, iri) : viewTrace(name, p, ents, iri)));
  });
}

function nativeTrace(name, e, iri) {
  const roleFor = (property) => e.realizes.find((r) => r.class === property.split('.')[0])?.role ?? null;
  return Object.entries(e.fields)
    .filter(([, f]) => f.property)
    .map(([field, { property }]) => ({ property, entity: name, field, role: roleFor(property), ...iri(property) }));
}

// `field` stays null until apply reads back the column the CLI named.
function connectorTrace(name, p, iri) {
  return Object.entries(p.properties ?? {}).map(([sourceField, property]) => (
    { property, entity: name, role: 'federated', source: labelOf(p), sourceField, field: null, ...iri(property) }));
}

function viewTrace(name, p, ents, iri) {
  return Object.entries(p.fields).flatMap(([from, as]) => {
    const { property } = ents[p.entity].fields[from];
    if (!property) return [];
    return [{ property, entity: name, field: as, role: 'view', from: `${p.entity}.${from}`, ...iri(property) }];
  });
}

// ---- apply: uip and placeholders ----------------------------------------------------------------------------

// The run's uip must not update or install tools under it.
const ENV = {
  UIPATH_CLI_DISABLE_VERSION_SYNC: '1',
  UIPATH_CLI_DISABLE_AUTOINSTALL: '1',
  UIPATH_CLI_DISABLE_TOOL_LINE_CHECK: '1',
};

function uip(args, { cwd, profile }) {
  const full = [...args, '--output', 'json', ...(profile ? ['--profile', profile] : [])];
  const r = spawnSync('uip', full, { cwd, encoding: 'utf8', env: { ...process.env, ...ENV } });
  const out = r.stdout ?? '';
  try {
    const parsed = JSON.parse(out.slice(out.indexOf('{')));
    return { ok: parsed.Result === 'Success', response: parsed };
  } catch {
    const Output = `${out}${r.stderr ?? ''}`.slice(-600);
    return { ok: false, response: { Result: 'Failure', Message: `uip gave no JSON (exit ${r.status})`, Output } };
  }
}

function findId(data) {
  if (!isObj(data)) return null;
  for (const k of ['ID', 'Id', 'id', 'EntityId', 'ChoiceSetId']) {
    if (typeof data[k] === 'string' && /^[0-9a-fA-F-]{36}$/.test(data[k])) return data[k];
  }
  for (const v of Object.values(data)) {
    const got = findId(v);
    if (got) return got;
  }
  return null;
}

/** Replaces each {{…}} placeholder with the id an earlier step's response gave. Throws when that step has none. */
function fill(value, ctx) {
  if (Array.isArray(value)) return value.map((v) => fill(v, ctx));
  if (isObj(value)) return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, fill(v, ctx)]));
  if (typeof value !== 'string') return value;
  const m = /^\{\{(.+)\}\}$/.exec(value);
  if (!m) return value;
  if (m[1] === 'folderKey') return ctx.folderKey;
  const [, step, key, fieldName] = /^(.+?)\.(idField|id|field)(?: (\S+))?$/.exec(m[1]) ?? [];
  const got = key === 'field' ? ctx.created[step]?.fields?.[fieldName] : ctx.created[step]?.[key];
  if (!got) throw new Error(`placeholder {{${m[1]}}} has no value: ${step} was not created first`);
  return got;
}

// ---- apply: read-back ---------------------------------------------------------------------------------------

/** Field-by-field differences between what was sent and what the platform stored. */
export function compare(body, stored, { local }) {
  const byName = new Map((stored ?? []).map((f) => [f.Name, f]));
  const fields = (body.fields ?? []).flatMap((want) => (byName.has(want.name)
    ? fieldDifferences(want, byName.get(want.name), local)
    : [`${want.name}: not stored`]));
  return [...fields, ...externalDifferences(body, stored ?? [], byName)];
}

function fieldDifferences(want, have, local) {
  const t = have.FieldDataType ?? {};
  const sql = have.SqlType ?? {};
  const out = [];
  const differs = (what, stored, sent) => {
    if (stored !== sent) out.push(`${want.name}: ${what} ${stored}, sent ${sent}`);
  };
  // A local read-back gives the SQL type (NVARCHAR, DECIMAL, …), not the field type: type is compared on a tenant only.
  if (!local) differs('type', t.Name, want.type);
  if (want.type in LENGTH_MAX) differs('length', t.LengthLimit ?? sql.LengthLimit, want.lengthLimit);
  if (want.type === 'DECIMAL') differs('precision', t.DecimalPrecision ?? sql.DecimalPrecision, want.decimalPrecision);
  differs('required', Boolean(have.IsRequired), Boolean(want.isRequired));
  differs('unique', Boolean(have.IsUnique), Boolean(want.isUnique));
  // Each reference is checked the way it was sent: by id on a folder, by name on --local.
  if (want.referenceEntityId) differs('points at', have.ReferenceEntity?.Id, want.referenceEntityId);
  if (want.referenceEntityName) differs('points at', have.ReferenceEntity?.Name, want.referenceEntityName);
  if (want.referenceFieldId) differs('displays field', have.ReferenceField?.Id, want.referenceFieldId);
  if (want.referenceFieldName) {
    differs('displays field', have.ReferenceField?.Definition?.Name, want.referenceFieldName);
  }
  if (want.choiceSetId) differs('choice set', have.ChoiceSetId, want.choiceSetId);
  if (want.choiceSetName) differs('choice set', have.ReferenceChoiceSet?.Name, want.choiceSetName);
  return out;
}

function externalDifferences(body, stored, byName) {
  const mapped = new Set(stored.map((f) => f.ExternalFieldMappingDetail?.ExternalFieldName).filter(Boolean));
  return (body.externalFields ?? []).flatMap((ext) => ext.fields.flatMap((f) => {
    // A connector source selects external field names and the CLI names the stored columns: only the mapping is
    // checked.
    if (ext.object !== undefined) {
      const source = `${ext.connectionName ?? ext.connectionId}/${ext.object}`;
      return mapped.has(f) ? [] : [`${source}.${f}: external field not stored`];
    }
    const name = typeof f === 'string' ? f : f.name;
    return byName.has(name) ? [] : [`${name}: not stored`];
  }));
}

/** What the platform stored for an entity, as columns: { name } for every stored field, with externalField and
 *  externalObjectId added for a field mapped from a connector. */
export function columnsOf(stored) {
  return (stored ?? []).filter((f) => f.Name).map((f) => {
    const mapping = f.ExternalFieldMappingDetail;
    if (!mapping) return { name: f.Name };
    return { name: f.Name, externalField: mapping.ExternalFieldName, externalObjectId: mapping.ExternalObjectId };
  });
}

/** The plan's trace with `field` filled for connector rows from the stored columns of each entity
 *  ({ entityName: columns[] }). Two stored fields carrying the same external name leave `field` null and mark the
 *  row `ambiguous`. */
export function fillTrace(trace, columnsByEntity) {
  return trace.map((row) => {
    if (row.role !== 'federated') return row;
    const hits = (columnsByEntity[row.entity] ?? []).filter((c) => c.externalField === row.sourceField);
    if (hits.length === 1) return { ...row, field: hits[0].name };
    return hits.length > 1 ? { ...row, field: null, ambiguous: true } : row;
  });
}

// ---- apply --------------------------------------------------------------------------------------------------

/** Runs a plan. Returns the result response and the exit code. */
export function apply(planned, { state, folderKey, profile, local, solution }) {
  const target = local ? 'local' : 'folder';
  const where = local ? { solution } : { folderKey };
  const planHash = hash(JSON.stringify(planned));
  const result = { planHash, target, ...where, created: state.created, readBack: {}, failed: null };
  const stop = (failed) => ({ result: { ...result, failed }, code: failed.refused ? 2 : 1 });
  if (planned.target !== target) {
    return stop({ step: null, refused: `the plan was compiled for ${planned.target}; apply was asked for ${target}` });
  }
  if (planned.refused?.length) return stop({ step: null, refused: 'the plan was refused; nothing to apply' });
  const run = {
    local,
    folderKey,
    created: state.created,
    scope: local ? ['--local'] : ['--folder-key', folderKey],
    opts: { cwd: local ? solution : undefined, profile: local ? undefined : profile },
    save: () => {
      const saved = { target, folderKey, solution, created: state.created };
      writeFileSync(state.path, `${JSON.stringify(saved, null, 2)}\n`);
    },
  };
  for (const step of planned.steps) {
    const failed = step.kind === 'choiceSet' ? applyChoiceSet(step, run) : applyEntity(step, run, result.readBack);
    if (failed) return stop(failed);
  }
  const columns = Object.fromEntries(planned.steps
    .filter((s) => result.readBack[s.id])
    .map((s) => [s.name, result.readBack[s.id].columns]));
  result.trace = fillTrace(planned.trace ?? [], columns);
  if (local) {
    const v = uip(['df', 'entities', 'validate', '--local'], run.opts);
    result.validate = v.response;
    if (!v.ok || v.response.Data?.Valid === false) return stop({ step: 'validate', platform: v.response });
  }
  const differences = Object.values(result.readBack).some((r) => r.differences.length);
  return { result, code: differences ? 1 : 0 };
}

/** Creates the choice set and each value the state does not hold yet. Returns the failure, or null. */
function applyChoiceSet(step, { local, created, scope, opts, save }) {
  if (!created[step.id]) {
    const r = uip(['df', 'choice-sets', 'create', step.name, '--display-name', step.displayName, ...scope], opts);
    if (!r.ok) return { step: step.id, platform: r.response };
    created[step.id] = { id: local ? step.name : findId(r.response.Data), values: [] };
    save();
  }
  const made = created[step.id];
  for (const [value, display] of step.values) {
    if (made.values.includes(value)) continue;
    const set = local ? step.name : made.id;
    const r = uip(['df', 'choice-set-values', 'create', set, value, '--display-name', display, ...scope], opts);
    if (!r.ok) return { step: `${step.id} value ${value}`, platform: r.response };
    made.values.push(value);
    save();
  }
  return null;
}

/** Creates the entity unless the state holds it, then reads it back, so a resumed run reports every entity.
 *  Returns the failure, or null. */
function applyEntity(step, { local, folderKey, created, scope, opts, save }, readBack) {
  let body;
  try {
    body = fill(step.body, { folderKey, created });
  } catch (err) {
    return { step: step.id, refused: err.message };
  }
  let id = created[step.id]?.id;
  if (!id) {
    const r = uip(['df', 'entities', 'create', step.name, '--body', JSON.stringify(body), ...scope], opts);
    if (!r.ok) return { step: step.id, platform: r.response };
    id = local ? step.name : findId(r.response.Data);
    // Saved before the read-back, so a run stopped there resumes without creating the entity twice.
    created[step.id] = { id, idField: null, fields: {} };
    save();
  }
  const got = uip(['df', 'entities', 'get', id, ...scope], opts);
  if (!got.ok) return { step: `${step.id} read back`, platform: got.response };
  const stored = got.response.Data?.Fields ?? [];
  created[step.id] = {
    id,
    idField: stored.find((f) => f.Name === 'Id')?.Id ?? null,
    fields: Object.fromEntries(stored.filter((f) => f.Name && f.Id).map((f) => [f.Name, f.Id])),
  };
  save();
  readBack[step.id] = {
    fields: (body.fields ?? body.externalFields.flatMap((x) => x.fields)).length,
    differences: compare(body, stored, { local }),
    columns: columnsOf(stored),
  };
  return null;
}

// ---- command line -------------------------------------------------------------------------------------------

function args(argv) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (!a.startsWith('--')) out._.push(a);
    else if (a === '--local') out.local = true;
    else out[a.slice(2)] = argv[(i += 1)];
  }
  return out;
}

const USAGE = 'usage: entities-compile.mjs plan --schema <entities.json> --out <plan.json> [--local] [--ledger <ledger.json>]\n'
  + '       entities-compile.mjs apply --plan <plan.json> --state <state.json> --out <result.json> '
  + '(--folder-key <key> [--profile <p>] | --local --solution <dir>)';

function runPlan(a) {
  let ledger;
  if (a.ledger) {
    try {
      ledger = JSON.parse(readFileSync(a.ledger, 'utf8'));
    } catch (err) {
      process.stderr.write(`${a.ledger}: ${err.message}\n`);
      return 2;
    }
  }
  const response = plan(readFileSync(a.schema, 'utf8'), { local: a.local, ledger });
  writeFileSync(a.out, `${JSON.stringify(response, null, 2)}\n`);
  process.stdout.write(`${JSON.stringify({ out: a.out, steps: response.steps.length, refused: response.refused })}\n`);
  return response.refused.length ? 2 : 0;
}

function runApply(a) {
  const target = a.local ? 'local' : 'folder';
  const prior = existsSync(a.state) ? JSON.parse(readFileSync(a.state, 'utf8')) : null;
  const sameTarget = a.local ? prior?.solution === a.solution : prior?.folderKey === a['folder-key'];
  if (prior && (prior.target !== target || !sameTarget)) {
    process.stderr.write(`${a.state} belongs to another target; use a new state file\n`);
    return 2;
  }
  const { result, code } = apply(JSON.parse(readFileSync(a.plan, 'utf8')), {
    state: { path: a.state, created: prior?.created ?? {} },
    folderKey: a['folder-key'],
    profile: a.profile,
    local: a.local,
    solution: a.solution,
  });
  writeFileSync(a.out, `${JSON.stringify(result, null, 2)}\n`);
  const summary = { out: a.out, created: Object.keys(result.created).length, failed: result.failed };
  process.stdout.write(`${JSON.stringify(summary)}\n`);
  return code;
}

function main(argv) {
  const a = args(argv);
  if (a._[0] === 'plan' && a.schema && a.out) return runPlan(a);
  if (a._[0] === 'apply' && a.plan && a.state && a.out && (a.local ? a.solution : a['folder-key'])) return runApply(a);
  process.stderr.write(`${USAGE}\n`);
  return 2;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) process.exit(main(process.argv.slice(2)));
