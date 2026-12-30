#!/usr/bin/env node
// The `### Data model` of an SDD (references/design/sdd-data-model-guide.md): its objects table, and the fields and
// links listing under it (rule 7). Prints the listing from the model, and checks the section an SDD holds against the
// model its `Ontology:` line names. Node.js built-ins only.
//
// Usage: node data-model-check.mjs <SDD.md>
//        node data-model-check.mjs --print <SCHEMA_OFN_PATH> [<CONSTRAINTS_TTL_PATH>]
//
// --print writes the `| Object | Fields | Links |` table: one row per class of the schema, in the schema's order.
//   Fields  each data property of the class: `name: type (bounds)`. The type is the schema's DataPropertyRange, or the
//           shape's sh:datatype. Bounds, from the property's shape: `required` (sh:minCount 1 or more), `one of A / B`
//           (sh:in), `length ≥ N`, `length ≤ N`, `≥ N`, `≤ N`, `> N`, `< N`. A value the model does not give is left out.
//   Links   each object property of the class: `name → Target (to-one)` when the shape bounds it with sh:maxCount 1 or
//           the schema declares it functional, `(to-many)` otherwise; `required` as for a field.
// A property belongs to the class its domain axiom names, or the class its `Class.property` name starts with.
//
// The check: exit 0 and `OK` when the SDD has no `### Data model`. In every objects table of the section, a Source of
// record cell never reads `UiPath Data Fabric`, a pending one reads `pending` alone, and an Existing cell is `—` or the
// one name of a tenant entity. With no `Ontology:` line nothing else is checked: the table then holds the Fields and
// Links columns itself. With the line, the objects table has no Fields or Links column, and:
//   the SDD that holds the Data model (a solution's overview SDD, a single project's SDD) has one objects table row
//     per class of the schema, each once and no other, and under it the listing: one row per class, each once, no
//     other row, and in each row exactly the fields and links --print gives, in any order;
//   a solution's project SDD (`Project SDD role` child, or a `Solution root SDD` row that names another SDD) holds
//     no listing: the solution's overview SDD holds it once.
// Exit 1 with one `FAIL:` line per difference, each quoting the entry as the model gives it. Exit 2 on a usage error.
// check-genome.mjs imports checkSddDataModel: its strict profile runs it on the SDD a `Designed in:` line links, and
// passes there an SDD with no listing, which may be one written before the listing existed.
import { existsSync, readFileSync, realpathSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { isSolutionRoot } from "./sdd-fingerprint.mjs";

const SHACL = "http://www.w3.org/ns/shacl#";
const XSD = "http://www.w3.org/2001/XMLSchema#";
const NAME = "(<[^>\\s]+>|[\\w-]*:[\\w.-]*[\\w-])";
const HEADING = /^(#{2,4})\s+(?:[\d.]+\s+)?Data model\s*$/im;
const LISTING_HEADER = ["object", "fields", "links"];
const OBJECTS_TABLE = "| Object | Source of record | Written by | Read by | Existing |";
const LISTING_LEAD = "Fields and links, copied from the model; the build reads the model:";
const CHILD_ROLE = /^\|\s*\*\*Project SDD role\*\*\s*\|\s*child\s*\|/im;
const ROOT_ROW = /^\|\s*\*\*Solution root SDD\*\*\s*\|/im;
const EMPTY = "—";

const readText = (path) => readFileSync(path, "utf8").replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
const local = (token) => (token.startsWith("<") ? token.slice(1, -1).split(/[#/]/).pop() : token.slice(token.indexOf(":") + 1));
const typeName = (token) => (token.startsWith(`<${XSD}`) ? `xsd:${local(token)}` : token);

/** The schema's axioms `Keyword(a b)` as [a, b] token pairs, in order. */
function axioms(ofn, keyword, arity) {
  const pattern = new RegExp(`\\b${keyword}\\(\\s*${Array(arity).fill(NAME).join("\\s+")}\\s*\\)`, "g");
  return [...ofn.matchAll(pattern)].map((m) => m.slice(1));
}

/** Every property shape of a SHACL file, by the local name of its sh:path: { datatype, min, max, bounds }. */
function shapes(ttl) {
  const sh = ttl.match(new RegExp(`^\\s*@?prefix\\s+([\\w-]*):\\s*<${SHACL}>`, "im"))?.[1] ?? "sh";
  // blank out comments, and remember where strings sit so that a bracket or a dot inside one ends nothing
  let text = "";
  for (let i = 0, quote = "", iri = false; i < ttl.length; i++) {
    const c = ttl[i];
    if (quote) { text += c; if (c === "\\") text += ttl[++i] ?? ""; else if (c === quote) quote = ""; }
    else if (iri) { text += c; if (c === ">") iri = false; }
    else if (c === "#") { while (i < ttl.length && ttl[i] !== "\n") i++; text += "\n"; }
    else { text += c; if (c === '"' || c === "'") quote = c; else if (c === "<" && /^<[^\s<>]*>/.test(ttl.slice(i))) iri = true; }
  }
  // every `[ … ]` block and every top-level statement, each with its nested blocks cut out
  const blocks = [];
  const open = [];
  let [statement, nested] = [0, []];
  for (let i = 0, quote = ""; i < text.length; i++) {
    const c = text[i];
    if (quote) { if (c === "\\") i++; else if (c === quote) quote = ""; continue; }
    if (c === '"' || c === "'") quote = c;
    else if (c === "<") i += (text.slice(i).match(/^<[^\s<>]*>/)?.[0].length ?? 1) - 1;
    else if (c === "[") open.push({ from: i + 1, nested: [] });
    else if (c === "]" && open.length) {
      const block = open.pop();
      blocks.push(own(text, block.from, i, block.nested));
      (open.at(-1)?.nested ?? nested).push([block.from - 1, i + 1]);
    } else if (c === "." && !open.length && /^\s?$/.test(text[i + 1] ?? "")) {
      blocks.push(own(text, statement, i, nested));
      [statement, nested] = [i + 1, []];
    }
  }
  const found = new Map();
  const number = (block, key) => block.bare.match(new RegExp(`\\b${sh}:${key}\\s+"?(-?\\d+(?:\\.\\d+)?)`))?.[1];
  for (const block of blocks) {
    const path = block.bare.match(new RegExp(`\\b${sh}:path\\s+${NAME}`))?.[1];
    if (!path || found.has(local(path))) continue;
    const bounds = [];
    const values = block.text.match(new RegExp(`\\b${sh}:in\\s*\\(((?:"(?:\\\\.|[^"\\\\])*"|[^)"])*)\\)`))?.[1];
    if (values !== undefined) {
      const list = [...values.matchAll(/"((?:\\.|[^"\\])*)"(?:\^\^\S+|@[\w-]+)?|([^\s"]+)/g)].map((m) => (m[1] ?? m[2]).replace(/\\(.)/g, "$1"));
      bounds.push(`one of ${list.join(" / ")}`);
    }
    for (const [key, label] of [["minLength", "length ≥"], ["maxLength", "length ≤"], ["minInclusive", "≥"], ["maxInclusive", "≤"], ["minExclusive", ">"], ["maxExclusive", "<"]]) {
      const n = number(block, key);
      if (n !== undefined) bounds.push(`${label} ${n}`);
    }
    found.set(local(path), {
      datatype: block.bare.match(new RegExp(`\\b${sh}:datatype\\s+${NAME}`))?.[1],
      target: block.bare.match(new RegExp(`\\b${sh}:class\\s+${NAME}`))?.[1],
      min: Number(number(block, "minCount") ?? 0),
      max: number(block, "maxCount") === undefined ? undefined : Number(number(block, "maxCount")),
      bounds,
    });
  }
  return found;
}

/** A block's own text, nested blocks cut out: as written, and with every string literal but a number emptied. */
function own(text, from, to, nested) {
  let out = "";
  let at = from;
  for (const [start, end] of nested) { out += `${text.slice(at, start)} `; at = end; }
  out += text.slice(at, to);
  return { text: out, bare: out.replace(/"((?:\\.|[^"\\])*)"|'(?:\\.|[^'\\])*'/g, (literal, body) => (/^-?\d+(\.\d+)?$/.test(body ?? "") ? literal : '""')) };
}

/** The model as the listing shows it: [{ name, fields: [entry], links: [entry], properties: [{ property, name }] }],
 * one per class, in the schema's order. `properties` holds each field of `fields` as the schema names it (`property`,
 * the local name of its IRI) and as the listing shows it (`name`): entity-fields-check.mjs counts them. */
export function readModel(schemaPath, constraintsPath) {
  const ofn = readText(schemaPath).replace(/"(?:\\.|[^"\\])*"/g, '""');
  const shape = constraintsPath ? shapes(readText(constraintsPath)) : new Map();
  const classes = axioms(ofn, "Declaration\\(\\s*Class", 1).map(([c]) => local(c));
  const pairs = (keyword) => new Map(axioms(ofn, keyword, 2).map(([p, v]) => [local(p), v]));
  const functional = new Set(axioms(ofn, "FunctionalObjectProperty", 1).map(([p]) => local(p)));
  const objects = new Map(classes.map((name) => [name, { name, fields: [], links: [], properties: [] }]));
  const place = (property, domains) => {
    const domain = domains.has(property) ? local(domains.get(property)) : property.split(".")[0];
    const object = objects.get(domain);
    return object && [object, property.startsWith(`${domain}.`) ? property.slice(domain.length + 1) : property];
  };
  const tail = (bounds) => (bounds.length ? ` (${bounds.join("; ")})` : "");
  const [dataDomains, dataRanges] = [pairs("DataPropertyDomain"), pairs("DataPropertyRange")];
  for (const [token] of axioms(ofn, "Declaration\\(\\s*DataProperty", 1)) {
    const property = local(token);
    const [object, name] = place(property, dataDomains) ?? [];
    if (!object) continue;
    const s = shape.get(property);
    const type = dataRanges.get(property) ?? s?.datatype;
    object.properties.push({ property, name });
    object.fields.push(`${name}${type ? `: ${typeName(type)}` : ""}${tail([...(s?.min >= 1 ? ["required"] : []), ...(s?.bounds ?? [])])}`);
  }
  const [linkDomains, linkRanges] = [pairs("ObjectPropertyDomain"), pairs("ObjectPropertyRange")];
  for (const [token] of axioms(ofn, "Declaration\\(\\s*ObjectProperty", 1)) {
    const property = local(token);
    const [object, name] = place(property, linkDomains) ?? [];
    if (!object) continue;
    const s = shape.get(property);
    const target = linkRanges.get(property) ?? s?.target;
    const one = s?.max === 1 || functional.has(property);
    object.links.push(`${name}${target ? ` → ${local(target)}` : ""}${tail([one ? "to-one" : "to-many", ...(s?.min >= 1 ? ["required"] : [])])}`);
  }
  return [...objects.values()];
}

/** The listing table of a model, as markdown lines. */
export function renderListing(model) {
  const cell = (entries) => (entries.length ? entries.join(", ").replace(/\|/g, "\\|") : EMPTY);
  return ["| Object | Fields | Links |", "|---|---|---|", ...model.map((o) => `| ${o.name} | ${cell(o.fields)} | ${cell(o.links)} |`)];
}

const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim());
const clean = (text) => text.replace(/[`*]/g, "").replace(/\\\|/g, "|").replace(/->/g, "→").replace(/\s+/g, " ").trim();
const key = (entry) => entry.replace(/\s+/g, "");
const entryName = (entry) => entry.split(/[:(→]/)[0].trim();

/** A listing cell's entries: split on the commas outside brackets. */
function entries(cell) {
  const text = clean(cell);
  if (!text || text === EMPTY || text === "-") return [];
  const out = [];
  let depth = 0;
  let at = 0;
  for (let i = 0; i < text.length; i++) {
    if (text[i] === "(") depth++;
    else if (text[i] === ")") depth = Math.max(0, depth - 1);
    else if (text[i] === "," && !depth) { out.push(text.slice(at, i).trim()); at = i + 1; }
  }
  return [...out, text.slice(at).trim()].filter(Boolean);
}

/** A section's tables, each as its lines: any line that is no table line, a blank one included, ends a table, so a
 * listing pasted under the objects table with one blank line between them is a table of its own. */
export function tableRuns(section) {
  const runs = [];
  let open = false;
  for (const line of section.split("\n")) {
    const row = line.trim().startsWith("|");
    if (row && !open) runs.push([]);
    if (row) runs.at(-1).push(line);
    open = row;
  }
  return runs;
}

const rowsOf = (table) => table.lines.slice(2).map(cells).filter((c) => c.length > 1);

/** What the cells of the objects tables hold that the guide's rules 3 and 6 do not allow. */
function cellFails(objects) {
  const fails = [];
  for (const table of objects) {
    const [sourceAt, existingAt] = ["source of record", "existing"].map((h) => table.header.indexOf(h));
    for (const row of rowsOf(table)) {
      const [name, source, existing] = [row[0], sourceAt < 0 ? "" : row[sourceAt] ?? "", existingAt < 0 ? "" : row[existingAt] ?? ""].map(clean);
      if (/^UiPath Data Fabric$/i.test(source)) fails.push(`'${name}', Source of record 'UiPath Data Fabric': write 'UiPath'`);
      if (/^pending\b/i.test(source) && !/^pending$/i.test(source)) fails.push(`'${name}', Source of record '${source}': a pending source reads 'pending' alone; a proposed system goes into its Action Required item`);
      if (existing && existing !== EMPTY && existing !== "-" && !/^[A-Za-z][A-Za-z0-9_]*$/.test(existing)) {
        fails.push(`'${name}', Existing '${existing}': the cell is '${EMPTY}', or the one name of the tenant entity the build reuses`);
      }
    }
  }
  return fails;
}

/** The rows of the objects table against the schema: one per class, each once, and no other. */
function rowFails(objects, model, schema) {
  if (!objects.length) return [`the \`### Data model\` has an \`Ontology:\` line and no objects table: add \`${OBJECTS_TABLE}\`, one row per class of ${schema}`];
  const names = objects.flatMap((table) => rowsOf(table).map((row) => clean(row[0])));
  const fails = [];
  for (const name of new Set(names)) {
    if (names.filter((n) => n === name).length > 1) fails.push(`objects table row '${name}' is written more than once: keep one`);
    if (!model.some((o) => o.name === name)) fails.push(`objects table row '${name}' is not a class of ${schema}: remove it, or name the object as the schema names its class`);
  }
  for (const object of model) if (!names.includes(object.name)) fails.push(`no objects table row for the schema's '${object.name}': add it`);
  return fails;
}

/** What an SDD's `### Data model` holds that the guide's rules, the model its `Ontology:` line names, or the SDD's
 * place in a solution do not allow: { fails: [text], ok: text }. requireListing false, for an SDD written before the
 * listing existed: an SDD with no listing passes with its cells checked alone, and a Fields or Links column fails
 * only beside a listing. */
export function checkSddDataModel(sddPath, { requireListing = true } = {}) {
  const sdd = readText(sddPath);
  const heading = sdd.match(HEADING);
  if (!heading) return { fails: [], ok: "no `### Data model` section" };
  const rest = sdd.slice(heading.index + heading[0].length);
  const section = rest.split(new RegExp(`^#{1,${heading[1].length}}\\s`, "m"))[0];
  const line = section.match(/^Ontology:\s*(.+)$/im);
  const tables = tableRuns(section).map((t) => ({ header: cells(t[0]).map((c) => c.toLowerCase()), lines: t }));
  const table = tables.find((t) => t.header.join("|") === LISTING_HEADER.join("|"))?.lines;
  const objects = tables.filter((t) => t.lines !== table && t.header[0] === "object");
  const fails = cellFails(objects);
  if (!line) return { fails, ok: "`### Data model` has no `Ontology:` line: its table holds the fields and links" };
  const columns = objects.some((t) => t.header.some((h) => h === "fields" || h === "links"));
  const leftover = columns ? ["the `### Data model` table has a Fields or Links column beside an `Ontology:` line: remove the column"] : [];
  if (!isSolutionRoot(sdd) && (CHILD_ROLE.test(sdd) || ROOT_ROW.test(sdd))) {
    // a solution lists the model's fields once, in its overview SDD
    const misplaced = table ? ["the `| Object | Fields | Links |` listing is in a project SDD of a solution: remove it; the solution's overview SDD holds the listing"] : [];
    return { fails: [...fails, ...misplaced, ...(table || requireListing ? leftover : [])], ok: "`### Data model` lists no fields: the solution's overview SDD holds the listing" };
  }
  if (!table && !requireListing) return { fails, ok: "`### Data model` has no fields and links listing" };
  const [schema, constraints] = line[1].split("·").map((f) => f.trim().replace(/^`|`$/g, ""));
  const schemaPath = resolve(dirname(sddPath), schema);
  const constraintsPath = /\.ttl$/i.test(constraints ?? "") ? resolve(dirname(sddPath), constraints) : undefined;
  const absent = [[schema, schemaPath], [constraints, constraintsPath]].filter(([, path]) => path && !existsSync(path));
  if (!/\.ofn$/i.test(schema) || absent.length) {
    return { fails: [...fails, `\`Ontology:\` line '${line[0].trim()}': ${absent.length ? `'${absent.map(([f]) => f).join("', '")}' not found relative to the SDD` : "its first path is not a `.ofn` schema"}`] };
  }
  const model = readModel(schemaPath, constraintsPath);
  // a Fields or Links column of the table beside the listing is a second copy, and nothing checks it
  fails.push(...leftover, ...rowFails(objects, model, schema));
  if (!table) {
    const print = `node data-model-check.mjs --print "${schema}"${constraintsPath ? ` "${constraints}"` : ""}`;
    return { fails: [...fails, `the \`### Data model\` has an \`Ontology:\` line and no \`| Object | Fields | Links |\` listing under its table: add the line \`${LISTING_LEAD}\` and, under it, the table \`${print}\` prints`] };
  }
  const written = table.slice(2).map(cells).filter((c) => c.length > 1);
  const rows = new Map(written.map((c) => [clean(c[0]), { cells: [c[1] ?? "", c[2] ?? ""], fields: entries(c[1] ?? ""), links: entries(c[2] ?? "") }]));
  for (const name of rows.keys()) {
    if (written.filter((c) => clean(c[0]) === name).length > 1) fails.push(`listing row '${name}' is written more than once: keep one`);
    if (!model.some((o) => o.name === name)) fails.push(`listing row '${name}' is not a class of ${schema}: remove it`);
  }
  for (const object of model) {
    const row = rows.get(object.name);
    if (!row) { fails.push(`no listing row for the schema's '${object.name}': add \`${renderListing([object])[2]}\``); continue; }
    for (const [at, kind] of ["fields", "links"].entries()) {
      const [want, got] = [object[kind], row[kind]];
      // the cell as --print writes it passes whatever its values hold: a `*`, a backtick, `->`, a bracket or a comma
      // in a value is read the same way on both sides
      if (key(clean(row.cells[at])) === key(clean(renderListing([object])[2].split(/(?<!\\)\|/)[at + 2]))) continue;
      const label = `${object.name}, ${kind === "fields" ? "Fields" : "Links"}`;
      for (const entry of want.filter((w) => !got.some((g) => key(g) === key(clean(w))))) {
        const near = got.find((g) => entryName(g) === entryName(clean(entry)));
        fails.push(near ? `${label}: '${near}' is '${entry}' in the model` : `${label}: '${entry}' is missing`);
      }
      for (const entry of got.filter((g) => !want.some((w) => entryName(clean(w)) === entryName(g)))) fails.push(`${label}: '${entry}' is not in the model: remove it`);
    }
  }
  return { fails, ok: `the fields and links of ${model.length} objects match ${schema}` };
}

const entry = (() => { try { return pathToFileURL(realpathSync(process.argv[1])).href; } catch { return ""; } })();
if (import.meta.url === entry) {
  const args = process.argv.slice(2);
  const print = args[0] === "--print";
  const files = print ? args.slice(1) : args;
  if (!files.length || files.length > (print ? 2 : 1) || files.some((f) => f.startsWith("--"))) {
    console.log("usage: node data-model-check.mjs <SDD.md>\n       node data-model-check.mjs --print <SCHEMA_OFN_PATH> [<CONSTRAINTS_TTL_PATH>]");
    process.exit(2);
  }
  const missing = files.find((f) => !existsSync(f));
  if (missing) { console.log(`usage: ${missing} not found`); process.exit(2); }
  if (print) {
    console.log(renderListing(readModel(...files)).join("\n"));
  } else {
    const { fails, ok } = checkSddDataModel(files[0]);
    for (const fail of fails) console.log(`FAIL: ${fail}`);
    if (fails.length) process.exit(1);
    console.log(`OK: ${ok}`);
  }
}
