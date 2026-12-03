import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chmodSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const skill = resolve(here, '../../skills/uipath-platform');
const { plan: compile, apply, check, compare, columnsOf, fillTrace, FIELD_TYPES, KINDS, ROLES, MAX_SOURCES } = await import(join(skill, 'scripts/entities-compile.mjs'));
// The fixtures cite E1 and E3; this ledger closes both, so every test below runs on a resolved manifest.
const resolved = { rows: [
  { id: 'E1', kind: 'exception' }, { id: 'R1', kind: 'resolution', closes: 'E1' },
  { id: 'E3', kind: 'exception' }, { id: 'R2', kind: 'resolution', closes: 'E3' },
] };
const plan = (text, opts = {}) => compile(text, { ledger: resolved, ...opts });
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

test('relationship and choice-set bodies carry placeholders on a folder, names on --local', () => {
  const folder = plan(fixture).steps.find((s) => s.name === 'clubAttendance').body.fields[0];
  assert.equal(folder.referenceEntityId, '{{entity clubMember.id}}');
  assert.equal(folder.referenceFolderKey, '{{folderKey}}');
  const local = plan(fixture, { local: true }).steps.find((s) => s.name === 'clubEvent').body.fields.find((f) => f.name === 'type');
  assert.equal(local.choiceSetName, 'EventType');
});

test('a relationship on --local names its target and the display field the Developer chose', () => {
  const member = plan(fixture, { local: true }).steps.find((s) => s.name === 'clubAttendance').body.fields[0];
  assert.deepEqual([member.referenceEntityName, member.referenceFieldName], ['clubMember', 'memberId']);
  assert.ok(!('referenceEntityId' in member) && !('referenceFieldId' in member));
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
    s.entities.clubRoster = { kind: 'federated', realizes: [{ class: 'Member', role: 'owner' }], primary: { connection: 'crm', connector: 'uipath-salesforce-sfdc', object: 'Contact', fields: ['Id', 'clubRoster'] } };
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
  'a SQL reserved entity name': [(s) => { s.entities.select = s.entities.clubMember; }, 'reserved SQL word, not a usable entity name'],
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

function fakeUip(dir, { failOn, failGetOn, storeRequired, duplicateExternal, dropExternal, dropDisplay } = {}) {
  const log = join(dir, 'calls.log');
  const bin = join(dir, 'uip');
  writeFileSync(bin, `#!/usr/bin/env node
const fs = require('node:fs');
const a = process.argv.slice(2);
fs.appendFileSync(${JSON.stringify(log)}, JSON.stringify(a) + '\\n');
const n = fs.readFileSync(${JSON.stringify(log)}, 'utf8').trim().split('\\n').length;
const id = (k) => (k.toString(16).padStart(8, '0') + '-0000-0000-0000-000000000000');
const out = (o) => { process.stdout.write(JSON.stringify(o)); process.exit(0); };
if (${JSON.stringify(failOn ?? '')} && a.includes(${JSON.stringify(failOn ?? '')}) && a[2] === 'create')
  out({ Result: 'Failure', Message: 'Error creating entity', Instructions: 'Failed to open all connection(s)', Retry: 'RetryWillNotFix' });
if (a[1] === 'entities' && a[2] === 'get' && a[3] === ${JSON.stringify(failGetOn ?? '')})
  out({ Result: 'Failure', Message: 'Error reading entity', Retry: 'RetryMayFix' });
if (a[1] === 'entities' && a[2] === 'get') {
  const store = JSON.parse(fs.readFileSync(${JSON.stringify(join(dir, 'store.json'))}, 'utf8'))[a[3]];
  out({ Result: 'Success', Data: { Fields: [{ Name: 'Id', Id: 'idf-' + a[3] }, ...store] } });
}
if (a[1] === 'entities' && a[2] === 'create') {
  const body = JSON.parse(a[a.indexOf('--body') + 1]);
  const p = ${JSON.stringify(join(dir, 'store.json'))};
  const store = fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : {};
  const col = (Name, ext) => ({ Name, Id: 'fid-' + Name, IsRequired: false, IsUnique: false, FieldDataType: {}, ...(ext ? { ExternalFieldMappingDetail: ext } : {}) });
  const external = (body.externalFields ?? []).flatMap((x) => x.object === undefined ? x.fields.map((f) => col(typeof f === 'string' ? f : f.name))
    : x.fields.filter((f) => f !== ${JSON.stringify(dropExternal ?? '')}).flatMap((f) => (f === ${JSON.stringify(duplicateExternal ?? '')} ? [f, f] : [f])
      .map((g, i) => col(g + 'Col' + i, { ExternalFieldName: g, ExternalObjectId: 'obj-' + x.object }))));
  store[id(n)] = store[a[3]] = [...external, ...(body.fields ?? []).map((f) => ({ Name: f.name, Id: 'fid-' + id(n) + '-' + f.name, IsRequired: ${storeRequired === undefined ? 'f.isRequired' : JSON.stringify(storeRequired)}, IsUnique: !!f.isUnique,
    FieldDataType: { Name: f.type, LengthLimit: f.lengthLimit, DecimalPrecision: f.decimalPrecision },
    ReferenceEntity: f.referenceEntityId ? { Id: f.referenceEntityId } : f.referenceEntityName ? { Name: f.referenceEntityName } : null,
    ReferenceField: f.referenceFieldId ? { Id: f.referenceFieldId }
      : f.referenceFieldName ? { Definition: { Name: ${dropDisplay ? "'Id'" : 'f.referenceFieldName'} } } : null,
    ChoiceSetId: f.choiceSetId, ReferenceChoiceSet: f.choiceSetName ? { Name: f.choiceSetName } : null }))];
  fs.writeFileSync(p, JSON.stringify(store));
  out({ Result: 'Success', Data: { Id: id(n) } });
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
  process.env.PATH = `${dir}:${path}`;
  try { return run(dir, log); } finally { process.env.PATH = path; }
}

const calls = (log) => readFileSync(log, 'utf8').trim().split('\n').map((l) => JSON.parse(l));

test('apply creates in order, fills ids from earlier responses, and reads back with no differences', { skip: process.platform === 'win32' }, () => {
  withFake({}, (dir, log) => {
    const state = { path: join(dir, 'state.json'), created: {} };
    const { result, code } = apply(plan(fixture), { state, folderKey: 'fk-1' });
    assert.equal(code, 0, JSON.stringify(result.failed));
    const creates = calls(log).filter((a) => a[2] === 'create' && a[1] === 'entities');
    assert.deepEqual(creates.map((a) => a[3]), ['clubMember', 'clubEvent', 'clubAttendance']);
    const attendance = JSON.parse(creates[2][creates[2].indexOf('--body') + 1]);
    assert.equal(attendance.fields[0].referenceEntityId, result.created['entity clubMember'].id);
    assert.equal(attendance.fields[0].referenceFieldId, `fid-${result.created['entity clubMember'].id}-memberId`);
    assert.equal(attendance.fields[0].referenceFolderKey, 'fk-1');
    assert.deepEqual(result.readBack['entity clubEvent'].differences, []);
  });
});

const savedState = (path) => ({ path, created: JSON.parse(readFileSync(path, 'utf8')).created });

test('a rerun with the same state creates nothing and still reads every entity back', { skip: process.platform === 'win32' }, () => {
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

test('an entity created before its read-back failed is not created again on resume', { skip: process.platform === 'win32' }, () => {
  withFake({ failGetOn: 'clubMember' }, (dir, log) => {
    const state = { path: join(dir, 'state.json'), created: {} };
    const first = apply(plan(fixture, { local: true }), { state, local: true, solution: dir });
    assert.equal(first.result.failed.step, 'entity clubMember read back');
    assert.equal(savedState(state.path).created['entity clubMember'].id, 'clubMember');
    fakeUip(dir);
    const again = apply(plan(fixture, { local: true }), { state: savedState(state.path), local: true, solution: dir });
    assert.equal(again.code, 0, JSON.stringify(again.result.failed));
    assert.equal(calls(log).filter((a) => a[2] === 'create' && a[3] === 'clubMember').length, 1);
  });
});

test('a platform failure stops the run and is passed through as returned', { skip: process.platform === 'win32' }, () => {
  withFake({ failOn: 'clubEvent' }, (dir, log) => {
    const { result, code } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.equal(code, 1);
    assert.equal(result.failed.step, 'entity clubEvent');
    assert.equal(result.failed.platform.Retry, 'RetryWillNotFix');
    assert.ok(!calls(log).some((a) => a[3] === 'clubAttendance'));
  });
});

test('a stored value that differs from the body is reported and exits 1', { skip: process.platform === 'win32' }, () => {
  withFake({ storeRequired: false }, (dir) => {
    const { result, code } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.equal(code, 1);
    assert.match(result.readBack['entity clubMember'].differences.join('\n'), /memberId: required false, sent true/);
  });
});

test('a plan compiled for a folder is refused by a local apply', () => {
  const { code, result } = apply(plan(fixture), { state: { path: '/dev/null', created: {} }, local: true, solution: '/nowhere' });
  assert.equal(code, 2);
  assert.match(result.failed.refused, /compiled for folder/);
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
    primary: { connection: 'CRM', connector: 'uipath-salesforce-sfdc', object: 'Contact', fields: ['Id', 'Email', 'Phone'], properties: { Email: 'Member.email' } },
    sources: [{ entity: 'clubMemberExt', join: { primaryField: 'Id', field: 'memberKey' }, fields: { memberKey: 'memberKey', points: 'points' } }],
  };
  return s;
};
const crm = (mutate = () => {}) => { const s = withCrm(); mutate(s); return s; };
const refusedCrm = (mutate) => plan(JSON.stringify(crm(mutate)), { local: true }).refused.join('\n');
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
    s.entities.memberCrm.sources.push({ connection: 'CRM', connector: 'uipath-salesforce-sfdc', object: 'Contact', fields: ['Id'], join: 'Id' });
  }, 'CRM/Contact is a source twice'],
  'a native used twice': [(s) => {
    s.entities.memberCrm.sources.push({ entity: 'clubMemberExt', fields: { memberKey: 'k2' }, join: { primaryField: 'Id', field: 'memberKey' } });
  }, 'native clubMemberExt is a source twice'],
  'more than six sources': [(s) => {
    for (let i = 0; i < MAX_SOURCES; i += 1) s.entities.memberCrm.sources.push({ connection: 'CRM', connector: 'k', object: `Obj${i}`, fields: ['Id'], join: 'Id' });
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

test('connector columns are not refused for a name a native source also selects', () => {
  assert.deepEqual(refusedCrm((s) => { s.entities.memberCrm.primary.fields.push('memberKey'); }), '');
});

test('exactly six sources are accepted', () => {
  assert.deepEqual(refusedCrm((s) => {
    for (let i = 0; i < MAX_SOURCES - 2; i += 1) s.entities.memberCrm.sources.push({ connection: 'CRM', connector: 'k', object: `Obj${i}`, fields: ['Id'], join: 'Id' });
  }), '');
});

test('a named primaryKey reaches the connector source body, as written', () => {
  const p = plan(JSON.stringify(crm((s) => { s.entities.memberCrm.primary.primaryKey = 'Id'; })), { local: true });
  assert.deepEqual(p.refused, []);
  assert.deepEqual(step(p, 'memberCrm').body.externalFields[0], { connectionName: 'CRM', object: 'Contact', primaryKey: 'Id', fields: ['Id', 'Email', 'Phone'] });
});

test('a federated entity over a connection is refused for a folder', () => {
  const refused = plan(JSON.stringify(withCrm())).refused.join('\n');
  assert.match(refused, /memberCrm: a federated entity over a connection is compiled for --local only/);
});

test('connector body on --local: connection, object, fields; joins by object and connection', () => {
  const body = step(plan(JSON.stringify(withCrm()), { local: true }), 'memberCrm').body;
  assert.deepEqual(body.externalFields, [
    { connectionName: 'CRM', object: 'Contact', fields: ['Id', 'Email', 'Phone'] },
    { entityName: 'clubMemberExt', fields: ['memberKey', 'points'] },
  ]);
  assert.deepEqual(body.joins, [{
    source: 'Contact', relatedSource: 'clubMemberExt', sourceField: 'Id', relatedField: 'memberKey',
    sourceConnectionName: 'CRM', relatedConnectionName: 'clubMemberExt',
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
  const p = plan(JSON.stringify(withCrm()), { local: true });
  assert.deepEqual(step(p, 'memberCrm').dependsOn, ['entity clubMemberExt']);
  assert.ok(p.order.indexOf('entity clubMemberExt') < p.order.indexOf('entity memberCrm'));
});

test('connections[] lists the distinct connections, sorted', () => {
  const s = crm((x) => { x.entities.memberCrm.sources.push({ connection: 'ERP', connector: 'k', object: 'Customer', fields: ['Id'], join: 'Id' }); });
  s.entities.second = { ...s.entities.memberCrm, primary: { connection: 'CRM', connector: 'k', object: 'Account', fields: ['Id'] }, sources: [{ connection: 'Accounting', connector: 'k', object: 'Customer', fields: ['Id'], join: 'Id' }] };
  assert.deepEqual(plan(JSON.stringify(s), { local: true }).connections, ['Accounting', 'CRM', 'ERP']);
  assert.deepEqual(plan(fixture).connections, []);
});

test('decisions sit beside the body, sorted and merged, never inside it', () => {
  const p = plan(JSON.stringify(withCrm()), { local: true });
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
  assert.equal(step(plan(fixture, { local: true }), 'clubEvent').body.fields.find((f) => f.name === 'tags').choiceSetName, 'EventType');
  assert.ok(step(plan(fixture), 'clubEvent').dependsOn.includes('choiceSet EventType'));
});

test('trace rows carry iri when a namespace is set, for natives, native sources and connector fields', () => {
  const { trace } = plan(JSON.stringify(withCrm()), { local: true });
  assert.deepEqual(trace.find((r) => r.entity === 'clubMember' && r.field === 'email'),
    { property: 'Member.email', entity: 'clubMember', field: 'email', role: 'owner', iri: 'https://example.org/club#Member.email' });
  assert.deepEqual(trace.find((r) => r.entity === 'memberCrm' && r.from),
    { property: 'Member.points', entity: 'memberCrm', field: 'points', role: 'view', from: 'clubMemberExt.points', iri: 'https://example.org/club#Member.points' });
  assert.deepEqual(trace.find((r) => r.role === 'federated'),
    { property: 'Member.email', entity: 'memberCrm', role: 'federated', source: 'CRM/Contact', sourceField: 'Email', field: null, iri: 'https://example.org/club#Member.email' });
  const none = club();
  delete none.namespace;
  assert.ok(plan(JSON.stringify(none)).trace.every((r) => !('iri' in r)));
});

test('compare: a connector selection is stored when some column maps its external field', () => {
  const body = step(plan(JSON.stringify(withCrm()), { local: true }), 'memberCrm').body;
  const stored = (extra) => [{ Name: 'EmailCol', ExternalFieldMappingDetail: { ExternalFieldName: 'Email', ExternalObjectId: 'o' } },
    { Name: 'IdCol', ExternalFieldMappingDetail: { ExternalFieldName: 'Id', ExternalObjectId: 'o' } }, { Name: 'memberKey' }, { Name: 'points' }, ...extra];
  assert.deepEqual(compare(body, stored([]), { local: true }), ['CRM/Contact.Phone: external field not stored']);
  assert.deepEqual(compare(body, stored([{ Name: 'Phone2', ExternalFieldMappingDetail: { ExternalFieldName: 'Phone' } }]), { local: true }), []);
  assert.deepEqual(compare(body, stored([{ Name: 'Phone2', ExternalFieldMappingDetail: { ExternalFieldName: 'Phone' } }]).filter((f) => f.Name !== 'points'), { local: true }), ['points: not stored']);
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

const localApply = (opts, planned, run) => withFake(opts, (dir, log) => {
  const state = { path: join(dir, 'state.json'), created: {} };
  const out = apply(planned, { state, local: true, solution: dir });
  return run(out, log, dir);
});

test('apply --local creates the connector view, fills columns and the trace from the read-back', { skip: process.platform === 'win32' }, () => {
  localApply({}, plan(JSON.stringify(withCrm()), { local: true }), ({ result, code }, log) => {
    assert.equal(code, 0, JSON.stringify(result));
    const create = calls(log).find((a) => a[2] === 'create' && a[3] === 'memberCrm');
    assert.deepEqual(JSON.parse(create[create.indexOf('--body') + 1]).externalFields[0].connectionName, 'CRM');
    const cols = result.readBack['entity memberCrm'].columns;
    assert.deepEqual(cols.find((c) => c.externalField === 'Email'), { name: 'EmailCol0', externalField: 'Email', externalObjectId: 'obj-Contact' });
    assert.ok(cols.some((c) => c.name === 'memberKey' && !('externalField' in c)));
    assert.equal(result.trace.find((r) => r.role === 'federated').field, 'EmailCol0');
    assert.deepEqual(result.readBack['entity clubMember'].columns.slice(0, 3), [{ name: 'Id' }, { name: 'memberId' }, { name: 'email' }]);
    assert.deepEqual(result.readBack['entity clubMember'].differences, []);
  });
});

test('a resumed --local run still fills the connector trace from the read-back', { skip: process.platform === 'win32' }, () => {
  localApply({}, plan(JSON.stringify(withCrm()), { local: true }), (first, log, dir) => {
    assert.equal(first.code, 0, JSON.stringify(first.result.failed));
    const again = apply(plan(JSON.stringify(withCrm()), { local: true }), { state: savedState(join(dir, 'state.json')), local: true, solution: dir });
    assert.equal(again.code, 0, JSON.stringify(again.result.failed));
    assert.equal(calls(log).filter((a) => a[2] === 'create' && a[3] === 'memberCrm').length, 1);
    assert.equal(again.result.trace.find((r) => r.role === 'federated').field, 'EmailCol0');
    assert.ok(again.result.readBack['entity memberCrm']);
  });
});

test('apply --local reports a relationship stored with another display field, and exits 1', { skip: process.platform === 'win32' }, () => {
  localApply({ dropDisplay: true }, plan(fixture, { local: true }), ({ result, code }) => {
    assert.equal(code, 1);
    assert.deepEqual(result.readBack['entity clubAttendance'].differences,
      ['member: displays field Id, sent memberId', 'eventRef: displays field Id, sent eventName']);
  });
});

test('apply reports a selected external field that no stored column maps, and exits 1', { skip: process.platform === 'win32' }, () => {
  localApply({ dropExternal: 'Phone' }, plan(JSON.stringify(withCrm()), { local: true }), ({ result, code }) => {
    assert.equal(code, 1);
    assert.deepEqual(result.readBack['entity memberCrm'].differences, ['CRM/Contact.Phone: external field not stored']);
  });
});

test('apply leaves field null and marks ambiguous when two stored columns carry the external name', { skip: process.platform === 'win32' }, () => {
  localApply({ duplicateExternal: 'Email' }, plan(JSON.stringify(withCrm()), { local: true }), ({ result, code }) => {
    assert.equal(code, 0, JSON.stringify(result));
    const row = result.trace.find((r) => r.role === 'federated');
    assert.deepEqual([row.field, row.ambiguous], [null, true]);
  });
});

test('apply for a folder still carries the plan trace and native columns', { skip: process.platform === 'win32' }, () => {
  withFake({}, (dir) => {
    const { result } = apply(plan(fixture), { state: { path: join(dir, 'state.json'), created: {} }, folderKey: 'fk-1' });
    assert.deepEqual(result.trace, plan(fixture).trace);
    assert.ok(result.readBack['entity clubEvent'].columns.some((c) => c.name === 'notes' && !('externalField' in c)));
  });
});

test('a federated entity over one connector object compiles with no joins', () => {
  const s = { version: 2, entities: { Supplier: { kind: 'federated', realizes: [{ class: 'Supplier', role: 'owner' }],
    primary: { connection: 'Coupa', connector: 'uipath-coupa-coupa', object: 'suppliers', fields: ['id', 'name'], properties: { name: 'Supplier.Name' } } } } };
  const r = plan(JSON.stringify(s), { local: true });
  assert.deepEqual(r.refused, []);
  const body = r.steps[0].body;
  assert.deepEqual(body.externalFields, [{ connectionName: 'Coupa', object: 'suppliers', fields: ['id', 'name'] }]);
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
