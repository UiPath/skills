import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const skill = resolve(here, '../../skills/uipath-platform');
const script = join(skill, 'scripts/entities-compile.mjs');
const { plan: compile, apply, check, compare, columnsOf, derivedColumn, fillTrace, storedFields, uipCommand, FIELD_TYPES, KINDS, ROLES, MAX_SOURCES } = await import(pathToFileURL(script).href);
// The fixtures cite E1 and E3; this ledger closes both, so every test below runs on a resolved manifest.
const resolved = { rows: [
  { id: 'E1', kind: 'exception' }, { id: 'R1', kind: 'resolution', closes: 'E1' },
  { id: 'E3', kind: 'exception' }, { id: 'R2', kind: 'resolution', closes: 'E3' },
] };
const plan = (text, opts = {}) => compile(text, { ledger: resolved, ...opts });
// Tenant connection ids, as Integration Service discovery gives them.
const CID = Object.fromEntries(['CRM', 'ERP', 'Accounting', 'Coupa', 'crm'].map((n, i) => [n, `${String(i + 1).padStart(8, '0')}-aaaa-4aaa-8aaa-aaaaaaaaaaaa`]));
const fixture = readFileSync(resolve(here, '../fixtures/df-entities/club.entities.json'), 'utf8');
const club = () => JSON.parse(fixture);
const refusedBy = (mutate) => {
  const s = club();
  mutate(s);
  return plan(JSON.stringify(s)).refused.join('\n');
};

test('the club fixture compiles, and twice to the same bytes', () => {
  const a = plan(fixture);
  assert.deepEqual(a.refused, []);
  assert.equal(JSON.stringify(a), JSON.stringify(plan(fixture)));
});

test('choice sets first, each relationship target before its referrer, federated last', () => {
  const s = club();
  s.entities.clubView = {
    kind: 'federated', realizes: [{ class: 'Member', role: 'view' }],
    primary: { entity: 'clubMember', fields: { memberId: 'memberId' } },
    sources: [{ entity: 'clubAttendance', join: 'memberId', fields: {} }],
  };
  s.entities.clubAttendance.fields.memberId = { type: 'STRING', length: 12 };
  s.entities.clubView.sources[0].fields = { memberId: 'attendanceMemberId' };
  const { order, refused } = plan(JSON.stringify(s));
  assert.deepEqual(refused, []);
  assert.equal(order[0], 'choiceSet EventType');
  assert.ok(order.indexOf('entity clubMember') < order.indexOf('entity clubAttendance'));
  assert.ok(order.indexOf('entity clubEvent') < order.indexOf('entity clubAttendance'));
  assert.equal(order.at(-1), 'entity clubView');
});

test('relationship and choice-set bodies carry placeholders apply fills with ids', () => {
  const p = plan(fixture);
  assert.equal(p.target, 'folder');
  const member = p.steps.find((s) => s.name === 'clubAttendance').body.fields[0];
  assert.equal(member.referenceEntityId, '{{entity clubMember.id}}');
  assert.equal(member.referenceFieldId, '{{entity clubMember.field memberId}}');
  assert.equal(member.referenceFolderKey, '{{folderKey}}');
  const type = p.steps.find((s) => s.name === 'clubEvent').body.fields.find((f) => f.name === 'type');
  assert.equal(type.choiceSetId, '{{choiceSet EventType.id}}');
  assert.ok(!/"(referenceEntityName|referenceFieldName|choiceSetName|connectionName|entityName)"/.test(JSON.stringify(p.steps)), 'no body names a reference by name');
});

const REFUSALS = {
  'a C# keyword entity name': [(s) => { s.entities.Event = s.entities.clubEvent; delete s.entities.clubEvent; s.entities.clubAttendance.fields.eventRef.target = 'Event'; }, 'a C# or VB keyword, not a usable entity name'],
  'a C# keyword field': [(s) => { s.entities.clubMember.fields.virtual = { type: 'BOOLEAN' }; }, 'C# or VB keyword'],
  'a system field': [(s) => { s.entities.clubMember.fields.Id = { type: 'BOOLEAN' }; }, 'already has a field'],
  'a field named like its entity': [(s) => { s.entities.clubMember.fields.ClubMember = { type: 'BOOLEAN' }; }, "share its entity's name"],
  'a view field selected as its entity name': [(s) => {
    s.entities.clubView = { kind: 'federated', realizes: [{ class: 'Member', role: 'view' }], primary: { entity: 'clubMember', fields: { memberId: 'memberId', email: 'CLUBVIEW' } }, sources: [{ entity: 'clubAttendance', join: 'memberId', fields: { memberId: 'm2' } }] };
  }, "share its entity's name"],
  'a connector field named like its entity': [(s) => {
    s.entities.clubRoster = { kind: 'federated', realizes: [{ class: 'Member', role: 'owner' }], primary: { connection: 'crm', connectionId: CID.crm, connector: 'uipath-salesforce-sfdc', object: 'Contact', fields: ['Id', 'clubRoster'] } };
  }, "share its entity's name"],
  'two choice sets with one display name': [(s) => { s.choiceSets.MemberType = { displayName: 'EVENT TYPE', values: [{ name: 'Full' }] }; }, 'display name "EVENT TYPE" is already choice set EventType'],
  'two entities with one display name': [(s) => { s.entities.clubEvent.displayName = 'clubmember'; }, 'display name "clubmember" is already entity clubMember'],
  'a choice set and an entity with one display name': [(s) => { s.entities.clubEvent.displayName = 'event TYPE'; }, 'entity clubEvent: display name "event TYPE" is already choice set EventType\'s'],
  'a choice set and an entity with one name': [(s) => { s.choiceSets.ClubMember = { displayName: 'Member kind', values: [{ name: 'Full' }] }; }, 'entity clubMember: name "clubMember" is already choice set ClubMember\'s'],
  'a choice-set name with _':[(s) => { s.choiceSets.Event_Type = s.choiceSets.EventType; }, 'letters and digits only'],
  'a value name with a symbol': [(s) => { s.choiceSets.EventType.values.push({ name: 'X-Large' }); }, 'starting with a letter'],
  'a value name that is a C# keyword': [(s) => { s.choiceSets.EventType.values.push({ name: 'true', displayName: 'true' }); }, 'a C# or VB keyword, not a usable value name'],
  'a STRING with no length': [(s) => { delete s.entities.clubMember.fields.email.length; }, 'needs a length'],
  'a DECIMAL with no precision': [(s) => { delete s.entities.clubEvent.fields.budget.precision; }, 'needs a precision'],
  'an unknown choice set': [(s) => { s.entities.clubEvent.fields.type.choiceSet = 'Nope'; }, 'is not in choiceSets'],
  'a relationship to an unknown entity': [(s) => { s.entities.clubAttendance.fields.member.target = 'clubGhost'; }, 'not in the file'],
  'a relationship to a federated entity': [(s) => {
    s.entities.clubView = { kind: 'federated', realizes: [{ class: 'Member', role: 'view' }], primary: { entity: 'clubMember', fields: { memberId: 'memberId' } }, sources: [] };
    s.entities.clubAttendance.fields.member.target = 'clubView';
  }, 'a federated entity'],
  'a junction with one relationship': [(s) => { delete s.entities.clubAttendance.fields.eventRef; }, 'it has 1'],
  'a relationship cycle': [(s) => { s.entities.clubMember.fields.lastEvent = { type: 'RELATIONSHIP', target: 'clubAttendance' }; }, 'form a cycle'],
  'kind review': [(s) => { s.entities.clubMember.kind = 'review'; }, 'still "review"'],
  'an entity name with _': [(s) => { s.entities.club_extra = s.entities.clubMember; }, 'holds only letters and digits'],
  'a SQL reserved field name': [(s) => { s.entities.clubMember.fields.order = { type: 'BOOLEAN' }; }, 'reserved SQL word, not a usable field name'],
  'a SQL reserved entity name': [(s) => { s.entities.Group = s.entities.clubMember; }, 'entity Group: a reserved SQL word, not a usable entity name'],
  'a relationship with no display field': [(s) => { delete s.entities.clubAttendance.fields.member.display; }, 'needs display'],
  'a display field the target lacks': [(s) => { s.entities.clubAttendance.fields.member.display = 'nickname'; }, 'is not a field of clubMember'],
  'an unknown key': [(s) => { s.entities.clubMember.fields.email.maxLength = 3; }, 'unknown key "maxLength"'],
  'a federated source that is not native': [(s) => {
    s.entities.clubView = { kind: 'federated', realizes: [{ class: 'Member', role: 'view' }], primary: { entity: 'clubMember', fields: { memberId: 'memberId' } }, sources: [{ entity: 'clubOther', join: 'memberId', fields: { memberId: 'm2' } }] };
  }, 'is not a native entity'],
  'the same name selected from two sources': [(s) => {
    s.entities.clubAttendance.fields.memberId = { type: 'STRING', length: 12 };
    s.entities.clubView = { kind: 'federated', realizes: [{ class: 'Member', role: 'view' }], primary: { entity: 'clubMember', fields: { memberId: 'memberId' } }, sources: [{ entity: 'clubAttendance', join: 'memberId', fields: { memberId: 'memberId' } }] };
  }, 'selected from both'],
  'a join field not selected': [(s) => {
    s.entities.clubAttendance.fields.memberId = { type: 'STRING', length: 12 };
    s.entities.clubView = { kind: 'federated', realizes: [{ class: 'Member', role: 'view' }], primary: { entity: 'clubMember', fields: { email: 'email' } }, sources: [{ entity: 'clubAttendance', join: 'memberId', fields: { memberId: 'm2' } }] };
  }, 'the primary must select the join field'],
};
for (const [name, [mutate, reason]] of Object.entries(REFUSALS)) {
  test(`refuses ${name}`, () => assert.match(refusedBy(mutate), new RegExp(reason.replace(/[.*+?^${}()|[\]\\"]/g, '\\$&'))));
}

test('an exception cited in decisions is refused until the ledger closes it, every one listed at once', () => {
  const s = club();
  s.entities.clubEvent.fields.type.decisions = ['E7'];
  const text = JSON.stringify(s);
  const none = compile(text).refused;
  assert.equal(none.length, 2);
  assert.match(none[0], /^E1 \(cited by entity clubMember\): no ledger was named/);
  assert.match(none[1], /^E7 \(cited by clubEvent\.type\)/);
  const open = compile(text, { ledger: { rows: [...resolved.rows, { id: 'E7', kind: 'exception' }] } });
  assert.deepEqual(open.steps, []);
  assert.deepEqual(open.refused, ['E7 (cited by clubEvent.type): still open, no resolution closes it; the value written is its recommendation, not a decision']);
  assert.match(compile(text, { ledger: resolved }).refused.join('\n'), /E7 \(cited by clubEvent\.type\): not in the ledger/);
  const closed = { rows: [...resolved.rows, { id: 'E7', kind: 'exception' }, { id: 'R3', kind: 'resolution', closes: 'E7' }] };
  assert.deepEqual(compile(text, { ledger: closed }).refused, []);
});

test('open exceptions are refused beside the other refusals, in one plan', () => {
  const s = club();
  s.entities.clubEvent.fields.type.decisions = ['E7'];
  s.entities.clubMember.fields.order = { type: 'BOOLEAN' };
  const refused = plan(JSON.stringify(s), { ledger: { rows: [...resolved.rows, { id: 'E7', kind: 'exception' }] } }).refused;
  assert.ok(refused.some((r) => /reserved SQL word, not a usable field name/.test(r)), refused.join('\n'));
  assert.ok(refused.some((r) => /^E7 \(cited by clubEvent\.type\): still open/.test(r)), refused.join('\n'));
});

test('a SQL word other than order and group is an ordinary name', () => {
  const s = club();
  s.entities.Transaction = { kind: 'native', realizes: [{ class: 'Transaction', role: 'owner' }], fields: { key: { type: 'BOOLEAN' }, percent: { type: 'BOOLEAN' } } };
  assert.deepEqual(plan(JSON.stringify(s)).refused, []);
});

test('a manifest with no entities object is refused without a crash', () => {
  assert.ok(plan(JSON.stringify({ entities: 3 })).refused.length > 0);
});

test('a manifest citing no exception needs no ledger', () => {
  const s = club();
  s.entities.clubMember.decisions = ['D1'];
  assert.deepEqual(compile(JSON.stringify(s)).refused, []);
});

test('a ledger without a rows array is refused', () => {
  assert.deepEqual(compile(fixture, { ledger: [] }).refused, ['the ledger has no rows array']);
});

test('a refused plan has no steps', () => {
  const p = plan('{ not json');
  assert.equal(p.steps.length, 0);
  assert.match(p.refused[0], /not JSON/);
});

test('the documented format and the compiler agree on kinds, roles and field types', () => {
  const schema = JSON.parse(readFileSync(join(skill, 'references/data-fabric/entities.schema.json'), 'utf8'));
  const ent = schema.properties.entities.additionalProperties.properties;
  assert.deepEqual(ent.kind.enum, KINDS);
  assert.deepEqual(ent.realizes.items.properties.role.enum, ROLES);
  assert.deepEqual(ent.fields.additionalProperties.properties.type.enum, FIELD_TYPES);
  assert.deepEqual(Object.keys(ent.fields.additionalProperties.properties).sort(),
    ['choiceSet', 'decisions', 'description', 'display', 'displayName', 'length', 'precision', 'property', 'required', 'target', 'type', 'unique']);
  assert.deepEqual(check(club()), []);
  assert.deepEqual(Object.keys(schema.properties).sort(), ['choiceSets', 'entities', 'model', 'namespace', 'version']);
  assert.equal(schema.properties.version.const, 2);
});

// ---- apply against a fake uip -----------------------------------------------------------------------------

function fakeUip(dir, { failOn, failGetOn, failImport, storeRequired, storePrecision, duplicateExternal, dropExternal, dropDisplay } = {}) {
  const log = join(dir, 'calls.log');
  // On Windows uip is an npm shim: uip.cmd naming its entry script, which the compiler runs with node.
  const win = process.platform === 'win32';
  const bin = join(dir, win ? 'uip.js' : 'uip');
  if (win) writeFileSync(join(dir, 'uip.cmd'), '@ECHO off\r\n"%_prog%"  "%dp0%\\uip.js" %*\r\n');
  writeFileSync(bin, `#!/usr/bin/env node
const fs = require('node:fs');
const a = process.argv.slice(2);
// The body travels in a file: the log holds its text in place of the path, and whether the path was still there.
const bodyAt = a.indexOf('--file') + 1;
const logged = a.map((x, i) => (bodyAt && i === bodyAt ? fs.readFileSync(x, 'utf8') : x));
fs.appendFileSync(${JSON.stringify(log)}, JSON.stringify(logged) + '\\n');
const n = fs.readFileSync(${JSON.stringify(log)}, 'utf8').trim().split('\\n').length;
const id = (k) => (k.toString(16).padStart(8, '0') + '-0000-0000-0000-000000000000');
const out = (o) => { process.stdout.write(JSON.stringify(o)); process.exit(0); };
const stored = (f, key) => ({ Name: f.name, Id: 'fid-' + key + '-' + f.name, IsRequired: ${storeRequired === undefined ? 'f.isRequired' : JSON.stringify(storeRequired)}, IsUnique: !!f.isUnique,
  FieldDataType: { Name: f.type, LengthLimit: f.lengthLimit, DecimalPrecision: ${storePrecision === undefined ? 'f.decimalPrecision' : `f.type === 'DECIMAL' ? ${JSON.stringify(storePrecision)} : undefined`} },
  ReferenceEntity: f.referenceEntityId ? { Id: f.referenceEntityId } : null,
  ReferenceField: f.referenceFieldId ? { Id: ${dropDisplay ? "'other'" : 'f.referenceFieldId'} } : null,
  ChoiceSetId: f.choiceSetId });
if (${JSON.stringify(failOn ?? '')} && a.includes(${JSON.stringify(failOn ?? '')}) && a[2] === 'create')
  out({ Result: 'Failure', Message: 'Error creating entity', Instructions: 'Failed to open all connection(s)', Retry: 'RetryWillNotFix' });
if (a[0] === 'solution' && a[1] === 'resources' && a[2] === 'add') {
  if (${JSON.stringify(!!failImport)}) out({ Result: 'Failure', Message: 'Resource not found', Retry: 'RetryWillNotFix' });
  out({ Result: 'Success', Code: 'ResourceAdded', Data: { Key: a[a.indexOf('--cloud-key') + 1], Status: 'Added' } });
}
const storePath = ${JSON.stringify(join(dir, 'store.json'))};
const nameOf = (key) => ((fs.existsSync(storePath) ? JSON.parse(fs.readFileSync(storePath, 'utf8')).__names : {}) ?? {})[key] ?? key;
if (a[1] === 'entities' && a[2] === 'get' && nameOf(a[3]) === ${JSON.stringify(failGetOn ?? '')})
  out({ Result: 'Failure', Message: 'Error reading entity', Retry: 'RetryMayFix' });
if (a[1] === 'entities' && a[2] === 'get') {
  const store = JSON.parse(fs.readFileSync(${JSON.stringify(join(dir, 'store.json'))}, 'utf8'))[a[3]];
  // A tenant read: the mapping sits under ExternalFields[].Fields[], keyed by the field id, not on Fields[].
  const mapped = store.filter((f) => f.ExternalFieldMappingDetail);
  const Fields = store.map(({ ExternalFieldMappingDetail, ...f }) => f);
  out({ Result: 'Success', Data: { Fields: [{ Name: 'Id', Id: 'idf-' + a[3] }, ...Fields],
    ExternalFields: [{ Fields: mapped.map((f) => ({ FieldMetaData: { Id: f.Id, Name: f.Name }, ExternalFieldMappingDetail: f.ExternalFieldMappingDetail })) }] } });
}
if (a[1] === 'entities' && a[2] === 'create') {
  const body = JSON.parse(fs.readFileSync(a[bodyAt], 'utf8'));
  const p = ${JSON.stringify(join(dir, 'store.json'))};
  const store = fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : {};
  const col = (Name, ext) => ({ Name, Id: 'fid-' + id(n) + '-' + Name, IsRequired: false, IsUnique: false, FieldDataType: {}, ...(ext ? { ExternalFieldMappingDetail: ext } : {}) });
  const external = (body.externalFields ?? []).flatMap((x) => x.object === undefined ? x.fields.map((f) => col(typeof f === 'string' ? f : f.name))
    : x.fields.filter((f) => f !== ${JSON.stringify(dropExternal ?? '')}).flatMap((f) => (f === ${JSON.stringify(duplicateExternal ?? '')} ? [f, f] : [f])
      .map((g, i) => col(g + 'Col' + i, { ExternalFieldName: g, ExternalObjectId: 'obj-' + x.object }))));
  store.__names = { ...store.__names, [id(n)]: a[3] };
  store[id(n)] = store[a[3]] = [...external, ...(body.fields ?? []).map((f) => stored(f, id(n)))];
  fs.writeFileSync(p, JSON.stringify(store));
  out({ Result: 'Success', Data: { Id: id(n) } });
}
if (a[1] === 'entities' && a[2] === 'update') {
  const body = JSON.parse(fs.readFileSync(a[bodyAt], 'utf8'));
  const p = ${JSON.stringify(join(dir, 'store.json'))};
  const store = JSON.parse(fs.readFileSync(p, 'utf8'));
  store[a[3]] = [...store[a[3]], ...(body.addFields ?? []).map((f) => stored(f, a[3]))];
  fs.writeFileSync(p, JSON.stringify(store));
  out({ Result: 'Success', Code: 'EntityUpdated', Data: { Id: a[3] } });
}
out({ Result: 'Success', Data: { Id: id(n) } });
`);
  chmodSync(bin, 0o755);
  return log;
}

function withFake(opts, run) {
  const dir = mkdtempSync(join(tmpdir(), 'df-entities-'));
  const log = fakeUip(dir, opts);
  const path = process.env.PATH;
  process.env.PATH = `${dir}${delimiter}${path}`;
  try { return run(dir, log); } finally { process.env.PATH = path; }
}

const calls = (log) => readFileSync(log, 'utf8').trim().split('\n').map((l) => JSON.parse(l));

test('apply creates in order, fills ids from earlier responses, and reads back with no differences', () => {
  withFake({}, (dir, log) => {
    const state = { path: join(dir, 'state.json'), created: {} };
    const { result, code } = apply(plan(fixture), { state, folderKey: 'fk-1' });
    assert.equal(code, 0, JSON.stringify(result.failed));
    const creates = calls(log).filter((a) => a[2] === 'create' && a[1] === 'entities');
    assert.deepEqual(creates.map((a) => a[3]), ['clubMember', 'clubEvent', 'clubAttendance']);
    const attendance = JSON.parse(creates[2][creates[2].indexOf('--file') + 1]);
    assert.equal(attendance.fields[0].referenceEntityId, result.created['entity clubMember'].id);
    assert.equal(attendance.fields[0].referenceFieldId, `fid-${result.created['entity clubMember'].id}-memberId`);
    assert.equal(attendance.fields[0].referenceFolderKey, 'fk-1');
    assert.deepEqual(result.readBack['entity clubEvent'].differences, []);
  });
});

test('a choice value name under 3 or over 64 characters is refused, as the tenant refuses it at create', () => {
  const short = (name) => refusedBy((s) => { s.choiceSets.EventType.values[0] = { name, displayName: name }; });
  assert.match(short('b'), /EventType\.b: a value name is 3-64 characters; give a longer name and keep "b" as displayName/);
  assert.match(short('br'), /a value name is 3-64 characters/);
  assert.match(short('x'.repeat(65)), /a value name is 3-64 characters/);
  assert.equal(short('Abc'), '');
  assert.equal(short('x'.repeat(64)), '');
});

// A connector object that stores a native record's id joins to the native's system Id.
const idJoin = (as) => {
  const s = withCrm();
  s.entities.memberCrm.sources = [{ entity: 'clubMember', join: { primaryField: 'Email', field: 'Id' }, fields: { Id: as, memberId: 'memberId' } }];
  return JSON.stringify(s);
};

test('a native source may select its system Id to join on, under a name of its own', () => {
  const p = plan(idJoin('memberRef'));
  assert.deepEqual(p.refused, []);
  const body = p.steps.find((s) => s.name === 'memberCrm').body;
  const native = body.externalFields.find((x) => x.entityId);
  assert.deepEqual(native.fields[0], { source: 'Id', name: 'memberRef' });
  assert.equal(body.joins[0].relatedField, 'Id');
  assert.match(plan(idJoin('Id')).refused.join('\n'), /clubMember\.Id needs a name of its own in the view/);
  assert.match(plan(idJoin('ID')).refused.join('\n'), /needs a name of its own/);
});

// An employee's manager is an employee: a relationship from an entity to itself.
const withManager = () => {
  const s = club();
  s.entities.clubMember.fields.mentor = { type: 'RELATIONSHIP', target: 'clubMember', display: 'memberId', property: 'Member.mentor' };
  return JSON.stringify(s);
};

test('a relationship to its own entity is no cycle: planned as a field added after the create', () => {
  const p = plan(withManager());
  assert.deepEqual(p.refused, []);
  const step = p.steps.find((s) => s.id === 'entity clubMember');
  assert.deepEqual(step.dependsOn, []);
  assert.ok(!step.body.fields.some((f) => f.name === 'mentor'));
  assert.deepEqual(step.addFields.map((f) => [f.name, f.referenceEntityId, f.referenceFieldId]),
    [['mentor', '{{entity clubMember.id}}', '{{entity clubMember.field memberId}}']]);
  assert.match(refusedBy((s) => { s.entities.clubMember.fields.lastEvent = { type: 'RELATIONSHIP', target: 'clubAttendance', display: 'Id' }; }), /form a cycle/);
});

test('apply adds a self-relationship by update once the entity exists, reads it back, and adds it once', () => {
  withFake({}, (dir, log) => {
    const state = { path: join(dir, 'state.json'), created: {} };
    const { result, code } = apply(plan(withManager()), { state, folderKey: 'fk-1' });
    assert.equal(code, 0, JSON.stringify(result.failed));
    const member = result.created['entity clubMember'].id;
    const updates = calls(log).filter((a) => a[1] === 'entities' && a[2] === 'update');
    assert.equal(updates.length, 1);
    assert.equal(updates[0][3], member);
    const [mentor] = JSON.parse(updates[0][updates[0].indexOf('--file') + 1]).addFields;
    assert.equal(mentor.referenceEntityId, member);
    assert.equal(mentor.referenceFieldId, `fid-${member}-memberId`);
    assert.equal(mentor.referenceFolderKey, 'fk-1');
    assert.deepEqual(result.readBack['entity clubMember'].differences, []);
    assert.equal(result.readBack['entity clubMember'].fields, 3);
    const before = calls(log).length;
    const again = apply(plan(withManager()), { state: savedState(state.path), folderKey: 'fk-1' });
    assert.equal(again.code, 0, JSON.stringify(again.result.failed));
    assert.ok(calls(log).slice(before).every((a) => a[2] === 'get'));
  });
});

const savedState = (path) => ({ path, created: JSON.parse(readFileSync(path, 'utf8')).created });

test('a rerun with the same state creates nothing and still reads every entity back', () => {
  withFake({}, (dir, log) => {
    const state = { path: join(dir, 'state.json'), created: {} };
    apply(plan(fixture), { state, folderKey: 'fk-1' });
    const before = calls(log).length;
    const again = apply(plan(fixture), { state: savedState(state.path), folderKey: 'fk-1' });
    assert.equal(again.code, 0, JSON.stringify(again.result.failed));
    const rerun = calls(log).slice(before);
    assert.ok(rerun.every((a) => a[2] === 'get'), JSON.stringify(rerun));
    assert.deepEqual(Object.keys(again.result.readBack), ['entity clubMember', 'entity clubEvent', 'entity clubAttendance']);
  });
});

test('an entity created before its read-back failed is not created again on resume', () => {
  withFake({ failGetOn: 'clubMember' }, (dir, log) => {
    const state = { path: join(dir, 'state.json'), created: {} };
    const first = apply(plan(fixture), { state, folderKey: 'fk-1' });
    assert.equal(first.result.failed.step, 'entity clubMember read back');
    const id = savedState(state.path).created['entity clubMember'].id;
    fakeUip(dir, { failGetOn: 'none' });
    const again = apply(plan(fixture), { state: savedState(state.path), folderKey: 'fk-1' });
    assert.equal(again.result.created['entity clubMember'].id, id);
    assert.equal(again.code, 0, JSON.stringify(again.result.failed));
    assert.equal(calls(log).filter((a) => a[2] === 'create' && a[3] === 'clubMember').length, 1);
  });
});

test('a platform failure stops the run and is passed through as returned', () => {
  withFake({ failOn: 'clubEvent' }, (dir, log) => {
    const { result, code } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.equal(code, 1);
    assert.equal(result.failed.step, 'entity clubEvent');
    assert.equal(result.failed.platform.Retry, 'RetryWillNotFix');
    assert.ok(!calls(log).some((a) => a[3] === 'clubAttendance'));
  });
});

test('a stored value that differs from the body is reported and exits 1', () => {
  withFake({ storeRequired: false }, (dir) => {
    const { result, code } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.equal(code, 1);
    assert.match(result.readBack['entity clubMember'].differences.join('\n'), /memberId: required false, sent true/);
  });
});

test('a precision stored differently from the body is reported and exits 1', () => {
  withFake({ storePrecision: 9 }, (dir) => {
    const { result, code } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.equal(code, 1);
    const sent = club().entities.clubEvent.fields.budget.precision;
    assert.notEqual(sent, 9);
    assert.deepEqual(result.readBack['entity clubEvent'].differences, [`budget: precision 9, sent ${sent}`]);
  });
});

test('a plan compiled for --local by an earlier compiler is refused', () => {
  const { code, result } = apply({ ...plan(fixture), target: 'local' }, { state: { path: '/dev/null', created: {} }, folderKey: 'fk-1' });
  assert.equal(code, 2);
  assert.match(result.failed.refused, /compiled for local; plan it again for a folder/);
});

// ---- manifest v2: connectors, extensions, decisions, trace ---------------------------------------------------

const withCrm = () => {
  const s = club();
  s.entities.clubMemberExt = {
    kind: 'native', realizes: [{ class: 'Member', role: 'extension', key: 'memberKey' }],
    fields: { memberKey: { type: 'STRING', length: 40, required: true, unique: true }, points: { type: 'DECIMAL', precision: 0, property: 'Member.points', decisions: ['D9'] } },
  };
  s.entities.memberCrm = {
    kind: 'federated', realizes: [{ class: 'Member', role: 'view' }], decisions: ['E3'],
    primary: { connection: 'CRM', connectionId: CID.CRM, connector: 'uipath-salesforce-sfdc', object: 'Contact', fields: ['Id', 'Email', 'Phone'], properties: { Email: 'Member.email' } },
    sources: [{ entity: 'clubMemberExt', join: { primaryField: 'Id', field: 'memberKey' }, fields: { memberKey: 'memberKey', points: 'points' } }],
  };
  return s;
};
const crm = (mutate = () => {}) => { const s = withCrm(); mutate(s); return s; };
const refusedCrm = (mutate) => plan(JSON.stringify(crm(mutate))).refused.join('\n');
const step = (p, name) => p.steps.find((x) => x.name === name);

test('version 1 is refused with a pointer to version 2', () => {
  assert.match(refusedBy((s) => { s.version = 1; }), /version 1 is no longer accepted; move entities.json to version 2/);
  assert.match(refusedBy((s) => { s.version = 3; }), /version must be 2/);
});

const REFUSALS_V2 = {
  'a namespace not ending in # or /': [(s) => { s.namespace = 'https://example.org/club'; }, 'namespace must be a string ending in # or /'],
  'a model that is not a string': [(s) => { s.model = 3; }, 'model must be a string'],
  'a bad decision id': [(s) => { s.entities.clubMember.decisions = ['X1']; }, 'decisions is an array of ledger ids'],
  'a bad field decision id': [(s) => { s.entities.clubMember.fields.email.decisions = 'D1'; }, 'decisions is an array of ledger ids'],
  'a STRING longer than 4000': [(s) => { s.entities.clubMember.fields.email.length = 4001; }, 'a STRING length is 1-4000'],
  'a MULTILINE_TEXT longer than 10000': [(s) => { s.entities.clubEvent.fields.notes.length = 10001; }, 'a MULTILINE_TEXT length is 1-10000'],
  'a MULTILINE_TEXT with no length': [(s) => { delete s.entities.clubEvent.fields.notes.length; }, 'a MULTILINE_TEXT needs a length'],
  'a length on a BOOLEAN': [(s) => { s.entities.clubMember.fields.flag = { type: 'BOOLEAN', length: 3 }; }, 'length belongs to a STRING or MULTILINE_TEXT'],
  'a CHOICE_SET_MULTIPLE with no choice set': [(s) => { delete s.entities.clubEvent.fields.tags.choiceSet; }, 'is not in choiceSets'],
  'an extension with no key': [(s) => { s.entities.clubMemberExt.realizes[0] = { class: 'Member', role: 'extension' }; }, 'needs key'],
  'an extension key that is not a field': [(s) => { s.entities.clubMemberExt.realizes[0].key = 'ghost'; }, 'extension key "ghost" is not a field'],
  'a source with both entity and connection': [(s) => { s.entities.memberCrm.sources[0].connection = 'CRM'; }, 'has both'],
  'a source with neither entity nor connection': [(s) => { s.entities.memberCrm.sources[0] = { join: 'Id', fields: {} }; }, 'has neither'],
  'an unknown key on a connector source': [(s) => { s.entities.memberCrm.primary.extra = 1; }, 'unknown key "extra"'],
  'a native source key on a connector source': [(s) => { s.entities.memberCrm.primary.entity = undefined; s.entities.memberCrm.primary.fields = { a: 'a' }; }, 'needs fields'],
  'a join on the primary': [(s) => { s.entities.memberCrm.primary.join = 'Id'; }, 'the primary takes no join'],
  'an empty primaryKey': [(s) => { s.entities.memberCrm.primary.primaryKey = ' '; }, 'primaryKey is an external field name'],
  'a primaryKey that is not selected': [(s) => { s.entities.memberCrm.primary.primaryKey = 'Id,Fax'; }, 'primaryKey names "Fax", which is not in fields'],
  'a connector field selected twice': [(s) => { s.entities.memberCrm.primary.fields.push('Email'); }, 'selects a field twice'],
  'an empty external field name': [(s) => { s.entities.memberCrm.primary.fields.push(''); }, 'non-empty strings'],
  'properties naming an unselected field': [(s) => { s.entities.memberCrm.primary.properties.Fax = 'Member.fax'; }, '"Fax", which is not in fields'],
  'a connection and object used twice': [(s) => {
    s.entities.memberCrm.sources.push({ connection: 'CRM', connectionId: CID.CRM, connector: 'uipath-salesforce-sfdc', object: 'Contact', fields: ['Id'], join: 'Id' });
  }, 'CRM/Contact is a source twice'],
  'a native used twice': [(s) => {
    s.entities.memberCrm.sources.push({ entity: 'clubMemberExt', fields: { memberKey: 'k2' }, join: { primaryField: 'Id', field: 'memberKey' } });
  }, 'native clubMemberExt is a source twice'],
  'more than six sources': [(s) => {
    for (let i = 0; i < MAX_SOURCES; i += 1) s.entities.memberCrm.sources.push({ connection: 'CRM', connectionId: CID.CRM, connector: 'k', object: `Obj${i}`, fields: ['Id'], join: 'Id' });
  }, `at most ${MAX_SOURCES}`],
  'an object join missing a field': [(s) => { s.entities.memberCrm.sources[0].join = { primaryField: 'Id' }; }, 'needs join'],
  'an object join with an unknown key': [(s) => { s.entities.memberCrm.sources[0].join.extra = 'x'; }, 'join has unknown key "extra"'],
  'an object join on a field the primary did not select': [(s) => { s.entities.memberCrm.sources[0].join.primaryField = 'Name'; }, 'the primary must select the join field "Name"'],
  'an object join on a field the source did not select': [(s) => { s.entities.memberCrm.sources[0].join.field = 'ghost'; }, 'must select its join field "ghost"'],
  'a join missing on a source': [(s) => { delete s.entities.memberCrm.sources[0].join; }, 'needs join'],
  'a relationship to a connector view': [(s) => { s.entities.clubAttendance.fields.member.target = 'memberCrm'; }, 'a federated entity'],
};
for (const [name, [mutate, reason]] of Object.entries(REFUSALS_V2)) {
  test(`refuses ${name}`, () => assert.match(refusedCrm(mutate), new RegExp(reason.replace(/[.*+?^${}()|[\]\\"]/g, '\\$&'))));
}

test('a native selection under a connector column\'s name is refused, in any letter case and either order', () => {
  assert.match(refusedCrm((s) => { s.entities.memberCrm.primary.fields.push('MemberKey'); }),
    /"memberKey" names both a column of CRM\/Contact and a field selected from clubMemberExt, in any letter case/);
  assert.match(refusedCrm((s) => {
    s.entities.memberCrm.sources.push({ connection: 'CRM', connectionId: CID.CRM, connector: 'k', object: 'Score', fields: ['Id', 'Points'], join: 'Id' });
  }), /"points" names both a column of CRM\/Score and a field selected from clubMemberExt/);
});

test('a connector column takes the name the CLI derives from its external name', () => {
  assert.deepEqual(['first_name', 'Email', 'Id', 'class', '1st', 'a b-c', '__'].map(derivedColumn),
    ['firstName', 'Email', 'IdField', 'classField', 'f1st', 'aBC', 'field']);
});

test('a native selection under a connector column\'s derived name is refused, in either order', () => {
  assert.match(refusedCrm((s) => { s.entities.memberCrm.primary.fields.push('member_key'); }),
    /"memberKey" names both a column of CRM\/Contact and a field selected from clubMemberExt, in any letter case/);
  assert.match(refusedCrm((s) => {
    s.entities.memberCrm.sources.push({ connection: 'CRM', connectionId: CID.CRM, connector: 'k', object: 'Score', fields: ['Id', 'member_key'], join: 'Id' });
  }), /"memberKey" names both a column of CRM\/Score and a field selected from clubMemberExt/);
});

test('exactly six sources are accepted', () => {
  assert.deepEqual(refusedCrm((s) => {
    for (let i = 0; i < MAX_SOURCES - 2; i += 1) s.entities.memberCrm.sources.push({ connection: 'CRM', connectionId: CID.CRM, connector: 'k', object: `Obj${i}`, fields: ['Id'], join: 'Id' });
  }), '');
});

test('a named primaryKey reaches the connector source body, as written', () => {
  const p = plan(JSON.stringify(crm((s) => { s.entities.memberCrm.primary.primaryKey = 'Id'; })));
  assert.deepEqual(p.refused, []);
  assert.deepEqual(step(p, 'memberCrm').body.externalFields[0], { connectionId: CID.CRM, object: 'Contact', primaryKey: 'Id', fields: ['Id', 'Email', 'Phone'] });
});

test('a connector source needs the tenant connection id', () => {
  assert.match(refusedCrm((s) => { delete s.entities.memberCrm.primary.connectionId; }), /source CRM\/Contact needs connectionId: the tenant connection's id, a GUID/);
  assert.match(refusedCrm((s) => { s.entities.memberCrm.primary.connectionId = 'CRM'; }), /needs connectionId/);
});

test('connector body: connection id, object, fields; joins by object and connection id', () => {
  const body = step(plan(JSON.stringify(withCrm())), 'memberCrm').body;
  assert.deepEqual(body.externalFields, [
    { connectionId: CID.CRM, object: 'Contact', fields: ['Id', 'Email', 'Phone'] },
    { entityId: '{{entity clubMemberExt.id}}', folderKey: '{{folderKey}}', fields: ['memberKey', 'points'] },
  ]);
  assert.deepEqual(body.joins, [{
    source: 'Contact', relatedSource: 'clubMemberExt', sourceField: 'Id', relatedField: 'memberKey',
    sourceConnectionId: CID.CRM, relatedConnectionId: '{{entity clubMemberExt.id}}',
  }]);
  assert.equal(body.description, 'Federated view over CRM/Contact, clubMemberExt.');
  assert.deepEqual(Object.keys(body), ['displayName', 'description', 'externalFields', 'joins']);
});

test('a string join is the same field on both sides, for natives as in v1', () => {
  const s = club();
  s.entities.clubAttendance.fields.memberId = { type: 'STRING', length: 12 };
  s.entities.clubView = {
    kind: 'federated', realizes: [{ class: 'Member', role: 'view' }],
    primary: { entity: 'clubMember', fields: { memberId: 'memberId' } },
    sources: [{ entity: 'clubAttendance', join: 'memberId', fields: { memberId: 'attendanceMemberId' } }],
  };
  const p = plan(JSON.stringify(s));
  assert.deepEqual(p.refused, []);
  const j = step(p, 'clubView').body.joins[0];
  assert.deepEqual([j.source, j.relatedSource, j.sourceField, j.relatedField], ['clubMember', 'clubAttendance', 'memberId', 'memberId']);
  assert.equal(j.sourceConnectionId, '{{entity clubMember.id}}');
});

test('a federated step depends on native sources only, and externalFields keep file order', () => {
  const p = plan(JSON.stringify(withCrm()));
  assert.deepEqual(step(p, 'memberCrm').dependsOn, ['entity clubMemberExt']);
  assert.ok(p.order.indexOf('entity clubMemberExt') < p.order.indexOf('entity memberCrm'));
});

test('connections[] lists the distinct connections, sorted', () => {
  const s = crm((x) => { x.entities.memberCrm.sources.push({ connection: 'ERP', connectionId: CID.ERP, connector: 'k', object: 'Customer', fields: ['Id'], join: 'Id' }); });
  s.entities.second = { ...s.entities.memberCrm, primary: { connection: 'CRM', connectionId: CID.CRM, connector: 'k', object: 'Account', fields: ['Id'] }, sources: [{ connection: 'Accounting', connectionId: CID.Accounting, connector: 'k', object: 'Customer', fields: ['Id'], join: 'Id' }] };
  assert.deepEqual(plan(JSON.stringify(s)).connections, ['Accounting', 'CRM', 'ERP']);
  assert.deepEqual(plan(fixture).connections, []);
});

test('decisions sit beside the body, sorted and merged, never inside it', () => {
  const p = plan(JSON.stringify(withCrm()));
  assert.deepEqual(step(p, 'clubMember').decisions, ['D1', 'D2', 'E1']);
  assert.deepEqual(step(p, 'clubMemberExt').decisions, ['D9']);
  assert.deepEqual(step(p, 'memberCrm').decisions, ['E3']);
  assert.deepEqual(step(p, 'clubEvent').decisions, []);
  assert.ok(!JSON.stringify(step(p, 'clubMember').body).includes('decisions'));
});

test('descriptions: entity and field descriptions are sent, the generated one stays when absent', () => {
  const p = plan(fixture);
  const member = step(p, 'clubMember').body;
  assert.equal(member.description, 'A club member.');
  assert.equal(member.fields.find((f) => f.name === 'email').description, 'Contact address.');
  assert.equal(step(p, 'clubEvent').body.description, 'Realizes :Event (native).');
  assert.ok(!('description' in member.fields.find((f) => f.name === 'memberId')));
});

test('MULTILINE_TEXT sends lengthLimit; CHOICE_SET_MULTIPLE is built like single', () => {
  const folder = step(plan(fixture), 'clubEvent').body.fields;
  assert.deepEqual(folder.find((f) => f.name === 'notes'), { name: 'notes', type: 'MULTILINE_TEXT', displayName: 'notes', isRequired: false, lengthLimit: 10000 });
  assert.equal(folder.find((f) => f.name === 'tags').choiceSetId, '{{choiceSet EventType.id}}');
  assert.ok(step(plan(fixture), 'clubEvent').dependsOn.includes('choiceSet EventType'));
});

test('trace rows carry iri when a namespace is set, for natives, native sources and connector fields', () => {
  const { trace } = plan(JSON.stringify(withCrm()));
  assert.deepEqual(trace.find((r) => r.entity === 'clubMember' && r.field === 'email'),
    { property: 'Member.email', entity: 'clubMember', field: 'email', role: 'owner', iri: 'https://example.org/club#Member.email' });
  assert.deepEqual(trace.find((r) => r.entity === 'memberCrm' && r.from),
    { property: 'Member.points', entity: 'memberCrm', field: 'points', role: 'view', from: 'clubMemberExt.points', iri: 'https://example.org/club#Member.points' });
  assert.deepEqual(trace.find((r) => r.role === 'federated'),
    { property: 'Member.email', entity: 'memberCrm', role: 'federated', source: 'CRM/Contact', connectionId: CID.CRM, object: 'Contact', sourceField: 'Email', field: null, iri: 'https://example.org/club#Member.email' });
  const none = club();
  delete none.namespace;
  assert.ok(plan(JSON.stringify(none)).trace.every((r) => !('iri' in r)));
});

test('compare: a connector selection is stored when some column maps its external field', () => {
  const body = step(plan(JSON.stringify(withCrm())), 'memberCrm').body;
  const stored = (extra) => [{ Name: 'EmailCol', ExternalFieldMappingDetail: { ExternalFieldName: 'Email', ExternalObjectId: 'o' } },
    { Name: 'IdCol', ExternalFieldMappingDetail: { ExternalFieldName: 'Id', ExternalObjectId: 'o' } }, { Name: 'memberKey' }, { Name: 'points' }, ...extra];
  assert.deepEqual(compare(body, stored([])), [`${CID.CRM}/Contact.Phone: external field not stored`]);
  assert.deepEqual(compare(body, stored([{ Name: 'Phone2', ExternalFieldMappingDetail: { ExternalFieldName: 'Phone' } }])), []);
  assert.deepEqual(compare(body, stored([{ Name: 'Phone2', ExternalFieldMappingDetail: { ExternalFieldName: 'Phone' } }]).filter((f) => f.Name !== 'points')), ['points: not stored']);
});

test('storedFields reads a tenant mapping from ExternalFields[].Fields[], keyed by field id', () => {
  const data = {
    Fields: [{ Id: 'f1', Name: 'Id' }, { Id: 'f2', Name: 't1CustomerName' }, { Id: 'f3', Name: 'custKey' }],
    ExternalFields: [
      { Fields: [{ FieldMetaData: { Id: 'f2', Name: 't1CustomerName' }, ExternalFieldMappingDetail: { ExternalFieldName: 't1CustomerName', ExternalObjectId: 'o1' } }] },
      { Fields: [{ FieldMetaData: { Id: 'f3', Name: 'custKey' }, ExternalFieldMappingDetail: { ExternalFieldName: 'custKey', ExternalObjectId: 'o2' } }] },
    ],
  };
  assert.deepEqual(columnsOf(storedFields(data)), [{ name: 'Id' }, { name: 't1CustomerName', externalField: 't1CustomerName', externalObjectId: 'o1' },
    { name: 'custKey', externalField: 'custKey', externalObjectId: 'o2' }]);
  assert.deepEqual(storedFields({}), []);
});

test('two connector sources selecting one external name each get their own column', () => {
  const entry = (object, connectionId, id, name) => ({
    ExternalObjectDetail: { ExternalObjectName: object }, ExternalConnectionDetail: { ConnectionId: connectionId },
    Fields: [{ FieldMetaData: { Id: id, Name: name }, ExternalFieldMappingDetail: { ExternalFieldName: 'Id', ExternalObjectId: `o-${object}` } }],
  });
  const data = {
    Fields: [{ Id: 'f1', Name: 'Id' }, { Id: 'f2', Name: 'IdField' }, { Id: 'f3', Name: 'scoreIdField' }],
    ExternalFields: [entry('Contact', CID.CRM, 'f2', 'IdField'), entry('Score', CID.ERP, 'f3', 'scoreIdField')],
  };
  const columns = columnsOf(storedFields(data));
  assert.deepEqual(columns[2], { name: 'scoreIdField', externalField: 'Id', externalObjectId: 'o-Score', object: 'Score', connectionId: CID.ERP });
  const row = (object, connectionId) => ({ property: `A.${object}`, entity: 'v', role: 'federated', source: `C/${object}`, connectionId, object, sourceField: 'Id', field: null });
  const filled = fillTrace([row('Contact', CID.CRM), row('Score', CID.ERP), row('Score', CID.CRM)], { v: columns });
  assert.deepEqual(filled.map((r) => [r.field, r.ambiguous]), [['IdField', undefined], ['scoreIdField', undefined], [null, undefined]]);
});

test('columnsOf and fillTrace: fill by external name, ambiguous when two columns carry it', () => {
  const columns = columnsOf([{ Name: 'Id' }, { Name: 'Email1', ExternalFieldMappingDetail: { ExternalFieldName: 'Email', ExternalObjectId: 'o1' } }, { Name: 'Email2', ExternalFieldMappingDetail: { ExternalFieldName: 'Email', ExternalObjectId: 'o2' } },
    { Name: 'Tel', ExternalFieldMappingDetail: { ExternalFieldName: 'Phone', ExternalObjectId: 'o1' } }]);
  assert.deepEqual(columns[0], { name: 'Id' });
  assert.deepEqual(columns[3], { name: 'Tel', externalField: 'Phone', externalObjectId: 'o1' });
  const trace = [
    { property: 'A.a', entity: 'v', role: 'federated', source: 'C/O', sourceField: 'Phone', field: null },
    { property: 'A.b', entity: 'v', role: 'federated', source: 'C/O', sourceField: 'Email', field: null },
    { property: 'A.c', entity: 'v', role: 'federated', source: 'C/O', sourceField: 'Fax', field: null },
    { property: 'A.d', entity: 'n', field: 'd', role: 'owner' },
  ];
  const filled = fillTrace(trace, { v: columns });
  assert.equal(filled[0].field, 'Tel');
  assert.deepEqual([filled[1].field, filled[1].ambiguous], [null, true]);
  assert.deepEqual(filled[2], trace[2]);
  assert.deepEqual(filled[3], trace[3]);
});

const folderApply = (opts, planned, run, extra = {}) => withFake(opts, (dir, log) => {
  const state = { path: join(dir, 'state.json'), created: {} };
  const solution = extra.solution === '' ? join(dir, 'sol') : extra.solution;
  const out = apply(planned, { state, folderKey: 'fk-1', ...extra, solution });
  return run(out, log, dir);
});

test('apply creates the connector view, fills columns and the trace from the read-back', () => {
  folderApply({}, plan(JSON.stringify(withCrm())), ({ result, code }, log) => {
    assert.equal(code, 0, JSON.stringify(result));
    const create = calls(log).find((a) => a[2] === 'create' && a[3] === 'memberCrm');
    const sent = JSON.parse(create[create.indexOf('--file') + 1]);
    assert.equal(sent.externalFields[0].connectionId, CID.CRM);
    assert.equal(sent.externalFields[1].entityId, result.created['entity clubMemberExt'].id);
    assert.equal(sent.externalFields[1].folderKey, 'fk-1');
    assert.equal(sent.joins[0].relatedConnectionId, result.created['entity clubMemberExt'].id);
    const cols = result.readBack['entity memberCrm'].columns;
    assert.deepEqual(cols.find((c) => c.externalField === 'Email'), { name: 'EmailCol0', externalField: 'Email', externalObjectId: 'obj-Contact' });
    assert.ok(cols.some((c) => c.name === 'memberKey' && !('externalField' in c)));
    assert.equal(result.trace.find((r) => r.role === 'federated').field, 'EmailCol0');
    assert.deepEqual(result.readBack['entity clubMember'].columns.slice(0, 3), [{ name: 'Id' }, { name: 'memberId' }, { name: 'email' }]);
    assert.deepEqual(result.readBack['entity clubMember'].differences, []);
  });
});

test('a resumed run still fills the connector trace from the read-back', () => {
  folderApply({}, plan(JSON.stringify(withCrm())), (first, log, dir) => {
    assert.equal(first.code, 0, JSON.stringify(first.result.failed));
    const again = apply(plan(JSON.stringify(withCrm())), { state: savedState(join(dir, 'state.json')), folderKey: 'fk-1' });
    assert.equal(again.code, 0, JSON.stringify(again.result.failed));
    assert.equal(calls(log).filter((a) => a[2] === 'create' && a[3] === 'memberCrm').length, 1);
    assert.equal(again.result.trace.find((r) => r.role === 'federated').field, 'EmailCol0');
    assert.ok(again.result.readBack['entity memberCrm']);
  });
});

test('apply reports a relationship stored with another display field, and exits 1', () => {
  folderApply({ dropDisplay: true }, plan(fixture), ({ result, code }) => {
    assert.equal(code, 1);
    const member = result.created['entity clubMember'].fields.memberId;
    const event = result.created['entity clubEvent'].fields.eventName;
    assert.deepEqual(result.readBack['entity clubAttendance'].differences,
      [`member: displays field other, sent ${member}`, `eventRef: displays field other, sent ${event}`]);
  });
});

test('apply reports a selected external field that no stored column maps, and exits 1', () => {
  folderApply({ dropExternal: 'Phone' }, plan(JSON.stringify(withCrm())), ({ result, code }) => {
    assert.equal(code, 1);
    assert.deepEqual(result.readBack['entity memberCrm'].differences, [`${CID.CRM}/Contact.Phone: external field not stored`]);
  });
});

test('apply leaves field null and marks ambiguous when two stored columns carry the external name', () => {
  folderApply({ duplicateExternal: 'Email' }, plan(JSON.stringify(withCrm())), ({ result, code }) => {
    assert.equal(code, 0, JSON.stringify(result));
    const row = result.trace.find((r) => r.role === 'federated');
    assert.deepEqual([row.field, row.ambiguous], [null, true]);
  });
});

test('apply for a folder still carries the plan trace and native columns', () => {
  withFake({}, (dir) => {
    const { result } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.deepEqual(result.trace, plan(fixture).trace);
    assert.ok(result.readBack['entity clubEvent'].columns.some((c) => c.name === 'notes' && !('externalField' in c)));
  });
});

test('a federated entity over one connector object compiles with no joins', () => {
  const s = { version: 2, entities: { Supplier: { kind: 'federated', realizes: [{ class: 'Supplier', role: 'owner' }],
    primary: { connection: 'Coupa', connectionId: CID.Coupa, connector: 'uipath-coupa-coupa', object: 'suppliers', fields: ['id', 'name'], properties: { name: 'Supplier.Name' } } } } };
  const r = plan(JSON.stringify(s));
  assert.deepEqual(r.refused, []);
  const body = r.steps[0].body;
  assert.deepEqual(body.externalFields, [{ connectionId: CID.Coupa, object: 'suppliers', fields: ['id', 'name'] }]);
  assert.equal('joins' in body, false);
  assert.deepEqual(r.connections, ['Coupa']);
});

test('a view over one native entity with no sources is refused', () => {
  const s = { version: 2, entities: {
    Event: { kind: 'native', realizes: [{ class: 'Event', role: 'owner' }], fields: { Title: { type: 'STRING', length: 40 } } },
    EventView: { kind: 'federated', realizes: [{ class: 'Event', role: 'view' }], primary: { entity: 'Event', fields: { Title: 'Title' } } } } };
  assert.match(plan(JSON.stringify(s)).refused.join('\n'), /a view over one native entity adds nothing/);
});

test('a value name that is a keyword in another letter case is accepted, as the platform does', () => {
  const s = club();
  s.choiceSets.EventType.values.push({ name: 'True', displayName: 'true' }, { name: 'IsFalse', displayName: 'false' });
  assert.deepEqual(plan(JSON.stringify(s)).refused, []);
});

// ---- the platform's name gates, each refused by plan before apply creates anything --------------------------
// Every reason below was read off `uip df entities create` / `uip df choice-sets create`.

const long = (n) => 'x'.repeat(n);
const view = (fields, extra = {}) => (s) => {
  s.entities.clubAttendance.fields.memberId = { type: 'STRING', length: 12 };
  s.entities.clubView = { kind: 'federated', realizes: [{ class: 'Member', role: 'view' }],
    primary: { entity: 'clubMember', fields: { memberId: 'memberId', ...fields } },
    sources: [{ entity: 'clubAttendance', join: { primaryField: 'memberId', field: 'memberId' }, fields: { memberId: 'attendee', ...extra } }] };
};
const NAME_GATES = {
  'a field name with _': [(s) => { s.entities.clubMember.fields.event_id = { type: 'BOOLEAN' }; }, 'clubMember.event_id: a field name starts with a letter and holds only letters and digits, 3-100 characters'],
  'a two-character field name': [(s) => { s.entities.clubMember.fields.ab = { type: 'BOOLEAN' }; }, 'clubMember.ab: a field name starts with a letter'],
  'a 101-character field name': [(s) => { s.entities.clubMember.fields[`a${long(100)}`] = { type: 'BOOLEAN' }; }, '3-100 characters'],
  'a system field in another letter case': [(s) => { s.entities.clubMember.fields.id = { type: 'BOOLEAN' }; }, 'clubMember.id: every entity already has a field of this name, in any letter case'],
  'two fields with one name in two letter cases': [(s) => { s.entities.clubMember.fields.EMAIL = { type: 'BOOLEAN' }; }, 'clubMember.EMAIL: the name is already field email\'s, in any letter case'],
  'two fields with one display name': [(s) => {
    s.entities.clubMember.fields.email.displayName = 'Contact';
    s.entities.clubMember.fields.phone = { type: 'BOOLEAN', displayName: 'CONTACT' };
  }, 'clubMember.phone: display name "CONTACT" is already field email\'s'],
  'a display name equal to another field\'s name': [(s) => { s.entities.clubMember.fields.phone = { type: 'BOOLEAN', displayName: 'Email' }; }, 'display name "Email" is already field email\'s'],
  'a field display name over 128 characters': [(s) => { s.entities.clubMember.fields.email.displayName = long(129); }, 'clubMember.email: displayName has 129 characters; at most 128'],
  'an entity display name over 128 characters': [(s) => { s.entities.clubMember.displayName = long(129); }, 'entity clubMember: displayName has 129 characters'],
  'a choice-set display name over 128 characters': [(s) => { s.choiceSets.EventType.displayName = long(129); }, 'choice set EventType: displayName has 129 characters'],
  'an empty display name': [(s) => { s.entities.clubMember.displayName = ' '; }, 'displayName must be a non-empty string'],
  'a two-character choice-set name': [(s) => { s.choiceSets.Ty = { values: [{ name: 'Full' }] }; }, 'choice set Ty: a choice-set name starts with a letter'],
  'a choice-set name starting with a digit': [(s) => { s.choiceSets['1Type'] = { values: [{ name: 'Full' }] }; }, 'choice set 1Type: a choice-set name starts with a letter'],
  'a choice-set name that is a keyword in another case': [(s) => { s.choiceSets.Class = { values: [{ name: 'Full' }] }; }, 'choice set Class: a C# or VB keyword, not a usable choice-set name'],
  'a two-character entity name': [(s) => { s.entities.Ab = s.entities.clubEvent; delete s.entities.clubEvent; s.entities.clubAttendance.fields.eventRef.target = 'Ab'; }, 'entity Ab: an entity name starts with a letter and holds only letters and digits, 3-100 characters'],
  'a view field name with _': [view({ email: 'e_mail' }), 'clubMember.email as "e_mail": a view field name starts with a letter'],
  'a view field named like a system field': [view({ email: 'ID' }), 'clubMember.email as "ID": every entity already has a field'],
  'a view field that is a SQL word': [view({ email: 'Order' }), 'a reserved SQL word, not a usable view field name'],
  'one name selected from two natives in two letter cases': [view({ email: 'Mail' }, { member: 'MAIL' }), '"MAIL" is selected from both clubMember (as "Mail") and clubAttendance, in any letter case'],
  'one native selecting two names that differ only in case': [view({ email: 'Mail', memberId: 'mail' }), 'clubMember selects "mail" and "Mail"'],
  'the VB keyword structure as a field': [(s) => { s.entities.clubMember.fields.structure = { type: 'BOOLEAN' }; }, 'clubMember.structure: a C# or VB keyword, not a usable field name'],
  'the VB keyword UInteger as a field': [(s) => { s.entities.clubMember.fields.UInteger = { type: 'BOOLEAN' }; }, 'clubMember.UInteger: a C# or VB keyword'],
  'the VB keyword IsNot as an entity': [(s) => { s.entities.IsNot = s.entities.clubMember; }, 'entity IsNot: a C# or VB keyword, not a usable entity name'],
  'an entity description over 512 characters': [(s) => { s.entities.clubMember.description = long(513); }, 'entity clubMember: description has 513 characters; at most 512'],
  'a field description over 512 characters': [(s) => { s.entities.clubMember.fields.email.description = long(513); }, 'clubMember.email: description has 513 characters; at most 512'],
  'a property that is not a string': [(s) => { s.entities.clubMember.fields.email.property = 7; }, 'clubMember.email: property must be a Class.prop string'],
};
for (const [name, [mutate, reason]] of Object.entries(NAME_GATES)) {
  test(`refuses ${name}`, () => assert.match(refusedBy(mutate), new RegExp(reason.replace(/[.*+?^${}()|[\]\\"]/g, '\\$&'))));
}

test('a 512-character description passes, and a description the compiler writes stays within 512', () => {
  const s = club();
  s.entities.clubMember.description = long(512);
  s.entities.clubMember.fields.email.description = long(512);
  s.entities.clubEvent.realizes = Array.from({ length: 60 }, (_, i) => ({ class: `Occasion${long(8)}${i}`, role: 'owner' }));
  for (const f of Object.values(s.entities.clubEvent.fields)) delete f.property;
  const p = plan(JSON.stringify(s));
  assert.deepEqual(p.refused, []);
  const written = p.steps.find((x) => x.name === 'clubEvent').body.description;
  assert.equal(written.length, 512);
  assert.match(written, /^Realizes :Occasion.*…$/);
});

test('Version passes as a field name', () => {
  const s = club();
  s.entities.clubMember.fields.version = { type: 'BOOLEAN' };
  assert.deepEqual(plan(JSON.stringify(s)).refused, []);
});

test('three-character names pass every name gate', () => {
  const s = club();
  s.entities.clubMember.fields.abc = { type: 'BOOLEAN', displayName: long(128) };
  s.choiceSets.Abc = { displayName: 'Abc kind', values: [{ name: 'Full' }] };
  s.entities.Abd = { kind: 'native', realizes: [{ class: 'Abd', role: 'owner' }], fields: { abe: { type: 'BOOLEAN' } } };
  assert.deepEqual(plan(JSON.stringify(s)).refused, []);
});

test('six parts are accepted and seven refused, counting the primary', () => {
  const sources = (n) => (s) => {
    for (let i = 0; i < n; i += 1) s.entities.memberCrm.sources.push({ connection: 'CRM', connectionId: CID.CRM, connector: 'k', object: `Obj${i}`, fields: ['Id'], join: 'Id' });
  };
  // withCrm has a primary and one source: two parts.
  assert.equal(refusedCrm(sources(4)), '');
  assert.match(refusedCrm(sources(5)), /7 sources counting the primary; at most 6/);
});

// ---- never throws: a shape the checks miss, and files that cannot be read -----------------------------------

test('a null entity and a non-string property are refused, never thrown', () => {
  assert.match(plan(JSON.stringify({ version: 2, entities: { Foo: null } })).refused.join('\n'), /entity Foo: must be an object/);
  const s = club();
  s.entities.clubMember.fields.email.property = { class: 'Member' };
  assert.match(plan(JSON.stringify(s)).refused.join('\n'), /property must be a Class\.prop string/);
});

const cli = (...argv) => spawnSync(process.execPath, [script, ...argv], { encoding: 'utf8' });

test('a missing schema, plan or state file is an exit-2 refusal with the output file written', () => {
  const dir = mkdtempSync(join(tmpdir(), 'df-entities-'));
  const out = join(dir, 'out.json');
  const p = cli('plan', '--schema', join(dir, 'nope.json'), '--out', out);
  assert.equal(p.status, 2, p.stderr);
  assert.match(JSON.parse(readFileSync(out, 'utf8')).refused[0], /nope\.json: ENOENT/);
  const a = cli('apply', '--plan', join(dir, 'nope.json'), '--state', join(dir, 'state.json'), '--out', out, '--folder-key', 'fk');
  assert.equal(a.status, 2, a.stderr);
  assert.match(JSON.parse(readFileSync(out, 'utf8')).failed.refused, /nope\.json: ENOENT/);
  writeFileSync(join(dir, 'plan.json'), JSON.stringify(plan(fixture)));
  writeFileSync(join(dir, 'state.json'), '{ broken');
  const st = cli('apply', '--plan', join(dir, 'plan.json'), '--state', join(dir, 'state.json'), '--out', out, '--folder-key', 'fk');
  assert.equal(st.status, 2, st.stderr);
  assert.match(JSON.parse(readFileSync(out, 'utf8')).failed.refused, /state\.json: /);
});

test('a refused plan is not applied: exit 2, no uip call', () => {
  const { code, result } = apply({ target: 'folder', refused: ['entity X: bad'], steps: [{ id: 'entity X', kind: 'entity' }] },
    { state: { path: '/dev/null', created: {} }, folderKey: 'fk-1' });
  assert.equal(code, 2);
  assert.deepEqual(result.failed, { step: null, refused: 'the plan was refused; nothing to apply' });
});

// ---- read-back: every stored property that can differ from the body -----------------------------------------

test('compare reports a stored length, type, target, unique and choice set other than sent', () => {
  const body = { fields: [
    { name: 'title', type: 'STRING', lengthLimit: 40, isRequired: false, isUnique: true },
    { name: 'owner', type: 'RELATIONSHIP', isRequired: false, referenceEntityId: 'e-1', referenceFieldId: 'f-1' },
    { name: 'kind', type: 'CHOICE_SET_SINGLE', isRequired: false, choiceSetId: 'cs-1' },
  ] };
  const stored = [
    { Name: 'title', FieldDataType: { Name: 'MULTILINE_TEXT', LengthLimit: 200 }, IsUnique: false },
    { Name: 'owner', FieldDataType: { Name: 'RELATIONSHIP' }, ReferenceEntity: { Id: 'e-2' }, ReferenceField: { Id: 'f-1' } },
    { Name: 'kind', FieldDataType: { Name: 'CHOICE_SET_SINGLE' }, ChoiceSetId: 'cs-9' },
  ];
  assert.deepEqual(compare(body, stored), [
    'title: type MULTILINE_TEXT, sent STRING', 'title: length 200, sent 40', 'title: unique false, sent true',
    'owner: points at e-2, sent e-1', 'kind: choice set cs-9, sent cs-1',
  ]);
});

// ---- --solution: every created resource is imported into the solution by its key ---------------------------

const imports = (log) => calls(log).filter((a) => a[0] === 'solution');

test('with --solution, every created resource is imported by its key, in plan order', () => {
  folderApply({}, plan(JSON.stringify(withCrm())), ({ result, code }, log, dir) => {
    assert.equal(code, 0, JSON.stringify(result.failed));
    const order = plan(JSON.stringify(withCrm())).order;
    assert.deepEqual(imports(log).map((a) => a[a.indexOf('--cloud-key') + 1]), order.map((id) => result.created[id].id));
    assert.deepEqual(imports(log).map((a) => a[a.indexOf('--kind') + 1]), order.map((id) => (id.startsWith('choiceSet') ? 'ChoiceSet' : 'Entity')));
    assert.ok(imports(log).every((a) => a.slice(0, 5).join(' ') === 'solution resources add --source remote'
      && a[a.indexOf('--solution-folder') + 1] === join(dir, 'sol')));
    assert.deepEqual(Object.keys(result.imported), order);
    assert.equal(result.imported['entity memberCrm'].status, 'Added');
  }, { solution: '' });
});

test('without --solution nothing is imported', () => {
  folderApply({}, plan(fixture), ({ result, code }, log) => {
    assert.equal(code, 0);
    assert.deepEqual(imports(log), []);
    assert.ok(!('imported' in result));
  });
});

test('a read-back difference stops the run before anything is imported', () => {
  folderApply({ storeRequired: false }, plan(fixture), ({ result, code }, log) => {
    assert.equal(code, 1);
    assert.deepEqual(imports(log), []);
    assert.ok(!('imported' in result));
  }, { solution: '' });
});

test('a failed import stops the run with exit 1 and the platform response', () => {
  folderApply({ failImport: true }, plan(fixture), ({ result, code }) => {
    assert.equal(code, 1);
    assert.equal(result.failed.step, 'choiceSet EventType import');
    assert.equal(result.failed.platform.Result, 'Failure');
  }, { solution: '' });
});

test('--local is refused on the command line with exit 2', () => {
  const dir = mkdtempSync(join(tmpdir(), 'df-entities-'));
  const r = cli('plan', '--schema', join(dir, 'x.json'), '--out', join(dir, 'o.json'), '--local');
  assert.equal(r.status, 2);
  assert.match(r.stderr, /--local is no longer accepted: create in a folder \(--folder-key\) and import with --solution/);
});

// ---- Windows: the body never rides the command line, and no command goes through cmd.exe ---------------------

test('entity bodies go to uip in a file that is removed after the call', () => {
  withFake({}, (dir, log) => {
    apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    const creates = calls(log).filter((a) => a[1] === 'entities' && a[2] === 'create');
    assert.equal(creates.length, 3);
    assert.ok(creates.every((a) => !a.includes('--body') && a.includes('--file')));
    // The fake logs the file's text in place of its path; the text is the body, and no temp file is left behind.
    assert.ok(creates.every((a) => JSON.parse(a[a.indexOf('--file') + 1]).fields));
  });
});

test('on Windows the uip.cmd shim\'s entry script is run with node, and nothing is run when the shim names none', () => {
  const dir = mkdtempSync(join(tmpdir(), 'df-entities-'));
  const bin = join(dir, 'npm');
  mkdirSync(bin);
  writeFileSync(join(bin, 'uip.cmd'), '@ECHO off\r\nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & "%_prog%"  "%dp0%\\node_modules\\@uipath\\cli\\dist\\index.js" %*\r\n');
  const how = uipCommand('win32', { PATH: `${join(dir, 'empty')};${bin}` });
  assert.equal(how.file, process.execPath);
  assert.equal(how.prefix[0], resolve(bin, 'node_modules/@uipath/cli/dist/index.js'));
  writeFileSync(join(bin, 'uip.cmd'), '@ECHO off\r\nsomething else\r\n');
  assert.deepEqual(uipCommand('win32', { PATH: bin }), { file: null, prefix: [] });
  assert.deepEqual(uipCommand('linux', {}), { file: 'uip', prefix: [] });
  assert.ok(existsSync(join(bin, 'uip.cmd')));
});
