#!/usr/bin/env node
// Compiles an approved entity schema (entities.json) into Data Fabric creates, and runs them.
//
//   node entities-compile.mjs plan  --schema entities.json --out plan.json [--ledger ledger.json]
//   node entities-compile.mjs apply --plan plan.json --state state.json --out result.json --folder-key <key> \
//     [--solution <dir>] [--profile <p>]
//
// plan reads the schema, and the ledger when one is named, and touches no network. An exception id (E<n>) in
// any decisions list is refused unless the ledger holds a resolution that closes it. apply runs `uip df` in the plan's
// order in the folder, then, with --solution, imports every created resource into that solution by its key.
// Exit codes: 0 ok; 1 the platform failed or stored something other than what was sent; 2 refused.
// The format, the gates and both responses: references/data-fabric/entities-from-schema-guide.md.

import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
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
// The keys the format accepts at each level; uipath-ontology's output-shapes guide lists the same (contract test).
export const TOP_KEYS = ['version', 'model', 'namespace', 'choiceSets', 'entities'];
export const CHOICE_SET_KEYS = ['displayName', 'values'];
export const ENTITY_KEYS = ['kind', 'displayName', 'description', 'decisions', 'realizes', 'fields', 'primary', 'sources'];
export const FIELD_KEYS = [
  'type', 'displayName', 'description', 'decisions', 'length', 'precision',
  'required', 'unique', 'choiceSet', 'target', 'display', 'property',
];
export const NATIVE_SOURCE_KEYS = ['entity', 'fields', 'join'];
export const CONNECTOR_SOURCE_KEYS = [
  'connection', 'connectionId', 'connector', 'object', 'fields', 'properties', 'join', 'primaryKey',
];
const DECISION_ID = /^[DER][0-9]+$/;
// Field names the platform reserves, in any letter case: "The following field names are reserved by the platform
// (case-insensitive): Id, CreatedBy, CreateTime, UpdatedBy, UpdateTime, RecordOwner, Version."
const SYSTEM_FIELDS = ['Id', 'CreateTime', 'UpdateTime', 'CreatedBy', 'UpdatedBy', 'RecordOwner', 'Version'];
const RESERVED_FIELDS = new Set(SYSTEM_FIELDS.map((f) => f.toLowerCase()));
// "Field 'x' 'displayName' exceeds 128 characters"; the same for an entity's and a choice set's display name.
const DISPLAY_NAME_MAX = 128;
// "Entity 'description' exceeds 512 characters"; the same for a field's description.
const DESCRIPTION_MAX = 512;
// Data Fabric refuses C# and VB keywords as entity and field names, in any letter case (RESERVED_LANGUAGE_KEYWORDS).
export const LANGUAGE_KEYWORDS = new Set(`abstract as base bool break byte case catch char checked class const continue decimal default
delegate do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface internal is
lock long namespace new null object operator out override params private protected public readonly ref return sbyte sealed short sizeof
stackalloc static string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using virtual void volatile while
addhandler addressof alias and andalso ansi auto boolean byref byval call cbool cbyte cchar cdate cdbl cdec cint clng cobj csbyte cshort
csng cstr ctype cuint culng cushort date declare dim directcast each elseif end endif erase error exit friend function get gettype
getxmlnamespace global gosub handles implements imports inherits integer isnot let lib like loop me mod module mustinherit mustoverride mybase
myclass narrowing next not nothing notinheritable notoverridable of on option optional or orelse overloads overridable overrides
paramarray partial property raiseevent redim rem removehandler resume select set shadows shared single step stop structure sub synclock then to
trycast uinteger until variant wend when widening with withevents writeonly xor`.split(/\s+/));
// "Field names must start with a letter, contain only letters and digits (no underscores), and be 3-100 characters long."
const FIELD_NAME = /^[A-Za-z][A-Za-z0-9]{2,99}$/;
// The platform's own refusal: "Entity name must start with a letter, use only letters and numbers, and be 3-100 characters."
const ENTITY_NAME = /^[A-Za-z][A-Za-z0-9]{2,99}$/;
// The two SQL words the platform refuses as an entity or field name ("'order' is a reserved SQL word"), in any letter
// case. Other SQL words are ordinary names: an entity `Transaction` and fields `key` and `percent` are created as named.
export const SQL_RESERVED = new Set(['order', 'group']);
// "Choice set names must start with a letter, contain only letters and digits (no underscores), and be 3-100 characters long."
const CHOICE_SET_NAME = /^[A-Za-z][A-Za-z0-9]{2,99}$/;
const VALUE_NAME = /^[A-Za-z][A-Za-z0-9]*$/;
const GUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

const hash = (text) => createHash('sha256').update(text).digest('hex').slice(0, 16);
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const names = (o) => Object.keys(o).sort();
const sortedSet = (xs) => [...new Set(xs)].sort();
const lower = (s) => s.toLowerCase();
/** Refuses a displayName that is not a non-empty string of at most 128 characters. */
const checkDisplayName = (at, item, why) => {
  const dn = item.displayName;
  if (dn === undefined) return;
  if (typeof dn !== 'string' || !dn.trim()) why.push(`${at}: displayName must be a non-empty string`);
  else if (dn.length > DISPLAY_NAME_MAX) why.push(`${at}: displayName has ${dn.length} characters; at most ${DISPLAY_NAME_MAX}`);
};
/** Refuses a description that is not a string of at most 512 characters. */
const checkDescription = (at, item, why) => {
  const d = item.description;
  if (d === undefined) return;
  if (typeof d !== 'string') why.push(`${at}: description must be a string`);
  else if (d.length > DESCRIPTION_MAX) why.push(`${at}: description has ${d.length} characters; at most ${DESCRIPTION_MAX}`);
};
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
  // on the display name per folder. The folder refuses a clash ("An entity with the same name 'ZipCodeType' or
  // display name 'Type' already exists").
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
  if (!CHOICE_SET_NAME.test(name)) {
    why.push(`${at}: a choice-set name starts with a letter and holds letters and digits only, 3-100 characters`);
  }
  // "Choice set name 'Class' is a reserved C# or VB keyword": any letter case, as for an entity.
  if (LANGUAGE_KEYWORDS.has(lower(name))) why.push(`${at}: a C# or VB keyword, not a usable choice-set name`);
  if (!isObj(cs) || !Array.isArray(cs.values) || !cs.values.length) {
    why.push(`${at}: needs values`);
    return;
  }
  checkDisplayName(at, cs, why);
  for (const k of Object.keys(cs)) if (!CHOICE_SET_KEYS.includes(k)) why.push(`${at}: unknown key "${k}"`);
  const seen = new Set();
  for (const v of cs.values) {
    if (!isObj(v) || typeof v.name !== 'string') {
      why.push(`${at}: each value needs a name`);
      continue;
    }
    if (!VALUE_NAME.test(v.name)) why.push(`${at}.${v.name}: a value name is letters and digits, starting with a letter`);
    // The tenant refuses a shorter or longer name at create ("Choiceset member name 'b' should be between 3 and 64
    // characters"), after the set itself exists.
    else if (v.name.length < 3 || v.name.length > 64) why.push(`${at}.${v.name}: a value name is 3-64 characters; give a longer name and keep "${v.name}" as displayName`);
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
  checkDisplayName(at, e, why);
  if (!KINDS.includes(e.kind)) {
    why.push(`${at}: kind must be one of ${KINDS.join(', ')}`);
    return;
  }
  if (e.kind === 'review') {
    why.push(`${at}: kind is still "review"; the review settles native or federated before anything is created`);
  }
  checkDescription(at, e, why);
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
  // Create refuses two fields of one entity with one name, or one display name (the name when none is given),
  // in any letter case: "Duplicate field name 'ABCD' (case-insensitive)", "Duplicate field display name 'same'".
  const names = new Map();
  const displayNames = new Map();
  for (const [fname, f] of Object.entries(e.fields)) {
    if (lower(fname) === lower(name)) why.push(`${at}.${fname}: a field cannot share its entity's name, in any letter case`);
    checkField(`${name}.${fname}`, fname, f, ctx, why);
    if (names.has(lower(fname))) why.push(`${at}.${fname}: the name is already field ${names.get(lower(fname))}'s, in any letter case`);
    else names.set(lower(fname), fname);
    const dn = isObj(f) && typeof f.displayName === 'string' ? f.displayName : fname;
    if (displayNames.has(lower(dn))) why.push(`${at}.${fname}: display name "${dn}" is already field ${displayNames.get(lower(dn))}'s, in any letter case`);
    else displayNames.set(lower(dn), fname);
  }
  const junction = Array.isArray(e.realizes) && e.realizes.some((r) => r?.role === 'junction');
  const relationships = Object.values(e.fields).filter((f) => isObj(f) && f.type === 'RELATIONSHIP').length;
  if (junction && relationships < 2) why.push(`${at}: a junction holds a relationship to each side; it has ${relationships}`);
}

function checkField(at, fname, f, ctx, why) {
  checkFieldName(at, fname, 'field', why);
  if (!isObj(f)) {
    why.push(`${at}: must be an object`);
    return;
  }
  for (const k of Object.keys(f)) if (!FIELD_KEYS.includes(k)) why.push(`${at}: unknown key "${k}"`);
  checkDisplayName(at, f, why);
  checkDescription(at, f, why);
  if (f.property !== undefined && (typeof f.property !== 'string' || !f.property)) why.push(`${at}: property must be a Class.prop string`);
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

const usableFieldName = (n) => FIELD_NAME.test(n) && !RESERVED_FIELDS.has(lower(n)) && !LANGUAGE_KEYWORDS.has(lower(n));
/** The column name the CLI derives for a connector field (data-fabric-tool `deriveInternalName`): the external name's
 *  letter-and-digit runs joined in camel case (`first_name` gives `firstName`), then `Field` or `Col` appended when
 *  that is not a usable field name. */
export function derivedColumn(external) {
  const runs = external.split(/[^A-Za-z0-9]+/).filter(Boolean);
  let base = runs.length ? runs[0] + runs.slice(1).map((r) => r[0].toUpperCase() + r.slice(1)).join('') : 'field';
  if (!/^[A-Za-z]/.test(base)) base = `f${base}`;
  if (usableFieldName(base)) return base;
  return usableFieldName(`${base}Field`) ? `${base}Field` : `${base}Col`;
}

/** The platform's field-name gates, for a native field and for the name a native source selects into a view. */
function checkFieldName(at, fname, what, why) {
  if (!FIELD_NAME.test(fname)) why.push(`${at}: a ${what} name starts with a letter and holds only letters and digits, 3-100 characters`);
  if (RESERVED_FIELDS.has(lower(fname))) why.push(`${at}: every entity already has a field of this name, in any letter case (${SYSTEM_FIELDS.join(', ')})`);
  if (LANGUAGE_KEYWORDS.has(lower(fname))) why.push(`${at}: a C# or VB keyword, not a usable ${what} name`);
  if (SQL_RESERVED.has(lower(fname))) why.push(`${at}: a reserved SQL word, not a usable ${what} name`);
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

// A relationship from an entity to itself (an employee's manager) is no cycle: apply adds it after the create.
function findCycle(ents) {
  const edges = (e) => Object.values(isObj(ents[e]?.fields) ? ents[e].fields : {})
    .filter((f) => f?.type === 'RELATIONSHIP' && ents[f.target] && f.target !== e)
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
  else why.push(`${at}: needs primary: a native { entity, fields } or a connector { connection, connectionId, connector, object, fields }`);
  // One connector object is a federated entity of its own (no joins); one native entity alone is not worth a view.
  if (e.sources !== undefined && !Array.isArray(e.sources)) {
    why.push(`${at}: sources must be a list`);
  } else if (!sourcesOf(e).length && !(isObj(e.primary) && isConnector(e.primary))) {
    why.push(`${at}: a view over one native entity adds nothing; give it at least one source`);
  } else {
    parts.push(...sourcesOf(e).map((p) => ({ p, role: 'source' })));
  }
  if (parts.length > MAX_SOURCES) why.push(`${at}: ${parts.length} sources counting the primary; at most ${MAX_SOURCES}`);
  const seen = { natives: new Set(), pairs: new Set(), selected: new Map(), external: new Map() };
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

// A view's column takes the name a part selects it under. The tenant refuses two native sources selecting one
// name, and the CLI renames the later of two in any letter case (uniqueName), so native names are checked here in
// any case. A connector column takes the name the CLI derives from its external name (derivedColumn) and cannot be
// renamed in the manifest, so two connector sources may select one name: the CLI prefixes the later column with its
// object, and fillTrace finds each by its source and external name. A native selection under a connector column's
// derived or external name is refused: the rename would leave the view's trace row naming the connector's column.
function selectOnce(at, as, label, seen, why) {
  const key = lower(as);
  const first = seen.selected.get(key);
  if (first === undefined) seen.selected.set(key, { label, as });
  else if (first.label === label) why.push(`${at}: ${label} selects "${first.as}" and "${as}", one name in any letter case; rename one`);
  else why.push(`${at}: "${as}" is selected from both ${first.label} (as "${first.as}") and ${label}, in any letter case; rename one`);
}

const sharedColumn = (at, as, native, connector) => `${at}: "${as}" names both a column of ${connector} and a field selected from ${native}, in any letter case; select ${native}'s under another name`;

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
    // Every native has the system field Id, its primary key, so a view may select it to join on.
    if (!(from === 'Id' || (isObj(src.fields) && from in src.fields))) why.push(`${at}: ${p.entity} has no field "${from}"`);
    if (typeof as !== 'string') {
      why.push(`${at}: ${p.entity}.${from} needs a usable name in the view`);
      continue;
    }
    if (from === 'Id' && lower(as) === 'id') {
      why.push(`${at}: ${p.entity}.Id needs a name of its own in the view, which has its own Id (for example "${lower(p.entity[0])}${p.entity.slice(1)}Ref")`);
      continue;
    }
    checkFieldName(`${at}: ${p.entity}.${from} as "${as}"`, as, 'view field', why);
    if (lower(as) === lower(name)) why.push(`${at}: ${p.entity}.${from} is selected as "${as}"; a field cannot share its entity's name, in any letter case`);
    selectOnce(at, as, p.entity, seen, why);
    if (seen.external.has(lower(as))) why.push(sharedColumn(at, as, p.entity, seen.external.get(lower(as))));
  }
  return true;
}

/** Returns false when the source is too broken for its join to be checked. */
function checkConnectorSource(at, p, { name, seen }, why) {
  const label = labelOf(p);
  for (const k of ['connection', 'connector', 'object']) {
    if (typeof p[k] !== 'string' || !p[k]) why.push(`${at}: a connector source needs ${k}, a non-empty string`);
  }
  // The tenant connection's id, from Integration Service discovery: the folder create names the connection by it.
  if (typeof p.connectionId !== 'string' || !GUID.test(p.connectionId)) {
    why.push(`${at}: source ${label} needs connectionId: the tenant connection's id, a GUID`);
  }
  const pair = `${p.connectionId ?? p.connection}\u0000${p.object}`;
  if (seen.pairs.has(pair)) why.push(`${at}: ${label} is a source twice`);
  seen.pairs.add(pair);
  if (!Array.isArray(p.fields) || !p.fields.length || p.fields.some((f) => typeof f !== 'string' || !f)) {
    why.push(`${at}: source ${label} needs fields: the external field names selected, non-empty strings`);
    return false;
  }
  if (new Set(p.fields).size !== p.fields.length) why.push(`${at}: source ${label} selects a field twice`);
  for (const fld of p.fields) {
    if (lower(fld) === lower(name)) why.push(`${at}: source ${label} selects "${fld}"; a field cannot share its entity's name, in any letter case`);
    for (const column of sortedSet([lower(fld), lower(derivedColumn(fld))])) {
      const native = seen.selected.get(column);
      if (native) why.push(sharedColumn(at, native.as, native.label, label));
      if (!seen.external.has(column)) seen.external.set(column, label);
    }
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
    if (!isObj(e)) continue;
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

export function plan(text, { ledger } = {}) {
  const response = { schemaHash: hash(text), target: 'folder', order: [], steps: [], trace: [], refused: [] };
  let schema;
  try {
    schema = JSON.parse(text);
  } catch (err) {
    response.refused.push(`not JSON: ${err.message}`);
    return response;
  }
  try {
    response.refused = check(schema);
    // Open exceptions are reported beside every other refusal, so one plan shows the review all of its questions.
    if (isObj(schema) && isObj(schema.entities)) response.refused.push(...openExceptions(schema, ledger));
    if (response.refused.length) return response;
    response.order = createOrder(schema);
    response.connections = connectionsOf(schema);
    response.steps = response.order.map((id) => stepOf(id, schema));
    response.trace = traceOf(schema);
  } catch (err) {
    // A shape check missed: refuse rather than throw, and name it as the compiler's defect.
    Object.assign(response, { order: [], steps: [], trace: [], refused: [`the compiler could not read this file (${err.message}); report it with the file`] });
    delete response.connections;
  }
  return response;
}

const federatedEntries = (schema) => Object.entries(schema.entities).filter(([, e]) => e.kind === 'federated');

function connectionsOf(schema) {
  const connectors = federatedEntries(schema).flatMap(([, e]) => partsOf(e).filter(isConnector));
  return sortedSet(connectors.map((p) => p.connection));
}

function stepOf(id, schema) {
  const [kind, name] = id.split(' ');
  if (kind === 'choiceSet') {
    const cs = schema.choiceSets[name];
    const values = cs.values.map((v) => [v.name, v.displayName ?? v.name]);
    return { id, kind, name, displayName: cs.displayName ?? name, values };
  }
  const e = schema.entities[name];
  const body = e.kind === 'native' ? nativeBody(name, e) : federatedBody(name, e);
  const step = { id, kind: 'entity', entityKind: e.kind, name, dependsOn: dependsOnOf(e, name), decisions: decisionsOf(e), body };
  // A relationship to the entity itself needs the entity's own id, so it is added by an update after the create.
  if (e.kind === 'native') {
    const self = Object.entries(e.fields).filter(([, f]) => f.type === 'RELATIONSHIP' && f.target === name);
    if (self.length) {
      body.fields = body.fields.filter((f) => !self.some(([n]) => n === f.name));
      step.addFields = self.map(([f, d]) => fieldBody(f, d));
    }
  }
  return step;
}

function dependsOnOf(e, name) {
  if (e.kind !== 'native') return sortedSet(partsOf(e).filter((p) => !isConnector(p)).map((p) => `entity ${p.entity}`));
  return sortedSet(Object.values(e.fields).flatMap((f) => {
    if (f.type === 'RELATIONSHIP') return f.target === name ? [] : [`entity ${f.target}`];
    return isChoiceSet(f.type) ? [`choiceSet ${f.choiceSet}`] : [];
  }));
}

/** The ledger ids an entity rests on: its own and, for a native, its fields'. Listed beside the body, never in it. */
function decisionsOf(e) {
  const fields = e.kind === 'native' ? Object.values(e.fields).flatMap((f) => f.decisions ?? []) : [];
  return sortedSet([...(e.decisions ?? []), ...fields]);
}

// ---- plan: bodies -------------------------------------------------------------------------------------------
// A body carries {{…}} placeholders for what an earlier step creates; apply fills them with ids.

const realizesText = (e) => sortedSet(e.realizes.map((r) => `:${r.class}`)).join(', ');
// A description the compiler writes itself is cut at the platform's limit; one the manifest gives is refused by check.
const ownDescription = (text) => (text.length > DESCRIPTION_MAX ? `${text.slice(0, DESCRIPTION_MAX - 1)}…` : text);

function nativeBody(name, e) {
  return {
    displayName: e.displayName ?? name,
    description: e.description ?? ownDescription(`Realizes ${realizesText(e)} (native).`),
    fields: Object.entries(e.fields).map(([f, d]) => fieldBody(f, d)),
  };
}

function fieldBody(name, f) {
  const b = { name, type: f.type, displayName: f.displayName ?? name, isRequired: f.required === true };
  if (f.description !== undefined) b.description = f.description;
  if (f.unique) b.isUnique = true;
  if (f.type in LENGTH_MAX) b.lengthLimit = f.length;
  if (f.type === 'DECIMAL') b.decimalPrecision = f.precision;
  if (isChoiceSet(f.type)) b.choiceSetId = `{{choiceSet ${f.choiceSet}.id}}`;
  if (f.type === 'RELATIONSHIP') {
    Object.assign(b, {
      referenceEntityId: `{{entity ${f.target}.id}}`,
      referenceFieldId: `{{entity ${f.target}.field ${f.display}}}`,
      referenceFolderKey: '{{folderKey}}',
    });
  }
  return b;
}

function federatedBody(name, e) {
  const body = {
    displayName: e.displayName ?? name,
    description: e.description ?? ownDescription(`Federated view over ${partsOf(e).map(labelOf).join(', ')}.`),
    externalFields: partsOf(e).map(externalFieldsOf),
  };
  // A federated entity over one connector object has no joins at all.
  if (sourcesOf(e).length) body.joins = sourcesOf(e).map((s) => joinBody(e.primary, s));
  return body;
}

function externalFieldsOf(p) {
  if (isConnector(p)) {
    const key = p.primaryKey === undefined ? {} : { primaryKey: p.primaryKey };
    return { connectionId: p.connectionId, object: p.object, ...key, fields: [...p.fields] };
  }
  const fields = Object.entries(p.fields).map(([from, as]) => (from === as ? from : { source: from, name: as }));
  return { entityId: `{{entity ${p.entity}.id}}`, folderKey: '{{folderKey}}', fields };
}

// A join side is an object and its connection id. A native side's object is its entity, and its connection is the
// entity's id (the CLI: "the source's connection id, or entity id for a native source").
function joinSide(p) {
  if (isConnector(p)) return { object: p.object, connection: p.connectionId };
  return { object: p.entity, connection: `{{entity ${p.entity}.id}}` };
}

function joinBody(primary, source) {
  const { primaryField, field } = joinOf(source);
  const from = joinSide(primary);
  const to = joinSide(source);
  return {
    source: from.object,
    relatedSource: to.object,
    sourceField: primaryField,
    relatedField: field,
    sourceConnectionId: from.connection,
    relatedConnectionId: to.connection,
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
    { property, entity: name, role: 'federated', source: labelOf(p), connectionId: p.connectionId, object: p.object, sourceField, field: null, ...iri(property) }));
}

function viewTrace(name, p, ents, iri) {
  return Object.entries(p.fields).flatMap(([from, as]) => {
    const { property } = ents[p.entity].fields[from] ?? {};
    if (!property) return [];
    return [{ property, entity: name, field: as, role: 'view', from: `${p.entity}.${from}`, ...iri(property) }];
  });
}

// ---- apply: uip and placeholders ----------------------------------------------------------------------------

// The run's uip must not update its tools under it. Autoinstall stays on: where `df` or `solution` is installed on
// first use, disabling it fails every step ("Tool 'df' is not installed").
const ENV = {
  UIPATH_CLI_DISABLE_VERSION_SYNC: '1',
  UIPATH_CLI_DISABLE_TOOL_LINE_CHECK: '1',
};

// On Windows npm installs uip as a uip.cmd shim, which spawnSync cannot start without a shell (ENOENT), and a shell
// would read % ! " inside an argument, quoted or not: names and display names come from the manifest. So the shim's
// own entry script is run with this node, and when no shim entry is found nothing is run: cmd.exe is never used.
// Entity bodies always travel in a file (--file).
const SHIM_ENTRY = /"%dp0%\\([^"]+)"\s+%\*/;

/** How to start uip on this platform: { file, prefix }; file is null when Windows has no shim entry to run. Exported for its test. */
export function uipCommand(platform = process.platform, env = process.env) {
  if (platform !== 'win32') return { file: 'uip', prefix: [] };
  const dirs = (env.PATH ?? env.Path ?? '').split(';').filter(Boolean);
  for (const dir of dirs) {
    const shim = join(dir, 'uip.cmd');
    if (!existsSync(shim)) continue;
    const m = readFileSync(shim, 'utf8').match(SHIM_ENTRY);
    if (m) return { file: process.execPath, prefix: [resolve(dir, m[1].replace(/\\/g, '/'))] };
    break;
  }
  return { file: null, prefix: [] };
}

function uip(args, { cwd, profile }) {
  const full = [...args, '--output', 'json', ...(profile ? ['--profile', profile] : [])];
  const how = uipCommand();
  if (!how.file) {
    const Message = 'could not start uip: no uip.cmd on PATH names its entry script; install uip through npm';
    return { ok: false, response: { Result: 'Failure', Message, Output: '' } };
  }
  const r = spawnSync(how.file, [...how.prefix, ...full], { cwd, encoding: 'utf8', env: { ...process.env, ...ENV }, shell: false });
  const out = r.stdout ?? '';
  try {
    const parsed = JSON.parse(out.slice(out.indexOf('{')));
    return { ok: parsed.Result === 'Success', response: parsed };
  } catch {
    const Output = `${out}${r.stderr ?? ''}`.slice(-600);
    const why = r.error ? `could not start uip (${r.error.code ?? r.error.message})` : `uip gave no JSON (exit ${r.status})`;
    return { ok: false, response: { Result: 'Failure', Message: why, Output } };
  }
}

/** Runs a uip command with the body in a temporary file passed as --file, never on the command line. */
function withBodyFile(name, body, argv, opts) {
  const dir = mkdtempSync(join(tmpdir(), 'entities-compile-'));
  const file = join(dir, `${name}.json`);
  try {
    writeFileSync(file, JSON.stringify(body));
    return uip([...argv, '--file', file], opts);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

function createEntity(name, body, scope, opts) {
  return withBodyFile(name, body, ['df', 'entities', 'create', name, ...scope], opts);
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
export function compare(body, stored) {
  const byName = new Map((stored ?? []).map((f) => [f.Name, f]));
  const fields = (body.fields ?? []).flatMap((want) => (byName.has(want.name)
    ? fieldDifferences(want, byName.get(want.name))
    : [`${want.name}: not stored`]));
  return [...fields, ...externalDifferences(body, stored ?? [], byName)];
}

function fieldDifferences(want, have) {
  const t = have.FieldDataType ?? {};
  const sql = have.SqlType ?? {};
  const out = [];
  const differs = (what, stored, sent) => {
    if (stored !== sent) out.push(`${want.name}: ${what} ${stored}, sent ${sent}`);
  };
  differs('type', t.Name, want.type);
  if (want.type in LENGTH_MAX) differs('length', t.LengthLimit ?? sql.LengthLimit, want.lengthLimit);
  if (want.type === 'DECIMAL') differs('precision', t.DecimalPrecision ?? sql.DecimalPrecision, want.decimalPrecision);
  differs('required', Boolean(have.IsRequired), Boolean(want.isRequired));
  differs('unique', Boolean(have.IsUnique), Boolean(want.isUnique));
  if (want.referenceEntityId) differs('points at', have.ReferenceEntity?.Id, want.referenceEntityId);
  if (want.referenceFieldId) differs('displays field', have.ReferenceField?.Id, want.referenceFieldId);
  if (want.choiceSetId) differs('choice set', have.ChoiceSetId, want.choiceSetId);
  return out;
}

function externalDifferences(body, stored, byName) {
  const mapped = new Set(stored.map((f) => f.ExternalFieldMappingDetail?.ExternalFieldName).filter(Boolean));
  return (body.externalFields ?? []).flatMap((ext) => ext.fields.flatMap((f) => {
    // A connector source selects external field names and the CLI names the stored columns: only the mapping is
    // checked.
    if (ext.object !== undefined) {
      const source = `${ext.connectionId}/${ext.object}`;
      return mapped.has(f) ? [] : [`${source}.${f}: external field not stored`];
    }
    const name = typeof f === 'string' ? f : f.name;
    return byName.has(name) ? [] : [`${name}: not stored`];
  }));
}

/** The stored fields of a read-back, each mapped field with its ExternalFieldMappingDetail and the source it came
 *  from (ExternalSource: { object, connectionId }). A tenant read gives the mapping under ExternalFields[].Fields[],
 *  keyed by the field's id, not on Fields[]; the entry names its object and its connection. */
export function storedFields(data) {
  const fields = Array.isArray(data?.Fields) ? data.Fields : [];
  const mappings = new Map((Array.isArray(data?.ExternalFields) ? data.ExternalFields : []).flatMap((x) => {
    const object = x?.ExternalObjectDetail?.ExternalObjectName;
    const connectionId = x?.ExternalConnectionDetail?.ConnectionId;
    const source = object && connectionId ? { ExternalSource: { object, connectionId } } : {};
    return (Array.isArray(x?.Fields) ? x.Fields : [])
      .filter((f) => f?.ExternalFieldMappingDetail && f.FieldMetaData?.Id)
      .map((f) => [f.FieldMetaData.Id, { ExternalFieldMappingDetail: f.ExternalFieldMappingDetail, ...source }]);
  }));
  return fields.map((f) => (f.ExternalFieldMappingDetail || !mappings.has(f.Id) ? f : { ...f, ...mappings.get(f.Id) }));
}

/** What the platform stored for an entity, as columns: { name } for every stored field, with externalField and
 *  externalObjectId added for a field mapped from a connector, and object and connectionId when the read names its
 *  source. */
export function columnsOf(stored) {
  return (stored ?? []).filter((f) => f.Name).map((f) => {
    const mapping = f.ExternalFieldMappingDetail;
    if (!mapping) return { name: f.Name };
    return { name: f.Name, externalField: mapping.ExternalFieldName, externalObjectId: mapping.ExternalObjectId, ...f.ExternalSource };
  });
}

/** The plan's trace with `field` filled for connector rows from the stored columns of each entity
 *  ({ entityName: columns[] }). A column is the row's when it carries the row's external name and comes from the
 *  row's source; a column whose read names no source counts for any source. More than one such column leaves
 *  `field` null and marks the row `ambiguous`. */
export function fillTrace(trace, columnsByEntity) {
  return trace.map((row) => {
    if (row.role !== 'federated') return row;
    const hits = (columnsByEntity[row.entity] ?? []).filter((c) => c.externalField === row.sourceField
      && (c.object === undefined || (c.object === row.object && lower(c.connectionId) === lower(row.connectionId ?? ''))));
    if (hits.length === 1) return { ...row, field: hits[0].name };
    return hits.length > 1 ? { ...row, field: null, ambiguous: true } : row;
  });
}

// ---- apply --------------------------------------------------------------------------------------------------

/** Runs a plan in the folder, then imports what it created into the solution when one is named.
 *  Returns the result response and the exit code. */
export function apply(planned, { state, folderKey, profile, solution }) {
  const planHash = hash(JSON.stringify(planned));
  const result = { planHash, target: 'folder', folderKey, created: state.created, readBack: {}, failed: null };
  const stop = (failed) => ({ result: { ...result, failed }, code: failed.refused ? 2 : 1 });
  if (planned.target !== 'folder') {
    return stop({ step: null, refused: `the plan was compiled for ${planned.target}; plan it again for a folder` });
  }
  if (planned.refused?.length) return stop({ step: null, refused: 'the plan was refused; nothing to apply' });
  const run = {
    folderKey,
    created: state.created,
    scope: ['--folder-key', folderKey],
    opts: { profile },
    save: () => writeFileSync(state.path, `${JSON.stringify({ target: 'folder', folderKey, created: state.created }, null, 2)}\n`),
  };
  for (const step of planned.steps) {
    const failed = step.kind === 'choiceSet' ? applyChoiceSet(step, run) : applyEntity(step, run, result.readBack);
    if (failed) return stop(failed);
  }
  const columns = Object.fromEntries(planned.steps
    .filter((s) => result.readBack[s.id])
    .map((s) => [s.name, result.readBack[s.id].columns]));
  result.trace = fillTrace(planned.trace ?? [], columns);
  // What the folder stored differs from what was sent: nothing goes into the solution until that is fixed.
  if (Object.values(result.readBack).some((r) => r.differences.length)) return { result, code: 1 };
  if (solution === undefined) return { result, code: 0 };
  result.solution = solution;
  result.imported = {};
  const failed = importAll(planned.steps, run, solution, result.imported);
  return failed ? stop(failed) : { result, code: 0 };
}

/** Creates the choice set and each value the state does not hold yet. Returns the failure, or null. */
function applyChoiceSet(step, { created, scope, opts, save }) {
  if (!created[step.id]) {
    const r = uip(['df', 'choice-sets', 'create', step.name, '--display-name', step.displayName, ...scope], opts);
    if (!r.ok) return { step: step.id, platform: r.response };
    created[step.id] = { id: findId(r.response.Data), values: [] };
    save();
  }
  const made = created[step.id];
  for (const [value, display] of step.values) {
    if (made.values.includes(value)) continue;
    const r = uip(['df', 'choice-set-values', 'create', made.id, value, '--display-name', display, ...scope], opts);
    if (!r.ok) return { step: `${step.id} value ${value}`, platform: r.response };
    made.values.push(value);
    save();
  }
  return null;
}

/** Creates the entity unless the state holds it, then reads it back, so a resumed run reports every entity.
 *  Returns the failure, or null. */
function applyEntity(step, { folderKey, created, scope, opts, save }, readBack) {
  let body;
  try {
    body = fill(step.body, { folderKey, created });
  } catch (err) {
    return { step: step.id, refused: err.message };
  }
  let id = created[step.id]?.id;
  if (!id) {
    const r = createEntity(step.name, body, scope, opts);
    if (!r.ok) return { step: step.id, platform: r.response };
    id = findId(r.response.Data);
    // Saved before the read-back, so a run stopped there resumes without creating the entity twice.
    created[step.id] = { id, idField: null, fields: {} };
    save();
  }
  const read = () => {
    const got = uip(['df', 'entities', 'get', id, ...scope], opts);
    if (!got.ok) return { failed: { step: `${step.id} read back`, platform: got.response } };
    const stored = storedFields(got.response.Data);
    created[step.id] = {
      id,
      idField: stored.find((f) => f.Name === 'Id')?.Id ?? null,
      fields: Object.fromEntries(stored.filter((f) => f.Name && f.Id).map((f) => [f.Name, f.Id])),
    };
    save();
    return { stored };
  };
  let { stored, failed } = read();
  if (failed) return failed;
  // Relationships to the entity itself, added once its id and fields exist; a resumed run adds only the missing.
  const missing = (step.addFields ?? []).filter((f) => !stored.some((s) => s.Name === f.name));
  if (missing.length) {
    let addFields;
    try {
      addFields = fill(missing, { folderKey, created });
    } catch (err) {
      return { step: `${step.id} add fields`, refused: err.message };
    }
    const r = withBodyFile(step.name, { addFields }, ['df', 'entities', 'update', id, ...scope], opts);
    if (!r.ok) return { step: `${step.id} add fields`, platform: r.response };
    ({ stored, failed } = read());
    if (failed) return failed;
  }
  const sent = step.addFields ? { ...body, fields: [...body.fields, ...fill(step.addFields, { folderKey, created })] } : body;
  readBack[step.id] = {
    fields: (sent.fields ?? sent.externalFields.flatMap((x) => x.fields)).length,
    differences: compare(sent, stored),
    columns: columnsOf(stored),
  };
  return null;
}

/** Imports every created resource into the solution by its key, in plan order. The import is idempotent and brings
 *  each resource's own dependencies (choice sets, relationship targets, native sources, connections) along.
 *  Returns the failure, or null. */
function importAll(steps, { created, opts }, solution, imported) {
  for (const step of steps) {
    const kind = step.kind === 'choiceSet' ? 'ChoiceSet' : 'Entity';
    const key = created[step.id]?.id;
    const r = uip(['solution', 'resources', 'add', '--source', 'remote', '--kind', kind, '--cloud-key', key,
      '--solution-folder', solution], opts);
    if (!r.ok) return { step: `${step.id} import`, platform: r.response };
    imported[step.id] = { key, status: r.response.Data?.Status ?? null };
  }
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

const USAGE = 'usage: entities-compile.mjs plan --schema <entities.json> --out <plan.json> [--ledger <ledger.json>]\n'
  + '       entities-compile.mjs apply --plan <plan.json> --state <state.json> --out <result.json> --folder-key <key> '
  + '[--solution <dir>] [--profile <p>]';

function runPlan(a) {
  let ledger;
  if (a.ledger) {
    try {
      ledger = JSON.parse(readFileSync(a.ledger, 'utf8'));
    } catch (err) {
      return refuse(a.out, { refused: [`${a.ledger}: ${err.message}`], steps: [] });
    }
  }
  let text;
  try {
    text = readFileSync(a.schema, 'utf8');
  } catch (err) {
    return refuse(a.out, { refused: [`${a.schema}: ${err.message}`], steps: [] });
  }
  const response = plan(text, { ledger });
  writeFileSync(a.out, `${JSON.stringify(response, null, 2)}\n`);
  process.stdout.write(`${JSON.stringify({ out: a.out, steps: response.steps.length, refused: response.refused })}\n`);
  return response.refused.length ? 2 : 0;
}

/** Writes a refusal to the output file and to stdout, and returns exit 2: the input could not be read. */
function refuse(out, response) {
  writeFileSync(out, `${JSON.stringify(response, null, 2)}\n`);
  process.stdout.write(`${JSON.stringify({ out, ...response })}\n`);
  return 2;
}

const readJson = (path) => {
  try {
    return { value: JSON.parse(readFileSync(path, 'utf8')) };
  } catch (err) {
    return { error: `${path}: ${err.message}` };
  }
};

function runApply(a) {
  const failed = (refused) => refuse(a.out, { created: {}, failed: { step: null, refused } });
  const state = existsSync(a.state) ? readJson(a.state) : { value: null };
  if (state.error) return failed(state.error);
  const prior = state.value;
  if (prior && (prior.target !== 'folder' || prior.folderKey !== a['folder-key'])) {
    return failed(`${a.state} belongs to another target; use a new state file`);
  }
  const planned = readJson(a.plan);
  if (planned.error) return failed(planned.error);
  if (!isObj(planned.value) || !Array.isArray(planned.value.steps)) return failed(`${a.plan}: not a plan written by entities-compile.mjs plan`);
  const { result, code } = apply(planned.value, {
    state: { path: a.state, created: prior?.created ?? {} },
    folderKey: a['folder-key'],
    profile: a.profile,
    solution: a.solution,
  });
  writeFileSync(a.out, `${JSON.stringify(result, null, 2)}\n`);
  const summary = { out: a.out, created: Object.keys(result.created).length, failed: result.failed };
  process.stdout.write(`${JSON.stringify(summary)}\n`);
  return code;
}

function main(argv) {
  const a = args(argv);
  // --local is gone: the folder holds what is created, and --solution imports it.
  if (a.local) {
    process.stderr.write(`--local is no longer accepted: create in a folder (--folder-key) and import with --solution\n${USAGE}\n`);
    return 2;
  }
  if (a._[0] === 'plan' && a.schema && a.out) return runPlan(a);
  if (a._[0] === 'apply' && a.plan && a.state && a.out && a['folder-key']) return runApply(a);
  process.stderr.write(`${USAGE}\n`);
  return 2;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) process.exit(main(process.argv.slice(2)));
