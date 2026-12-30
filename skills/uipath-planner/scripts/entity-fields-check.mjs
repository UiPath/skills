#!/usr/bin/env node
// The `### Data Fabric entities` section of an SDD (references/design/sdd-data-model-guide.md rule 8): how the entities
// the build created cover the objects of the model. Prints the section's table from the created entity set, and checks
// the one an SDD holds against that set, so a name or a count the build did not produce fails. Node.js built-ins only.
// Reads files, writes none.
//
// Usage: node entity-fields-check.mjs <SDD.md>
//        node entity-fields-check.mjs --print <SDD.md>
//
// Where the section is. The SDD whose `### Data model` has the `Ontology:` line holds the table: a solution's overview
// SDD, or a single project's SDD. A solution's project SDD holds two lines and no table: `Objects used: Invoice
// (reads), Supplier (reads, writes)`, the objects of the model the project reads or writes, and `Entities: see the
// solution overview SDD.`; its model is the one in the SDD its `Solution root SDD` handoff row names.
//
// The entity set is read beside the schema, from the files `uipath-ontology`'s Data-model mode leaves there,
// <MODEL_NAME> being the last segment of the ontology IRI:
//   <MODEL_NAME>-entities.json   the approved manifest: each entity's kind, the classes it realizes, a native's fields
//   <MODEL_NAME>-result.json     what was created and read back: `created`, `readBack` columns, `trace`
//   <MODEL_NAME>-partition.json  optional: `reused`, the tenant entities that realize a class as they are
// An entity counts once the result holds its id and its read-back. A result whose `failed` names a step stopped
// partway: no entity of it counts until the creation finishes. Nothing is derived from the model but each object's
// own fields, which the count is taken against.
//
// --print writes what the section holds: for a project SDD of a solution the `Entities: see…` line; else
//   `Entities: written once the entity set is created.` while no entity exists, and once one does the table
//   `| Object | Entities | Fields covered |`, one row per class of the schema, in the schema's order:
//   Entities        each created entity that holds the object, `; `-separated, those whose role is owner first:
//                   `<Entity> (<kind>[, <role>]): <field>, <field>`. kind is `native`, `federated, read-only`, or
//                   `existing` for a reused tenant entity; role is the manifest's, left out for owner. The fields are
//                   the entity's stored fields that carry a field of this object, under the names the read-back
//                   gives them. `—` when no entity holds the object.
//   Fields covered  `<N> of <T>`. T: the object's fields, the data properties the schema declares for the class
//                   (links are not counted). N: those of them that at least one entity of the row carries, each
//                   counted once. Below T, with an entity, the fields not covered follow: `3 of 5 (not covered:
//                   dueDate, currency)`. `—` for an object an existing entity holds: the entity set does not hold
//                   that entity's fields.
//
// The check: an SDD whose own `### Data model` has the `Ontology:` line and that has no `### Data Fabric entities`
// fails, unless it is a solution's project SDD (`Project SDD role` child): --print then gives what the section holds.
// Exit 0 and `OK` when any other SDD has no `### Data Fabric entities`, or has one and no `Ontology:` line, its own
// or its solution overview's: a section of that name in a design with no ontology is the SDD's own, never rule 8's.
// With the section and an `Ontology:` line:
//   a solution's project SDD holds its `Objects used:` line, each entry a class of the schema with access `reads`,
//     `writes` or `reads, writes`, and the `Entities: see…` line; a table or the pending line there fails;
//   any other SDD holds no `Objects used:` line; while no entity exists it holds the `Entities: written once…` line
//     and no table; once one exists, the table holds exactly the rows --print gives, each once, entries in any order,
//     and that line is gone.
// Exit 1 with one `FAIL:` line per difference. Exit 2 on a usage error.
// check-genome.mjs imports checkSddEntities: its strict profile runs it on the SDD a `Designed in:` line links and on
// each child SDD that SDD lists, and passes there an SDD with no section, which may be one written before the section
// existed. Two findings are a NOTE there, not a failure:
//   `unrecorded`  the SDD still holds the pending line after the entities were created: the user may have declined
//                 the edit, and the section names nothing wrong;
//   `unverified`  what the section is read against is not there: a table with no result file beside the schema, or
//                 with one whose `failed` names a step (the table may be an earlier run's, and a run that stopped
//                 partway says nothing against it), or a project SDD whose solution overview is not found.
// sdd-fingerprint.mjs leaves the pending line and the table out of an SDD's fingerprint.
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { readModel } from "./data-model-check.mjs";

const HEADING = /^(#{2,4})\s+(?:[\d.]+\s+)?Data Fabric entities\s*$/im;
const MODEL_HEADING = /^(#{2,4})\s+(?:[\d.]+\s+)?Data model\s*$/im;
const ROOT_ROW = /^\|\s*\*\*Solution root SDD\*\*\s*\|\s*([^|\n]+?)\s*\|/im;
const CHILD_ROLE = /^\|\s*\*\*Project SDD role\*\*\s*\|\s*child\s*\|/im;
const TABLE_HEADER = ["object", "entities", "fields covered"];
const ACCESS = ["reads", "writes", "reads, writes"];
const EMPTY = "—";
export const PENDING_LINE = "Entities: written once the entity set is created.";
export const POINTER_LINE = "Entities: see the solution overview SDD.";
const OBJECTS_USED = /^Objects used:[ \t]*(.*)$/im;
const ENTITY_TABLE = "| Object | Entities | Fields covered |";

const readText = (path) => readFileSync(path, "utf8").replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim());
const clean = (text) => text.replace(/[`*]/g, "").replace(/\\\|/g, "|").replace(/\s+/g, " ").trim();
const key = (entry) => entry.replace(/\s+/g, "");
const isObject = (value) => typeof value === "object" && value !== null && !Array.isArray(value);

/** A cell's entries: split on the separator outside brackets. */
function entries(cell, separator = ",") {
  const text = clean(cell);
  if (!text || text === EMPTY || text === "-") return [];
  const out = [];
  let [depth, at] = [0, 0];
  for (let i = 0; i < text.length; i++) {
    if (text[i] === "(") depth++;
    else if (text[i] === ")") depth = Math.max(0, depth - 1);
    else if (text[i] === separator && !depth) { out.push(text.slice(at, i).trim()); at = i + 1; }
  }
  return [...out, text.slice(at).trim()].filter(Boolean);
}

/** One entry of an Entities cell, `Entity (kind): field, field`: its entity, and a form that reads the same whatever
 * the order of its fields. */
function entityEntry(entry) {
  const [label = "", ...rest] = entries(entry, ":");
  const fields = entries(rest.join(":")).map(key).sort();
  return { name: label.split("(")[0].trim(), form: `${key(label)}:${fields.join(",")}` };
}

/** The text under a heading, up to the next heading of its level or above; undefined when the heading is absent. */
function sectionOf(text, heading) {
  const m = text.match(heading);
  return m ? text.slice(m.index + m[0].length).split(new RegExp(`^#{1,${m[1].length}}\\s`, "m"))[0] : undefined;
}

/** A section's tables: [{ header: [lower-cased cells], rows: [[cells]] }]. */
function tablesOf(section) {
  return section.split(/\n(?!\s*\|)/).map((t) => t.split("\n").filter((l) => l.trim().startsWith("|"))).filter((t) => t.length)
    .map((t) => ({ header: cells(t[0]).map((c) => clean(c).toLowerCase()), rows: t.slice(2).map(cells) }));
}

/** The model an SDD's entities come from: { schema, schemaPath, constraintsPath, own, root }, { none } when no
 * `Ontology:` line names one, or { fail, unverified }. own: the SDD's own `### Data model` names it, so this SDD holds
 * the table; else `root` is the solution overview that does. */
function modelOf(sddPath, sdd) {
  const ontology = (text) => sectionOf(text, MODEL_HEADING)?.match(/^Ontology:\s*(.+)$/im);
  let [line, base] = [ontology(sdd), sddPath];
  const own = Boolean(line);
  if (!line) {
    const root = sdd.match(ROOT_ROW)?.[1].replace(/^\[[^\]]*\]\(([^)\s]+)\)$/, "$1").replace(/^`|`$/g, "").trim();
    const rootPath = root && resolve(dirname(sddPath), root);
    if (rootPath && existsSync(rootPath)) [line, base] = [ontology(readText(rootPath)), rootPath];
    else if (root) {
      return {
        fail: `the \`Solution root SDD\` row names '${root}', which is not found relative to the SDD`,
        unverified: `the section is not checked: the solution overview '${root}' is not found relative to the SDD`,
      };
    }
  }
  if (!line) return { none: true };
  const [schema, constraints] = line[1].split("·").map((f) => f.trim().replace(/^`|`$/g, ""));
  const schemaPath = resolve(dirname(base), schema);
  const constraintsPath = /\.ttl$/i.test(constraints ?? "") ? resolve(dirname(base), constraints) : undefined;
  const absent = [[schema, schemaPath], [constraints, constraintsPath]].filter(([, path]) => path && !existsSync(path));
  if (!/\.ofn$/i.test(schema) || absent.length) {
    return { fail: `\`Ontology:\` line '${line[0].trim()}' of ${basename(base)}: ${absent.length ? `'${absent.map(([f]) => f).join("', '")}' not found relative to it` : "its first path is not a `.ofn` schema"}` };
  }
  return { schema, schemaPath, constraintsPath, own, root: basename(base) };
}

/** <MODEL_NAME>: the last segment of the ontology IRI, as written. */
function modelName(schemaPath) {
  const iri = readText(schemaPath).match(/\bOntology\(\s*<([^>\s]+)>/)?.[1];
  return iri?.replace(/[#/]+$/, "").split(/[#/]/).pop();
}

/** The created entity set beside a schema: { entities: [{ name, kind, objects: [{ class, role }], carried }],
 * resultFile }, { entities: [], pending } when no finished result is there to read, pending saying why, or { fail }
 * when a file of the set cannot be read. carried: each stored field of the entity with the model property it carries,
 * [{ field, property }]; null for a reused tenant entity, whose fields the set does not hold. */
function entitySet(schemaPath) {
  const name = modelName(schemaPath);
  if (!name) return { fail: `${basename(schemaPath)} has no \`Ontology(<IRI>\` line to name the entity set by` };
  const file = (suffix) => join(dirname(schemaPath), `${name}-${suffix}.json`);
  if (!existsSync(file("result"))) return { entities: [], pending: `no ${basename(file("result"))} sits beside the schema` };
  const json = {};
  for (const part of ["entities", "result", "partition"]) {
    if (!existsSync(file(part))) {
      if (part === "entities") return { fail: `${basename(file("result"))} sits beside the schema without ${basename(file("entities"))}` };
      continue;
    }
    try { json[part] = JSON.parse(readText(file(part))); } catch { return { fail: `${basename(file(part))} is not valid JSON` }; }
    if (!isObject(json[part])) return { fail: `${basename(file(part))} does not hold a JSON object` };
  }
  // the creation stopped partway: nothing of it is recorded until it finishes
  if (json.result.failed) return { entities: [], pending: `${basename(file("result"))} records a creation that stopped partway` };
  const [created, readBack] = [json.result.created, json.result.readBack].map((v) => (isObject(v) ? v : {}));
  const trace = Array.isArray(json.result.trace) ? json.result.trace : [];
  const entities = [];
  for (const [entity, e] of Object.entries(isObject(json.entities.entities) ? json.entities.entities : {})) {
    const step = `entity ${entity}`;
    if (!isObject(e) || !created[step]?.id || !readBack[step]) continue;
    const columns = (Array.isArray(readBack[step].columns) ? readBack[step].columns : []).map((c) => c.name);
    // a native's field carries the property the manifest gives it; a federated column, named at create, the trace's
    const carried = e.kind === "native"
      ? Object.entries(e.fields ?? {}).filter(([field]) => columns.includes(field)).map(([field, f]) => ({ field, property: f?.property }))
      : columns.map((field) => ({ field, property: trace.find((row) => row.entity === entity && row.field === field)?.property }));
    entities.push({ name: entity, kind: e.kind === "native" ? "native" : "federated, read-only", objects: (e.realizes ?? []).map((r) => ({ class: r.class, role: r.role })), carried });
  }
  for (const r of Array.isArray(json.partition?.reused) ? json.partition.reused : []) {
    if (r.entity && r.class) entities.push({ name: r.entity, kind: "existing", objects: [{ class: String(r.class).replace(/^cls:/, ""), role: "owner" }], carried: null });
  }
  return { entities, resultFile: basename(file("result")) };
}

/** One object's row, as its two cells: the entities that hold it, and how many of its fields they carry. */
function coverage(object, set) {
  const role = (entity) => entity.objects.find((o) => o.class === object.name)?.role ?? "owner";
  const holds = set.entities.filter((e) => e.objects.some((o) => o.class === object.name));
  const holders = [...holds.filter((e) => role(e) === "owner"), ...holds.filter((e) => role(e) !== "owner")];
  const own = new Set(object.properties.map((p) => p.property));
  const entities = holders.map((e) => {
    const fields = (e.carried ?? []).filter((c) => own.has(c.property)).map((c) => c.field);
    const label = `${e.name} (${e.kind}${role(e) === "owner" ? "" : `, ${role(e)}`})`;
    return fields.length ? `${label}: ${fields.join(", ")}` : label;
  });
  if (holders.some((e) => !e.carried)) return { entities, covered: EMPTY }; // an existing entity's fields are not in the set
  const carried = new Set(holders.flatMap((e) => e.carried.map((c) => c.property)));
  const missing = object.properties.filter((p) => !carried.has(p.property)).map((p) => p.name);
  const count = `${object.properties.length - missing.length} of ${object.properties.length}`;
  return { entities, covered: holders.length && missing.length ? `${count} (not covered: ${missing.join(", ")})` : count };
}

/** What the section holds for a model, as markdown lines, and each object's row. */
export function renderEntities(set, model) {
  if (!set?.entities.length) return { lines: [PENDING_LINE], rows: [] };
  const cell = (text) => text.replace(/\|/g, "\\|");
  const rows = model.map((object) => ({ object: object.name, ...coverage(object, set) }));
  return {
    lines: [ENTITY_TABLE, "|---|---|---|", ...rows.map((r) => `| ${r.object} | ${cell(r.entities.join("; ") || EMPTY)} | ${cell(r.covered)} |`)],
    rows,
  };
}

/** A solution's project SDD: its `Objects used:` line and the line that points at the overview, which holds the table. */
function checkProjectSdd(section, tables, classes, model) {
  const fails = [];
  const used = entries(section.match(OBJECTS_USED)?.[1] ?? "");
  if (!used.length) fails.push("the section has no `Objects used:` line: name each object of the model this project reads or writes, `Objects used: <Object> (reads), <Object> (reads, writes)`, or remove the section");
  const objects = [];
  for (const entry of used) {
    const [, name, access] = entry.match(/^(.*?)\s*(?:\(([^()]*)\))?$/);
    if (!classes.includes(name)) fails.push(`Objects used: '${name}' is not a class of ${model.schema}: remove it`);
    else if (!objects.includes(name)) objects.push(name);
    if (!ACCESS.includes((access ?? "").toLowerCase().replace(/\s*,\s*/, ", "))) fails.push(`Objects used: '${entry}' does not say how the project uses the object: write '${name} (reads)', '${name} (writes)' or '${name} (reads, writes)'`);
  }
  const lines = section.split("\n").map((l) => l.trim());
  if (tables.length || lines.includes(PENDING_LINE)) fails.push(`the entities are listed once for the solution, in its overview SDD (${model.root}): remove the ${tables.length ? "table" : `line \`${PENDING_LINE}\``} here and write \`${POINTER_LINE}\``);
  else if (!lines.includes(POINTER_LINE)) fails.push(`write the line \`${POINTER_LINE}\` under the \`Objects used:\` line`);
  return { fails, ok: `${objects.length} objects; their entities are in the solution overview SDD`, lines: [POINTER_LINE] };
}

/** An SDD's `### Data Fabric entities` read against its model and the created entity set:
 * { fails: [text], ok: text, lines: what --print writes, unrecorded: the one fail of an SDD that is right as far as
 * it goes and still holds the pending line after the entities were created, unverified: { fail, note }, the fail
 * raised because what the section is read against is not there, with the line check-genome.mjs notes in its place }. */
export function checkSddEntities(sddPath, { requireSection = true } = {}) {
  const sdd = readText(sddPath);
  const section = sectionOf(sdd, HEADING);
  if (section === undefined) {
    const none = { fails: [], ok: "no `### Data Fabric entities` section" };
    // the SDD whose own Data model names the ontology owes the section; a solution's project SDD owes none
    const owes = requireSection && !CHILD_ROLE.test(sdd) && /^Ontology:/im.test(sectionOf(sdd, MODEL_HEADING) ?? "");
    if (!owes) return none;
    const model = modelOf(sddPath, sdd);
    if (model.fail) return { fails: [model.fail] };
    const set = entitySet(model.schemaPath);
    if (set.fail) return { fails: [set.fail] };
    const { lines, rows } = renderEntities(set, readModel(model.schemaPath, model.constraintsPath));
    const what = rows.length ? `the table \`node entity-fields-check.mjs --print "${basename(sddPath)}"\` prints` : `the line \`${PENDING_LINE}\``;
    return { fails: [`the \`### Data model\` has an \`Ontology:\` line and no \`### Data Fabric entities\` section follows it: add the heading with ${what} under it`], lines };
  }
  const model = modelOf(sddPath, sdd);
  // with no ontology the section is not rule 8's: an SDD may hold a section of that name of its own
  if (model.none) return { fails: [], ok: "`### Data Fabric entities` is not checked: no `Ontology:` line in this SDD's `### Data model` or its solution overview's" };
  if (model.fail) return { fails: [model.fail], ...(model.unverified ? { unverified: { fail: model.fail, note: model.unverified } } : {}) };
  const objects = readModel(model.schemaPath, model.constraintsPath);
  const tables = tablesOf(section);
  if (!model.own) return checkProjectSdd(section, tables, objects.map((o) => o.name), model);
  const fails = [];
  if (OBJECTS_USED.test(section)) fails.push("`Objects used:` is the line of a solution's project SDD: remove it here; this SDD's Data model table names who reads and writes each object");
  const set = entitySet(model.schemaPath);
  if (set.fail) return { fails: [...fails, set.fail] };
  const want = renderEntities(set, objects);
  const table = tables[0];
  // the line as --print writes it: sdd-fingerprint.mjs leaves out exactly these lines
  const has = (line) => section.split("\n").some((l) => l.trim() === line);
  if (!want.rows.length) {
    const early = `the section holds a table, and no entity is created yet: remove the table and write \`${PENDING_LINE}\``;
    if (table) fails.push(early);
    else if (!has(PENDING_LINE)) fails.push(`write the line \`${PENDING_LINE}\` under the heading`);
    // with no finished result to read it against, the table may be an earlier run's: check-genome.mjs notes it
    const unverified = table && set.pending ? { unverified: { fail: early, note: `the table is not checked against the entity set: ${set.pending}` } } : {};
    return { fails, ok: "no entity is created yet", lines: want.lines, ...unverified };
  }
  const print = `node entity-fields-check.mjs --print "${basename(sddPath)}"`;
  if (!table) {
    const unrecorded = `${set.resultFile} holds created entities, and the section lists none: write what \`${print}\` prints in place of the \`${PENDING_LINE}\` line`;
    // out of date, not wrong: the section still says no entity is recorded, and names none
    return { fails: [...fails, unrecorded], lines: want.lines, ...(has(PENDING_LINE) && !fails.length ? { unrecorded } : {}) };
  }
  if (table.header.join("|") !== TABLE_HEADER.join("|")) fails.push(`the table's header is not \`${ENTITY_TABLE}\``);
  if (has(PENDING_LINE)) fails.push(`the entities are created and listed: remove the line \`${PENDING_LINE}\``);
  const rows = table.rows.filter((r) => r.length > 1);
  const got = new Map(rows.map((r) => [clean(r[0]), r]));
  for (const name of got.keys()) {
    if (rows.filter((r) => clean(r[0]) === name).length > 1) fails.push(`object '${name}' has more than one row: keep one`);
    if (!want.rows.some((r) => r.object === name)) fails.push(`row '${name}' is not a class of ${model.schema}: remove it`);
  }
  for (const row of want.rows) {
    const written = got.get(row.object);
    if (!written) { fails.push(`no row for the object '${row.object}': add the row \`${print}\` prints`); continue; }
    const [wanted, held] = [row.entities.map(entityEntry), entries(written[1] ?? "", ";").map((e) => ({ text: e, ...entityEntry(e) }))];
    // each written entry answers one entry of the set: a second entry of an entity the row already lists fails too
    const left = [...held];
    const take = (h) => left.splice(left.indexOf(h), 1);
    for (const [at, entry] of wanted.entries()) {
      const same = left.find((h) => h.form === entry.form);
      if (same) { take(same); continue; }
      const near = left.find((h) => h.name === entry.name);
      if (near) take(near);
      fails.push(near ? `${row.object}, Entities: '${near.text}' is '${row.entities[at]}' in the entity set` : `${row.object}, Entities: '${row.entities[at]}' is missing`);
    }
    for (const entry of left) {
      fails.push(wanted.some((w) => w.name === entry.name)
        ? `${row.object}, Entities: '${entry.text}' lists ${entry.name} a second time: keep the one entry the entity set gives`
        : `${row.object}, Entities: '${entry.text}' is no entity of ${row.object} in the created entity set: remove it`);
    }
    if (key(clean(written[2] ?? "")) !== key(row.covered)) fails.push(`${row.object}, Fields covered: '${clean(written[2] ?? "")}' is '${row.covered}' in the entity set`);
  }
  return { fails, ok: `${want.rows.length} objects match ${set.resultFile}`, lines: want.lines };
}

const entry = (() => { try { return pathToFileURL(realpathSync(process.argv[1])).href; } catch { return ""; } })();
if (import.meta.url === entry) {
  const args = process.argv.slice(2);
  const print = args[0] === "--print";
  const files = print ? args.slice(1) : args;
  if (files.length !== 1 || files[0].startsWith("--")) {
    console.log("usage: node entity-fields-check.mjs <SDD.md>\n       node entity-fields-check.mjs --print <SDD.md>");
    process.exit(2);
  }
  if (!existsSync(files[0])) { console.log(`usage: ${files[0]} not found`); process.exit(2); }
  const { fails, ok, lines } = checkSddEntities(files[0]);
  if (print) {
    if (!lines) { for (const fail of fails.length ? fails : [`nothing to print: ${ok}`]) console.log(`FAIL: ${fail}`); process.exit(1); }
    console.log(lines.join("\n"));
  } else {
    for (const fail of fails) console.log(`FAIL: ${fail}`);
    if (fails.length) process.exit(1);
    console.log(`OK: ${ok}`);
  }
}
