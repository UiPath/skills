#!/usr/bin/env node
// The `### Data Fabric entities` section of a project SDD (references/design/sdd-data-model-guide.md rule 8): prints
// its entity rows from the entity set the build created, and checks the ones an SDD holds against that set, so a name
// the build did not produce fails. Node.js built-ins only. Reads files, writes none.
//
// Usage: node entity-fields-check.mjs <SDD.md>
//        node entity-fields-check.mjs --print <SDD.md>
//
// The model is the one the `Ontology:` line of the SDD's own `### Data model` names, or, for a solution's project SDD,
// the one in the SDD its `Solution root SDD` handoff row names. The entity set is read beside the schema, from the
// files `uipath-ontology`'s Data-model mode leaves there, <MODEL_NAME> being the last segment of the ontology IRI:
//   <MODEL_NAME>-entities.json   the approved manifest: each entity's kind, the classes it realizes, a native's fields
//   <MODEL_NAME>-result.json     what was created and read back: `created`, `readBack` columns, `trace`
//   <MODEL_NAME>-partition.json  optional: `reused`, the tenant entities that realize a class as they are
// An entity counts once the result holds its id and its read-back. A result whose `failed` names a step stopped
// partway: no entity of it counts until the creation finishes. A native field is listed when the read-back holds it,
// a federated column as the read-back names it: nothing is derived from the model.
//
// The section starts with the objects of the model the project uses, `Objects used: Invoice (reads), Supplier (reads,
// writes)`. --print writes what follows that line: `Entities: written once the entity set is created.` while no
//   entity of those objects exists, else the table `| Entity | Kind | Objects | Fields |`, one row per entity that
//   realizes one of them:
//   Kind     `native`, `federated (read-only)`, or `existing` for a reused tenant entity
//   Objects  each class the entity realizes, with its role when not owner: `Member (junction)`
//   Fields   native `name: TYPE(size) (required; unique) = Class.property`, a relationship `name → Target`, a choice
//            `name: CHOICE_SET_SINGLE Set`; federated `column ← Object.sourceField = Class.property`; `—` for existing
//   and `No entity yet: A, B.` for the SDD's objects no created entity realizes.
//
// The check: exit 0 and `OK` when the SDD has no `### Data Fabric entities`. A solution overview SDD (`Project SDD
// role` root) holds none: its project SDDs do. With the section:
//   every entry of `Objects used:` names a class of the schema, with access `reads`, `writes` or `reads, writes`;
//   while no entity of those objects exists, the section names no entity and holds the `Entities: written once…` line;
//   once one exists, the table holds exactly the rows --print gives, each once, entries in any order, and that line
//   is gone.
// Exit 1 with one `FAIL:` line per difference. Exit 2 on a usage error.
// check-genome.mjs imports checkSddEntities: its strict profile runs it on the SDD a `Designed in:` line links and on
// each child SDD that SDD lists. There, an SDD that still holds the pending line after the entities were created is a
// NOTE, not a failure (`unrecorded`): the user may have declined the edit, and the section names nothing wrong.
// sdd-fingerprint.mjs leaves the lines --print writes out of an SDD's fingerprint.
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { basename, dirname, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { readModel } from "./data-model-check.mjs";
import { isSolutionRoot } from "./sdd-fingerprint.mjs";

const HEADING = /^(#{2,4})\s+(?:[\d.]+\s+)?Data Fabric entities\s*$/im;
const MODEL_HEADING = /^(#{2,4})\s+(?:[\d.]+\s+)?Data model\s*$/im;
const ROOT_ROW = /^\|\s*\*\*Solution root SDD\*\*\s*\|\s*([^|\n]+?)\s*\|/im;
const ENTITY_HEADER = ["entity", "kind", "objects", "fields"];
const ACCESS = ["reads", "writes", "reads, writes"];
const EMPTY = "—";
export const PENDING_LINE = "Entities: written once the entity set is created.";
const OBJECTS_USED = /^Objects used:[ \t]*(.*)$/im;
const ENTITY_TABLE = "| Entity | Kind | Objects | Fields |";
const NO_ENTITY = "No entity yet:";

const readText = (path) => readFileSync(path, "utf8").replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim());
const clean = (text) => text.replace(/[`*]/g, "").replace(/\\\|/g, "|").replace(/->/g, "→").replace(/<-/g, "←").replace(/\s+/g, " ").trim();
const key = (entry) => entry.replace(/\s+/g, "");
const fieldName = (entry) => entry.split(/[:←→=(]/)[0].trim();
const isObject = (value) => typeof value === "object" && value !== null && !Array.isArray(value);

/** A cell's entries: split on the commas outside brackets. */
function entries(cell) {
  const text = clean(cell);
  if (!text || text === EMPTY || text === "-") return [];
  const out = [];
  let [depth, at] = [0, 0];
  for (let i = 0; i < text.length; i++) {
    if (text[i] === "(") depth++;
    else if (text[i] === ")") depth = Math.max(0, depth - 1);
    else if (text[i] === "," && !depth) { out.push(text.slice(at, i).trim()); at = i + 1; }
  }
  return [...out, text.slice(at).trim()].filter(Boolean);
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

/** The model an SDD's entities come from: { schema, schemaPath, constraintsPath }, or { fail }. */
function modelOf(sddPath, sdd) {
  const own = sectionOf(sdd, MODEL_HEADING)?.match(/^Ontology:\s*(.+)$/im);
  let [line, base] = [own, sddPath];
  if (!line) {
    const root = sdd.match(ROOT_ROW)?.[1].replace(/^\[[^\]]*\]\(([^)\s]+)\)$/, "$1").replace(/^`|`$/g, "").trim();
    const rootPath = root && resolve(dirname(sddPath), root);
    if (rootPath && existsSync(rootPath)) [line, base] = [sectionOf(readText(rootPath), MODEL_HEADING)?.match(/^Ontology:\s*(.+)$/im), rootPath];
    else if (root) return { fail: `the \`Solution root SDD\` row names '${root}', which is not found relative to the SDD` };
  }
  if (!line) return { fail: "`### Data Fabric entities` needs a model: neither this SDD's `### Data model` nor its solution overview's has an `Ontology:` line. With no ontology the Data model table holds the fields the build creates: remove the section" };
  const [schema, constraints] = line[1].split("·").map((f) => f.trim().replace(/^`|`$/g, ""));
  const schemaPath = resolve(dirname(base), schema);
  const constraintsPath = /\.ttl$/i.test(constraints ?? "") ? resolve(dirname(base), constraints) : undefined;
  const absent = [[schema, schemaPath], [constraints, constraintsPath]].filter(([, path]) => path && !existsSync(path));
  if (!/\.ofn$/i.test(schema) || absent.length) {
    return { fail: `\`Ontology:\` line '${line[0].trim()}' of ${basename(base)}: ${absent.length ? `'${absent.map(([f]) => f).join("', '")}' not found relative to it` : "its first path is not a `.ofn` schema"}` };
  }
  return { schema, schemaPath, constraintsPath };
}

/** <MODEL_NAME>: the last segment of the ontology IRI, as written. */
function modelName(schemaPath) {
  const iri = readText(schemaPath).match(/\bOntology\(\s*<([^>\s]+)>/)?.[1];
  return iri?.replace(/[#/]+$/, "").split(/[#/]/).pop();
}

const nativeField = (name, f) => {
  const size = f.type === "DECIMAL" ? f.precision : f.length;
  const head = f.type === "RELATIONSHIP" ? `${name} → ${f.target}`
    : /^CHOICE_SET_/.test(f.type ?? "") ? `${name}: ${f.type}${f.choiceSet ? ` ${f.choiceSet}` : ""}`
      : `${name}${f.type ? `: ${f.type}${size === undefined ? "" : `(${size})`}` : ""}`;
  const marks = [f.required && "required", f.unique && "unique"].filter(Boolean);
  return `${head}${marks.length ? ` (${marks.join("; ")})` : ""}${f.property ? ` = ${f.property}` : ""}`;
};

/** The created entity set beside a schema: { entities: [{ name, kind, objects: [{ class, role }], fields: [entry] }],
 * resultFile }, null when nothing was created yet, or { fail } when a file of the set cannot be read. */
function entitySet(schemaPath) {
  const name = modelName(schemaPath);
  if (!name) return { fail: `${basename(schemaPath)} has no \`Ontology(<IRI>\` line to name the entity set by` };
  const file = (suffix) => join(dirname(schemaPath), `${name}-${suffix}.json`);
  if (!existsSync(file("result"))) return null;
  const json = {};
  for (const part of ["entities", "result", "partition"]) {
    if (!existsSync(file(part))) {
      if (part === "entities") return { fail: `${basename(file("result"))} sits beside the schema without ${basename(file("entities"))}` };
      continue;
    }
    try { json[part] = JSON.parse(readText(file(part))); } catch { return { fail: `${basename(file(part))} is not valid JSON` }; }
    if (!isObject(json[part])) return { fail: `${basename(file(part))} does not hold a JSON object` };
  }
  if (json.result.failed) return null; // the creation stopped partway: nothing of it is recorded until it finishes
  const [created, readBack] = [json.result.created, json.result.readBack].map((v) => (isObject(v) ? v : {}));
  const trace = Array.isArray(json.result.trace) ? json.result.trace : [];
  const entities = [];
  for (const [entity, e] of Object.entries(isObject(json.entities.entities) ? json.entities.entities : {})) {
    const step = `entity ${entity}`;
    if (!isObject(e) || !created[step]?.id || !readBack[step]) continue;
    const columns = Array.isArray(readBack[step].columns) ? readBack[step].columns : [];
    const stored = new Set(columns.map((c) => c.name));
    const carried = (column) => trace.find((row) => row.entity === entity && row.field === column)?.property;
    let fields;
    if (e.kind === "native") {
      fields = Object.entries(e.fields ?? {}).filter(([field]) => stored.has(field)).map(([field, f]) => nativeField(field, f));
    } else {
      const sources = [e.primary, ...(e.sources ?? [])].filter(Boolean);
      const fromNative = sources.filter((s) => s.entity).flatMap((s) => Object.entries(s.fields ?? {})
        .filter(([, as]) => stored.has(as)).map(([from, as]) => [as, `${as} ← ${s.entity}.${from}`]));
      const fromConnector = columns.filter((c) => c.externalField).map((c) => {
        const object = c.object ?? trace.find((row) => row.entity === entity && row.field === c.name)?.object;
        return [c.name, `${c.name} ← ${object ? `${object}.` : ""}${c.externalField}`];
      });
      fields = [...fromConnector, ...fromNative].map(([column, entry]) => `${entry}${carried(column) ? ` = ${carried(column)}` : ""}`);
    }
    entities.push({ name: entity, kind: e.kind === "native" ? "native" : "federated (read-only)", objects: (e.realizes ?? []).map((r) => ({ class: r.class, role: r.role })), fields });
  }
  for (const r of Array.isArray(json.partition?.reused) ? json.partition.reused : []) {
    if (r.entity && r.class) entities.push({ name: r.entity, kind: "existing", objects: [{ class: String(r.class).replace(/^cls:/, ""), role: "owner" }], fields: [] });
  }
  return { entities, resultFile: basename(file("result")) };
}

const objectsCell = (entity) => [...new Set(entity.objects.map((o) => (o.role && o.role !== "owner" ? `${o.class} (${o.role})` : o.class)))];

/** What follows the `Objects used:` line for these objects, as markdown lines, and the entities it lists. */
export function renderEntities(set, objects) {
  const listed = (set?.entities ?? []).filter((e) => e.objects.some((o) => objects.includes(o.class)));
  if (!listed.length) return { lines: [PENDING_LINE], listed };
  const cell = (list) => (list.length ? list.join(", ").replace(/\|/g, "\\|") : EMPTY);
  const without = objects.filter((o) => !listed.some((e) => e.objects.some((x) => x.class === o)));
  return {
    lines: [ENTITY_TABLE, "|---|---|---|---|",
      ...listed.map((e) => `| ${e.name} | ${e.kind} | ${cell(objectsCell(e))} | ${cell(e.fields)} |`),
      ...(without.length ? ["", `${NO_ENTITY} ${without.join(", ")}.`] : [])],
    listed, without,
  };
}

/** An SDD's `### Data Fabric entities` read against its model and the created entity set:
 * { fails: [text], ok: text, lines: what --print writes, unrecorded: the one fail of an SDD that is right as far as
 * it goes and still holds the pending line after the entities were created }. */
export function checkSddEntities(sddPath) {
  const sdd = readText(sddPath);
  const section = sectionOf(sdd, HEADING);
  if (section === undefined) return { fails: [], ok: "no `### Data Fabric entities` section" };
  if (isSolutionRoot(sdd)) return { fails: ["`### Data Fabric entities` is in a solution overview SDD: move each object's row to the project SDD that reads or writes it, and remove the section here"] };
  const model = modelOf(sddPath, sdd);
  if (model.fail) return { fails: [model.fail] };
  const classes = readModel(model.schemaPath, model.constraintsPath).map((o) => o.name);
  const tables = tablesOf(section);
  const used = entries(section.match(OBJECTS_USED)?.[1] ?? "");
  const fails = [];
  if (!used.length) fails.push("the section has no `Objects used:` line: name each object of the model this project reads or writes, `Objects used: <Object> (reads), <Object> (reads, writes)`, or remove the section");
  const objects = [];
  for (const entry of used) {
    const [, name, access] = entry.match(/^(.*?)\s*(?:\(([^()]*)\))?$/);
    if (!classes.includes(name)) fails.push(`Objects used: '${name}' is not a class of ${model.schema}: remove it`);
    else if (!objects.includes(name)) objects.push(name);
    if (!ACCESS.includes((access ?? "").toLowerCase().replace(/\s*,\s*/, ", "))) fails.push(`Objects used: '${entry}' does not say how the project uses the object: write '${name} (reads)', '${name} (writes)' or '${name} (reads, writes)'`);
  }
  const set = entitySet(model.schemaPath);
  if (set?.fail) return { fails: [...fails, set.fail] };
  const want = renderEntities(set, objects);
  const table = tables.find((t) => t.header[0] === "entity");
  const rows = (table?.rows ?? []).filter((r) => r.length > 1);
  const got = new Map(rows.map((r) => [clean(r[0]), r]));
  for (const name of got.keys()) if (rows.filter((r) => clean(r[0]) === name).length > 1) fails.push(`entity '${name}' has more than one row: keep one`);
  // the line as --print writes it: sdd-fingerprint.mjs leaves out exactly these lines
  const has = (line) => section.split("\n").some((l) => l.trim() === line);
  if (!want.listed.length) {
    if (got.size) fails.push(`the section names ${[...got.keys()].map((n) => `'${n}'`).join(", ")}, and no entity of its objects is created yet: remove the table and write \`${PENDING_LINE}\``);
    else if (!has(PENDING_LINE)) fails.push(`write the line \`${PENDING_LINE}\` under the \`Objects used:\` line`);
    return { fails, ok: `${objects.length} objects; no entity of theirs is created yet`, lines: want.lines };
  }
  const print = `node entity-fields-check.mjs --print "${basename(sddPath)}"`;
  if (!table) {
    const unrecorded = `${set.resultFile} holds created entities of this SDD's objects, and the section lists none: write what \`${print}\` prints in place of the \`${PENDING_LINE}\` line`;
    // out of date, not wrong: the section still says no entity is recorded, and names none
    return { fails: [...fails, unrecorded], lines: want.lines, ...(has(PENDING_LINE) && !fails.length ? { unrecorded } : {}) };
  }
  if (table.header.join("|") !== ENTITY_HEADER.join("|")) fails.push(`the entity table's header is not \`${ENTITY_TABLE}\``);
  if (has(PENDING_LINE)) fails.push(`the entities are created and listed: remove the line \`${PENDING_LINE}\``);
  for (const name of got.keys()) {
    if (want.listed.some((e) => e.name === name)) continue;
    fails.push(set.entities.some((e) => e.name === name)
      ? `entity '${name}' realizes none of this SDD's objects: remove the row, or add its object to the \`Objects used:\` line`
      : `entity '${name}' is not in the created entity set (${set.resultFile}): remove the row`);
  }
  for (const entity of want.listed) {
    const row = got.get(entity.name);
    if (!row) { fails.push(`no row for the created entity '${entity.name}': add the row \`${print}\` prints`); continue; }
    if (clean(row[1] ?? "").toLowerCase() !== entity.kind) fails.push(`${entity.name}, Kind: '${clean(row[1] ?? "")}' is '${entity.kind}' in the entity set`);
    for (const [label, wanted, written] of [["Objects", objectsCell(entity), entries(row[2] ?? "")], ["Fields", entity.fields, entries(row[3] ?? "")]]) {
      for (const entry of wanted.filter((w) => !written.some((g) => key(g) === key(w)))) {
        const near = written.find((g) => fieldName(g) === fieldName(entry));
        fails.push(near ? `${entity.name}, ${label}: '${near}' is '${entry}' in the entity set` : `${entity.name}, ${label}: '${entry}' is missing`);
      }
      for (const entry of written.filter((g) => !wanted.some((w) => fieldName(w) === fieldName(g)))) {
        fails.push(`${entity.name}, ${label}: '${entry}' is not in the created entity: remove it`);
      }
    }
  }
  const noEntity = section.split("\n").map(clean).find((l) => l.startsWith(NO_ENTITY));
  const wantNoEntity = want.lines.find((l) => l.startsWith(NO_ENTITY));
  if (wantNoEntity && key(noEntity ?? "") !== key(wantNoEntity)) fails.push(`write the line \`${wantNoEntity}\` under the entity table`);
  if (!wantNoEntity && noEntity) fails.push(`'${noEntity}': every object of the section has a created entity: remove the line`);
  return { fails, ok: `${want.listed.length} entities of ${objects.length} objects match ${set.resultFile}`, lines: want.lines };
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
    if (!lines) { for (const fail of fails.length ? fails : ["the SDD has no `### Data Fabric entities` section"]) console.log(`FAIL: ${fail}`); process.exit(1); }
    console.log(lines.join("\n"));
  } else {
    for (const fail of fails) console.log(`FAIL: ${fail}`);
    if (fails.length) process.exit(1);
    console.log(`OK: ${ok}`);
  }
}
