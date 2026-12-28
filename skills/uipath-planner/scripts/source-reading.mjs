#!/usr/bin/env node
// Turns a source into a numbered reading, and checks a genome against it line by line. Node >= 20, built-ins only.
//
// Usage:
//   source-reading.mjs read  <SOURCE_ROOT | WORKFLOW_FILE> --out <WORK_DIR> [--project NAME ...]
//   source-reading.mjs read  --rendering <FILE | FOLDER> ... --out <WORK_DIR>
//   source-reading.mjs read  --document <FILE | FOLDER> ... --out <WORK_DIR>
//   source-reading.mjs show  <WORK_DIR> <LINES>
//   source-reading.mjs trace <WORK_DIR> <GENOME.md> [--lines <LINES>] [--processes <FILE> --recordsets <FILE>]
//   source-reading.mjs close <GENOME.md> [--processes <FILE> --recordsets <FILE>]
//   source-reading.mjs template <TEMPLATE_CONTENT_DIR>     rewrites assets/reframework-template.json (maintainers)
//
// read   A UiPath project or solution: one `<project>.txt` per project, its files in call order, each XAML workflow as
//        one line per activity with every property it sets, a workbook as its rows, any other source file as its own
//        lines. A plain text stands between quotes, an expression as it is written, `(not set)` for neither; a value of the file that
//        no form of line shows is added to its activity's line (`also X.Y=…`), so that none is lost without a word. With --rendering: the renderings another tool wrote (a framework pack's), as their own lines. With
//        --document: an SDD, a PDD or another document a genome is written from (Markdown, text, Word, and PDF where
//        `pdftotext` is installed), one line per paragraph, list item and table row. Every line
//        a genome must account for has a number, one sequence over the whole source. Prints the inventory: projects,
//        files, sizes, entry points, the calls of workflows it cannot find or whose name is computed at run time, workflows
//        no entry point reaches, a library's private ones and those left out of the package, the constructs that work item by item, the
//        folders and files not read; what is commented out calls nothing. The projects are the ones a `.uipx` lists and every folder with a `project.json` or `project.uiproj`;
//        without a `.uipx` also the outermost folders with a `package.json` or `pyproject.toml`; a workflow file given alone
//        is a project of one file. Nothing outside the source root is read, nor the `--out` folder inside it: a listed project
//        that lies outside is named. The unit tests of a project of code are counted, not read. A file it cannot read, a damaged one included, is listed in its reading with the reason.
//        Exit 2 when nothing could be read or `--project` names no project. A source that reads as it did before keeps its
//        `left-out.txt`, what `trace` has judged and the check files. Of one that reads otherwise, the last two are removed,
//        `left-out.txt` is renamed to `left-out.txt.old`, its line numbers being the earlier reading's, and a line says that
//        so are those of the references in a genome being written.
// show   What stands behind numbered lines (`12-18,40`): a XAML element or a file's own lines with their line numbers, a
//        JSON object by its path, a workbook row's cells by their addresses. A line that is no source text says so: a
//        rendering's, a text taken out of a PDF or a Word file. A file that changed since `read` is named. A secret is masked here too.
// trace  Reads the references `{@12-18,40}` a genome's lines end with, a process genome's component genomes included.
//        Prints the numbered lines no statement refers to, the rows of a document's table beside one a statement refers
//        to, the lines that only a statement on many lines refers to, the texts of the referred lines that no genome holds, the
//        references that name no line, the files `read` could not read, and the strict check's findings. A UiPath source or a rendering: also the
//        steps, rules, table rows and bullets of the sections that say what the automation does which name no source line, no decision and no `*[Inferred]*` mark; they hold nothing back.
//        A UiPath source: also the step-table paths no file has, of source objects and data sets,
//        and the entry points no genome names. Once no line is open, every reference names one and the strict check passes, writes `<slug>-check-<round>-<n>.txt` for a
//        reader: the reading with each statement under the lines it rests on, and at the end of the last file the statements that name no source line. A file two projects hold is numbered once and named. In a later round `<slug>-changed-<round>-1.txt`
//        holds the lines whose statements changed and the new ones without a line, for the lead agent. A document gets neither, its statements being its
//        own words. --lines limits it to a part's lines and the paths to the projects they belong to, and what only the
//        reconciliation of the parts settles is reported without holding the check files back. A file without the genome
//        marker is a part's notes: it is traced with --lines only, and gets no check file, its lines staying unjudged until a
//        genome holds them. `<WORK_DIR>/left-out.txt` (a part's: `<part>-left-out.txt`) holds the lines left out on purpose,
//        `<LINES>: <reason>` per line. `<slug>-trace.json` holds what was judged, a file per genome or part traced. Exit 2 on
//        `--lines` the source does not have.
// close  Removes the references and runs the strict check, which fails one that is misspelt (`{@L12}`). A file without the genome
//        marker fails, unchanged.
//
// A secret's value is replaced by "(secret, not shown)" in every output: by the name it stands under in code, data, a table or a
// login activity, and, where a comment, an annotation or a text spells it out ("the password is …") or a condition compares with it,
// when it also looks like one.
//
// Left out of a XAML reading, because they say nothing about behaviour: view state, namespace and assembly lists, layout
// sizes, cached connector schemas, embedded images, designer ids, a property set to nothing (`{x:Null}`), a container
// with nothing in it. In a project built on the Robotic Enterprise Framework, a framework file is given by its
// differences from the template (assets/reframework-template.json): the lines it adds or changes, the notes it wrote on others, the ones it lacks. What
// the template does as shipped (that file's `behaviour`, kept by hand) is numbered once, before the workflows.
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { constants } from "node:buffer";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { fileURLToPath, pathToFileURL } from "node:url";

const SKIP_DIRS = new Set([".agent", ".agent-builder", ".claude", ".flow-sdk", ".local", ".codedworkflows", ".storage", ".tmh", ".screenshots", ".project", "node_modules", "dist",
  ".venv", "__pycache__", "userProfile", ".git", ".app", ".objects", "bin", "obj", "Exceptions_Screenshots"]);
const SCRIPT_FOLDER = path.dirname(fileURLToPath(import.meta.url));
const MAX_UNPACKED = 1 << 28;  // bytes the wanted parts of one archive may unpack to
const PROJECT_CONTEXT = "rules/project-context.md";  // of a skipped `.claude`: what the author wrote about the project
const SKIP_FILES = new Set(["CodedWorkflow.cs", "ConnectionsManager.cs", "ConnectionsFactory.cs", "ObjectRepository.cs",
  "WorkflowRunnerService.cs", "AppsRequestTrigger.xaml", "caseplan.case.bpmn", "package-descriptor.json", "package-lock.json", "uv.lock"]);
const UIPATH_MANIFESTS = ["project.json", "project.uiproj"];  // each makes its folder a project, wherever it lies
const MANIFESTS = [...UIPATH_MANIFESTS, "pyproject.toml", "package.json"];
const SKIP_META = ["project.uiproj", "entry-points.json"];  // beside a project.json they repeat it and the entry workflow's arguments
// Markdown that speaks of the project; any other, a prompt above all, is content the project runs on.
const ABOUT_PROJECT = /^(readme|agents|claude|changelog|contributing|project-context|license|security)(?:[-_.][a-z]{2})?\.md$/i;
const TEXT_KINDS = new Set([".cs", ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".flow", ".bpmn", ".dmn", ".json", ".case", ".toml", ".md", ".txt", ".csv",
  ".yaml", ".yml", ".config", ".xml", ".html", ".css", ".sql", ".vb", ".ps1", ".uiproj"]);
const OTHER_KINDS = new Set([".xaml", ".xlsx", ".xlsm", ".uipx", ".entity"]);
const isRead = (file) => { const ext = path.extname(file).toLowerCase(); return TEXT_KINDS.has(ext) || OTHER_KINDS.has(ext); };
// What only a test runner loads, in a project of code: it changes nothing the automation does.
const UNIT_TEST = /(?:^|\/)__(?:tests|mocks|snapshots)__\/|\.(?:test|spec)\.[cm]?[jt]sx?$|(?:^|\/)(?:test_[^/]+|[^/]+_test|conftest)\.py$|(?:^|\/)tests?\/.+\.(?:[cm]?[jt]sx?|py)$/i;
const MAX_ROWS = 200;  // of a workbook sheet or a data file: the rest is counted
const DATA_FILE = 60_000;  // bytes above which a file no code of the project is made of is data, given by its first rows

const fail = (message) => { console.error(message); process.exit(2); };
const posix = (p) => p.split(path.sep).join("/");
const kb = (n) => `${Math.max(1, Math.round(n / 1024))} KB`;

/** A file the reading cannot give: its message is printed beside the file's name. */
class Unreadable extends Error {}
const encodings = new Map();  // of the files read in an encoding that is no Unicode

/** A source file's text: Unicode, else the encoding its XML declaration names, else Windows-1252, which `encodings` then records. */
function readSource(file) {
  if (fs.statSync(file).size > constants.MAX_STRING_LENGTH) throw new Unreadable("too large to read as text");
  const bytes = fs.readFileSync(file), [a, b] = bytes;
  if ((a === 0xff && b === 0xfe) || (a && b === 0)) return new TextDecoder("utf-16le").decode(bytes);
  if ((a === 0xfe && b === 0xff) || (a === 0 && b)) return new TextDecoder("utf-16be").decode(bytes);
  if (bytes.includes(0)) throw new Unreadable("not a text file");
  try { return new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch { /* not UTF-8 */ }
  let decoder = new TextDecoder("windows-1252");
  try { decoder = new TextDecoder(bytes.toString("latin1", 0, 200).match(/^<\?xml[^>]*encoding=["']([\w-]+)/)?.[1] ?? "windows-1252"); } catch { /* a name no decoder has */ }
  if (decoder.encoding === "utf-8") decoder = new TextDecoder("windows-1252");
  encodings.set(file, decoder.encoding);
  return decoder.decode(bytes);
}
const textOrNone = (file) => { try { return readSource(file); } catch { return ""; } };

// --- XML ----------------------------------------------------------------------------

const ENTITIES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
const decode = (s) => s.replace(/&(#x?[0-9a-fA-F]+|\w+);/g, (all, e) =>
  e[0] === "#" ? String.fromCodePoint(e[1] === "x" ? parseInt(e.slice(2), 16) : +e.slice(1)) : ENTITIES[e] ?? all);

const breaks = (s) => s.split("\n").length - 1;

/** The document's element tree: {name, attrs: [[name, value, from, to]], children, text, pieces: [[from, to]], line, end}, `from` and
 *  `to` being offsets in SOURCE of what is between the quotes or the tags. The root also holds its `comments` as such offsets, and
 *  `damaged`, the first element whose tags do not match. No DTD, no external entity. */
export function parseXml(source) {
  const root = { name: "#root", attrs: [], children: [], text: "", pieces: [], line: 1, end: 1, comments: [], damaged: "" };
  const stack = [root];
  const token = /<!--[\s\S]*?-->|<!\[CDATA\[([\s\S]*?)\]\]>|<[?!][^>]*>|<\/([^\s>]+)\s*>|<([^\s/>]+)((?:\s+[^\s=/>]+\s*=\s*(?:"[^"]*"|'[^']*'))*)\s*(\/?)>|([^<]+)/g;
  let line = 1, at = 0;
  for (let m; (m = token.exec(source));) {
    for (; at < m.index; at++) if (source[at] === "\n") line++;
    const top = stack[stack.length - 1];
    if (m[1] !== undefined) { top.text += m[1]; top.pieces.push([m.index + 9, m.index + 9 + m[1].length]); }
    else if (m[6] !== undefined) { top.text += decode(m[6]); top.pieces.push([m.index, m.index + m[6].length]); }
    else if (m[2]) {
      if (m[2] !== top.name) root.damaged ||= stack.length > 1 ? `<${top.name}> is never closed` : `</${m[2]}> closes nothing`;
      if (stack.length > 1) stack.pop().end = line;
    } else if (m[3]) {
      const node = { name: m[3], attrs: [], children: [], text: "", pieces: [], line, end: line + breaks(m[0]) };
      for (const a of m[4].matchAll(/([^\s=]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) {
        const raw = a[2] ?? a[3], to = m.index + 1 + m[3].length + a.index + a[0].length - 1;
        node.attrs.push([a[1], decode(raw), to - raw.length, to]);
      }
      top.children.push(node);
      if (!m[5]) stack.push(node);
    } else if (m[0].startsWith("<!--")) root.comments.push([m.index + 4, m.index + m[0].length - 3]);
  }
  if (stack.length > 1) root.damaged ||= `<${stack.at(-1).name}> is never closed`;
  return root;
}
/** The tree of a document that has to be whole: one cut short would read as a shorter one. */
function parseWhole(source) {
  const root = parseXml(source);
  if (root.damaged) throw new Unreadable(`damaged: ${root.damaged}`);
  return root;
}

const local = (name) => name.slice(name.indexOf(":") + 1);
const attr = (node, name) => node.attrs.find(([n]) => n === name)?.[1];
const EXPRESSION = /^(CSharpValue|CSharpReference|VisualBasicValue|VisualBasicReference|Literal)$/;
const ARGUMENT = /^(In|Out|InOut)Argument$/;

// --- Secrets ------------------------------------------------------------------------

// Every file is masked before it is read or shown: what a name or its form gives away as a secret goes. One under a name that does not say so stays.
const HIDDEN = "(secret, not shown)";
const SECRET_NAME = new RegExp(["pass?wor[dt]", "passwd", "pass[-_ ]?phrase", "passcode", "(?<!(?<![a-z])(?:on|by)[-_ ]?)pass$", "pwd", "secret(?!ar)", "token(?!i[sz])", "secure[-_ ]?(?:text|string)",
  "(?:api|access|account|private|shared|subscription|signing|encryption|auth|ssh|master)[-_ ]?key",
  "kennwort", "geheimnis", "wachtwoord", "mot[-_ ]?de[-_ ]?passe", "(?<![a-z])mdp(?![a-z])", "contrase(?:ñ|n\\u0303?)a",
  "(?<!palabras?[-_ ]?|en|con|es|auto)clave(?!l|cin|[-_ ]?(?:prod|unidad))", "(?<!de)senha", "parol(?:a\\u0306?|ă)"].join("|"), "i");
// `TokenUrl`, `SecretName`: the last word says that the value is about a secret. A public key's token is none.
const ABOUT_SECRET = /(?:name|ur[il]|endpoint|asset|path|(?<!pro)file|folder|type|(?<!ac)count|limit|selector|lifetime|expir\w*|length|label|column|field|status|state|rule|policy|message|subject|action|reason|hint|mode|expired|changed|required|enabled|valid|[-_ ]?id|publickeytoken)s?$/i;
/** `pw` and `pin` as a name's last word: `SapPw`, `user_pin`, never `Spin`. */
const SHORT_SECRET = /(?:^|[^A-Za-z]|(?<=[a-z])(?=P))(?:pw|Pw|PW|pin|Pin|PIN)$/;
/** Whether NAME is a secret's. A sentence of more than three words is a text that speaks of one ("Your password has expired."). */
const namesSecret = (name) => (SECRET_NAME.test(name) || SHORT_SECRET.test(name.trim())) && !ABOUT_SECRET.test(name.trim()) && !(/[.?!…]$/.test(name.trim()) && name.trim().split(/\s+/).length > 3);
const isSecret = (name, value) => namesSecret(name) && /\S/.test(value) && !/^\s*(?:true|false|yes|no|null|none|\{x:Null\})\s*$/i.test(value) && !(/tokens?$/i.test(name) && /^\d+$/.test(value));
/** In prose a secret's name is a word like any other: its value has to look like one. */
const isWrittenSecret = (name, value) => isSecret(name, value) && /^\S{4,}$/.test(value.trim()) && /\d|[!@#$%^&*+=]|[a-z][A-Z]/.test(value) && !/^\W*(?:https?:|[<{[$(])/.test(value);
/** Without a mark between the two, a word after a secret's name is most often the next word of the sentence: one mixed like a password is not. */
const isSpokenSecret = (name, value) => isWrittenSecret(name, value) && value.length > 5 && (/^\d+$/.test(value) || (/\d/.test(value) && /\p{L}/u.test(value) && (/[^\p{L}\p{N}_./:-]/u.test(value) || (value.length > 7 && /\p{Lu}/u.test(value) && /\p{Ll}/u.test(value)))));
const hiddenLike = (text) => HIDDEN + "\n".repeat(breaks(text));  // the lines below keep their numbers

const CREDENTIAL = /^(?:NetworkCredential|PSCredential|HTTPBasicAuth)$/i;  // the second argument is the password
const MAY_HOLD = new RegExp(`${SECRET_NAME.source.replace("pass$", "pass")}|contrase|pw(?![a-z])|pin(?![a-z])|NetworkCredential|PSCredential|HTTPBasicAuth`, "i");
const LETTER = "\\p{L}\\p{M}\\p{N}_";
const WORD = new RegExp(`^[${LETTER}$-]+$`, "u");
const CODE_TOKEN = /"""[^]*?"""|'''[^]*?'''|@"(?:[^"]|"")*"|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\[^])*`|\{\s*(?:(?:private |protected |internal )?(?:get|set|init)\b[^{};]*;\s*)+\}|[\p{L}\p{M}\p{N}_$-]+|[^]/gu;
const VB_TOKEN = /"(?:[^"\n]|"")*"|[\p{L}\p{M}\p{N}_$]+|[^]/gu;
const LITERAL = /^(@?"""|'''|@?["'`])([^]*)\1$|^@"([^]*)"$/;
const literal = (token) => { const m = token.length > 1 && token.match(LITERAL); return m ? { quote: m[1] ?? '@"', body: m[2] ?? m[3] } : null; };
const CONVERTS = /(?:String|Bytes|CStr|Concat|Join|Format|Trim|Encode\w*|Decode\w*)$/i;  // a call that gives its argument back
const STORES = /^(?:Add|TryAdd|Set\w*|Append|put)$/i;

/** Code without the literals it gives to a name that is a secret's: `dbPassword = "…"`, `password: "…"`, `["DbPassword"] = "…"`,
 *  `Add("DbPassword", "…")`, or as a password to a credential. A literal that only looks the secret up stays (`config("DbPassword")`), and so
 *  does one it is compared with (`passwordState == "Expired"`; in an expression of Visual Basic a `=` compares), unless it looks like a secret.
 *  GIVEN: the whole of TEXT is such a value. */
function maskCode(text, vb, given = false) {
  if (!given && !MAY_HOLD.test(text)) return text;
  const open = [];  // the brackets around the token: {call, made, index, arg, name}
  let out = "", name = "", word = "", before = "", held = "", last = "", label = "", quoted = false, choice = false, made = false;
  let target = given ? { depth: 0, by: "=", value: false, whole: true } : null;
  const compares = vb && isExpression(text);
  const aim = (by) => { target = { depth: open.length, by, value: false, compared: by === "=" && (last === "!" || (compares && last !== ":" && !open.some((o) => o.brace))) }; choice = false; };
  for (const m of text.matchAll(vb ? VB_TOKEN : CODE_TOKEN)) {
    const token = m[0], text_ = literal(token), around = open[open.length - 1];
    if (text_) {
      const looksUp = target && open.length > target.depth && around.call !== null && !around.made
        && (around.index || (around.arg === 0 ? !CONVERTS.test(around.call) : /asset|credential|secret/i.test(around.call)));
      const computed = /\$?\{[^}]*\}/.test(text_.body) && (last === "$" || token[0] === "`" || /^f$/i.test(last));
      const inside = target && open.length > target.depth, isKey = inside && around.call === null && !choice && /^\s*:(?!:)/.test(text.slice(m.index + token.length, m.index + token.length + 20));
      const isOther = inside && around.call !== null && label && !namesSecret(label) && !VALUE_KEY.test(label);  // another argument: `folder: "Shared"`
      const converted = /^ConvertTo-SecureString$/i.test(/^-String$/i.test(last) ? before : last);
      const hide = (target || converted) && text_.body.trim() && !looksUp && !computed && !isKey && !isOther && !(target?.compared && !isWrittenSecret("password", text_.body)) && !/^(?:<[^>]*>|\$?\{.*\}|%\w+%|true|false|yes|no)$/i.test(text_.body);
      out += hide ? text_.quote + hiddenLike(text_.body) + (text_.quote === '@"' ? '"' : text_.quote) : token;
      if (target) target.value = true;
      name = text_.body; last = '"'; quoted = true;
      continue;
    }
    out += token;
    if (/^\s$/.test(token)) {
      if (token === "\n") { if (target && !target.whole && (target.value || target.by === ":") && open.length <= target.depth) target = null; }
      continue;
    }
    if (WORD.test(token)) {
      if (vb && /^as$/i.test(token)) held = name;
      if (/^(?:return|yield|throw|raise)$/.test(token) && target && !target.whole) target = null;
      made = /^new$/i.test(token) || (made && /^(?:new|\.)$/i.test(last));
      before = word; word = name = token; quoted = false;
      if (target) target.value = true;
    } else if (/^[([{]$/.test(token)) {
      open.push({ call: WORD.test(last) ? word : /^[)\]]$/.test(last) ? "" : null, made, index: token === "[", brace: token === "{", arg: 0, name });
      name = ""; label = ""; quoted = false;
    } else if (/^[)\]}]$/.test(token)) {
      const closed = open.pop();
      if (target && !target.whole && open.length < target.depth) target = null;
      name = quoted ? name : closed?.name || name;
    } else if (token.length > 1) continue;  // a property's accessors, between its name and its value
    else if (token === "=" || token === ":") {
      const own = held || name;
      if (own) label = own;
      if (token === "=" && last === "=" && target) target.compared = true;
      const goesOn = target && (target.whole || open.length > target.depth || (token === "=" && !target.value) || (token === "=" && target.by === ":" && last !== '"') || (token === ":" && choice));
      if (!goesOn && token === ":" && (quoted ? word : before) === "case") target = null;
      else if (!goesOn) { if (namesSecret(own)) aim(token); else if (last !== "=" && last !== "!" && last !== ":") target = null; }
      held = "";
    } else if (token === "," || token === ";") {
      const pair = token === "," && quoted && around?.arg === 0 && (around.call === null ? /^\s*[$@]*(["'`])(?:(?!\1)[^\n\\]|\\.)*\1\s*[})\]]/.test(text.slice(m.index + 1)) : STORES.test(around.call));
      if (around && token === ",") around.arg++;
      if (target && !target.whole && open.length <= target.depth) target = null;
      if (!target && ((pair && namesSecret(name)) || (token === "," && around?.arg === 1 && CREDENTIAL.test(around.call ?? "")))) aim(",");
      name = ""; label = "";
    } else if (token === "?") choice = true;
    else if (!/^[!><.@]$/.test(token)) name = "";
    last = token;
  }
  return out;
}

const WRITTEN = new RegExp(`((?:(?<![${LETTER}-])[${LETTER}-]+ ){0,2}(?<![${LETTER}-])[${LETTER}-]+)(["'\`*]*\\s*(?::=|[:=])\\s*["'\`*]*)(?:(?<=(["'\`]))(?:(?!\\3)\\S)+(?=\\3)|\\S+?(?=[.,;:)\\]}"'\`*]{0,9}(?:\\s|$)))`, "gu");
// `The password for SAP is …`, `password - …`, `password "…"`, `the user bob and the password …`: the word before, what stands between, the value.
const SPOKEN = new RegExp(`((?<![${LETTER}-])[${LETTER}-]+)([^\\S\\n]+(?:(?:is|are|was|ist|lautet|est|es|este|->|→|[-–—])[^\\S\\n]+)?["'\`*]*)(?:(?<=(["'\`]))(?:(?!\\3)\\S)+(?=\\3)|\\S+?(?=[.,;:)\\]}"'\`*]{0,9}(?:\\s|$)))`, "gu");
const WORDS_BEFORE = new RegExp(`(?:[${LETTER}-]+[^\\S\\n]+){0,4}$`, "u");
const KEYED = /((?<![\w-])(?:key|name)["']?\s*[:=]\s*(["'])((?:(?!\2)[^\n])*)\2[^<>{}]{0,300}?(?<![\w-])value["']?\s*[:=]\s*(["']))((?:(?!\4)[^\n])*)(?=\4)/gi;
/** A text written for people without the secrets it spells out: `password: …`, `key="DbPassword" value="…"`. */
function maskProse(text) {
  if (!MAY_HOLD.test(text)) return text;
  /** Where a value given without quotes ends: before the next `name=` of a connection string, the next `&` of an address's query. */
  const endOf = (said, m, start, end) => {
    if (m[3]) return end;
    const line = said.slice(start, end + 80).split("\n", 1)[0];  // the next name can hold a space, where the value was cut
    const next = line.search(/[?&](?:amp;)?$/.test(said.slice(0, m.index)) ? /&/ : /(?<!&#?\w{1,6});[^\S\n]*\p{L}[\p{L}\d _.-]*=/u);  // no `;` of an `&amp;`
    return next >= 0 && start + next < end ? start + next : end;
  };
  const without = (said, form, isOne) => {
    let out = "", at = 0;
    form.lastIndex = 0;
    for (let m; (m = form.exec(said));) {
      const start = m.index + m[1].length + m[2].length;
      form.lastIndex = endOf(said, m, start, form.lastIndex);
      if (!isOne(m[1], said.slice(start, form.lastIndex), m[2], said.slice(Math.max(0, m.index - 80), m.index))) { form.lastIndex = start; continue; }  // what follows can be a name itself
      out += said.slice(at, start) + HIDDEN;
      at = form.lastIndex;
    }
    return out + said.slice(at);
  };
  /** A verb or a dash can stand some words after the name; without one, the name ends at the word before the value. */
  const isSpoken = (word, value, between, before) => {
    if (!/\d/.test(value)) return false;
    const looks = /["'`]$/.test(between) ? isWrittenSecret : isSpokenSecret, words = `${before.match(WORDS_BEFORE)[0]}${word}`.split(/\s+/);
    if (/\S/.test(between.replace(/["'`*]/g, ""))) return looks(words.join(" "), value);
    return [1, 2, 3].some((n) => words.length >= n && !(n > 1 && namesSecret(words.slice(-n, -1).join(" "))) && looks(words.slice(-n).join(" "), value));
  };
  const keyed = text.replace(KEYED, (all, lead, q, key, mark, value) => (isSecret(key, value) ? lead + HIDDEN : all));
  return without(without(keyed, WRITTEN, isWrittenSecret), SPOKEN, isSpoken);
}

/** A pattern of a language's tokens by its file's extension, a comment captured. */
function tokensOf(ext) {
  const comment = ext === ".ps1" ? "<#[^]*?#>|#[^\\n]*" : /^\.(py|ya?ml|toml)$/.test(ext) ? "#[^\\n]*" : ext === ".vb" ? "'[^\\n]*" : ext === ".sql" ? "/\\*[^]*?\\*/|--[^\\n]*" : "/\\*[^]*?\\*/|//[^\\n]*";
  return new RegExp(`(${comment})|${(ext === ".vb" ? /"(?:[^"]|"")*"|[^"']/ : CODE_TOKEN).source}`, "gu");
}
/** Code without the secrets its comments and its texts spell out. */
const maskWords = (code, ext) => (!MAY_HOLD.test(code) ? code : code.replace(tokensOf(ext), (token, comment) => {
  if (comment) return maskProse(comment);
  const text = literal(token);
  return text ? text.quote + maskProse(text.body) + token.slice(text.quote.length + text.body.length) : token;
}));

const JSON_EXPRESSION =/^\s*(?:=|\$\{|\$[a-z]\w*[.[]|\{\{|\{\w+\}\s*$|\[\w+\]\s*$)/i;
/** The value of a name that is a secret's: an expression keeps what it reads, a plain value goes. */
const hide = (value, vb, expression = isExpression(value)) => (expression ? maskCode(value, vb, true) : hiddenLike(value));

const ANNOTATION = /(^|[:.])Annotation\.AnnotationText$/;
const quotes = (raw) => raw.replace(/&quot;/g, '"'), unquotes = (raw) => raw.replace(/"/g, "&quot;");
/** What an assignment writes to: its last key or name (`config("DbPassword")`, `row.Token`). */
const targetName = (to) => to.match(/"([^"]*)"\s*\)*(?:\.\w+)?\s*\]?\s*$/)?.[1] ?? to.match(LAST_NAME)?.[1] ?? "";
const LAST_NAME = new RegExp(`([${LETTER}]+)[^${LETTER}]*$`, "u");
const deepText = (node) => attr(node, "ExpressionText") ?? node.text + node.children.map(deepText).join("");

const TYPES = /TypeInto|TypeSecure|SetText|SetValue/;
/** The control an activity acts on, as its selectors' last tags describe it: the ones before name the window and the page. */
const controlOf = (node) => [...node.attrs, ...node.children.filter((c) => c.name.includes(".")).map((c) => [c.name, deepText(c)])]
  .filter(([name]) => /Selector/.test(name) && !/Scope|Window|Browser/.test(name)).map(([, value]) => value.match(/<[^<>]*>(?=[^<>]*$)/)?.[0] ?? value).concat(node.children.map(controlOf)).join(" ");

const ESCAPED_BREAK = /&#(?:x[ad]|1[03]);/gi, MARK = "\n\uE000";
/** CHANGE applied to raw XML whose escaped line breaks count as line breaks. */
const byLine = (raw, change) => change(raw.replace(ESCAPED_BREAK, `${MARK}$&`)).replaceAll(MARK, "");

/** XML without its secrets: attributes, elements and XAML properties named like one, the value beside such a `key` or `name`, the
 *  defaults of such arguments and variables, what is assigned to them or typed into a password's control, the literals of the code in
 *  between, and what its comments, annotations and texts spell out. */
function maskXml(source, xaml) {
  if (!MAY_HOLD.test(source)) return source;
  const edits = [], vb = xaml && !/CSharpValue|CSharpReference|Language="CSharp"/.test(source);
  const prose = (raw) => (MAY_HOLD.test(raw) ? byLine(raw, maskProse) : raw);
  const clean = (raw, code) => { if (!MAY_HOLD.test(raw)) return raw; const own = maskCode(raw, vb); return code ? byLine(own, (t) => maskWords(t, vb ? ".vb" : ".js")) : prose(own); };
  const put = ([from, to], change) => {
    const raw = source.slice(from, to), next = unquotes(change(quotes(raw)));
    if (next !== unquotes(quotes(raw))) edits.push([from, to, next]);
  };
  const inTable = new Set();  // an HTML table's cells that hold a secret
  const walk = (node, given) => {
    const type = local(node.name), dotted = type.includes("."), leaf = !node.children.length;
    if (type === "Reference") return;
    if (ANNOTATION.test(node.name)) { const words = (n) => { n.pieces.forEach((piece) => put(piece, prose)); n.children.forEach(words); }; return words(node); }
    if (!xaml && type === "table") {
      const rows = all(node, "tr").map((r) => r.children.filter((c) => /^t[dh]$/.test(c.name))), texts = rows.map((r) => r.map((c) => deepText(c).trim()));
      rows.forEach((r, i) => secretCells(i ? texts[0] : [], texts[i], isWrittenSecret).forEach((goes, k) => { if (goes) inTable.add(r[k]); }));
    }
    given ||= inTable.has(node);
    const key = ["x:Key", "key", "Key", "Name", "name"].map((n) => attr(node, n)).find(Boolean) ?? "";
    const holdsValue = !xaml || ARGUMENT.test(type) || EXPRESSION.test(type) || /^(Variable|Property|String|Object)$/.test(type);
    const keyed = holdsValue && namesSecret(key), code = EXPRESSION.test(type) && type !== "Literal";
    const whole = given || (keyed && (xaml || leaf)) || ((dotted || leaf) && namesSecret(type.split(".").pop()));
    const assigned = xaml && /^Assign(Operation)?$/.test(type) && namesSecret(targetName(attr(node, "To") ?? deepText(node.children.find((c) => /\.To$/.test(c.name)) ?? { attrs: [], children: [], text: "" })));
    const typed = xaml && !dotted && TYPES.test(type) && SECRET_NAME.test(`${attr(node, "DisplayName") ?? ""} ${controlOf(node)}`);
    const goes = (name) => (assigned && name === "Value") || (typed && name === "Text");
    for (const [name, value, from, to] of node.attrs) {
      if (/^xmlns/.test(name)) continue;
      if (/^(x|sap|sap2010|mc):|^DisplayName$/.test(name)) { put([from, to], prose); continue; }
      const own = local(name).split(".").pop(), under = /^(value|default|defaultValue|ExpressionText)$/i.test(own) && (keyed || given);
      const secret = (under || goes(own)) && isSecret("secret", value) || isSecret(own, value);
      put([from, to], (raw) => (secret ? hide(raw, vb, own === "ExpressionText" || (!xaml && JSON_EXPRESSION.test(raw)) || undefined) : clean(raw, xaml && (/^(Code|Condition|ExpressionText)$/.test(own) || isExpression(raw)))));
    }
    for (const piece of node.pieces) {
      const raw = source.slice(...piece);
      if (raw.trim()) put(piece, (t) => (whole && isSecret("secret", t) ? hide(t, vb, code || (!xaml && JSON_EXPRESSION.test(t)) || undefined) : clean(t, code || CODE_KEY.test(type) || isExpression(t))));
    }
    for (const child of node.children) walk(child, (whole && xaml) || inTable.has(node) || goes(local(child.name).split(".")[1]) || (!xaml && keyed && /^value$/i.test(local(child.name))));
  };
  const root = parseXml(source);
  root.children.forEach((node) => walk(node, false));
  for (const [from, to] of root.comments) {  // it can hold elements that were taken out
    const raw = source.slice(from, to), next = prose(maskXml(raw, xaml));
    if (next !== raw) edits.push([from, to, next]);
  }
  return edits.sort((x, y) => y[0] - x[0]).reduce((text, [from, to, next]) => text.slice(0, from) + next + text.slice(to), source);
}

/** Which cells of a table's row stand under a secret's name, or give the value of one the row starts with: in the columns whose heading
 *  says so, else in the next cell. */
function secretCells(heads, cells, secret) {
  const valued = heads.some((h) => VALUE_HEAD.test(h));
  return cells.map((c, k) => secret(heads[k] ?? "", c) || (k > 0 && (valued ? VALUE_HEAD.test(heads[k] ?? "") : k === 1 && !NAME_HEAD.test(heads[k] ?? "")) && secret(cells[0], c)));
}
const NAME_HEAD = /^\W*(?:orchestrator[-_ ]?)?(?:asset|credential)(?:[-_ ]?name)?s?\W*$/i;
const VALUE_HEAD = /^\W*(?:.*\b)?(?:value|default|wert|valeur|valor|valoare|waarde|content)\W*$/i;
/** A table's rows without their secrets. Its headings are the first row of several cells: a title can stand above them. */
function maskRows(rows, secret = isSecret) {
  const top = rows.findIndex((cells) => cells.filter((c) => c.trim()).length > 1);
  return rows.map((cells, i) => { const goes = secretCells(i > top ? rows[top] ?? [] : [], cells, secret); return cells.map((c, k) => (goes[k] ? hiddenLike(c) : maskProse(c))); });
}

const PRIVATE_KEY = /-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----(?:(?!-----)[^])*(?:-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----)?/g;
/** The key a JSON value stands under: its own, or for a `value` or a `default` the name beside it or above it. */
const VALUE_KEY = /^(value|default|defaultValue|currentValue|const|example|examples)$/i;
/** Parsed JSON without its secrets, changed in place. What stands below a secret's key belongs to it: its value in each environment, and any that
 *  looks like a secret. INSIDE: V stands below one. */
function maskJson(v, key = "", inside = false) {
  if (typeof v === "string" && v.includes("PRIVATE KEY")) v = v.replace(PRIVATE_KEY, hiddenLike);
  if (typeof v === "string") return isSecret(key, v) || (inside && !NAMES_THINGS.test(key) && !ABOUT_SECRET.test(key) && isWrittenSecret("password", v)) ? hide(v, false, JSON_EXPRESSION.test(v)) : CODE_KEY.test(key) || JSON_EXPRESSION.test(v) ? maskWords(maskCode(v), ".js") : maskProse(maskCode(v));
  if (typeof v === "number") return Math.abs(v) >= 1000 && isSecret(key, String(v)) ? HIDDEN : v;
  if (!v || typeof v !== "object") return v;
  const named = Array.isArray(v) ? "" : [v.name, v.Name, v.key, v.Key, v.id, v.displayName, v.label].find((n) => typeof n === "string" && namesSecret(n)) ?? "";
  for (const k of Object.keys(v)) if (!named || v[k] !== named) v[k] = maskJson(v[k], Array.isArray(v) ? key : VALUE_KEY.test(k) || k === "spec" ? named || key : EACH_CASE.test(k) && namesSecret(key) ? key : k, inside || namesSecret(key));
  return v;
}

const splitRow = (line, mark) => line.match(new RegExp(`(?:"(?:[^"]|"")*"|[^${mark}])*(?:${mark === "\t" ? "\\t" : mark}|$)`, "g")) ?? [];

/** A text file without its secrets, line for line. */
function maskText(given, ext) {
  const source = given.includes("PRIVATE KEY") ? given.replace(PRIVATE_KEY, hiddenLike) : given;
  if (/^\.(xaml|xml|config|bpmn|dmn|html)$/.test(ext)) return maskXml(source, ext === ".xaml");
  if (!MAY_HOLD.test(source)) return source;
  if (ext === ".csv") {
    const lines = source.split("\n"), mark = [";", "\t", ","].find((c) => lines[0].includes(c)) ?? ",";
    const bare = (c) => c.replace(/[;,\t\r]$/, "").replace(/^"|"$/g, ""), rows = lines.map((l) => splitRow(l, mark));
    return maskRows(rows.map((cells) => cells.map(bare))).map((cells, i) => rows[i].map((cell, k) => cell.replace(bare(cell), () => cells[k])).join("")).join("\n");
  }
  if (/^\.(md|txt)$/.test(ext)) {
    let heads = null;
    return source.split("\n").map((line) => {
      if (!line.trim().startsWith("|")) { heads = null; return maskProse(line); }
      const cells = line.split(/(?<!\\)\|/), bare = cells.map((c) => c.trim().replace(/^[`*]+|[`*]+$/g, ""));  // the first is what stands before the first bar
      const goes = secretCells(heads?.slice(1) ?? [], bare.slice(1), isWrittenSecret);
      heads ??= bare;
      return cells.map((c, k) => (goes[k - 1] ? ` ${HIDDEN} ` : maskProse(c))).join("|");
    }).join("\n");
  }
  const text = maskCode(/^\.ya?ml$/.test(ext) ? maskYaml(source) : source, ext === ".vb");
  if (!/^\.(ya?ml|toml)$/.test(ext)) return maskWords(text, ext);
  const plain = (all, lead, name, sep, value) => (isSecret(name, value) && (isKey(name) || isWrittenSecret(name, value)) && !NAMES_ONE.test(unquoted(value)) ? `${lead}${name}${sep}${HIDDEN}` : all);
  return maskWords(text.replace(SETTING_LINE, plain).replace(COMMAND_ARGUMENT, plain).replace(NEXT_WORD, plain), ext);
}
// The value ends at the line's end or at a comment, which a space precedes: a `#` inside it is its own. `${X}`, `$(X)` and `$vars.x` only name one.
const SETTING_LINE = new RegExp(`^([^\\S\\n]*(?:-[^\\S\\n]+)?["']?)([${LETTER}][${LETTER}. -]{0,120}?)(["']?[^\\S\\n]{0,40}(?:=[^\\S\\n]*(?!["'<])|:[^\\S\\n]*(?!["'|>&*!{[<#])))(\\S(?:[^\\n]*?\\S)?)(?=[^\\S\\n]+#|[^\\S\\n]*$)`, "gmu");
// `--password=…`, `--token …`, `-e DB_PASSWORD=…` in a command.
const COMMAND_ARGUMENT = new RegExp(`((?:^|[\\s"'])(?:--?|-D)?)([${LETTER}][${LETTER}.-]{0,80})(=)(?!["'(<])([^\\s"']+)`, "gu");
const NEXT_WORD = new RegExp(`((?:^|[\\s"'])--)([${LETTER}][${LETTER}.-]{0,80})([^\\S\\n]{1,9})(?![(<|&;\\\\-])("[^"\\n]*"|'[^'\\n]*'|[^\\s"',;]+)`, "gu");

const YAML_KEY = /^( *(?:- +)*)("[^"]*"|'[^']*'|[^\s"'#{}[\],&*!|>%@`][^"'{}[\]]{0,160}?) {0,40}:(?=\s|$)(.*)$/u;
const YAML_MARKS = /^\s*(?:[&!]\S*\s+)*(?:[&!]\S*$)?/;  // an anchor or a tag before the value
const NAMING_KEY = /^(?:name|key|id|displayName|label|title)$/i;
const EACH_CASE = /^(?:prod\w*|dev\w*|test\w*|uat|qa|stag\w*|live|local|default|primary|secondary|current|previous|old|new|main|admin|user)$/i;  // below a secret's key: its value in each case
/** A whole value that only names a secret kept elsewhere: `${X}`, `$(X)`, `${{ x.y || x.z }}`, `$vars.x`, `{{x}}`, an alias. A default beside the name (`${X:-…}`) is one. */
const NAMES_ONE = /^(?:\$\{[\w. ]+\}|\$\([\w. -]+\)|\$\{\{[\w. |-]+\}\}|\{\{[\w. -]+\}\}|\$(?:vars|env|secrets|inputs?|steps)(?:\.[\w-]+)+|\*[\w-]+)$/;
const FLOW_LINES = 200;  // an inline collection is followed over at most this many lines
const isKey = (name) => name.trim().split(/\s+/).length <= 5;  // more words are a sentence
const unquoted = (name) => name.trim().replace(/^(["'])(.*)\1$/, "$2");
/** Where the quote that opens TEXT closes, or -1. */
const quoteEnd = (text, quote) => { for (let i = 1; i < text.length; i++) if (quote === '"' && text[i] === "\\") i++; else if (text[i] === quote) { if (quote === "'" && text[i + 1] === "'") i++; else return i; } return -1; };

/** The inline collection (`{…}`, `[…]`) TEXT opens with: {end: where it closes, or -1, masked: it, each innermost collection that names a secret hidden whole}. */
function maskFlow(text) {
  const open = [], gone = [];
  let piece = "", quote = "", end = -1;
  const settle = () => { if (open.length && isSecret(piece.trim(), "set")) open.at(-1).secret = true; piece = ""; };
  const close = (at) => { settle(); const { from, secret } = open.pop(); if (secret) gone.push([from + 1, at]); };
  for (let i = 0; i < text.length && end < 0; i++) {
    const c = text[i];
    if (quote) {
      if (quote === '"' && c === "\\") piece += text[++i] ?? "";
      else if (c === quote && quote === "'" && text[i + 1] === "'") i++;
      else if (c === quote) quote = "";
      else piece += c;
    } else if ((c === '"' || c === "'") && /^\s*(?:[&!]\S*\s+)*$/.test(piece)) quote = c;
    else if (c === "#" && /\s/.test(text[i - 1] ?? "")) { while (i + 1 < text.length && text[i + 1] !== "\n") i++; }
    else if (c === "{" || c === "[") { settle(); open.push({ from: i }); }
    else if (c === "}" || c === "]") { close(i); if (!open.length) end = i + 1; }
    else if (c === "," || c === ":") settle();
    else piece += c;
  }
  while (open.length) close(text.length);
  let masked = "", at = 0;
  for (const [from, to] of gone.sort((x, y) => x[0] - y[0] || y[1] - x[1])) if (from >= at) { masked += text.slice(at, from) + hiddenLike(text.slice(from, to)); at = to; }
  return { end, masked: masked + text.slice(at) };
}

/** YAML without its secrets, line for line, rather too much hidden than too little. What stands below a secret's key belongs to it: a block, a
 *  text over several lines, a list, its value for each environment. The `value` of an entry is judged by the entry's name, wherever that stands. */
function maskYaml(source) {
  const raw = source.split("\n"), lines = raw.map((l) => (l.endsWith("\r") ? l.slice(0, -1) : l)), held = new Set();  // the entries named after a secret
  const walk = () => {
    const out = [...lines], hide = (i, lead) => { if (lines[i].trim()) out[i] = lead + HIDDEN; };
    let open = [{ column: -1, line: -1 }];  // what a line stands under: {column, line, item, secret, text: its value is a text, quote: still open, names: the entry it names, said}
    let flagged = -1;
    const hear = (key, said) => { if (key.said.length > 200) return; key.said = `${key.said} ${said.slice(0, 200)}`.trim(); if (isSecret(key.said, "set")) held.add(key.names); };
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i], last = open.at(-1);
      if (last.quote) {
        const closes = quoteEnd(last.quote + line, last.quote);
        if (last.secret) hide(i, line.match(/^ */)[0]); else hear(last, closes < 0 ? line : line.slice(0, closes - 1));
        if (closes >= 0) last.quote = "";
        continue;
      }
      if (!line.trim()) continue;
      const marker = line.match(/^(?:---|\.\.\.)(?:\s+|$)/);
      if (marker) { open = [{ column: -1, line: i }]; if (/^(?:#|$)/.test(line.slice(marker[0].length))) continue; }
      const [indent, dash] = marker ? [marker[0]] : line.match(/^ *(- +|-$)?/), depth = indent.length - (dash?.length ?? 0);
      while (open.length > 1 && !(depth > open.at(-1).column || (dash && depth === open.at(-1).column && !open.at(-1).text && !open.at(-1).item))) open.pop();
      const under = open.at(-1);
      if (under.text) { if (under.secret) hide(i, indent); else hear(under, line); continue; }
      const found = line.match(YAML_KEY), own = found && isKey(found[2]) ? found : null, lead = own ? own[1] : indent, after = own ? own[3] : line.slice(indent.length), marks = after.match(YAML_MARKS)[0], value = after.slice(marks.length);
      const name = own ? unquoted(own[2]) : "", start = line.slice(0, line.length - value.length), bare = /^(?:#|$)/.test(value);
      if (own && dash) open.push({ column: depth, line: i, item: true, secret: under.secret, whole: under.whole });  // the entries of one item belong together
      const entry = open.at(-1), id = `${entry.line}${entry.item ? "-" : ""}`;
      const secret = own ? isSecret(name, "set") || (VALUE_KEY.test(name) && held.has(id)) || Boolean(entry.secret && (VALUE_KEY.test(name) || EACH_CASE.test(name) || (entry.whole && isWrittenSecret("password", unquoted(value.replace(/\s#.*$/, "")))))) : Boolean((under.secret || flagged === depth) && !bare);
      flagged = dash && !own && /^["']?--?[\w.-]+["']?\s*$/.test(value) && isSecret(unquoted(value), "set") ? depth : -1;  // `- --password`: the next item is its value
      const key = { column: own ? lead.length : depth, line: i, whole: /(?:pass?wor[dt]|pass|pwd|token|secret|key)s?$/i.test(name), secret, text: false, quote: "", names: id, said: "" };
      if (own || dash) open.push(key);
      if (bare) continue;
      if (value[0] === "{" || value[0] === "[") {  // it can go on over the lines below
        let flow = maskFlow(value), more = 0;
        if (flow.end < 0) { const text = [value, ...lines.slice(i + 1, i + FLOW_LINES)].join("\n"); flow = maskFlow(text); more = flow.end < 0 ? 0 : breaks(text.slice(0, flow.end)); }
        if (secret) { out[i] = start + HIDDEN; for (let k = 1; k <= more; k++) hide(i + k, lines[i + k].match(/^ */)[0]); if (flow.end < 0) key.text = true; } else flow.masked.split("\n").slice(0, more + 1).forEach((l, k) => { out[i + k] = k ? l : start + l; });
        i += more;
        continue;
      }
      const quote = /^["']/.test(value) ? value[0] : "", closes = quote ? quoteEnd(value, quote) : -1, block = /^[|>][-+\d]*\s*(?:#.*)?$/.test(value);
      if (own && NAMING_KEY.test(name) && !secret) { key.text = true; key.quote = closes < 0 ? quote : ""; if (!block) hear(key, quote ? value.slice(1, closes < 0 ? undefined : closes) : value.replace(/\s#.*$/, "")); continue; }
      if (!secret) continue;
      const plain = unquoted(closes < 0 ? value.replace(/\s#.*$/, "") : value.slice(0, closes + 1));
      if (own && (NAMES_ONE.test(plain) || !isSecret("password", plain) || (/tokens?$/i.test(name) && /^\d+$/.test(plain)))) continue;
      if (own || dash) key.text = true; else under.text = true;
      if (block) { if (!own) hide(i, start); continue; }
      if (quote && closes < 0) (own || dash ? key : under).quote = quote;
      const note = (quote ? (closes < 0 ? "" : value.slice(closes + 1)) : value).match(/\s#.*$/)?.[0] ?? "";
      out[i] = `${start}${closes < 0 ? HIDDEN : `${quote}${HIDDEN}${quote}`}${note}`;
    }
    return out;
  };
  walk();  // finds the entries whose name stands after their value
  return walk().map((l, i) => (raw[i].endsWith("\r") ? `${l}\r` : l)).join("\n");
}

/** A source file's text without its secrets. */
const readMasked = (file) => maskText(readSource(file), path.extname(file).toLowerCase());

const QUERY_KEYS = "sig|token|key|code|access_token|refresh_token|id_token|api[-_]?key|subscription-key|client_secret|client_assertion|secret|password|pwd";
const QUERY = new RegExp(`((?:[?&](?:amp;)?(?:${QUERY_KEYS})|\\b(?:client_secret|client_assertion|refresh_token|access_token))=)(?![[{(<=])[^&\\s"'<>]+`, "gi");
/** A printed line without the secrets its text spells out: an address that is itself a secret or names its user's password, a key in
 *  a query or a form, a connection string's password. */
export const masked = (text) => (text.includes("PRIVATE KEY") ? text.replace(PRIVATE_KEY, hiddenLike) : text)
  .replace(/(https?:\/\/)([^\s"'<>/?]*)((?:[/?][^\s"'<>]*)?)/gi, (all, scheme, host, rest) => (/^(?:[^@]*@)?hooks\.|webhook|logic\.azure|powerplatform/i.test(host) || /webhook/i.test(rest)) && !/^(?:docs|learn|support|developer)\./i.test(host) && rest.length > 1 ? `${scheme}${host}/${HIDDEN}` : all)
  .replace(/(\b[a-z][a-z\d+.-]*:\/\/[^\s:/?#@"'<>]*:)(?![[{(<])[^\s/?#@"'<>]+(?=@)/gi, `$1${HIDDEN}`)
  .replace(QUERY, `$1${HIDDEN}`)
  .replace(/((?:^|["'\s=])(?:password|pwd|secret|token|api_?key)=)(?![[{(<="'])[^&\s"'<>]+(?=&)/gi, `$1${HIDDEN}`)
  .replace(/(?<=[;"'=|:]\s*)((?:password|pwd|accountkey|sharedaccesskey)\s*=\s*)(?![\s"[{(<=$]|&quot;)(?:'[^'"]*'|[^;"'\s]+)/gi, `$1${HIDDEN}`)
  .replace(/\b(Bearer |Basic )[\w.~+/=-]{16,}/g, `$1${HIDDEN}`);

// --- Texts --------------------------------------------------------------------------

const TWO_WORDS = /\p{L}{2,}(?=[^\p{L}\n]*\s)[^\p{L}\n]+\p{L}{2,}/u;
const TEXT_PROPERTY = /^(value|default|.*(message|text|subject|body|title|caption|content|prompt))$/i;
/** The literals of a piece of code. */
const strings = (code, vb) => [...code.matchAll(vb ? VB_TOKEN : CODE_TOKEN)].map((m) => literal(m[0])?.body).filter(Boolean);
const isExpression = (value) => /^\s*\[[^]*\]\s*$/.test(value);
/** What a property says: an expression its literals, a plain value itself when it is a text and no name, path or choice. */
const saidBy = (name, value, expression, vb) => (expression ? strings(value, vb) : !/^\s*<|^\{x:/.test(value) && (TEXT_PROPERTY.test(name) || TWO_WORDS.test(value)) ? [value] : []);

const NO_TEXT_BEFORE = /(?:\b(?:import|from|require|include|using)\s*\(?|\b(?:className|class|id|key|href|src|type|variant|style|role|htmlFor|rel|xmlns(?::\w+)?)=\{?)\s*$/;
/** The texts of a source file by their line: quoted ones of every form, the text between tags, a text file's own lines. */
function fileTexts(source, ext) {
  const found = new Map(), at = [0];
  for (let i = source.indexOf("\n"); i >= 0; i = source.indexOf("\n", i + 1)) at.push(i + 1);
  const lineOf = (offset) => { let low = 0, high = at.length; while (high - low > 1) { const mid = (low + high) >> 1; if (at[mid] <= offset) low = mid; else high = mid; } return low + 1; };
  const say = (offset, text) => text.split("\n").forEach((t, i) => { if (t.trim()) { const line = lineOf(offset) + i; if (!found.has(line)) found.set(line, []); found.get(line).push(t); } });
  if (ext === ".txt") { say(0, source); return found; }
  if (/^\.ya?ml$/.test(ext)) source.split("\n").forEach((line, i) => { const value = line.replace(/^\s*(?:-\s+)?(?:[\w."'-]+:(?:\s|$))?/, ""); if (TWO_WORDS.test(value) && !/^#/.test(value)) say(at[i], value); });
  let code = source;
  if (/^\.(tsx|jsx|js|html|xml|config|bpmn|dmn)$/.test(ext)) {
    code = source.replace(/(?<!=)[>}]([^<>{}]*\p{L}[^<>{}]*)(?=<|\{)/gu, (all, text, offset) => {
      if (/[;=]|&&|\|\||\b(?:return|const|let|function|import|export|extends|else)\b|^\s*[(),.:\]]/.test(text.replace(/&\w+;/g, ""))) return all;
      say(offset + 1, decode(text));
      return all[0] + text.replace(/[^\n]/g, " ");
    });
  }
  for (const m of code.matchAll(tokensOf(ext))) {
    const text = !m[1] && literal(m[0]);
    if (text && !/^[./@]/.test(text.body) && !NO_TEXT_BEFORE.test(code.slice(Math.max(0, m.index - 40), m.index))) say(m.index + text.quote.length, text.body);
  }
  return found;
}

// --- XAML ---------------------------------------------------------------------------

const DROP_ELEMENTS = /^(sap|sap2010):(?!Annotation\.AnnotationText$)|^(mva:)?VisualBasic\.Settings$|^TextExpression\.|\.SearchableFields$|\.EntityMetadata$|\.EnumValues$|^x:Null$|^AssemblyReference$|BackupSlot$/;
const DROP_ATTRS = /^xmlns|^(sap|sap2010|mc|xml):|^(ImageBase64|InformativeScreenshot|IconBase64|ScopeGuid|ScopeIdentifier|CVScreenId|ActivityTypeId|UiPathActivityTypeId|HealingAgentBehavior|x:Class|DisplayName|x:TypeArguments|x:Name|x:Key)$/;
// On a UI target these identify the recording; on any other activity the same name is a setting (a queue item's Reference).
const DROP_ON_TARGET = /^(ContentHash|Guid|Id|Reference|DesignTimeRectangle|DesignTimeScaleFactor|Version|FuzzySelectorArgument|BrowserURL|TextMethod)$/;
const TARGET = /^(ui:Target|uix:Target\w*|uix:N\w+)$/;
const VERIFIES = /^Verify\w*Options$/;
// Values every activity of the kind carries from the designer: they set nothing the reader needs.
const DEFAULT_VALUES = new Set(["UnSafe=False", "ActivateBefore=True", "KeyModifiers=None", "MouseButton=Left", "ClickType=Single", "SearchSteps=Selector",
  "Area=0, 0, 0, 0", "CreatedAfterSolutionSupport=False", "ConnectionMode=Undefined", "UseISConnection=False", "CacheStrategy=None", "IsFinal=False"]);
/** Whether a property is left out of a reading on purpose. Any other is printed, or `untold` finds it. A fuzzy selector stays where the target is
 *  found by it and by no exact one. */
const isLetGo = (node, name, value) => value === "{x:Null}" || DROP_ATTRS.test(name) || DEFAULT_VALUES.has(`${local(name)}=${value}`)
  || (name === "FuzzySelectorArgument" && /^FuzzySelector\b/.test(attr(node, "SearchSteps") ?? "") ? false : TARGET.test(node.name) && DROP_ON_TARGET.test(name))
  || (VERIFIES.test(local(node.name)) && name === "Version");
const PLAIN_NAMES = new Set(["Then", "Else", "Try", "Catch", "Finally", "Body", "Do", "Sequence", "Target appears", "Target does not appear"]);
const TRANSPARENT = /^(ActivityAction|ActivityFunc|ActivityDelegate|Array|Collection|List|Dictionary|ObservableCollection|FlowStep)$/;
// A property whose name says when its content runs: kept even when only transparent elements stand in it.
const BRANCH = /^(True|False|Default|Condition)$/;
const CONTAINER = /^(Sequence|Flowchart|StateMachine|TryCatch|Parallel)$/;
const CHECK =/Verify|Assert/;
const COMMON = /^(System|mscorlib|Microsoft|UiAutomation|UIAutomationNext|Presentation\w*|WindowsBase)(\.|$)/i;
const NO_TEXT = /Selector|Annotation|^(Configuration|WorkflowFileName|Language|Target)$/;  // properties whose words are no text of the process
// What the check for values no line holds passes over: a connector's field without a value, the objects a scope or an engine hands its content, a
// list of a flowchart's nodes, how much room a list keeps, a type (printed in its short form), an empty sequence.
const UNTOLD = /^(OperationEntityField|DelegateInArgument|DelegateOutArgument|RequiredArgumentAttribute|Sequence)$/, UNTOLD_PROPERTY = /^(Capacity|Type)$/;
const NO_LINE = /^(Version|ShouldSerialize\w*)$/;

const MAX_VALUE = 3000;  // characters of one property: a longer one is embedded data, and `show` prints it
const flat = (s, most = MAX_VALUE) => {
  const text = s.replace(/\r/g, "").replace(/\n\s*/g, " ⏎ ");
  return text.length > most ? `${text.slice(0, most)}… (${text.length - most} more characters)` : text;
};
const one = (s, most) => flat(s.trim(), most);
/** A text that is a value as it stands: between quotes, with the spaces at its ends, so that none reads as an expression or as nothing. */
const inQuotes = (s) => `"${flat(s)}"`;
const PLAIN_TYPE = /^\w+:(?:String|Object)$/;  // the type of most values: said only where it tells a kind of loop or of case
const shortType = (t) => (t ?? "").replace(/[a-z0-9]+:/gi, "");


/** A switch case's key: an attribute, or an element inside the case. */
const keyOf = (node) => attr(node, "x:Key") ?? node.children.find((c) => c.name === "x:Key")?.text.trim();
const noteOf = (node) => attr(node, "sap2010:Annotation.AnnotationText") ?? node.children.filter((c) => ANNOTATION.test(c.name)).map(deepText).join("\n");

function connector(value) {
  try {
    const c = JSON.parse(exactNumbers(zlib.gunzipSync(Buffer.from(value, "base64"), { maxOutputLength: MAX_UNPACKED }).toString("utf8"))), own = c.InstanceParameters ?? {};
    const picks = Object.entries(c.CachedLookupValues ?? {}).flatMap(([field, found]) => (found ?? []).map((v) => `${field}=${v.Id}${v.DisplayName && v.DisplayName !== v.Id ? ` "${v.DisplayName}"` : ""}`));
    const said = { connector: own.ConnectorKey, object: c.ObjectName ?? own.ObjectName, operation: c.Operation ?? own.Operation, call: [c.HttpMethod ?? own.HttpMethod, c.Path].filter(Boolean).join(" "), page: c.MaxPageSize, filter: c.FilterExpression };
    return `{${[...Object.entries(said).filter(([, v]) => v).map(([k, v]) => `${k}=${v}`), ...picks.filter((p) => !/^ObjectName=/.test(p))].join(" ")}}`;
  } catch { return "(compressed, not readable)"; }
}

/** Whether a part of a call only says which file is called. */
const NAMES_FILE = (part) => /^(note=|WorkflowFileName=[^[("]*\.(xaml|cs)$)/i.test(part);
const VARIABLE = /^(?!(?:True|False|Nothing|null)$)[\p{L}_][\p{L}\p{M}\p{N}_]*$/iu;
const UNSET = "(not set)";

/** The reading of one workflow: [{text, line, end, depth, must, texts}]. `must`: the genome has to account for it. `line` to `end`:
 *  its element in the file. `texts`: what it writes, shows or compares. ENTRY: a caller outside the project can start it, so its
 *  arguments are its contract. */
export function readXaml(source, entry = true) {
  source = maskXml(source, true);
  const vb = !/CSharpValue|CSharpReference|Language="CSharp"/.test(source);
  const out = [];
  const add = (depth, text, node, must = true, said = []) => out.push({ depth, text, line: node.line, end: node.end, must, texts: said, node });
  const activity = parseWhole(source).children.find((c) => local(c.name) === "Activity");
  if (!activity) return [{ depth: 0, text: "(not a workflow: its first element is no Activity. Open the file)", line: 1, end: breaks(source) + 1, must: true, texts: [] }];

  const labels = new Map();  // what a reference points to, by its id
  const labelOf = (node) => attr(node, "DisplayName") ?? (local(node.name) === "FlowStep" ? node.children.filter((c) => !/\./.test(c.name) && c.name !== "x:Key" && !DROP_ELEMENTS.test(c.name)).map(labelOf)[0] : null)
    ?? `${local(node.name)}${attr(node, "Condition") ? ` ${one(attr(node, "Condition"), 80)}` : ""}`;
  const collectLabels = (node) => { const id = attr(node, "x:Name"); if (id) labels.set(id, one(labelOf(node))); node.children.forEach(collectLabels); };
  collectLabels(activity);
  const ref = (id) => `#${id.trim()}${labels.has(id.trim()) ? ` "${labels.get(id.trim())}"` : ""}`;

  const contentOf = (node) => node.children.filter((c) => !DROP_ELEMENTS.test(c.name) && !ANNOTATION.test(c.name) && c.name !== "x:Key");
  const isText = (node) => /^(\w+:)?(String|Object)$/.test(attr(node, "x:TypeArguments") ?? (local(node.name) === "String" ? "String" : ""));
  /** What an expression element says: its code can stand in an element of its own, beside where its result goes. */
  const codeOf = (node) => attr(node, "ExpressionText") ?? attr(node, "Value") ?? node.text + node.children.filter((c) => !c.name.includes(".")).map((c) => c.text).join("");
  /** The value of an argument, expression or text element: an expression as it is, a text between quotes, "" when it is not set, or null
   *  when it holds activities. */
  const valueOf = (node) => {
    const type = local(node.name), kids = contentOf(node);
    if (type === "Literal" && (isText(node) || attr(node, "Value") === "")) return inQuotes(codeOf(node));
    if (EXPRESSION.test(type)) return one(codeOf(node));
    if (!kids.length) {
      if (!node.text.trim() && attr(node, "xml:space") !== "preserve") return "";
      return isText(node) && !isExpression(node.text) ? inQuotes(attr(node, "xml:space") === "preserve" ? node.text : node.text.trim()) : one(node.text);
    }
    if (kids.length === 1 && (EXPRESSION.test(local(kids[0].name)) || ARGUMENT.test(local(kids[0].name)) || (kids[0].name === "x:String" && ARGUMENT.test(type)))) return valueOf(kids[0]);
    if (kids.length === 1 && local(kids[0].name) === "Reference") return ref(kids[0].text);
    if (kids.every((c) => !c.children.length && c.attrs.every(([n]) => n === "xml:space") && c.text.trim())) return kids.map((c) => one(c.text)).join(" | ");
    return null;
  };
  /** A property written on the element itself. */
  const written = (value) => ((value === "" || value !== value.trim()) && !isExpression(value) ? inQuotes(value) : one(value));
  /** The variable an argument is bound to, when it is bound to nothing else. */
  const variableOf = (node) => {
    const [kid] = contentOf(node), code = kid && EXPRESSION.test(local(kid.name)) && local(kid.name) !== "Literal" ? codeOf(kid).trim() : isExpression(node.text) ? node.text.trim().slice(1, -1).trim() : null;
    return code !== null && VARIABLE.test(code) ? code : null;
  };
  /** Arguments as `name <- what goes in; name -> where it comes out`, one bound to a variable of its own name by the name alone. */
  const bound = (args, ofWorkflow) => args.map((c) => {
    const name = attr(c, "x:Key"), value = valueOf(c) || UNSET;
    if (name === undefined) return value;
    return ofWorkflow && variableOf(c) === name ? name : `${name} ${{ InArgument: "<-", OutArgument: "->", InOutArgument: "<->" }[local(c.name)]} ${value}`;
  }).join("; ");
  /** The texts of a value element: an expression's literals, a plain value itself. */
  const saysIn = (name, node) => {
    const type = local(node.name);
    if (ANNOTATION.test(node.name) || type === "Reference" || node.name === "x:Key") return [];
    if (EXPRESSION.test(type)) return saidBy(name, codeOf(node), type !== "Literal", vb);
    const kids = node.children.filter((c) => !DROP_ELEMENTS.test(c.name));
    return kids.length ? kids.flatMap((c) => saysIn(name, c)) : saidBy(name, node.text, isExpression(node.text), vb);
  };
  const packages = new Map(activity.attrs.map(([n, v]) => [n.slice(6), v.match(/;assembly=(?:UiPath\.)?([\w.]+?)(?:\.Activities)?$/)?.[1]]).filter(([, name]) => name && !COMMON.test(name)));
  const from = (node) => { const name = node.name.includes(":") && packages.get(node.name.split(":")[0]); return name ? ` [${name}]` : ""; };

  const settings = (node) => {
    const parts = [], blocks = [], said = [], ownVb = /^CSharp$/.test(attr(node, "Language") ?? "") ? false : vb;
    let handsOver = true;  // every argument is a variable's or not set
    for (const [name, value] of node.attrs) {
      const target = value.match(/^\{x:Reference (\w+)\}$/)?.[1];
      if (target) { parts.push(`${local(name)}=${ref(target)}`); continue; }
      if (!NO_TEXT.test(name) && !DROP_ATTRS.test(name)) said.push(...saidBy(local(name), value, name === "Code" || isExpression(value), ownVb));
      if (name === "sap2010:Annotation.AnnotationText") parts.push(`note="${one(value)}"`);
      else if (name === "sap2010:WorkflowViewState.IdRef" && CHECK.test(node.name)) parts.push(`IdRef=${value}`);
      else if (name === "HealingAgentBehavior" && value === "Disabled") parts.push("HealingAgentBehavior=Disabled");
      else if (isLetGo(node, name, value)) continue;
      else if (name === "Configuration" && value.startsWith("H4sI")) parts.push(`Configuration=${connector(value)}`);
      else parts.push(`${local(name)}=${written(value)}`);
    }
    if (noteOf(node) && !attr(node, "sap2010:Annotation.AnnotationText")) parts.push(`note="${one(noteOf(node))}"`);
    const given = node.children.filter((c) => ARGUMENT.test(local(c.name)));
    if (given.length && !/^List$/.test(local(node.name))) { parts.push(`arguments(${bound(given)})`); said.push(...given.flatMap((c) => saysIn(attr(c, "x:Key") ?? "", c))); }
    for (const child of node.children) {
      const empty = child.name === "x:Null" && keyOf(child) !== undefined;  // a case that does nothing
      if ((DROP_ELEMENTS.test(child.name) && !empty) || ANNOTATION.test(child.name) || child.name === "x:Key" || given.includes(child)) continue;
      const owner = local(child.name).split(".");
      if (owner.length < 2) { blocks.push([null, child]); continue; }
      const prop = owner.slice(1).join(".");
      if (prop === "Variables") { blocks.push([prop, child]); continue; }
      if (prop === "To" && local(node.name) === "Transition") {
        const to = child.children.find((c) => /^(State|Reference)$/.test(local(c.name)));
        if (to) parts.unshift(`To=${local(to.name) === "Reference" ? ref(to.text) : attr(to, "x:Name") ? ref(attr(to, "x:Name")) : `"${one(labelOf(to))}"`}`);
        if (to && local(to.name) === "State") blocks.push([prop, child]);
        continue;
      }
      const holder = child.children.length === 1 && local(child.children[0].name) === "Dictionary" ? child.children[0] : child;  // older files wrap the arguments
      const args = holder.children.filter((c) => ARGUMENT.test(local(c.name)));
      if (args.length && args.length === holder.children.length && args.some((c) => attr(c, "x:Key")) && args.every((c) => valueOf(c) !== null)) {
        parts.push(`${prop}(${bound(args, /InvokeWorkflowFile$/.test(node.name))})`);
        handsOver &&= args.every((c) => variableOf(c) !== null || valueOf(c) === "");
        said.push(...args.flatMap((c) => saysIn(attr(c, "x:Key") ?? "", c)));
        continue;
      }
      const target = child.children.length === 1 && /^Target(Anchorable|App)$/.test(local(child.children[0].name)) && settings(child.children[0]);
      if (target && !target.blocks.length) { parts.push(`${prop === "Target" ? "on" : prop} {${target.parts.map((p) => p.replace(/^(Full|Scope)SelectorArgument=/, (_, k) => (k === "Full" ? "" : "in "))).join(" ")}}`); continue; }
      const verifies = child.children.length === 1 && VERIFIES.test(local(child.children[0].name)) && settings(child.children[0]);
      if (verifies && !verifies.blocks.length) { parts.push(`${prop}={${verifies.parts.join(" ")}}`); said.push(...verifies.said); continue; }
      const value = valueOf(child);
      if (value === null) blocks.push([prop, child]);
      else if (value !== "") { parts.push(`${prop}=${value}`); if (!NO_TEXT.test(prop)) said.push(...saysIn(prop, child)); }
    }
    return { parts, blocks, said, handsOver };
  };

  const walk = (node, depth) => {
    const type = local(node.name);
    if (DROP_ELEMENTS.test(node.name)) return;
    if (type === "OperationEntityField" && !node.children.length) return;
    if (type === "CommentOut") {
      const names = [];
      const collect = (n) => { const d = attr(n, "DisplayName"); if (d) names.push(d); n.children.forEach(collect); };
      node.children.forEach(collect);
      return add(depth, `disabled: ${names.join("; ") || "(no names)"}`, node, false);
    }
    const { parts, blocks, said, handsOver } = settings(node);
    if (NO_LINE.test(type) && !blocks.length) return;
    if (node.name === "x:Reference") return;
    if (!node.attrs.some(([n]) => n !== "x:Key" && n !== "xml:space") && !node.children.some((c) => c.name !== "x:Key") && node.text.trim()) return add(depth, one(node.text), node, true, saysIn("", node));
    const name = attr(node, "DisplayName"), id = attr(node, "x:Name"), types = attr(node, "x:TypeArguments");
    if (/^Delegate(In|Out)Argument$/.test(type)) return /^(WSSessionData|Image)$/.test(attr(node, "Name")) ? undefined : add(depth, `each: ${attr(node, "Name")}`, node, false);
    if (type === "List" && node.children.every((c) => ARGUMENT.test(local(c.name)))) {
      if (node.children.length) add(depth, `values: ${bound(node.children)}`, node, true, node.children.flatMap((c) => saysIn("value", c)));
      return;
    }
    if (type === "Sequence" && (!name || PLAIN_NAMES.has(name)) && !parts.length && !id) {
      return blocks.forEach(([prop, child]) => block(prop, child, depth - 1));
    }
    if ((TRANSPARENT.test(type) && !parts.filter((p) => !p.startsWith("Capacity=")).length)) {
      if (type === "FlowStep" && id) add(depth, `#${id}:`, node, false);
      return blocks.forEach(([prop, child]) => (prop ? child.children.forEach((c) => walk(c, depth)) : block(null, child, depth - 1)));
    }
    if (type === "AssignOperation" || type === "Assign") {
      const get = (prop) => { const i = parts.findIndex((p) => p.startsWith(`${prop}=`)); return i < 0 ? null : parts.splice(i, 1)[0].slice(prop.length + 1); };
      const to = get("To"), value = get("Value");
      add(depth, [to === null ? type : `${to} := ${value ?? UNSET}`, name && name !== "Assign" ? `‹${name}›` : "", ...parts].filter(Boolean).join(" "), node, true, said);
      if (to !== null && value !== null) return;
    } else {
      const text = [type === name ? `${type}${from(node)}` : name ? `${type}${from(node)} "${name}"` : `${type}${from(node)}`, id ? `#${id}` : "", types && (/Catch|ForEach|Argument|Switch|Variable/.test(type) || !PLAIN_TYPE.test(types)) ? `<${shortType(types)}>` : "", ...parts].filter(Boolean).join(" ");
      add(depth, text, node, !(CONTAINER.test(type) && !parts.some((p) => !p.startsWith("note="))) && !(type === "InvokeWorkflowFile" && handsOver && parts.every((p) => NAMES_FILE(p) || p.startsWith("Arguments("))), said);
    }
    blocks.forEach(([prop, child]) => block(prop, child, depth));
  };

  const block = (prop, child, depth) => {
      if (prop === "Variables") {
        for (const v of child.children) {
          const { parts: set, blocks: more, said } = settings(v);
          const start = set.filter((p) => !p.startsWith("Name=") && !p.startsWith("Modifiers="));
          add(depth + 1, `var ${attr(v, "Name")}: ${shortType(attr(v, "x:TypeArguments"))}${start.length ? ` ${start.join(" ")}` : ""}`, v, start.length > 0 || more.length > 0, said);
        }
      } else if (prop) {
        const plain = /^(Body|Activities|Try|Entry|Action|ActivityBody|AssignOperations)$/.test(prop) || (!BRANCH.test(prop) && child.children.every((c) => TRANSPARENT.test(local(c.name))));
        const before = out.length;
        if (!plain) add(depth + 1, `${prop}:`, child, false);
        child.children.forEach((c) => walk(c, depth + (plain ? 1 : 2)));
        if (!plain && out.length === before + 1) out.pop();
      } else {
        const key = keyOf(child), kind = local(child.name);
        if (key === undefined) return walk(child, depth + 1);
        const says = kind === "Null" ? " (nothing)" : kind === "Reference" ? ` → ${ref(child.text)}` : "";
        add(depth + 1, `case ${one(key)}:${says}`, child, true, saidBy("value", key, false, vb));
        if (!says) walk(child, depth + 2);
      }
  };

  for (const child of activity.children) {
    if (child.name === "x:Members") {
      for (const p of child.children) {
        const name = attr(p, "Name"), note = noteOf(p);
        const [, given, from] = activity.attrs.find(([n]) => n.endsWith(`.${name}`)) ?? [], start = given !== undefined && given !== "{x:Null}" ? given : null;
        const required = all(p, "RequiredArgumentAttribute").length ? " (required)" : "";
        add(0, `argument ${name}: ${shortType(attr(p, "Type"))}${required}${start !== null ? ` = ${written(start)}` : ""}${note ? ` note="${one(note)}"` : ""}`, p, entry || start !== null, start ? saidBy("default", start, isExpression(start), vb) : []);
        if (start !== null) out[out.length - 1].also = breaks(source.slice(0, from)) + 1;  // the default is written in the file's first element
      }
    } else if (/^this:|\./.test(child.name) && !DROP_ELEMENTS.test(child.name) && !ANNOTATION.test(child.name)) {
      const value = valueOf(child) ?? (child.children.length === 1 ? valueOf(child.children[0]) : null);
      if (value) add(0, `argument default ${local(child.name).split(".").pop()} = ${value}`, child, true, saysIn("default", child));
    } else walk(child, 0);
  }

  // The lines above are written form by form. A value in a form none of them knows would be lost without a word: whatever the file holds
  // that its line does not show, and nothing lets go, is told on the line of the activity it belongs to.
  const shown = new Map();
  for (const l of out) shown.set(l.node, [...(shown.get(l.node) ?? []), l]);
  const complete = (node, lines, path) => {
    const type = local(node.name);
    if ((DROP_ELEMENTS.test(node.name) && node.name !== "x:Null") || type === "CommentOut" || (UNTOLD.test(type) && !node.children.length)) return;
    if (type === "Reference" && /^(Flowchart|StateMachine)$/.test(lines[0]?.node.name)) return;
    const own = shown.get(node), near = own ?? lines, at = own ? [] : ARGUMENT.test(type) || EXPRESSION.test(type) || TRANSPARENT.test(type) ? path : [...path, type.split(".").pop()];
    const tell = (name, value, words) => {
      const text = one(value).slice(0, 200).replace(/^\[([\p{L}\p{N}_]+)\]$/u, "$1");
      if (!near.length || near.some((l) => l.text.includes(text))) return;
      near[0].text += ` also ${[...at, name].filter(Boolean).join(".")}=${written(value)}`;
      near[0].must = true;
      near[0].texts = [...near[0].texts, ...words];
    };
    for (const [name, value] of node.attrs) {
      const kept = name === "x:Key" || ANNOTATION.test(name) || !isLetGo(node, name, value);
      if (!kept || /^H4sI/.test(value) || UNTOLD_PROPERTY.test(name)) continue;
      const target = value.match(/^\{x:Reference (\w+)\}$/)?.[1];
      tell(local(name), target ?? value, NO_TEXT.test(name) || target ? [] : saidBy(local(name), value, isExpression(value), vb));
    }
    if (node.text.trim()) tell("", node.text, saidBy("", node.text, isExpression(node.text), vb));
    if (!own && !type.includes(".") && !node.children.length && !node.text.trim() && !node.attrs.some(([n]) => !DROP_ATTRS.test(n)) && !ARGUMENT.test(type) && !EXPRESSION.test(type) && !TRANSPARENT.test(type) && node.name !== "x:Null") tell("", type, []);
    node.children.forEach((c) => complete(c, near, at));
  };
  complete(activity, [], []);
  out.forEach((l) => delete l.node);
  return out;
}

// --- The Robotic Enterprise Framework -----------------------------------------------

const TEMPLATE_FILE = new URL("../assets/reframework-template.json", import.meta.url);
const TEMPLATE_PART = /^(main|framework\/.+|gettransactiondata|settransactionstatus|closeallapplications|killallprocesses|initallsettings|initallapplications|retrycurrenttransaction|takescreenshot)\.xaml$/;
const NOTE = / note="([^]*?)"(?= \w+=| \w+\(|$)/g;
const notesIn = (text) => [...text.matchAll(NOTE)].map((m) => m[1]).filter((n) => n.trim());
const bare = (text) => text.replace(/^(\w+) \[[\w.]+\]/, "$1").replace(NOTE, "").replace(/#__ReferenceID\w+ (?=")/g, "").replace(/ ?#__ReferenceID\w+:?/g, "").replace(/\s+/g, " ").trim();

let template;
function templateLines() {
  if (template) return template;
  let shipped;
  try { shipped = JSON.parse(fs.readFileSync(TEMPLATE_FILE, "utf8")); } catch (e) { fail(`${fileURLToPath(TEMPLATE_FILE)} cannot be read (${e.code ?? e.name}): install the skill again`); }
  const { lines, files, notes, annotations, behaviour } = shipped;
  return (template = { behaviour, annotations: new Set(annotations), files: Object.fromEntries(Object.entries(files).map(([name, editions]) => [name, editions.map((e) => e.map((i) => lines[i]))])), notes: new Set(notes) });
}

/** Whether LINES[i] and BASE[j] pair up, by longest common subsequence: [indexes of LINES paired, indexes of BASE paired]. */
function common(lines, base) {
  const w = base.length + 1, t = new Uint16Array((lines.length + 1) * w);
  for (let i = lines.length - 1; i >= 0; i--) for (let j = base.length - 1; j >= 0; j--) t[i * w + j] = lines[i] === base[j] ? t[(i + 1) * w + j + 1] + 1 : Math.max(t[(i + 1) * w + j], t[i * w + j + 1]);
  const a = new Set(), b = new Set();
  for (let i = 0, j = 0; i < lines.length && j < base.length;) {
    if (lines[i] === base[j]) { a.add(i++); b.add(j++); } else if (t[(i + 1) * w + j] >= t[i * w + j + 1]) i++; else j++;
  }
  return [a, b];
}

/** A framework file's reading as its differences from the closest edition of the template; the reading itself when it has none. */
function againstTemplate(name, lines) {
  const editions = templateLines().files[path.basename(name).toLowerCase()];
  if (!editions) return lines;
  const own = lines.map((l) => bare(l.text)), depths = lines.map((l) => l.depth);
  const [kept, had, base, levels] = editions.map((e) => { const t = e.map((x) => x.slice(x.indexOf(" ") + 1)); return [...common(own, t), t, e.map((x) => parseInt(x))]; }).sort((x, y) => (3 * y[0].size - y[2].length) - (3 * x[0].size - x[2].length))[0];
  if (kept.size < own.length * 0.4) return lines;
  const pair = new Map([...kept].map((i, n) => [i, [...had][n]]));
  const above = (list, i) => { while (--i >= 0 && !list[i]); return list[i]; };
  own.forEach((text, i) => {  // the designer writes a state machine's states in the order they were last opened; any other line that stands elsewhere was moved
    const j = kept.has(i) ? -1 : base.findIndex((t, k) => t === text && !had.has(k) && (/^(State|Transition) "/.test(text) || above(own, i) === above(base, k)));
    if (j >= 0) { kept.add(i); had.add(j); pair.set(i, j); }
  });
  const holder = (at, i, paired) => { for (let d = at[i], k = i - 1; k >= 0; k--) if (at[k] < d) { if (paired(k)) return k; d = at[k]; } return -1; };
  const moved = [...pair].filter(([i, j]) => { if (/^(State|Transition) "/.test(own[i]) || !own[i]) return false; const a = holder(depths, i, (k) => kept.has(k)), b = holder(levels, j, (k) => had.has(k)); return (a < 0 ? -1 : pair.get(a)) !== b; });
  moved.forEach(([i, j]) => { kept.delete(i); had.delete(j); });
  const named = (text) => text.match(/^(\w+ "[^"]+")/)?.[1];
  const changed = new Set(own.filter((_, i) => !kept.has(i)).map(named).filter(Boolean));
  const out = [];
  let run = 0;
  const flush = () => { if (run) out.push({ depth: 0, text: `… ${run} lines as in the template`, line: 0, must: false }); run = 0; };
  const ownNote = (l) => notesIn(l.text).some((n) => !templateLines().annotations.has(n));  // what the project wrote about a line it did not change
  lines.forEach((l, i) => {
    if (kept.has(i) && !ownNote(l)) { run++; return; }
    if (run) { run--; flush(); out.push({ ...lines[i - 1], must: false }); }
    out.push({ ...l, must: l.must || /^InvokeWorkflowFile|^(True|False|Default|Condition):$/.test(l.text) });
  });
  flush();
  const lacks = base.filter((_, j) => !had.has(j)).filter((t) => !/^(note:|var |argument |each: |\w+:$)/.test(t) && !changed.has(named(t)));
  if (lacks.length) out.push({ depth: 0, text: "The template has these lines, this file does not:", line: 0, must: true }, ...lacks.map((text) => ({ depth: 1, text, line: 0, must: false })));
  return out;
}

function cmdTemplate(args) {
  const files = {}, notes = new Set(), annotations = new Set(), lines = [], at = new Map(), { behaviour } = templateLines();
  const number = (text) => at.get(text) ?? (at.set(text, lines.push(text) - 1), lines.length - 1);
  template = { files: {}, notes, annotations };
  for (const file of walkFiles(path.resolve(args._[0] ?? fail("template needs <TEMPLATE_CONTENT_DIR>")))) {
    const name = path.basename(file).toLowerCase();
    if (/\.xaml$/.test(name) && !/[\\/]Tests[\\/]/.test(file)) {
      const read = readXaml(readSource(file)), edition = read.map((l) => number(`${l.depth} ${bare(l.text)}`));
      read.forEach((l) => notesIn(l.text).forEach((n) => annotations.add(n)));
      if (!(files[name] ??= []).some((e) => e.join() === edition.join())) files[name].push(edition);
    } else if (name === "config.xlsx") {
      const found = readWorkbook(fs.readFileSync(file)).flatMap((l) => l.text.split(" | ").slice(2)).filter((c) => c.length > 20 && !c.startsWith("("));
      found.forEach((c) => notes.add(c));
    }
  }
  fs.writeFileSync(TEMPLATE_FILE, `${JSON.stringify({ source: "github.com/UiPath-Services/StudioTemplates, REFramework", lines, files, notes: [...notes], annotations: [...annotations], behaviour })}\n`, "utf8");
}

// --- Workbooks and data -------------------------------------------------------------

/** {name: Buffer} of the entries WANTED selects, read in memory from the archive's central directory. */
function unzip(buffer, wanted) {
  const files = {};
  let end = buffer.length - 22, room = MAX_UNPACKED;
  while (end >= 0 && buffer.readUInt32LE(end) !== 0x06054b50) end--;
  if (end < 0) return files;
  let at = buffer.readUInt32LE(end + 16);
  for (let i = buffer.readUInt16LE(end + 10); i > 0 && buffer.readUInt32LE(at) === 0x02014b50; i--) {
    const method = buffer.readUInt16LE(at + 10), size = buffer.readUInt32LE(at + 20), n = buffer.readUInt16LE(at + 28);
    const name = buffer.toString("utf8", at + 46, at + 46 + n), start = buffer.readUInt32LE(at + 42);
    if (wanted(name)) {
      const from = start + 30 + buffer.readUInt16LE(start + 26) + buffer.readUInt16LE(start + 28);
      const data = buffer.subarray(from, from + size);
      try { files[name] = method === 8 ? zlib.inflateRawSync(data, { maxOutputLength: Math.max(1, room) }) : data; } catch (e) {
        throw e.code === "ERR_BUFFER_TOO_LARGE" ? new Unreadable(`too large to read: it unpacks to more than ${MAX_UNPACKED >> 20} MB`) : e;
      }
      room -= files[name].length;
    }
    at += 46 + n + buffer.readUInt16LE(at + 30) + buffer.readUInt16LE(at + 32);
  }
  return files;
}

const all = (node, name) => node.children.flatMap((c) => (local(c.name) === name ? [c] : all(c, name)));
const textOf = (node) => (node.children.length ? node.children.filter((c) => local(c.name) !== "rPh").map(textOf).join("") : node.text);

const columnOf = (letters) => [...letters].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1;
const lettersOf = (k) => (k < 26 ? "" : lettersOf(Math.floor(k / 26) - 1)) + String.fromCharCode(65 + (k % 26));
/** Whether a table's first row is one of its rows and no heading: a number, a path or an address names no column. */
const holdsValues = (cells) => cells.some((c) => /^\s*(?:-?\d|[a-z]:\\|\\\\\w|\w+:\/\/)|\w@\w/i.test(c));
const EMPTY_RUN = 8;  // empty cells in a row before they are counted instead

/** What a number format shows of a serial number: {date, clock}, its day and its time of day. */
function formatOf(id, code) {
  if (code === undefined) return { date: (id >= 14 && id <= 17) || id === 22 || (id >= 27 && id <= 36) || (id >= 50 && id <= 58), clock: (id >= 18 && id <= 22) || (id >= 45 && id <= 47) };
  const bare = code.split(";")[0].replace(/"[^"]*"|\\.|[_*]./g, "").replace(/\[(?!(?:h+|m+|s+)\])[^\]]*\]|AM\/PM|A\/P/gi, ""), clock = /[hs]|\[m/i.test(bare);
  return { date: /[dy]/i.test(bare) || (!clock && /m/i.test(bare)), clock };
}
/** A serial number as its cell shows it. DATE1904: the workbook counts its days from 1904. */
function serialText(text, { date, clock }, date1904) {
  const n = +text, two = (v) => String(v).padStart(2, "0");
  if (!text?.trim() || !(n >= 0) || !(date || clock) || (n === 0 && !clock)) return text ?? "";
  if (n < 1) { const s = Math.round(n * 86400); return `${two(Math.floor(s / 3600))}:${two(Math.floor(s / 60) % 60)}${s % 60 ? `:${two(s % 60)}` : ""}`; }
  const days = n + (date1904 ? 1462 : n < 60 ? 1 : 0), day = new Date(Math.round((days - 25569) * 86400) * 1000);  // the 1900 count holds a 29 February that never was
  return Number.isNaN(+day) ? text : day.toISOString().replace(/T00:00:00\.000Z$|\.000Z$/, "").replace("T", " ");
}

/** A workbook as a line per row, each cell in its column; a line's `cells` hold their full texts by address. */
export function readWorkbook(buffer) {
  const files = unzip(buffer, (n) => /^xl\/(workbook\.xml|styles\.xml|sharedStrings\.xml|_rels\/workbook\.xml\.rels|worksheets\/[^/]+\.xml)$/.test(n));
  if (!files["xl/workbook.xml"]) throw new Unreadable("not a workbook this script can read: encrypted, in the old binary format, or damaged");
  const xml = (n) => parseWhole(files[n]?.toString("utf8") ?? "");
  const shared = all(xml("xl/sharedStrings.xml"), "si").map(textOf);
  const links = Object.fromEntries(all(xml("xl/_rels/workbook.xml.rels"), "Relationship").map((r) => [attr(r, "Id"), attr(r, "Target").replace(/^\/?(xl\/)?/, "xl/")]));
  const styles = xml("xl/styles.xml"), formats = Object.fromEntries(all(styles, "numFmt").map((f) => [attr(f, "numFmtId"), attr(f, "formatCode")]));
  const shows = all(styles, "cellXfs").flatMap((x) => x.children).map((x) => { const id = +(attr(x, "numFmtId") ?? 0); return formatOf(id, formats[id]); });
  const book = xml("xl/workbook.xml"), date1904 = /^(1|true)$/.test(attr(all(book, "workbookPr")[0] ?? { attrs: [] }, "date1904") ?? "");
  const out = [];
  for (const sheet of all(book, "sheet")) {
    const written = new Map(), ranges = [];  // a formula stands in the first cell of those that share it: its address by its id, or the range it fills
    const place = (at) => { const m = at?.match(/^([A-Z]+)(\d+)$/); return m ? [columnOf(m[1]), +m[2]] : null; };
    const formulaAt = (c, f) => {
      const at = attr(c, "r"), id = f && attr(f, "si"), ref = f && attr(f, "ref"), own = place(at);
      if (f?.text) {
        if (id !== undefined) written.set(id, at);
        if (attr(f, "t") === "array" && ref?.includes(":")) ranges.push({ at, from: place(ref.split(":")[0]), to: place(ref.split(":")[1]) });
        return ` (formula ${f.text})`;
      }
      const from = f ? written.get(id) : own && ranges.find((r) => r.from && r.to && [0, 1].every((i) => own[i] >= r.from[i] && own[i] <= r.to[i]))?.at;
      return from ? ` (formula shared with ${from})` : f ? " (formula)" : "";
    };
    const valueAt = (c) => {
      const kind = attr(c, "t"), v = c.children.find((x) => local(x.name) === "v"), f = c.children.find((x) => local(x.name) === "f");
      const value = kind === "s" ? shared[+v?.text] ?? "" : kind === "inlineStr" ? textOf(c) : kind === "b" ? (v?.text === "1" ? "TRUE" : "FALSE") : (kind ?? "n") === "n" && shows[+(attr(c, "s") ?? 0)] ? serialText(v?.text, shows[+(attr(c, "s") ?? 0)], date1904) : v?.text ?? "";
      return `${value}${formulaAt(c, f)}`;
    };
    const found = [];
    for (const row of all(xml(links[attr(sheet, "r:id")]), "row")) {
      const cells = [];  // the file holds no element for an empty cell: each says its column itself
      for (const c of row.children.filter((x) => local(x.name) === "c")) { const at = attr(c, "r")?.match(/^[A-Z]+/)?.[0]; cells[at ? columnOf(at) : cells.length] = valueAt(c); }
      const full = Array.from(cells, (c) => c ?? "");
      if (full.some((c) => c.trim())) found.push({ number: +(attr(row, "r") ?? (found.at(-1)?.number ?? 0) + 1), full });
    }
    const rows = maskRows(found.map((r) => r.full)), heads = rows[0] ?? [];
    out.push({ depth: 0, text: `sheet "${attr(sheet, "name")}"${/hidden/i.test(attr(sheet, "state") ?? "") ? " (hidden)" : ""}, ${rows.length} rows`, line: 0, must: false });
    rows.slice(0, MAX_ROWS).forEach((row, i) => {
      const { notes } = templateLines(), shipped = row.map((c) => notes.has(one(c)));
      let last = row.findLastIndex((c) => c.trim());
      while (shipped[last]) last--;
      const cells = [];
      for (let k = 0; k <= last; k++) {
        let empty = k;
        while (empty < last && !row[empty].trim()) empty++;
        if (empty - k > EMPTY_RUN) { cells.push(`(${empty - k} empty)`); k = empty; }
        cells.push(shipped[k] ? "(as in the template)" : one(row[k]) || "(empty)");
      }
      if (cells.length) out.push({ depth: 1, text: cells.join(" | "), line: 0, must: i > 0 || rows.length === 1 || holdsValues(row), cells: row.flatMap((c, k) => (c.trim() ? [[`${lettersOf(k)}${found[i].number}`, c]] : [])),
        texts: row.filter((c, k) => k && TWO_WORDS.test(c) && !/descri|comment|note|remark/i.test(heads[k] ?? "")) });
    });
    if (rows.length > MAX_ROWS) out.push({ depth: 1, text: `(${rows.length - MAX_ROWS} more rows)`, line: 0, must: true });
  }
  return out;
}

const spelledNumbers = new Set();
/** JSON with each number a JavaScript number would spell otherwise (`1.10`, one of twenty digits) as a text, which `spelledNumbers` records. */
function exactNumbers(source) {
  if (!/[\d.]{16}|\.\d*0(?!\d)|\d[eE][+-]?\d|-0(?![\d.])/.test(source)) return source;
  return source.replace(/"(?:[^"\\]|\\[^])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g, (token) => {
    if (token[0] === '"' || String(+token) === token) return token;
    spelledNumbers.add(token);
    return `"${token}"`;
  });
}
/** SOURCE parsed, without its secrets. The parser's own message is never printed: it quotes the file. */
function parseJson(source) {
  try { return maskJson(JSON.parse(exactNumbers(source.replace(/^\uFEFF/, "")))); } catch { throw new Unreadable("not valid JSON"); }
}
/** A JSON file that holds an object, or an empty object when it holds none, cannot be read or is a link: that leads to a file of somewhere else. */
const json = (file) => { try { if (!fs.lstatSync(file).isFile()) return {}; const v = parseJson(readSource(file)); return v && typeof v === "object" ? v : {}; } catch { return {}; } };

const listed = (v) => [v ?? []].flat().filter((e) => typeof e === "string" && e.trim());
// Of a manifest: what has a line of its own, and what Studio keeps for itself. Any other field that is set goes on one line.
const MANIFEST_KEYS = /^(name|description|projectId|projectVersion|studioVersion|targetFramework|expressionLanguage|runtimeOptions|dependencies|entryPoints|globalHandler|main|designOptions|schemaVersion|isTemplate|templateProjectData|publishData|previousProjectId|modernBehavior)$/;
const DESIGN_KEYS = /^(outputType|fileInfoCollection|libraryOptions|processOptions|projectProfile|saveToCloud|modernBehavior)$/;
/** The manifest fields a genome states, the ones left at their default dropped. */
function readManifest(source) {
  const m = parseJson(source) ?? {}, design = m.designOptions ?? {};
  const isSet = (v) => v !== null && v !== "" && v !== false && v !== "None" && !(typeof v === "object" && !Object.keys(v).length);
  const said = (v) => (Array.isArray(v) && v.every((e) => typeof e !== "object") ? v.join(", ") : typeof v === "object" ? JSON.stringify(v) : v);
  const set = (o = {}) => Object.entries(o).filter(([, v]) => isSet(v)).map(([k, v]) => `${k}=${said(v)}`).join("; ");
  const others = (o, known) => set(Object.fromEntries(Object.entries(o).filter(([k]) => !known.test(k))));
  const rows = [["name", m.name], ["description", m.description], ["projectId", m.projectId], ["version", m.projectVersion], ["studio", m.studioVersion],
    ["type", design.outputType], ["framework", m.targetFramework], ["language", m.expressionLanguage], ["runtime", Object.entries(m.runtimeOptions ?? {}).filter(([, v]) => v === false || isSet(v)).map(([k, v]) => `${k}=${said(v)}`).join("; ")],
    ["dependencies", set(m.dependencies)], ["entry points", (m.entryPoints ?? []).map((e) => e?.filePath).join(", ")], ["global handler", m.globalHandler],
    ["private workflows, which the library's own workflows alone can call", listed(design.libraryOptions?.privateWorkflows).join(", ")], ["left out of the package", listed(design.processOptions?.ignoredFiles).join(", ")],
    ["also set", [others(m, MANIFEST_KEYS), others(design, DESIGN_KEYS), others(design.libraryOptions ?? {}, /^(privateWorkflows|includeOriginalXaml)$/), others(design.processOptions ?? {}, /^ignoredFiles$/)].filter(Boolean).join("; ")]];
  const tests = [design.fileInfoCollection ?? []].flat().map((f) => set(f));
  return [...rows.filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`), ...(tests.length ? ["test cases:", ...tests.map((t) => ` ${t}`)] : [])].map((text) => ({ depth: 0, text, line: 0, must: /^(runtime|global handler): /.test(text), path: text.startsWith("runtime: ") ? ["runtimeOptions"] : text.startsWith("global handler: ") ? ["globalHandler"] : undefined, texts: [] }));
}

/** Setting groups that act only on activities of their own: [group, what the workflows hold when it acts]. */
const SETTING_NEEDS = [[/^UiAutomation /, /<ui:Target |<ui:OpenBrowser|<ui:BrowserScope|<ui:WindowScope/], [/^CV /, /:CV\w+ /], [/OCR/, /OCR/], [/ SAP$/, /:NSAP|\.SAP/],
  [/ UITask$/, /UITask/], [/ Semantic/, /Semantic|:NFillForm|:NExtractForm|:NSetValue|:NClosePopup/], [/ ClosePopup$/, /:NClosePopup/], [/ InjectJs$/, /:NInjectJs/], [/ (HealingAgent|Highlight|Logging|RobotLogging)$/, /(?!)/]];

/** A settings file as one line per group: `UIAutomationNext Generic: DelayAfter=0.3; …`. */
function readSettings(source, workflows) {
  const groups = new Map();
  for (const [key, value] of Object.entries(parseJson(source) ?? {})) {
    if (value === "" || value === null) continue;
    const parts = key.split("."), prop = parts.pop(), group = parts.join(".").replace(/^UiPath\./, "").replace(".Activities.", " ");
    groups.set(group, [...(groups.get(group) ?? []), `${prop}=${value}`]);
  }
  return [...groups].filter(([g]) => !SETTING_NEEDS.some(([group, needs]) => group.test(g || "OCR") && !needs.test(workflows))).map(([g, list]) => ({ depth: 0, text: `${g}: ${list.join("; ")}`, line: 0, must: false }));
}

// Keys the designers write for themselves: where a node sits, what it shows while edited, which editor wrote it.
const DESIGNER_KEYS = /^(typeVersion|telemetryData|\$schema|\$id|elementId|parentElement|isInvalidDropTarget|isPendingParent|originalVar|entryPointId|uniqueId|projectId|contentTokens|_jsonSchema|isExpression|BindingsVersion|DisplayLabel|SolutionsSupport|showProjectCreationExperience|storageVersion|intsvcActivityConfig|publishVersion)$/;
const PLACED_KEYS = ["layout", "position", "measured", "viewport", "ui", "size", "style", "collapsed", "icon", "width", "height"];
const DESIGNED = /\.(flow|case)$|^(caseplan|agent|Workflow|bindings|bindings_v2|entry-points|resource)\.json$/;
const LINE = 320, LONG = 160;

// What every node of a flow hands on by itself: its whole result, a part of it, or its error. An End node's own mapping holds an expression.
const STANDARD_SOURCE = /^=(?:this|Error|result(?:\.\w+)*)$/;
/** The error output every node has: the failure as the engine gives it, its fields the engine's own. */
const usualError = (o) => /^=(result\.)?Error$/.test(typeof o?.source === "string" ? o.source : o?.source?.expression ?? "")
  && Object.keys(o.schema?.properties ?? {}).every((k) => /^(code|message|detail|category|status)$/.test(k));

/** A flow or case without what its editor generates: a node type's manifest, unless the node itself names no resource, the outputs
 *  every node of a type has, and how the node compiles; the defaults a node runs with stay. A case task's error output is cut to the variable it fills. REPLACED is told each object that takes another's place. */
function ownContent(data, replaced) {
  const swap = (from, to) => { replaced(from, to); return to; };
  if (Array.isArray(data.definitions)) {
    const defaults = new Map(data.definitions.map((d) => [d?.nodeType, d?.inputDefaults]));
    for (const n of [data.nodes ?? []].flat()) {  // what a node leaves unset runs with the default its type's manifest holds
      const unset = Object.entries(defaults.get(n?.type) ?? {}).filter(([k, v]) => !(k in (n.inputs ?? {})) && v !== "" && v !== null && !(typeof v === "object" && !Object.keys(v).length));
      if (unset.length) n.unsetSoDefault = Object.fromEntries(unset);
    }
    const own = new Set((data.nodes ?? []).filter((n) => n?.model).map((n) => n.type));
    data.definitions = swap(data.definitions, data.definitions.filter((d) => d?.model && !own.has(d.nodeType)).map((d) => swap(d, { nodeType: d.nodeType, model: d.model })));
  }
  const port = (name, usual) => (name && name !== usual ? `:${name}` : "");
  if (Array.isArray(data.edges)) data.edges = swap(data.edges, data.edges.map((e) => (e?.sourceNodeId ? `${e.sourceNodeId}${port(e.sourcePort, "output")} → ${e.targetNodeId}${port(e.targetPort, "input")}` : e)));
  if (Array.isArray(data.variables?.nodes)) data.variables.nodes = swap(data.variables.nodes, data.variables.nodes.filter((v) => v.id !== `${v.binding?.nodeId}.${v.binding?.outputId}`));
  for (const o of [data, ...[data.nodes ?? []].flat().flatMap((n) => [n, n?.data, n?.display, n?.data?.display])]) if (o && typeof o === "object") for (const k of PLACED_KEYS) delete o[k];
  const walk = (v) => {
    if (!v || typeof v !== "object") return;
    if (Array.isArray(v.outputs)) v.outputs = swap(v.outputs, v.outputs.map((o) => (o?.name === "Error" && o.source === "=Error" ? swap(o, { name: o.name, var: o.var ?? o.id }) : o)));
    else for (const [k, o] of Object.entries(v.outputs ?? {})) if (k === "error" ? usualError(o) : STANDARD_SOURCE.test(o?.source) && !o.schema && !o.properties && !o.enum && !o.body) delete v.outputs[k];
    if (v.model && typeof v.model === "object") { delete v.model.context; delete v.model.expansion; }
    Object.values(v).forEach(walk);
  };
  walk(data);
  return data;
}

/** An id a designer generated (`Stage_rq7XtQ`, `vV8QHRJIJ`), not one a person can read (`Task_Review`, `hitlTask2`). */
const READABLE = /^[A-Z]?[a-z]{2,}(?:[A-Z][a-z]{2,})*\d*$/;
const generatedId = (id) => (/^[A-Za-z]+_(?=\w*[A-Z\d])[A-Za-z0-9]{6}$/.test(id) || /^[a-z][A-Za-z0-9]{8}$/.test(id) && ((id.match(/[A-Z]/g)?.length ?? 0) > 2 || /\d/.test(id) && /[A-Z]/.test(id))) && !READABLE.test(id.slice(id.indexOf("_") + 1));

const NAMES_THINGS = /^(\$?id|key|name|displayName|label|type|nodeType|var|icon|source|target|path|folder\w*|version|format|\$schema|\$ref|required)$/i;
const CODE_KEY = /(?<!tran)script(?!ion)|expression|^code$|query/i;  // a description is no script
/** The texts of a JSON value: a string of several words or one a text's key stands before, the literals of an expression. */
function jsonTexts(key, v, designed) {
  if (v && typeof v === "object") return Object.entries(v).flatMap(([k, x]) => jsonTexts(Array.isArray(v) ? key : k, x, designed));
  if (typeof v !== "string" || NAMES_THINGS.test(key) || (designed && key === "description")) return [];
  if (CODE_KEY.test(key) || /description/i.test(key) || /^\s*=/.test(v)) return strings(v, false);  // a description tells of the thing: only what it quotes is a text
  return TWO_WORDS.test(v) || /(message|text|subject|body|title|caption|content|prompt)$/i.test(key) ? [v] : [];
}

/** A JSON document as lines: an object that fits on one line, else its plain values on a line and the others under it. A generated id
 *  is given by the name of what it stands for. A line's `path` leads to what it was made from. */
function readJson(source, name) {
  let data;
  try { data = parseJson(source); } catch { return readText(maskText(source, ".json"), ".json"); }
  const designed = DESIGNED.test(path.basename(name)), laidOut = /\.(flow|case)$|^caseplan\.json$/.test(path.basename(name));
  const plain = (v) => v === null || typeof v !== "object";
  if (plain(data)) return data === null ? [] : [{ depth: 0, text: one(String(data)), line: 0, must: true, path: [], texts: jsonTexts("", data) }];
  const paths = new Map();
  const locate = (v, at) => { if (plain(v)) return; paths.set(v, at); Object.entries(v).forEach(([k, x]) => locate(x, [...at, Array.isArray(v) ? +k : k])); };
  locate(data, []);
  const names = new Map(), sharing = new Map();  // the ids of each name
  const collect = (v) => {
    if (plain(v)) return;
    const own = [v.displayName, v.label, v.data?.label, v.display?.label, v.name].find((n) => typeof n === "string" && n);
    if (typeof v.id === "string" && own && v.id !== v.var) {  // a variable keeps its own name
      sharing.set(own, (sharing.get(own) ?? new Set()).add(v.id));
      if (generatedId(v.id)) names.set(v.id, own);
    }
    Object.values(v).forEach(collect);
  };
  if (designed) { ownContent(data, (from, to) => paths.set(to, paths.get(from))); collect(data); }
  const isReferred = (id) => source.indexOf(id) !== source.lastIndexOf(id);
  const ambiguous = new Set([...names].filter(([id, own]) => sharing.get(own).size > 1 && isReferred(id)).map(([id]) => id));
  for (const id of ambiguous) names.set(id, `${names.get(id)} (${id})`);
  const named = (text) => (names.size ? text.replace(/\w{6,}/g, (word) => names.get(word) ?? word) : text);
  const show = (v) => (typeof v === "string" ? one(named(v), Infinity) || '""' : JSON.stringify(v));
  const kept = (v) => Object.entries(v).filter(([k, x]) => {
    if (!designed || Array.isArray(v)) return true;
    if (DESIGNER_KEYS.test(k) || !plain(x) && !Array.isArray(x) && !Object.keys(x).length || x === "" && /^(target|body|description)$/.test(k)) return false;
    if (k === "id" && typeof x === "string" && generatedId(x)) return ambiguous.has(x) || !names.has(x) && isReferred(x);
    if (k === "source" && x === v.value) return false;
    return !(/^(id|value|target|source)$/.test(k) && typeof x === "string" && typeof v.name === "string" && x.replace(/^=/, "") === v.name || k === "displayName" && x === v.name);
  });
  // A JSON schema's properties as `name*: type, format, description`, the star marking a required one.
  const isSchema = (v) => !plain(v) && !plain(v.properties) && !Array.isArray(v.properties) && (v.type === "object" || Array.isArray(v.required)) && Object.values(v.properties).every((p) => !plain(p));
  const field = (key, p, required) => {
    const { type, format, description, required: own, properties, items, title, ...rest } = p, inner = isSchema(p) ? p : items && isSchema(items) ? items : null;
    const others = (o, taken) => Object.entries(o).filter(([k]) => !DESIGNER_KEYS.test(k) && !taken.includes(k)).map(([k, x]) => `${k}=${inline(x)}`);
    const each = !items || plain(items) || Array.isArray(items) ? [] : others(items, inner === items ? ["type", "properties", "required"] : ["type"]);
    const more = [...(each.length ? [`each: ${each.join(", ")}`] : []), ...others(rest, [])];
    return `${key}${required || own === true ? "*" : ""}: ${[[type].flat().join("|") + (items ? ` of ${inner ? "" : items.type ?? "any"}` : "") + (inner ? inline(inner) : ""), format, ...more].filter(Boolean).join(", ")}${description ? ` "${one(description)}"` : ""}`;
  };
  const fields = (v) => [...Object.entries(v.properties).map(([k, p]) => field(k, p, Array.isArray(v.required) && v.required.includes(k))),
    ...(Array.isArray(v.required) && !v.required.length && Object.keys(v.properties).length ? ["(none required)"] : [])];
  const inline = (v) => (plain(v) ? show(v) : isSchema(v) ? `{${fields(v).join("; ")}}` : Array.isArray(v) ? `[${v.map(inline).join(", ")}]` : `{${kept(v).map(([k, x]) => `${k}=${inline(x)}`).join("; ")}}`);
  const out = [];
  const says = (entries) => entries.some(([k]) => !/^(version|id|\$schema|\$id|projectId)$/.test(k));
  const add = (depth, text, must, at, entries = []) => out.push({ depth, text, line: 0, must, path: at, texts: entries.flatMap(([k, x]) => jsonTexts(k, x, laidOut)) });
  const walk = (name, value, depth, at) => {
    const key = name || "-", head = name ? `${name}:` : "-";
    let v = value;
    while (Array.isArray(v) && v.length === 1 && !plain(v[0])) v = v[0];
    if (plain(v)) return add(depth, `${head} ${show(v)}`, says([[key]]), at, [[key, v]]);
    const entries = kept(v), own = paths.get(v) ?? at, keyed = Array.isArray(v) ? entries.map(([, x]) => [key, x]) : entries;
    if (!entries.length) return;
    const whole = inline(v);
    if (whole.length <= LINE) return add(depth, `${head} ${whole.replace(/^\{([^]*)\}$/, "$1")}`, says(entries), own, isSchema(v) ? [] : keyed);
    if (isSchema(v)) { add(depth, head, false, own); const inside = Object.keys(v.properties); fields(v).forEach((text, i) => add(depth + 1, text, true, inside[i] === undefined ? own : [...own, "properties", inside[i]])); return; }
    const short = Array.isArray(v) ? [] : entries.filter(([, x]) => inline(x).length <= (plain(x) ? LONG : LONG / 2));
    add(depth, `${head}${short.length ? ` ${short.map(([k, x]) => `${k}=${inline(x)}`).join("; ")}` : ""}`, says(short) && short.length > 0, own, short);
    entries.filter((e) => !short.includes(e)).forEach(([k, x]) => walk(Array.isArray(v) ? "" : k, x, depth + 1, [...own, Array.isArray(v) ? +k : k]));
  };
  Object.entries(data).filter(([k]) => !designed || !DESIGNER_KEYS.test(k)).forEach(([k, v]) => walk(Array.isArray(data) ? "" : k, v, 0, [Array.isArray(data) ? +k : k]));
  return out;
}

const IN_CODE = /^\.(cs|vb|py|tsx?|m?js|jsx)$/;
/** A masked text file as its own lines; a line's `end` is the last one before the next that has a number. */
function readText(source, ext = ".txt") {
  const rows = source.replace(/^\uFEFF/, "").split(/\r?\n/), said = fileTexts(source.replace(/^\uFEFF/, "").replace(/\r\n/g, "\n"), ext);
  const lines = rows.map((text, i) => {
    const bare = text.trim();
    return { depth: 0, text: text.trimEnd().replace(/\t/g, "  "), line: i + 1, end: i + 1, texts: said.get(i + 1) ?? [], must: /[\p{L}\p{N}]/u.test(bare) && !/^\w+:$|^→ goto |^(<\/|<\?xml)/.test(bare) && !(IN_CODE.test(ext) && /^(using [\w.]+( = [^;]+)?;|import |from .* import |namespace |#region|#endregion|\/\/\/)/.test(bare)), blank: !bare };
  }).filter((l) => !l.blank);
  lines.reduceRight((below, l) => { if (!l.must) return below; l.end = Math.max(l.line, below - 1); return l.line; }, rows.length + 1);
  return lines;
}

// --- Documents ----------------------------------------------------------------------

const ITEM = /^\s*(?:(?:[-*•o▪]|\(?[a-z\d]{1,3}[.)])\s+\S|\d+(?:\.\d+)+\.?\s+\p{Lu}\S*\p{Ll})/u;
const COLUMNS = /\S {3,}\S/;
const EDGE = 3;

/** A document as its paragraphs, list items and table rows: a wrapped paragraph on one line, headings without a number. */
export function readDocument(file) {
  const ext = path.extname(file).toLowerCase();
  if (ext === ".docx") return readWord(fs.readFileSync(file));
  if (ext !== ".pdf") return readMarkdown(maskText(readSource(file), ".md"));
  const run = spawnSync("pdftotext", ["-layout", "-enc", "UTF-8", path.resolve(file), "-"], { encoding: "utf8", maxBuffer: 1 << 28, cwd: SCRIPT_FOLDER });  // Windows looks for a program in this folder before the PATH
  if (run.error || run.status) throw new Unreadable(`${run.error?.code === "ENOENT" ? "`pdftotext` is not installed" : run.error?.message ?? run.stderr.trim()}. Read the document itself and compare it with the genome by hand`);
  return readPlain(run.stdout);
}

/** Pictures of a document that are larger than a logo: a PDF's image objects, a Word file's media, a Markdown file's image links. */
function countPictures(file) {
  const bytes = fs.readFileSync(file), ext = path.extname(file).toLowerCase();
  if (ext === ".pdf") return [...bytes.toString("latin1").matchAll(/<<(?:(?!>>\s*stream)[^])*?\/Subtype\s*\/Image\b(?:(?!>>\s*stream)[^])*/g)].filter(([o]) => !/\/ImageMask\s+true/.test(o) && Number(o.match(/\/Width\s+(\d+)/)?.[1]) > 200 && Number(o.match(/\/Height\s+(\d+)/)?.[1]) > 120).length;
  if (ext === ".docx") return Object.values(unzip(bytes, (n) => /^word\/media\/.+\.(png|jpe?g|gif|emf|wmf|svg)$/i.test(n))).filter((b) => b.length > 8000).length;
  return (bytes.toString("utf8").match(/!\[[^\]]*\]\(/g) ?? []).length;
}

function readMarkdown(source) {
  const rows = source.replace(/^\uFEFF/, "").split(/\r?\n/), out = [];
  let fence = "", joined = false;  // the marks that opened the block of code
  rows.forEach((row, i) => {
    const bare = row.trim(), marks = bare.match(/^(?:`{3,}(?=[^`]*$)|~{3,})/)?.[0];  // a line with a backtick after its marks is text in them
    if (marks && (!fence || (bare === marks && marks.startsWith(fence)))) { fence = fence ? "" : marks; joined = false; return; }
    if (!bare || (!fence && /^<!--.*-->$/.test(bare)) ||/^\|?[\s:|-]+$/.test(bare)) { joined = false; return; }
    const heading = !fence && /^#{1,6} /.test(bare), names = bare.startsWith("|") && /^\|?[\s:|-]*-[\s:|-]*$/.test(rows[i + 1]?.trim() ?? "");
    const own = fence || heading || bare.startsWith("|") || ITEM.test(row) || !joined;
    if (own) out.push({ depth: 0, text: row.trimEnd(), line: i + 1, end: i + 1, must: !heading && !names });
    else Object.assign(out[out.length - 1], { text: `${out[out.length - 1].text} ${bare}`, end: i + 1 });
    joined = !fence && !heading && !bare.startsWith("|");
  });
  return out;
}

/** Text laid out on pages: a block with columns keeps its lines, TABLE saying which belong together, since one row of it
 *  can take several; any other is joined up to the next list item. A page's header or footer is left out: up to three lines
 *  that open or end several pages, with nothing between them and the edge but lines that do too. */
export function readPlain(source) {
  const pages = source.split("\f").map((page) => page.split(/\r?\n/).map((r) => r.trimEnd())), same = (r) => r.trim().replace(/\d+/g, "#");
  const edgeOf = (page, from, step) => { let i = from; while (page[i] !== undefined && !page[i].trim()) i += step; const out = []; for (; page[i]?.trim() && out.length < EDGE; i += step) out.push(i); return out; };
  const edges = pages.map((page) => [edgeOf(page, 0, 1), edgeOf(page, page.length - 1, -1)]), on = new Map();
  pages.forEach((page, p) => new Set(edges[p].flat().map((i) => same(page[i]))).forEach((r) => on.set(r, (on.get(r) ?? 0) + 1)));
  const repeats = (r) => on.get(same(r)) > 2 && !ITEM.test(r);
  const dropped = pages.map((page, p) => new Set(edges[p].flatMap((edge) => { const end = edge.findIndex((i) => !repeats(page[i])); return edge.slice(0, end < 0 ? EDGE : end); }).filter((i) => page[i].trim().length > 12)));
  const out = [];
  let block = [], tables = 0;
  const close = () => {
    const wide = block.some((b) => COLUMNS.test(b.text.trim()));
    if (wide) { tables++; maskColumns(block); } else block.forEach((b) => { b.text = maskProse(b.text); });
    if (block.length === 1 && !wide && /^\p{Lu}[^.:;]{2,70}$/u.test(block[0].text.trim())) out.push({ ...block[0], must: false });
    else block.forEach((b, i) => {
      if (wide || !i || ITEM.test(b.text)) out.push(wide ? { ...b, table: tables } : { ...b, text: b.text.trim() });
      else out[out.length - 1].text += ` ${b.text.trim()}`;
    });
    block = [];
  };
  let line = 0;
  pages.forEach((page, p) => {
    page.forEach((text, i) => {
      line++;
      if (!text.trim()) close();
      else if (!dropped[p].has(i)) block.push({ depth: 0, text, line, must: /[\p{L}\p{N}]/u.test(text) });
    });
    close();
  });
  const edge = new Map();  // once each, a page's own number aside
  pages.forEach((page, p) => [...dropped[p]].sort((a, b) => a - b).forEach((i) => { const text = page[i].trim(), key = text.replace(new RegExp(`\\b${p + 1}\\b`), "#"); if (!edge.has(key)) edge.set(key, text); }));
  if (edge.size) out.push({ depth: 0, text: "Left out as page headers or footers:", line: 0, must: false }, ...[...edge.values()].map((text) => ({ depth: 1, text: maskProse(text), line: 0, must: false })));
  return out;
}

/** Masks a laid-out table's cells under a heading that is a secret's name, by where the column stands, and beside one. */
function maskColumns(block) {
  const cells = (row) => [...row.matchAll(/\S+(?: {1,2}\S+)*/g)].map((m) => [m.index, m[0]]), heads = cells(block[0].text);
  block.forEach((b, i) => {
    const row = cells(b.text), above = row.map(([at, text]) => (i && heads.find(([from, name]) => from < at + text.length && at < from + name.length)?.[1]) || "");
    const goes = secretCells(above, row.map(([, t]) => t), isWrittenSecret);
    for (const [k, [at, text]] of [...row.entries()].reverse()) if (goes[k]) b.text = b.text.slice(0, at) + HIDDEN + b.text.slice(at + text.length);
    b.text = maskProse(b.text);
  });
}

// What Word writes as an element and shows as a character.
const WORD_MARKS = { __proto__: null, tab: " ", ptab: " ", br: " ", cr: " ", noBreakHyphen: "-", softHyphen: "" };
/** A character of a symbol font: these fonts keep theirs where Unicode has none of its own, so any but a known one is named. */
const SYMBOLS = { __proto__: null, "Symbol A3": "≤", "Symbol B3": "≥", "Symbol B9": "≠", "Symbol BB": "≈", "Symbol B1": "±", "Symbol B4": "×", "Symbol B8": "÷", "Symbol AE": "→", "Symbol AC": "←", "Symbol DE": "⇒", "Symbol B7": "•",
  "Wingdings E0": "→", "Wingdings DF": "←", "Wingdings F0": "⇨", "Wingdings FC": "✓", "Wingdings FB": "✗", "Wingdings FE": "☑", "Wingdings FD": "☒", "Wingdings A8": "☐", "Wingdings 6F": "☐", "Wingdings A7": "▪" };
function symbolOf(node) {
  const code = parseInt(attr(node, "w:char") ?? "", 16), font = attr(node, "w:font") ?? "";
  if (!(code > 0)) return "";
  return SYMBOLS[`${font} ${(code & 0xff).toString(16).toUpperCase()}`] ?? (code >= 0xe000 && code <= 0xf8ff ? `(symbol ${font} ${code.toString(16)})` : String.fromCodePoint(code));
}

const ROMAN = [[1000, "m"], [900, "cm"], [500, "d"], [400, "cd"], [100, "c"], [90, "xc"], [50, "l"], [40, "xl"], [10, "x"], [9, "ix"], [5, "v"], [4, "iv"], [1, "i"]];
/** The number Word counts for a paragraph of a list: the file holds only which list and level it is on, and a text can refer to "step 3". */
function wordNumbers(file) {
  if (!file) return () => "";
  const xml = parseWhole(file.toString("utf8")), val = (node, name) => { const n = node?.children.find((c) => local(c.name) === name); return n && attr(n, "w:val"); };
  const kinds = new Map(all(xml, "abstractNum").map((a) => [attr(a, "w:abstractNumId"), new Map(a.children.filter((c) => local(c.name) === "lvl").map((l) => [+attr(l, "w:ilvl"), { start: +(val(l, "start") ?? 1), format: val(l, "numFmt") ?? "decimal", text: val(l, "lvlText") ?? "" }]))]));
  const lists = new Map(all(xml, "num").map((n) => [attr(n, "w:numId"), { levels: kinds.get(val(n, "abstractNumId")), starts: new Map(n.children.filter((c) => local(c.name) === "lvlOverride").map((o) => [+attr(o, "w:ilvl"), val(o, "startOverride")]).filter(([, s]) => s !== undefined)), kind: val(n, "abstractNumId") }]));
  const counts = new Map(), begun = new Set();
  const spell = (n, format) => (/letter/i.test(format) ? ((s) => (/^upper/.test(format) ? s.toUpperCase() : s))(String.fromCharCode(97 + ((n - 1) % 26)).repeat(Math.ceil(n / 26)))
    : /roman/i.test(format) ? ((s) => (/^upper/.test(format) ? s.toUpperCase() : s))(ROMAN.reduce(([out, left], [v, r]) => [out + r.repeat(Math.floor(left / v)), left % v], ["", n])[0]) : format === "decimalZero" ? String(n).padStart(2, "0") : String(n));
  return (p) => {
    const at = p.children.find((c) => local(c.name) === "pPr")?.children.find((c) => local(c.name) === "numPr"), id = val(at, "numId"), level = +(val(at, "ilvl") ?? 0), list = lists.get(id), own = list?.levels?.get(level);
    if (!own || !p.children.some((c) => local(c.name) !== "pPr")) return "";
    if (own.format === "bullet") return "- ";
    if (own.format === "none") return "";
    const count = counts.get(list.kind) ?? counts.set(list.kind, []).get(list.kind);  // lists of one kind go on counting, unless one starts anew
    if (list.starts.has(level) && !begun.has(`${id} ${level}`)) count[level] = undefined;
    begun.add(`${id} ${level}`);
    count[level] = count[level] === undefined ? +(list.starts.get(level) ?? own.start) : count[level] + 1;
    count.length = level + 1;
    const text = own.text.replace(/%(\d)/g, (_, k) => { const l = list.levels.get(k - 1); return spell(count[k - 1] ?? l?.start ?? 1, l?.format ?? "decimal"); });
    return text ? `${text} ` : "";
  };
}

function readWord(buffer) {
  const kept = unzip(buffer, (n) => /^word\/(document|footnotes|endnotes|comments|numbering|header\d*|footer\d*)\.xml$/.test(n)), file = kept["word/document.xml"];
  if (!file) throw new Unreadable("not a Word document this script can read: encrypted, in the old binary format, or damaged");
  const xml = parseWhole(file.toString("utf8"));
  // a content control, a tracked insertion or a custom element can stand between a table and its rows, or a row and its cells
  const parts = (node, name) => node.children.flatMap((c) => (local(c.name) === name ? [c] : /^(sdt|sdtContent|customXml|ins|moveTo|smartTag)$/.test(local(c.name)) ? parts(c, name) : []));
  // a text box stands twice, the second time for older readers
  const said = (node) => {
    const type = local(node.name);
    if (type === "t") return node.text;
    if (type in WORD_MARKS) return WORD_MARKS[type];
    if (type === "sym") return symbolOf(node);
    if (/^(foot|end)noteReference$/.test(type)) return ` (${type.replace("Reference", "")} ${attr(node, "w:id")})`;
    if (/^(Fallback|moveFrom|del)$/.test(type)) return "";  // said again for older readers, or no longer in the text
    return node.children.map((c) => `${said(c)}${local(c.name) === "p" && type !== "body" ? " " : ""}`).join("");
  };
  const out = [], numberOf = wordNumbers(kept["word/numbering.xml"]);
  const push = (text, must) => { if (text.trim()) out.push({ depth: 0, text: text.trim(), line: 0, must }); };
  const walk = (node) => node.children.forEach((c) => {
    if (local(c.name) === "p") push(maskProse(numberOf(c) + said(c)), !/^(Heading|Title|TOC)/i.test(attr(all(c, "pStyle")[0] ?? { attrs: [] }, "w:val") ?? ""));
    else if (local(c.name) === "tbl") maskRows(parts(c, "tr").map((r) => parts(r, "tc").map((x) => all(x, "p").map((p) => numberOf(p) + said(p)).join(" ").trim())), isWrittenSecret)
      .forEach((cells, i, rows) => push(cells.join(" | "), i > 0 || rows.length === 1 || holdsValues(cells)));
    else if (local(c.name) !== "moveFrom") walk(c);
  });
  walk(xml);
  for (const [part, element, label] of [["footnotes", "footnote", "Footnote"], ["endnotes", "endnote", "Endnote"], ["comments", "comment", "Comment"]]) {
    if (!kept[`word/${part}.xml`]) continue;
    all(parseWhole(kept[`word/${part}.xml`].toString("utf8")), element).filter((n) => !/separator/i.test(attr(n, "w:type") ?? ""))
      .forEach((n) => { const text = maskProse(all(n, "p").map(said).join(" ").trim()); if (text) push(`${label}${part !== "comments" && attr(n, "w:id") ? ` ${attr(n, "w:id")}` : ""}: ${text}`, part !== "comments"); });
  }
  const edges = new Set(Object.keys(kept).filter((n) => /\/(header|footer)/.test(n)).map((n) => maskProse(all(parseWhole(kept[n].toString("utf8")), "p").map(said).join(" ").trim())).filter(Boolean));
  if (edges.size) out.push({ depth: 0, text: "Left out as page headers or footers:", line: 0, must: false }, ...[...edges].map((text) => ({ depth: 1, text, line: 0, must: false })));
  return out;
}

// --- Projects -----------------------------------------------------------------------

const PLACEHOLDER = /^(placeholder\.txt|LICENSE(\.(txt|md))?|\.gitignore|.*\.xaml\.json)$/i;

const entriesOf = (dir) => fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name));
/** How many files this script could read lie under DIR, whatever their folders are called. */
function countRead(dir) {
  let entries = [];
  try { entries = entriesOf(dir); } catch { /* not ours to open */ }
  return entries.reduce((n, e) => n + (e.isDirectory() ? countRead(path.join(dir, e.name)) : e.isFile() && isRead(e.name) ? 1 : 0), 0);
}

let ownFolder = null;  // the folder of the readings, where it lies inside the source
/** The files under DIR. APART: folders of other projects, not entered. LEFT collects what is not entered for another reason: [path, why]. */
function* walkFiles(dir, { apart, left } = {}) {
  let entries = [];
  try { entries = entriesOf(dir); } catch (e) { left?.push([dir, `cannot be opened: ${e.code}`]); }
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (apart?.has(full)) continue;
      if (samePath(full) === ownFolder) { if (left && countRead(full)) left.push([full, "the --out folder"]); continue; }
      if (!SKIP_DIRS.has(entry.name)) { yield* walkFiles(full, { apart, left }); continue; }
      const context = path.join(full, PROJECT_CONTEXT), there = entry.name === ".claude" && fs.existsSync(context);
      const told = there && within(samePath(fs.realpathSync(full)), samePath(fs.realpathSync(context)));
      if (told) yield context; else if (there) left?.push([context, "a link"]);
      const count = left ? countRead(full) - told : 0;
      if (count) left.push([full, `${count} ${count === 1 ? "file" : "files"}`]);
    } else if (entry.isSymbolicLink()) left?.push([full, "a link"]);
    else if (entry.isFile() && !SKIP_FILES.has(entry.name) && !PLACEHOLDER.test(entry.name) && !entry.name.endsWith(".Generated.xaml")) yield full;
  }
}

const within = (dir, inside) => inside === dir || inside.startsWith(dir.endsWith(path.sep) ? dir : dir + path.sep);
/** A path to compare by: one letter with a mark has two spellings, and a file system can give either. */
const samePath = (p) => { const own = p.normalize("NFC"); return process.platform === "linux" ? own : own.toLowerCase(); };
/** A path inside a source as one spelling: `.\Sub\A.xaml`, `Sub/A.xaml`. */
const plainPath = (p) => path.posix.normalize(p.trim().replace(/\\/g, "/")).normalize("NFC");

/** The project folders under ROOT, in the order of the walk; the projects a solution lists that are not there; and those it lists
 *  OUTSIDE it: [as listed, folder]. */
function findProjects(root, left) {
  const files = [...walkFiles(root, { left })], holders = (names) => files.filter((f) => names.includes(path.basename(f))).map((f) => path.dirname(f));
  const uipath = holders(UIPATH_MANIFESTS), onDisk = new Map(files.flatMap((f) => [f, path.dirname(f)].map((p) => [samePath(p), path.dirname(f)])));
  const missing = [], outside = [], top = fs.realpathSync(root);
  const listed = files.filter((f) => /\.uipx$/i.test(f)).flatMap((file) => [json(file).Projects ?? []].flat().map((p) => p?.ProjectRelativePath).filter((p) => typeof p === "string").flatMap((p) => {
    const at = path.resolve(path.dirname(file), p.replace(/\\/g, "/")), known = onDisk.get(samePath(at));
    if (known) return [known];
    if (!within(samePath(root), samePath(at))) { outside.push([p, path.dirname(at)]); return []; }
    if (!fs.existsSync(at)) { missing.push(p); return []; }
    if (!within(samePath(top), samePath(fs.realpathSync(at)))) { outside.push([p, path.dirname(fs.realpathSync(at))]); return []; }
    return [fs.statSync(at).isDirectory() ? at : path.dirname(at)];
  }));
  const packages = listed.length || missing.length || outside.length ? [] : holders(MANIFESTS).filter((d) => !uipath.some((u) => within(u, d)));
  const wanted = new Set([...uipath, ...listed, ...packages.filter((d) => !packages.some((o) => o !== d && within(o, d)))]);
  const inOrder = holders(MANIFESTS).filter((d, i, all) => wanted.has(d) && all.indexOf(d) === i);
  const found = [...inOrder, ...[...wanted].filter((d) => !inOrder.includes(d))];
  return { projects: found.length ? found : [root], missing, outside };
}

const PROJECT_RECORDS = /^(package|process|app)$/i;  // written from the projects the solution lists
/** What the record of a deployed process sets that its project does not say: [setting, the value every new process has]. */
const PROCESS_SETTINGS = [["environmentVariables", ""], ["inputArguments", "{}"], ["jobPriority", "Medium"], ["alwaysRunning", false], ["autoStartProcess", false], ["jobRecording", "Disabled"],
  ["retentionAction", "Delete"], ["retentionPeriod", 30], ["staleRetentionAction", "Delete"], ["staleRetentionPeriod", 180], ["hiddenForAttendedUser", false], ["remoteControlAccess", "None"]];
function readProcessRecord({ name, spec = {} }) {
  const own = PROCESS_SETTINGS.filter(([k, usual]) => spec[k] !== undefined && spec[k] !== null && spec[k] !== "" && spec[k] !== usual);
  return own.length ? [{ depth: 0, text: `process "${name}" as deployed: ${own.map(([k]) => `${k}=${typeof spec[k] === "object" ? JSON.stringify(spec[k]) : one(String(spec[k]))}`).join("; ")}`, line: 0, must: own.some(([k]) => !/^(alwaysRunning|hiddenForAttendedUser)$/.test(k)), path: ["resource", "spec"], texts: [] }] : [];
}
const GENERATED_NOTE = "Scaffolded by `uip`";

/** Whether the compiled form of a builder file, by its name, is in the file's folder or a folder below it. */
const compiledForm = (file, name) => [...walkFiles(path.dirname(file))].some((f) => path.basename(f) === name || (name.endsWith(".case") && /^caseplan\.(case|json)$/.test(path.basename(f))));

/** The Object Repository's names: each application with its screens, each screen with its elements. No descriptor. */
function readObjects(dir) {
  const lines = [];
  const walk = (folder, depth) => {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true }).filter((e) => e.isDirectory())) {
      const full = path.join(folder, entry.name), file = path.join(full, ".metadata");
      if (!fs.existsSync(file)) continue;
      const { Name, Type } = json(file), below = [];
      if (Type === "Element") continue;
      if (Type === "Screen") {
        const names = (at) => fs.readdirSync(at, { withFileTypes: true }).filter((e) => e.isDirectory()).forEach((e) => { const m = path.join(at, e.name, ".metadata"); if (fs.existsSync(m)) below.push(json(m).Name); names(path.join(at, e.name)); });
        names(full);
      }
      if (Type !== "AppVersion") lines.push({ depth, text: `${Type} "${Name}"${below.filter(Boolean).length ? `: ${below.filter(Boolean).join("; ")}` : ""}`, line: 0, must: false });
      walk(full, depth + (Type === "AppVersion" ? 0 : 1));
    }
  };
  if (fs.existsSync(dir)) walk(dir, 0);
  return lines;
}

// Of an entity's field: what its line says in a form of its own, and the ids and dates the service writes.
const FIELD_KEYS = /^(Name|DisplayName|LengthLimit|FieldDisplayType|Description|DefaultValue|ChoiceSetName|Id|\w+Id|Create\w*|Update\w*|Is(Required|Unique|ForeignKey|Encrypted|Attachment|SystemField))$/;
/** A solution's resource record as lines: its kind, name and settings; an entity's own fields, a choice set's values. */
function readRecord(record) {
  const { kind, name, type } = record, spec = record.spec ?? {};
  const inner = (typeof spec.resourceJson === "string" && parseJson(spec.resourceJson)) || {}, at = ["resource"], inside = [...at, "spec", "resourceJson"];
  const settings = [];
  const walk = (value, key) => {
    if (value && typeof value === "object") Object.entries(value).forEach(([k, v]) => walk(v, key ? `${key}.${k}` : k));
    else if (value !== "" && value !== null && !/^name$|(^|\.)(key|id|resourceJson|connectorVersion)$/i.test(key)) settings.push(`${key}=${one(String(value))}`);
  };
  walk(spec, "");
  const folders = [record.folders ?? []].flat().map((f) => f?.fullyQualifiedName).filter((f) => f && f !== "solution_folder");
  if (folders.length) settings.push(`folder=${folders.join(", ")}`);
  const lines = [{ depth: 0, text: `${kind} "${name}"${type ? ` (${type})` : ""}${inner.Description ? ` note="${one(inner.Description)}"` : ""} ${settings.join(" ")}`.trim(), line: 0, must: true, path: at, texts: jsonTexts("spec", { ...spec, resourceJson: "" }) }];
  for (const [i, f] of [inner.Fields ?? []].flat().entries()) {
    if (f.IsSystemField) continue;
    const flags = ["IsRequired", "IsUnique", "IsForeignKey", "IsEncrypted", "IsAttachment"].filter((k) => f[k]).map((k) => k.slice(2).toLowerCase());
    const more = [f, f.SqlType ?? {}].flatMap((o) => Object.entries(o)).filter(([k, v]) => !FIELD_KEYS.test(k) && v !== null && v !== "" && v !== false && typeof v !== "object").map(([k, v]) => `${k}=${v}`);
    lines.push({ depth: 1, text: `field ${f.Name}: ${f.SqlType?.Name ?? f.FieldDisplayType}${f.SqlType?.LengthLimit ? `(${f.SqlType.LengthLimit})` : ""} ${[f.FieldDisplayType, f.ReferenceEntity?.Name ?? f.ReferenceChoiceSet?.Name ?? f.ChoiceSetName ?? "", ...flags, ...more].filter(Boolean).join(", ")}${f.DefaultValue ? ` default=${f.DefaultValue}` : ""}${f.Description ? ` note="${one(f.Description)}"` : ""}`, line: 0, must: true, path: [...inside, "Fields", i], texts: jsonTexts("default", f.DefaultValue) });
  }
  lines.push(...[inner.Data ?? []].flat().map((v, i) => ({ depth: 1, text: `value ${v.Name}${v.DisplayName && v.DisplayName !== v.Name ? ` "${v.DisplayName}"` : ""}`, line: 0, must: true, path: [...inside, "Data", i], texts: v.DisplayName ? [String(v.DisplayName)] : [] })));
  return lines;
}

const COMMENT_OUT = /<(\/?)(?:[\w.-]+:)?CommentOut(?:\s+[^\s=/>]+\s*=\s*(?:"[^"]*"|'[^']*'))*\s*(\/?)>/g;
const CS_COMMENT = /"""[^]*?"""|@"(?:[^"]|"")*"|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|\/\*[^]*?\*\/|\/\/[^\n]*/g;
const blank = (text) => "\n".repeat(breaks(text));
/** A source without the activities and the comments that are switched off, each line where it was. */
function withoutDisabled(source, ext) {
  if (ext === ".cs") return source.replace(CS_COMMENT, (token) => (/^\/[/*]/.test(token) ? blank(token) || " " : token));
  const text = source.replace(/<!--[^]*?-->/g, blank);
  let out = "", at = 0, from = 0, depth = 0;
  for (const m of text.matchAll(COMMENT_OUT)) {
    if (m[2]) continue;
    if (!m[1]) { if (!depth++) from = m.index; } else if (depth && !--depth) { const end = m.index + m[0].length; out += text.slice(at, from) + blank(text.slice(from, end)); at = end; }
  }
  return out + text.slice(at);
}
const liveTexts = new Map();
/** What a XAML or C# file does: its text without what is switched off. Any other file's text. */
function live(file) {
  const ext = path.extname(file).toLowerCase();
  if (ext !== ".xaml" && ext !== ".cs") return textOrNone(file);
  if (!liveTexts.has(file)) liveTexts.set(file, withoutDisabled(textOrNone(file), ext));
  return liveTexts.get(file);
}

const INVOKED = /(?<!\w)WorkflowFileName\s*=\s*"([^"]*)"|<([\w:]+)\.WorkflowFileName\s*>([^]*?)<\/\2\.WorkflowFileName\s*>|(?<!\w)FileName="([^"]+\.xaml)"/g;
const CODED = /(?<![\p{L}\p{N}_])(?:workflows\.([\p{L}\p{M}\p{N}_]+)\s*\(|RunWorkflow(?:Async)?\s*\(\s*(@?"(?:[^"\\\n]|\\.)*"(?=\s*[,)])|[^,)]+))/gu;
const PLAIN_TEXT = /^@?"((?:[^"]|"")*)"$/;
/** The workflows a file calls: {path | name, said, line}, by its path, by its `name` in code, or neither when the call computes it. */
function callsIn(file) {
  const text = live(file), coded = /\.cs$/i.test(file), found = [];
  let line = 1, at = 0;
  for (const m of text.matchAll(coded ? CODED : INVOKED)) {
    for (; at < m.index; at++) if (text[at] === "\n") line++;
    if (coded && m[1]) { found.push({ name: m[1], said: `workflows.${m[1]}`, line }); continue; }
    const element = m[3], expression = coded || /<(?:[\w.-]+:)?(?:CSharp|VisualBasic)Value\b/.test(element ?? "");
    const given = coded ? m[2].trim() : decode(m[1] ?? m[4] ?? element.match(/\b(?:ExpressionText|Value)="([^"]*)"/)?.[1] ?? element.replace(/<[^>]*>/g, "")).trim();
    if (!given || given === "{x:Null}") continue;
    const code = expression ? given : isExpression(given) ? given.slice(1, -1).trim() : null, own = code === null ? given : code.match(PLAIN_TEXT)?.[1];
    found.push(own === undefined ? { said: code, line } : { path: plainPath(own), said: own, line });
  }
  return found;
}

/** The project's files, the ones its entry points reach first and in call order; and what it names that is not among them: the entry
 *  points of its manifest ABSENT, the calls LOST, the calls COMPUTED at run time, each call {said, file, line}. META: its manifest. */
function callOrder(dir, files, meta) {
  const key = (p) => plainPath(p).toLowerCase();
  const byName = new Map(files.map((f) => [key(posix(path.relative(dir, f))), f]));
  const source = files.filter((f) => /\.(xaml|cs)$/i.test(f)), infos = [meta.designOptions?.fileInfoCollection ?? []].flat();
  const byIdentifier = new Map(source.map((f) => [path.parse(f).name.normalize("NFC").replace(/[^\p{L}\p{M}\p{N}_]/gu, "_").toLowerCase(), f]).reverse());
  const named = [meta.main, meta.globalHandler, ...infos.map((f) => f.executionTemplatePath), ...(meta.entryPoints ?? []).map((e) => e?.filePath), ...infos.filter((f) => f.testCaseType === "TestCase").map((f) => f.fileName)].filter((p) => typeof p === "string" && p.trim());
  const starts = [...new Set(named.map((p) => byName.get(key(p))).filter(Boolean))], absent = [...new Set(named.filter((p) => !byName.has(key(p))))];
  const library = meta.designOptions?.outputType === "Library", among = (list) => new Set(listed(list).map((p) => byName.get(key(p))).filter(Boolean));
  const inside = among(meta.designOptions?.libraryOptions?.privateWorkflows), unpacked = among(meta.designOptions?.processOptions?.ignoredFiles);
  const declares = source.filter((f) => /\.cs$/i.test(f)).flatMap((f) => [...live(f).matchAll(/^[^/"\n]*\b(?:class|record|struct|enum|interface)\s+([\p{L}\p{M}\p{N}_]+)/gmu)].map((m) => [m[1].normalize("NFC"), f]));
  const calls = new Map(source.map((f) => [f, callsIn(f)])), calleeOf = (c) => (c.path !== undefined ? byName.get(c.path.toLowerCase()) : c.name && byIdentifier.get(c.name.normalize("NFC").toLowerCase()));
  const uses = (file) => {
    if (!declares.length) return [];
    const words = new Set(live(file).replace(/\.cs$/i.test(file) ? /^\s*(using (static )?[\w.]+( = [^;(]+)?;|namespace .*)$/gm : /$^/, "").normalize("NFC").match(/[\p{L}\p{M}\p{N}_]+/gu));
    return declares.filter(([type, f]) => f !== file && words.has(type)).map(([, f]) => f);
  };
  const order = [], reached = new Set();
  const visit = (file) => { if (reached.has(file)) return; reached.add(file); order.push(file); [...(calls.get(file) ?? []).map(calleeOf).filter(Boolean), ...uses(file)].forEach(visit); };
  starts.forEach(visit);
  const rest = source.filter((f) => !reached.has(f));
  const unmet = [...order, ...rest].flatMap((file) => (calls.get(file) ?? []).filter((c) => !calleeOf(c)).map((c) => ({ ...c, file })));
  return { order: [...order, ...rest], starts, unreached: library || !starts.length ? [] : rest, offered: library ? [...order, ...rest].filter((f) => !inside.has(f) && !unpacked.has(f)) : [], inside, unpacked, library, absent,
    lost: unmet.filter((c) => c.path !== undefined || c.name), computed: unmet.filter((c) => c.path === undefined && !c.name) };
}

const CODE = /\.(xaml|cs|py|tsx?|m?js|flow|bpmn|case|vb|sql)$|^(agent|resource|Workflow|caseplan|uipath|langgraph)\.json$/;

function readFile(file, entry, workflows) {
  if (/\.uipx$/i.test(file)) {
    const solution = parseJson(readSource(file)) ?? {};
    return [`SolutionId: ${solution.SolutionId ?? "none"}`, ...[solution.Projects ?? []].flat().map((p) => `project ${p?.ProjectRelativePath} (${p?.Type})`)].map((text) => ({ depth: 0, text, line: 0, must: false }));
  }
  if (posix(file).includes("/solution_folder/") && file.endsWith(".json")) { const resource = parseJson(readSource(file))?.resource; return !resource ? [] : /^process$/i.test(resource.kind) ? readProcessRecord(resource) : PROJECT_RECORDS.test(resource.kind) ? [] : readRecord(resource); }
  if (/^tsconfig[\w.]*\.json$/.test(path.basename(file))) return [];  // compiler options
  if (/\.entity$/.test(file)) return [{ depth: 0, text: "(an entity's definition: the solution's record of the entity gives its fields. Without that record, open this file)", line: 0, must: false }];
  const compiled = file.match(/^(.*\.(?:flow|bpmn|case))\.ts$/);  // the builder form of a file the project also holds
  if (compiled && compiledForm(file, path.basename(compiled[1]))) return [];
  if (/^(AGENTS|CLAUDE)\.md$/i.test(path.basename(file)) && (fs.statSync(file).size < 40 || readSource(file).includes(GENERATED_NOTE))) return [];
  const lines = parseFile(file, entry, workflows);
  if (!lines || CODE.test(path.basename(file)) || lines.length <= MAX_ROWS || fs.statSync(file).size < DATA_FILE) return lines;
  return [...lines.slice(0, MAX_ROWS), { depth: 0, text: `(${lines.length - MAX_ROWS} more lines: a data file of ${kb(fs.statSync(file).size)})`, line: lines[MAX_ROWS].line, end: lines.at(-1).line, must: true }];
}

function parseFile(file, entry, workflows = "") {
  const ext = path.extname(file).toLowerCase(), base = path.basename(file);
  if (base === "project.json") return readManifest(readSource(file));
  if (/^settings-\w+\.json$/.test(base)) return readSettings(readSource(file), workflows);
  if (ext === ".xaml") return readXaml(readSource(file), entry);
  if (ext === ".xlsx" || ext === ".xlsm") return readWorkbook(fs.readFileSync(file));
  if (/^(package|entry-points|operate)\.json$|\.uiproj$/.test(base)) return readJson(readSource(file), file).map((l) => ({ ...l, must: false }));
  if (base === "bindings_v2.json" && !json(file).resources?.length) return /\b(QueueType|QueueName|AssetName|CredentialName|StorageBucketName|ProcessName)=/.test(workflows) ? [{ depth: 0, text: "no resource is declared: each queue, asset, bucket or process is found by its name alone", line: 0, path: [], must: true }] : [];
  if (ext === ".json" || ext === ".flow" || ext === ".case") return readJson(readSource(file), file);
  if (TEXT_KINDS.has(ext)) {
    const lines = readText(readMasked(file).replace(/<bpmndi:BPMNDiagram[^]*<\/bpmndi:BPMNDiagram>|<dmndi:DMNDI>[^]*<\/dmndi:DMNDI>|^[^\S\n]*<bpmn:(incoming|outgoing)>.*$/gm, (cut) => "\n".repeat(breaks(cut))), ext);
    if (ext === ".csv" && lines.length > MAX_ROWS) return [...lines.slice(0, MAX_ROWS), { depth: 0, text: `(${lines.length - MAX_ROWS} more rows)`, line: lines[MAX_ROWS].line, end: lines.at(-1).line, must: true }];
    if (ext === ".css") {  // how a screen looks: its named colours and sizes, and any text it adds
      const own = lines.filter((l) => /^\s*--[\w-]+:|content:\s*["'][^"']*\p{L}/u.test(l.text)).map((l) => ({ ...l, end: l.line, must: /content:/.test(l.text) }));
      return [...own, { depth: 0, text: `(${lines.length - own.length} more lines of style)`, line: 0, must: false }];
    }
    return ABOUT_PROJECT.test(base) || base === "pyproject.toml" ? lines.map((l) => ({ ...l, must: false })) : lines;
  }
  return null;
}

/** Main.xaml is a state machine beside the framework's own workflows. */
const isFramework = (dir, files) => files.some((f) => /^(Framework\/)?SetTransactionStatus\.xaml$/i.test(posix(path.relative(dir, f)))) &&
  files.some((f) => /^main\.xaml$/i.test(path.basename(f)) && textOrNone(f).includes("<StateMachine"));

const SHIPPED = 'The framework as shipped, true of every line "as in the template"';

const oneLine = (text) => masked(text).replace(/(?<!\s)\s*[\r\n]\s*/g, " ⏎ ");  // a line break would start a line with a number of its own
const UNREAD_WHY = / KB\): /;
const whyUnread = (e) => (e instanceof Unreadable ? e.message : `damaged, or of another kind than its name says (${e.code ?? e.name})`);

/** The record of a numbered line: where it stands in the source, and its texts. */
const record = (l, file, name) => ({ file: posix(file), name, line: l.line, end: l.end, also: l.also, path: l.path, cells: l.cells?.map(([at, text]) => [at, masked(text)]), text: oneLine(l.text), texts: l.texts?.map(masked).filter((t) => !t.includes(HIDDEN)), table: l.table });

/** Writes FILES as the reading at TARGET; numbers continue from INDEX, which records what each stands for. SEEN: the readings that hold a
 *  file already. OBJECTS: the Object Repository's folder. Returns its size, by file the numbers of its lines, `first` to `last`, how many
 *  files it HOLDS and the ones UNREAD with the reason. */
function writeReading(target, title, files, base, index, seen, framework, objects = path.join(base, ".objects")) {
  const text = [`# ${oneLine(title)}`, ""], spans = new Map();
  const unread = [], repeated = [], tests = [];
  let holds = 0;
  const workflows = files.filter(({ file }) => file.endsWith(".xaml")).map(({ file }) => live(file).replace(/xmlns:\w+="[^"]*"|<AssemblyReference>[^<]*|<x:String[^>]*>[^<]*/g, "")).join("\n");
  let shipped = framework;
  for (const { file, note } of files) {
    const name = posix(path.relative(base, file));
    if (shipped && file.endsWith(".xaml")) {
      shipped = false;
      text.push(`## ${SHIPPED}`);
      for (const t of templateLines().behaviour) { index.push({ file: SHIPPED, line: 0, text: t, name: SHIPPED }); text.push(`${index.length} ${t}`); }
      text.push("");
    }
    spans.set(file, { first: index.length + 1, last: index.length });
    if (files.length > 1 && UNIT_TEST.test(name)) { tests.push(file); continue; }
    let lines = null, size = "", key = "";
    try {
      size = kb(fs.statSync(file).size);
      if (isRead(file)) {
        if (fs.statSync(file).size > constants.MAX_STRING_LENGTH) throw new Unreadable("too large to read as text");
        const entry = note === "entry point" || note === "public workflow", folded = framework && TEMPLATE_PART.test(name.toLowerCase());
        // Two files are one when they read alike: what the lines depend on beside the file's bytes is in the key. Settings and
        // bindings also depend on the project's workflows: settings are compared by their lines, bindings speak of their own project.
        const byLines = /^settings-\w+\.json$/.test(path.basename(file));
        if (byLines) key = [path.basename(file), ...(lines = readFile(file, entry, workflows)).map((l) => l.text)].join("\n");
        else if (path.basename(file) !== "bindings_v2.json") key = [path.basename(file), entry, folded, createHash("sha1").update(fs.readFileSync(file)).digest("hex")].join("|");
        if (seen.has(key)) { repeated.push({ name, as: seen.get(key).title, here: seen.get(key).base === base, acts: seen.get(key).told && !SETS_UP.test(name) && !(framework && /^Tests\//i.test(name)) }); holds++; continue; }
        lines ??= readFile(file, entry, workflows);
        if (lines && folded) lines = againstTemplate(name, lines);
      }
    } catch (e) { unread.push(`${name} (${size}): ${whyUnread(e)}`); continue; }
    if (!lines) { unread.push(`${name} (${size})`); continue; }
    holds++;
    if (!lines.length) continue;
    if (key) seen.set(key, { title, base, told: lines.some((l) => l.must) });
    const notes = [note, encodings.has(file) ? `read as ${encodings.get(file)}: it is not UTF-8` : ""].filter(Boolean).join("; ");
    text.push(`## ${name}${notes ? ` (${notes})` : ""}`);
    for (const l of lines) {
      const pad = " ".repeat(l.depth);
      if (!l.must) { text.push(`   ${pad}${oneLine(l.text)}`); continue; }
      index.push(record(l, file, name));
      text.push(`${index.length} ${pad}${oneLine(l.text)}`);
    }
    spans.get(file).last = index.length;
    text.push("");
  }
  const repository = objects ? readObjects(objects) : [];
  if (repository.length) text.push("## Object Repository", ...repository.map((l) => `   ${" ".repeat(l.depth)}${oneLine(l.text)}`), "");
  if (repeated.length) text.push(`Files another reading already holds: ${repeated.map((r) => `${r.name} (as in ${r.as.split(" (")[0]})`).join("; ")}`, "");
  const untold = tests.length ? `unit tests not read: ${tests.length} ${tests.length === 1 ? "file" : "files"}, ${kb(tests.reduce((n, f) => n + fs.statSync(f).size, 0))}` : "";
  if (untold) text.push(`${untold[0].toUpperCase()}${untold.slice(1)}. Look one up in the source for what the code leaves unclear.`, "");
  if (unread.length) text.push("## Files not read here", ...unread.map((u) => `   ${u}`), "");
  fs.writeFileSync(target, text.join("\n"), "utf8");
  return { size: fs.statSync(target).size, spans, holds, unread, untold, repeated: repeated.filter((r) => r.acts) };
}

const SETS_UP = /(^|\/)(\.settings\/|project\.(json|uiproj)$|package\.json$|pyproject\.toml$)/i;  // settings and manifests: what each project has of its own

const TAKES = "takes queue items", ADDS = "adds queue items", LOOPS = "loops over rows, files, mails or a list";
const PER_ITEM = [[TAKES, /<(?:\w+:)?Get(QueueItem|TransactionItem|QueueItems)\b|\.Get(TransactionItem|QueueItems?)\(|queue\.(get|wait)|GetNextItem/i], [ADDS, /<(?:\w+:)?(Bulk)?Add(Queue|Transaction)Items?\b|\.Add(QueueItem|TransactionItem)\(|BulkAddQueueItems/],
  [LOOPS, /<(?:\w+:)?(?:(?:Parallel)?ForEach\w*|(?:Interruptible)?(?:Do)?While)\b|\bforeach\s*\(|core\.logic\.(?:loop|dowhile)|multiInstanceLoopCharacteristics/i]];
/** The same in a rendering, whose words are another tool's. */
const RENDERED = [[TAKES, /\b(?:get|take|fetch)\w*\W+(?:the\W+)?(?:next\W+)?(?:work\W?)?(?:queue|transaction)\W?items?\b|GetNextItem/i], [ADDS, /\b(?:bulk\W?)?(?:add|insert|create)\w*\W+(?:\w+\W+)?(?:work\W?)?(?:queue|transaction)\W?items?\b|\badd\w*\W+to\W+(?:the\W+)?(?:work\W?)?queue\b/i],
  [LOOPS, /\bfor\W?each\b|\bfor every\b|\bloops?\b|^[\W\d]*(?:do\W?)?(?:while|until|repeat)\b/i]];

/** Gives each reading a file name no other has, on a file system that ignores case too, and none the script or the lead agent uses. */
function fileNames(...reserved) {
  const taken = new Set(reserved);
  return (name) => {
    const plain = name.normalize("NFC").replace(/[^\p{L}\p{M}\p{N}_.-]+/gu, "-") || "project";
    let own = plain;
    for (let i = 2; taken.has(own.toLowerCase()) || /(^|-)left-out$|-(check|changed)-\d+-\d+$/i.test(own); i++) own = `${plain}-${i}`;
    taken.add(own.toLowerCase());
    return `${own}.txt`;
  };
}

const isFolder = (p) => fs.existsSync(p) && fs.statSync(p).isDirectory();
const folderOf = (p) => (isFolder(p) ? path.resolve(p) : path.dirname(path.resolve(p)));
/** Every file under DIR but those under OWN, the readings' folder; LINKS takes what is not entered. */
function* allFiles(dir, own, links) {
  for (const entry of entriesOf(dir)) {
    const full = path.join(dir, entry.name);
    if (entry.isSymbolicLink() || (entry.isDirectory() && /^(\.git|node_modules)$/.test(entry.name))) links.push(full);
    else if (!entry.isDirectory()) yield full;
    else if (samePath(full) !== own) yield* allFiles(full, own, links);
  }
}

/** The files GIVEN names, a folder's own in the order of their names, `Task 2` before `Task 10`: a command line cannot name some hundred files. */
function filesOf(given, out) {
  return [...new Set(given.map((p) => path.resolve(p)).flatMap((p) => {
    if (!isFolder(p)) {
      if (fs.existsSync(p) && samePath(fs.realpathSync.native(path.dirname(p))) === samePath(fs.realpathSync.native(out))) fail(`${posix(p)} lies in the --out folder: write the readings to another folder`);
      return [p];
    }
    const links = [], inOrder = [...allFiles(p, folderInside(p, out), links)].sort((a, b) => posix(a).localeCompare(posix(b), undefined, { numeric: true }));
    if (links.length) console.log(`Not read, links and the folders of git and node: ${links.map(posix).join(", ")}`);
    if (!inOrder.length) fail(`${posix(p)} holds no file`);
    return inOrder;
  }))];
}

/** Readings of other tools' renderings or of documents, one per file. */
function readGiven(given, base, args, out, index, readings) {
  const nameFor = fileNames();
  for (const file of given) {
    const from = index.length + 1;
    let lines;
    try {
      lines = args.document ? readDocument(file) : readText(maskText(readSource(file), path.extname(file).toLowerCase())).map((l) => ({ ...l, texts: undefined }));
    } catch (e) { console.log(`${posix(file)}: not read, ${e.code === "ENOENT" ? "no such file" : whyUnread(e)}`); continue; }
    const target = path.join(out, nameFor(path.parse(file).name));
    if (path.resolve(target) === file) fail(`${file} is in the working folder itself: write the readings to another folder`);
    const name = posix(path.relative(base, file)), taken = args.document && /\.(pdf|docx)$/i.test(file);  // no text file: a line number would point nowhere
    const text = lines.map((l) => {
      if (!l.must) return `   ${oneLine(l.text)}`;
      index.push({ ...record(l, file, name), ...(taken ? { line: 0, end: undefined } : {}), table: l.table && `${file} ${l.table}` });
      return `${index.length} ${oneLine(l.text)}`;
    });
    readings.push(path.basename(target));
    fs.writeFileSync(target, `${text.join("\n")}\n`, "utf8");
    const pictures = args.document ? countPictures(file) : 0;
    console.log(`${posix(target)}${name === path.basename(file) ? "" : ` (${name})`}: lines ${from}-${index.length}, ${kb(fs.statSync(target).size)}${encodings.has(file) ? `, read as ${encodings.get(file)}: it is not UTF-8` : ""}${pictures ? `, ${pictures} picture(s) it cannot hold: look at them in the document` : ""}${args.document && index.length < from ? ", no text: a scan, read its pages as images" : ""}`);
    if (args.document) continue;
    const works = RENDERED.map(([what, sign], k) => [what, index.flatMap((l, i) => (i >= from - 1 && (sign.test(l.text) || PER_ITEM[k][1].test(l.text)) ? [i + 1] : []))]).filter(([, list]) => list.length);
    if (works.length) console.log(`  work per item: ${works.map(([what, list]) => `${what} in ${ranges(list)}`).join("; ")}`);
  }
  if (!readings.length) fail("No file could be read");
}

/** The folder of the readings where it lies inside ROOT, as the walk will meet it. */
function folderInside(root, out) {
  const inner = path.relative(fs.realpathSync.native(root), fs.realpathSync.native(out));  // native: a folder's short name on Windows is the same folder
  if (!inner) fail("--out is the source folder itself: write the readings to another folder");
  return inner.split(path.sep)[0] === ".." || path.isAbsolute(inner) ? null : samePath(path.join(root, inner));
}

const numbersOf = (from, to) => (to < from ? "no numbered line" : `lines ${from}-${to}`);

function cmdRead(args) {
  const out = args.out ?? fail("read needs --out <WORK_DIR>");
  const index = [], seen = new Map(), readings = [], sources = [], failures = [], twice = [];
  const earlier = ownFile(path.join(out, "lines.json"))?.readings ?? [], before = readingIn(out);
  const named = args.rendering ?? args.document;
  if (named) {
    if (!named.length) fail(`--${args.rendering ? "rendering" : "document"} needs <FILE> or <FOLDER>`);
    fs.mkdirSync(out, { recursive: true });
    readGiven(filesOf(named, out), folderOf(named[0]), args, out, index, readings);
  } else {
    let root = path.resolve(args._[0] ?? fail("read needs <SOURCE_ROOT>")), single = null;  // a workflow file alone is a project of one file
    if (!fs.existsSync(root)) fail(`${root} does not exist`);
    if (fs.statSync(root).isFile()) {
      if (!/\.uipx$/i.test(root) && !MANIFESTS.includes(path.basename(root))) single = root;
      root = path.dirname(root);
    }
    fs.mkdirSync(out, { recursive: true });
    ownFolder = folderInside(root, out);
    let total = 0, holds = 0;
    const unread = [], left = [], { projects, missing, outside } = single ? { projects: [root], missing: [], outside: [] } : findProjects(root, left), apart = new Set(projects);
    const metaOf = new Map(projects.map((dir) => [dir, single ? {} : json(path.join(dir, "project.json"))]));
    const nameOf = (dir) => oneLine(String(single ? path.parse(single).name : metaOf.get(dir).name ?? json(path.join(dir, "project.uiproj")).Name ?? path.basename(dir)));
    if (args.project) {
      const names = projects.map(nameOf), unknown = args.project.filter((n) => !names.includes(n));
      if (unknown.length || !args.project.length) fail(`${unknown.length ? `No project is named ${unknown.join(", ")}` : "--project needs NAME"}. The projects here: ${names.join(", ")}`);
    }
    const loose = projects.includes(root) ? [] : [...walkFiles(root, { apart })], nameFor = fileNames(...(loose.length ? ["solution"] : []));
    const addSources = (files, base, project, spans, entries = []) => sources.push(...files.map((f) => ({ path: posix(path.relative(root, f)), own: posix(path.relative(base, f)), project, entry: entries.includes(f), ...spans.get(f) })));  // `first` to `last`: its numbers, none when last < first
    if (missing.length) console.log(`The solution lists projects that are not here: ${missing.join(", ")}`);
    if (outside.length) {
      let wide = root;
      while (!outside.every(([, dir]) => within(samePath(wide), samePath(dir))) && path.dirname(wide) !== wide) wide = path.dirname(wide);
      console.log(`The solution lists projects outside the source folder, not read: ${outside.map(([p]) => p).join(", ")}. To read them too, run read on the folder that holds them all: ${posix(wide)}`);
    }
    if (loose.length && !args.project) {
      const target = path.join(out, "solution.txt"), from = index.length + 1;
      const { size, spans, ...rest } = writeReading(target, "Solution: what its projects share", loose.sort((a, b) => b.endsWith(".uipx") - a.endsWith(".uipx")).map((file) => ({ file, note: "" })), root, index, seen, false);
      if (index.length >= from || size > 200) {
        total += size;
        readings.push(path.basename(target));
        console.log(`Solution: ${numbersOf(from, index.length)}, ${kb(size)} -> ${posix(target)}`);
      } else fs.rmSync(target);
      holds += rest.holds;
      unread.push(...rest.unread);
      addSources(loose, root, "", spans);
    }
    for (const dir of projects) {
      const meta = metaOf.get(dir), name = nameOf(dir), fileName = nameFor(name);
      if (args.project && !args.project.includes(name)) continue;
      const files = single ? [single] : [...walkFiles(dir, { apart: new Set(projects.filter((d) => d !== dir)) })];
      const settings = files.filter((f) => posix(path.relative(dir, f)).startsWith(".settings/"));
      const kept = files.filter((f) => !settings.includes(f));
      const { order, starts, unreached, library, offered, inside, unpacked, absent, lost, computed } = callOrder(dir, kept, single ? { main: path.basename(single) } : meta);
      if (!single && fs.existsSync(path.join(dir, "project.json"))) SKIP_META.forEach((n) => { const i = kept.findIndex((f) => path.basename(f) === n && path.dirname(f) === dir); if (i >= 0) kept.splice(i, 1); });
      const first = kept.filter((f) => MANIFESTS.includes(path.basename(f)) || /^readme/i.test(path.basename(f)) || posix(f).endsWith(`/.claude/${PROJECT_CONTEXT}`));
      const rest = kept.filter((f) => !order.includes(f) && !first.includes(f));
      const release = settings.filter((f) => posix(f).includes("/Release/"));
      const from = index.length + 1, target = path.join(out, fileName);
      const unused = computed.length ? "no entry point reaches it by its name" : "no entry point reaches it";
      const { size, spans, ...told } = writeReading(target, `${name} (${single ? path.basename(single) : posix(path.relative(root, dir)) || "."})`,
        [...first, ...(release.length ? release : settings), ...order, ...rest].map((file) => ({ file, note: unpacked.has(file) ? "left out of the package" : inside.has(file) ? "private workflow" : starts.includes(file) ? "entry point" : offered.includes(file) && file.endsWith(".xaml") ? "public workflow" : unreached.includes(file) ? unused : "" })), dir, index, seen, isFramework(dir, order), single ? null : undefined);
      total += size;
      holds += told.holds;
      unread.push(...told.unread);
      failures.push(...told.unread.filter((u) => UNREAD_WHY.test(u)).map((u) => `${name} ${u}`));
      readings.push(path.basename(target));
      addSources(kept, dir, posix(path.relative(root, dir)), spans, library ? offered : starts.filter((f) => !unpacked.has(f)));
      const raw = kept.reduce((n, f) => n + (/\.(xaml|cs|flow|bpmn|json|py|ts|tsx)$/i.test(f) ? fs.statSync(f).size : 0), 0);
      const type = single ? "one file" : meta.designOptions?.outputType ?? json(path.join(dir, "project.uiproj")).ProjectType ?? "project";
      console.log(`${name}: ${type}, ${order.length} workflows, ${numbersOf(from, index.length)}, ${kb(size)} (from ${kb(raw)}) -> ${posix(target)}`);
      const works = PER_ITEM.map(([what, sign]) => [what, kept.filter((f) => /\.(xaml|cs|flow|bpmn)$/i.test(f) && sign.test(live(f))).map((f) => posix(path.relative(dir, f)))]).filter(([, list]) => list.length);
      if (told.untold) console.log(`  ${told.untold}`);
      if (told.repeated.length) {
        const own = `${name} (${posix(path.relative(root, dir)) || "."})`, plain = (title) => title.split(" (")[0];
        const both = (r) => (plain(r.as) === name ? [r.as, own] : [plain(r.as), name]);  // two projects of one name by their folders too
        console.log(`  numbered once, the same file standing elsewhere: ${told.repeated.map((r) => `${r.name} (${r.here ? "in this project" : both(r)[0]})`).join(", ")}`);
        twice.push(...told.repeated.filter((r) => !r.here).map((r) => ({ name: r.name, in: both(r) })));
      }
      if (works.length) console.log(`  work per item: ${works.map(([what, list]) => `${what} in ${list.join(", ")}`).join("; ")}`);
      if (order.length) console.log(`  ${library ? `a library: each of its ${offered.length} public workflows is an entry${inside.size ? `; private: ${[...inside].map((f) => posix(path.relative(dir, f))).join(", ")}` : ""}` : `entry points: ${starts.map((f) => posix(path.relative(dir, f))).join(", ") || "none declared"}`}`);
      if (unpacked.size) console.log(`  left out of the package: ${[...unpacked].map((f) => posix(path.relative(dir, f))).join(", ")}`);
      const failed = told.unread.filter((u) => UNREAD_WHY.test(u)), other = told.unread.filter((u) => !UNREAD_WHY.test(u));
      if (failed.length) console.log(`  not read, open each yourself: ${failed.join("; ")}`);
      if (other.length) console.log(`  of a kind this script does not read: ${other.slice(0, 10).join(", ")}${other.length > 10 ? ` and ${other.length - 10} more, listed in the reading` : ""}`);
      if (absent.length) console.log(`  entry points the manifest names that are not here: ${absent.join(", ")}`);
      const calls = (list) => list.map((c) => `${one(oneLine(maskCode(c.said, /\.xaml$/i.test(c.file))), 200)} (${posix(path.relative(dir, c.file))} line ${c.line})`).join(", ");
      if (lost.length) console.log(`  invoked, not among the project's files: ${calls(lost)}`);
      if (computed.length) console.log(`  invoked by a name computed at run time: ${calls(computed)}`);
      if (unreached.length) console.log(`  no entry point reaches${computed.length ? " by name" : ""}: ${unreached.map((f) => posix(path.relative(dir, f))).join(", ")}${computed.length ? ". Any of them may be what a computed call above runs" : ""}`);
      liveTexts.clear();
    }
    if (!holds) {
      readings.forEach((r) => fs.rmSync(path.join(out, r)));
      fail(`Nothing in ${args._[0]} could be read${unread.length ? `: ${unread.join("; ")}` : ": it holds no file this script reads"}${left.length ? `. Not entered: ${left.map(([f, why]) => `${posix(path.relative(root, f)) || "."} (${why})`).join(", ")}` : ""}`);
    }
    if (left.length) console.log(`Folders not read, by the files in them this script could read: ${left.map(([f, why]) => `${posix(path.relative(root, f))} (${why})`).join(", ")}`);
    console.log(`${index.length} numbered lines, ${kb(total)} to read (about ${Math.round(total / 3500)}k tokens)`);
  }
  fs.writeFileSync(path.join(out, "lines.json"), JSON.stringify({ readings, sources, document: !!args.document, rendering: !!args.rendering, unread: failures, twice, lines: index }), "utf8");
  fs.writeFileSync(path.join(out, HASHES), JSON.stringify(Object.fromEntries([...new Set(index.map((l) => l.file))].filter(fs.existsSync).map((f) => [f, hashOf(f)]))), "utf8");
  const now = readingIn(out);
  if (before.size === now.size && [...now].every(([name, text]) => before.get(name) === text)) return;
  for (const old of earlier) if (!readings.includes(old) && fs.existsSync(path.join(out, path.basename(old)))) fs.rmSync(path.join(out, path.basename(old)));  // of a source read before
  for (const old of fs.readdirSync(out)) {
    if (/(^|-)trace\.json$|-(check|changed)-\d+-\d+\.txt$/.test(old)) fs.rmSync(path.join(out, old));
    else if (LEFT_OUT.test(old)) {
      fs.renameSync(path.join(out, old), path.join(out, `${old}.old`));
      console.log(`${old} gave its reasons by the line numbers of an earlier reading and no longer applies: it is now ${old}.old. Write the reasons that still hold again, with the numbers of this reading`);
    }
  }
  if (before.size) console.log("The source does not read as it did before: the references {@…} a genome being written already holds are the earlier reading's numbers. Write them again with the numbers of this reading");
}

const HASHES = "files.json";  // apart from lines.json: a file can change without reading otherwise
const hashOf = (file) => createHash("sha1").update(fs.readFileSync(file)).digest("hex");

/** The reading a working folder holds, each of its files' text by its name; empty when it holds none. */
function readingIn(work) {
  const names = ownFile(path.join(work, "lines.json"))?.readings;
  return new Map(names ? ["lines.json", ...names].map((name) => path.join(work, path.basename(name))).filter(fs.existsSync).map((file) => [path.basename(file), fs.readFileSync(file, "utf8")]) : []);
}

const LEFT_OUT = /(^|-)left-out\.txt$/;

// --- Show and trace -----------------------------------------------------------------

export function lineSet(spec, max, where, wrong = (message) => console.log(message)) {
  const found = [];
  for (const part of spec.split(",").map((s) => s.trim()).filter(Boolean)) {
    const m = part.match(/^(\d+)(?:\s*[-–]\s*(\d+))?$/);
    if (!m) { wrong(`Unreadable reference "${part}" in ${where}`); continue; }
    const from = +m[1], to = +(m[2] ?? m[1]);
    if (from < 1 || to > max || from > to) { wrong(`No such lines ${part} in ${where}: the source has 1-${max}`); continue; }
    for (let i = from; i <= to; i++) found.push(i);
  }
  return found;
}

/** A file this script wrote, or null when it is cut short. */
const ownFile = (file) => { try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch { return null; } };
const loadIndex = (work) => { const f = path.join(work, "lines.json"); return (fs.existsSync(f) ? ownFile(f) : fail(`${f} is missing: run \`read\` first`)) ?? fail(`${f} is damaged: run \`read\` again`); };

const SHOWN = 20000;  // characters of one source line: past it, embedded data
const SHOWN_LINES = 400;  // of what stands behind one number

/** The value a line's PATH leads to in a parsed JSON file, through JSON held in a string too. */
const follow = (data, steps) => steps.reduce((v, step) => (typeof v === "string" ? parseJson(v) : v)?.[step], data);
const spelled = (steps) => steps.map((s) => (typeof s === "number" ? `[${s}]` : /^\w+$/.test(s) ? `.${s}` : `[${JSON.stringify(s)}]`)).join("").replace(/^\./, "") || "the whole file";

/** The lines of ROWS an element stands on, without the elements in it that have a number of their own: those are named instead. */
function ownLines(l, rows, inside) {
  const out = [];
  for (let at = l.line; at <= l.end; at++) {
    const next = inside.filter((x) => x.line === at && x.line > l.line && x.end < l.end).sort((a, b) => b.end - a.end)[0];
    if (!next) { out.push(`L${at}: ${rows[at - 1] ?? ""}`); continue; }
    const count = next.end - at + 1, held = ranges(inside.filter((x) => x.line >= at && x.end <= next.end).map((x) => x.n));
    out.push(`… L${at}${count > 1 ? `-L${next.end}` : ""}, ${count} ${count === 1 ? "line" : "lines"}: ${/^\d+$/.test(held) ? "number" : "numbers"} ${held}`);
    at = next.end;
  }
  return out;
}

function cmdShow(args) {
  const [work, spec] = args._;
  if (!work || !spec) fail("show needs <WORK_DIR> <LINES>");
  const { lines: index, document, rendering } = loadIndex(work), opened = new Map(), hashes = ownFile(path.join(work, HASHES)) ?? {};
  const open = (file, kind, get) => { const key = `${kind} ${file}`; if (!opened.has(key)) opened.set(key, get(file)); return opened.get(key); };
  const what = rendering ? " (the rendering, not the source: open the source it was made from for what it leaves out)" : document ? " (the document's text as read, not its page)" : "";
  let last = "";
  for (const n of lineSet(spec, index.length, "the request")) {
    const l = index[n - 1];
    if (l.file !== last) {
      console.log(`== ${last = l.file}${what}`);
      if (hashes[l.file] && fs.existsSync(l.file) && hashOf(l.file) !== hashes[l.file]) console.log("CHANGED since it was read: these can be other lines than the ones numbered. Run read again");
    }
    let shown;
    try {
      if (l.cells) shown = l.cells.flatMap(([at, text]) => `${at}: ${text}`.split(/\r?\n/));
      else if (l.path) {
        const v = follow(open(l.file, "json", (f) => parseJson(readSource(f))), l.path);
        shown = [`${spelled(l.path)}:`, ...(typeof v === "string" ? v : (JSON.stringify(v, null, 2) ?? "").replace(/"(-?\d[\d.eE+-]*)"/g, (text, n) => (spelledNumbers.has(n) ? n : text))).split(/\r?\n/)];
      } else if (l.line) {
        const rows = open(l.file, "text", (f) => readMasked(f).split(/\r?\n/));
        const inside = /\.xaml$/i.test(l.file) ? open(l.file, "numbers", (f) => index.flatMap((x, i) => (x.file === f && x.line ? [{ n: i + 1, line: x.line, end: x.end }] : []))) : [];
        shown = [...(l.also ? [`L${l.also}: ${rows[l.also - 1] ?? ""}`] : []), ...ownLines({ line: l.line, end: l.end ?? l.line }, rows, inside)];
      } else shown = [`${what ? "" : "(the reading's own words, no text of the file) "}${l.text}`];
    } catch (e) { shown = [`cannot be shown, the file has changed or is gone (${e instanceof Unreadable ? e.message : e.code ?? e.name}). The reading says: ${l.text}`]; }
    for (const t of shown.slice(0, SHOWN_LINES).map(masked)) console.log(`${n} ${t.length > SHOWN ? `${t.slice(0, SHOWN)}… (${t.length - SHOWN} more characters)` : t}`);
    if (shown.length > SHOWN_LINES) console.log(`${n} … (${shown.length - SHOWN_LINES} more lines${l.line ? `, to L${l.end}` : ""}: open the file for them)`);
  }
}

const BETWEEN = "\u0001";  // between two statements of one line: a statement can hold any printed character
const REFERENCE = /[ \t]*\{@\s*(\d[\d\s,–-]*)\}/g;
/** What looks like a reference and is none: `{@L12}`, `{@12` without its end. Nothing counts it, and nothing would remove it. */
const MISSPELT = /\{@\s*(?:lines?\s*|L|#)?\d[^}\n]{0,60}\}?/gi;
const WIDE = 15;  // lines: a statement on more of them says little of each
const CHECK_FILES = 2, CHECK_SIZE = 400_000;  // characters one reader can hold beside what it looks up
const CHECK_TASK = `Below is an automation's source, one numbered line per action, and under its lines the statements (S1, S2, …) of the
specification written from them. Someone will rebuild the automation from the statements alone, without the source.
Make two lists.

WRONG: a statement that claims something its lines do not do, or widens or narrows it; a line whose statements lose a
condition, an operand, a rounding, a boundary, a default, a wait, a count, an order, a literal text or format, or what is
done to which control or window; a line marked "left out" that changes what the automation does. Not wrong: plain words for a
control, an activity or a variable; no selector, designer name or type; a fact another statement carries; "as in the
template" lines.

UNSAID: what the lines mean together and no statement says, where the rebuilder would have to guess and could guess
otherwise. Take each workflow, page, task or component in turn and ask of it:
1. What it reads (a list, a file, a page, a field, an argument, a setting): what follows when that is empty, missing,
   malformed or in another form, or when there are several or more than one page of it?
2. What it never checks or does: a result or a status it ignores, a record or a file already there from an earlier run or
   item, a limit, an expiry, a further page?
3. What is left when it fails, runs again or ends: a window, a file, a value, a record, an item half done, a handler that
   still runs?
4. What it receives, holds or returns that nothing uses, and which values stay empty or at the value they start with?
5. How a text, a path, a number or a list is put together or compared, where another language would do it otherwise?
6. What a single line chooses without a word in its statements: which of two rows wins, what an empty value counts as,
   which errors a handler takes?
Follow a value into the workflow that is called and back to the caller. State the answer the lines give, never a question
or advice; where they give none, leave the point out.`;
const CHANGED_TASK = `The source lines whose statements changed since the last round, each with its statements. Does every statement say what
its lines do, and nothing they do not do?
`;
const UNSOURCED_HEADING = "Statements that name no source line";
const UNSOURCED_TASK = `Then say of each statement under "${UNSOURCED_HEADING}", at the end of this file, whether
the source says it, says otherwise or says nothing.`;
const instructions = (readings, unsourced) => `${CHECK_TASK}${unsourced ? `\n\n${UNSOURCED_TASK}` : ""}

The rest of the source may be judged from another file: nothing is missing because this one ends. Open ${readings}
for a workflow called from here, or a line you cannot judge.

Write no file and start no other agent. Reply with the two lists, one line per point, "<lines>: <the fact, as the specification should state it>",
the ones a rebuild is most likely to get wrong first, forty at most in the second.
`;

/** The genome files a trace covers: the file given, and for a process genome its component genomes. */
function genomeFiles(genome) {
  if (!genome || !fs.existsSync(genome)) fail(`${genome ?? "<GENOME.md>"} does not exist`);
  const folder = genome.replace(/\.md$/, "");
  return [genome, ...(fs.existsSync(folder) && fs.statSync(folder).isDirectory() ? fs.readdirSync(folder).filter((f) => f.endsWith("-genome.md")).sort().map((f) => path.join(folder, f)) : [])];
}

/** The statement a genome line makes: its text without its number, under its headings and the item it belongs to; a table row with its column names. */
function statement(lines, i) {
  const clean = (t) => t.replace(REFERENCE, "").trim();
  const cells = (t) => clean(t).replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
  let own = clean(lines[i]);
  const above = [];
  if (own.startsWith("|")) {
    let top = i;
    while (top > 0 && lines[top - 1].trim().startsWith("|")) top--;
    const names = cells(lines[top]);
    own = cells(lines[i]).map((c, k) => `${names[k] ?? ""}: ${c}`).join("; ");
    i = top;
  }
  for (let k = i - 1, depth = lines[i].match(/^\s*/)[0].length; k >= 0; k--) {
    if (/^#/.test(lines[k])) { above.unshift(lines[k].replace(/^#+\s*/, "").trim()); break; }
    const d = lines[k].match(/^\s*/)[0].length;
    if (lines[k].trim() && d < depth) { above.unshift(clean(lines[k]).slice(0, 120)); depth = d; }
  }
  return `[${above.join(" > ")}] ${own}`;
}

const BEHAVIOUR_SECTION = /^## (?:Workflow|Business Rules|Messages, Files and Reports|Error Handling)\b/;
const LISTED = /^\s*(?:\d+\.|[a-z]{1,2}\.|[-*])\s+\S/;  // a step, a substep, a rule or another bullet
const SOURCED_OR_DECIDED = /\{@|\*\[Inferred|\((?:ruling open:\s*|process\s+)?D\d+(?:\s*,\s*D\d+)*\)/;  // a guess has its mark, a decision its number
const STUB_OR_WITHDRAWN = /^\s*(?:\d+\.|[a-z]{1,2}\.|[-*])\s+(?:Withdrawn:|None\.|No business rules beyond|No error handling:)|\|\s*Withdrawn:/;
/** The statements of a genome file's LINES that say what the automation does and that nothing stands behind: [index, statement]. With a
 *  SCOPE of source lines, those in a step or a group of rules that rests on one of them: a closed genome holds no other references. */
function unsourcedStatements(lines, scope, max) {
  const found = [], blockOf = [], touched = new Set();
  lines.forEach((text, i) => {
    blockOf.push(/^#{2,} |^\d+\. /.test(text) ? i : blockOf[i - 1] ?? 0);
    if (scope && [...text.matchAll(REFERENCE)].some((m) => lineSet(m[1], max, "", () => {}).some((n) => scope.has(n)))) touched.add(blockOf[i]);
  });
  let inside = false, row = 0;  // of the table the line stands in: 1 its header, 2 the rule under it
  lines.forEach((text, i) => {
    row = text.trim().startsWith("|") ? row + 1 : 0;
    if (/^## /.test(text)) inside = BEHAVIOUR_SECTION.test(text);
    const states = row ? row > 2 && /[\p{L}\p{N}]/u.test(text) : LISTED.test(text);
    if (inside && states && !SOURCED_OR_DECIDED.test(text) && !STUB_OR_WITHDRAWN.test(text) && (!scope || touched.has(blockOf[i]))) found.push([i, statement(lines, i)]);
  });
  return found;
}

/** What a text spells out: its pieces with a word in them, cut at the values it inserts. */
const pieces = (text) => text.split(/\$?\{\{?[^{}]*\}\}?|⏎|\r?\n/).map((piece) => piece.replace(/""/g, '"').trim())
  .filter((t) => /\p{L}{2,}/u.test(t) && !/^<|^[a-z]+:\/\/schemas|^[\w.]+\.(xaml|dll)$|^(true|false|null|nothing|none)$/i.test(t));

/** The texts of a line only its printed form holds: what it quotes. A single quote or a backtick marks a name as often as a text. */
function quoted(line) {
  const found = [];
  for (const m of line.matchAll(/"((?:[^"]|"")*)"|[“„]([^”“]*)[”“]|(?<![\p{L}\d])'([^'\n]*)'(?![\p{L}\d])|`([^`\n]*)`/gu)) {
    const before = line.slice(0, m.index), text = m[1] ?? m[2] ?? m[3] ?? m[4];
    if (/(?:^|\s)(?:\w*[Dd]isplay\w*|note)=?$/.test(before) || (m[1] !== undefined && /^[A-Za-z]+ $/.test(before)) || (text === (m[3] ?? m[4]) && !TWO_WORDS.test(text))) continue;
    found.push(text);
  }
  return found;
}

const ranges = (list) => list.reduce((out, n) => { const last = out[out.length - 1]; if (last && last[1] === n - 1) last[1] = n; else out.push([n, n]); return out; }, []).map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(",");

/** A genome's level by its marker; none in a part's notes. */
const levelOf = (genome) => fs.readFileSync(genome, "utf8").match(/UIPATH-AUTOMATION-GENOME:\s*(\w+)/)?.[1];
const NO_MARKER = "the file has no `UIPATH-AUTOMATION-GENOME` line, the one its template opens with";

/** The strict check of the genome, its source references allowed for: its FAIL lines. A part's notes, traced by its lines, have none. */
function strictCheck(genome, args, references) {
  const level = levelOf(genome);
  if (!level) return args.lines && references ? { ok: true, text: "not run: the file holds notes, not a genome" } : { ok: false, text: `FAIL: not run, ${NO_MARKER}` };
  const extra = ["processes", "recordsets"].flatMap((name) => (args[name] ? [`--${name}`, args[name][0]] : []));
  const run = spawnSync(process.execPath, [fileURLToPath(new URL("check-genome.mjs", import.meta.url)), level, genome, "--profile", "strict", ...(references ? ["--source-references"] : []), ...(args.lines ? ["--part"] : []), ...extra], { encoding: "utf8" });
  return { ok: run.status === 0, text: run.status === 0 ? run.stdout.trim().replace(/^(OK) .*/m, "$1") : `${run.stdout}${run.stderr}`.trim() };
}

function readLeftOut(work, max) {
  const left = new Map();
  for (const file of fs.readdirSync(work).filter((f) => LEFT_OUT.test(f))) {
    for (const row of readSource(path.join(work, file)).split(/\r?\n/).filter((r) => r.trim())) {
      const [spec, ...reason] = row.split(":");
      if (!reason.join(":").trim()) { console.log(`${file} gives no reason for ${spec}`); continue; }
      lineSet(spec, max, file).forEach((n) => left.set(n, reason.join(":").trim()));
    }
  }
  return left;
}

/** A UiPath source's Source Map against its files: step-table paths that name no file, entry points no genome names. SCOPE: the
 *  numbers of a part, whose files' entry points alone are asked for. A path is written from the source's root or from its project's
 *  folder: where several projects hold it, it is the one's the genome file's other paths and references belong to. */
function checkPaths(held, files, scope, total) {
  const sources = held.map((f) => ({ ...f, path: f.path.normalize("NFC"), own: f.own.normalize("NFC") }));
  const texts = files.map((f) => fs.readFileSync(f, "utf8")).filter((t) => /UIPATH-AUTOMATION-GENOME|^### Steps\s*$/m.test(t));
  if (!texts.length) return true;  // notes, before the genome is written
  // a data set can be a table, or a file of the run outside the project: only a file of the project is looked for
  const isDataFile = (p) => !/^(?:[A-Za-z]:|[\\/]|\w+:\/\/|[%{<])/.test(p) && (isRead(p) || /[\\/]/.test(p));
  const holders =(name) => [(f) => f.path === name, (f) => f.own === name, (f) => f.path.endsWith(`/${name}`)].map((is) => sources.filter(is)).find((list) => list.length) ?? [];
  const missing = new Set(), named = new Set(), shared = new Set();
  for (const text of texts) {
    let inSteps = false;
    for (const row of text.split(/\r?\n/)) {
      if (/^#/.test(row)) inSteps = /^### Steps\s*$/.test(row);
      else if (inSteps && /^\|\s*\d/.test(row)) {
        const [, , objects = "", data = ""] = row.split(/(?<!\\)\|/), paths = (cell) => [...cell.matchAll(/`([^`]+\.\w+)`/g)].map((m) => m[1]);
        for (const p of [...paths(objects), ...paths(data).filter(isDataFile)].map(plainPath)) if (!holders(p).length) missing.add(p);
      }
    }
    const found = [...text.matchAll(/`([^`\n]+)`|\]\(([^)\s]+)\)/g)].flatMap((m) => { const t = plainPath(m[1] ?? m[2]); return [t, t.replace(/[:#(].*$/, "").trim(), ...t.split(/[\s,;]+/)]; });
    const several = [], projects = new Set([...text.matchAll(REFERENCE)].flatMap((m) => m[1].match(/\d+/g).map(Number)).flatMap((n) => sources.filter((f) => f.first <= n && n <= f.last).map((f) => f.project)));
    for (const token of new Set(found.filter((t) => /\.\w+$/.test(t)))) {
      const at = holders(token), from = at.length ? at : sources.filter((f) => token.endsWith(`/${f.path}`)).sort((a, b) => b.path.length - a.path.length).slice(0, 1);
      if (from.length === 1) { named.add(from[0].path); if (from[0].project) projects.add(from[0].project); } else if (from.length) several.push([token, from]);
    }
    for (const [token, from] of several) {
      const own = from.filter((f) => projects.has(f.project));
      if (own.length === 1) named.add(own[0].path); else if (from.some((f) => f.entry)) shared.add(token);
    }
  }
  const mine = (f) => { const first = Math.min(f.first, total); return !scope || [...scope].some((n) => n >= first && n <= Math.max(first, f.last)); };
  const unnamed = sources.filter((f) => f.entry && !named.has(f.path) && mine(f)).map((f) => f.path);
  if (missing.size) console.log(`STEP TABLE names no file of the source: ${[...missing].join(", ")}`);
  if (unnamed.length) console.log(`ENTRY no Source Map names: ${unnamed.join(", ")}`);
  if (unnamed.length && shared.size) console.log(`  ${[...shared].join(", ")}: several projects have such a file, so write the path from the source's root`);
  return !missing.size && !unnamed.length;
}

/** The check files of a round: the readings with each statement under the first lines it rests on, WANTED lines only; the last one
 *  ends with the UNSOURCED statements no round before had. */
function writeChecks(work, prefix, readings, wanted, of, left, changed, unsourced) {
  const parts = readings.map((r) => ({ size: 0, blocks: [], title: r.name }));
  const named = new Map();
  readings.forEach((reading, k) => {
    const part = parts[k];
    let heading = "", context = [], open = [], key = null;
    const close = () => { if (key) part.blocks[part.blocks.length - 1].push(...key.split(BETWEEN).filter(Boolean).map((t) => { const had = named.get(t); if (had) return `      ${had} (above)`; const id = `S${named.size + 1}`; named.set(t, id); return `      ${id} ${t}`; })); key = null; open = []; };
    for (const text of reading.text) {
      const n = +(text.match(/^(\d+) /)?.[1] ?? 0);
      if (!n) { if (/^## /.test(text)) { close(); heading = text; context = []; } else if (text.trim()) context = [...context.slice(-3), text]; continue; }
      if (!wanted.has(n)) { close(); context = [...context.slice(-3), text.replace(/^\d+ /, "  ")]; continue; }
      const mine = left.has(n) ? `left out: ${left.get(n)}` : [...(of.get(n) ?? [])].join(BETWEEN);
      if (mine !== key || context.length || heading) {
        close();
        part.blocks.push([...(heading ? [heading] : []), ...context]);
        key = mine;
      }
      part.blocks[part.blocks.length - 1].push(text);
      heading = ""; context = []; open.push(n);
    }
    close();
  });
  const blocks = parts.flatMap((p) => p.blocks.map((b, i) => (i ? b : [`# ${p.title}`, ...b])));
  const total = blocks.reduce((n, b) => n + b.join("\n").length, 0), count = Math.max(total > 12_000 && !changed ? CHECK_FILES : 1, Math.ceil(total / CHECK_SIZE));
  const files = [];
  for (let i = 0, part = 1; part <= count; part++) {
    const chunk = [];
    for (let used = 0; i < blocks.length && (part === count || used < total / count); i++) { chunk.push(blocks[i].join("\n")); used += blocks[i].join("\n").length; }
    // a statement the other file printed is printed again where this one first names it
    const own = new Set();
    const full = new Map([...named].map(([t, id]) => [id, t]));
    const body = chunk.join("\n").replace(/^ {6}(S\d+) (\(above\)|.*)$/gm, (line, id) => { if (own.has(id)) return `      ${id} (above)`; own.add(id); return `      ${id} ${full.get(id)}`; });
    const target = path.join(work, `${prefix}-${part}.txt`), at = (n) => posix(path.resolve(work, n));
    const last = part === count && unsourced.length > 0;
    fs.writeFileSync(target, `${changed ? CHANGED_TASK + (last ? `${UNSOURCED_TASK}\n` : "") : instructions(parts.map((p) => at(`${p.title}.txt`)).join(", "), last)}\n${body}\n${last ? `\n## ${UNSOURCED_HEADING}\n${unsourced.join("\n")}\n` : ""}`, "utf8");
    files.push(posix(target));
  }
  return files;
}

function cmdTrace(args) {
  const [work, genome] = args._;
  if (!work || !genome) fail("trace needs <WORK_DIR> <GENOME.md>");
  const { lines: index, readings: names, sources, document, unread, twice } = loadIndex(work);
  const slug = path.basename(genome, ".md").replace(/-genome$/, ""), files = genomeFiles(genome);
  const scope = args.lines ? new Set(lineSet(args.lines.join(","), index.length, "--lines", fail)) : null;
  if (scope && !scope.size) fail("--lines needs the numbers of the lines, as 12-80,95");
  // Parts traced side by side keep a file each; what any of them had judged counts for the genome written from them.
  const store = path.join(work, `${slug}-trace.json`), at = (f) => fs.statSync(f).mtimeMs;
  const stores = fs.readdirSync(work).filter((f) => /-trace\.json$/.test(f)).map((f) => path.join(work, f)).sort((a, b) => at(a) - at(b));
  const last = { round: (fs.existsSync(store) && ownFile(store)?.round) || 0, seen: Object.assign({}, ...stores.map((f) => ownFile(f)?.seen)), unsourced: new Set(stores.flatMap((f) => ownFile(f)?.unsourced ?? [])) };
  const round = last.round + 1, of = new Map(), width = new Map(), wrong = [], unsourced = [];
  let whole = "";
  for (const file of files) {
    const lines = fs.readFileSync(file, "utf8").split(/\r?\n/);
    lines.forEach((text, i) => {
      const place = `${path.basename(file)} line ${i + 1}`;
      wrong.push(...(text.replace(REFERENCE, "").match(MISSPELT) ?? []).map((m) => `${place}: ${m}, written {@12-18,40}`));
      const refs = [...text.matchAll(REFERENCE)].flatMap((m) => lineSet(m[1], index.length, place, (message) => wrong.push(message)));
      if (!refs.length) return;
      if (/^\s*#/.test(text) || !/[\p{L}\p{N}]/u.test(text.replace(REFERENCE, ""))) { wrong.push(`${place}: a reference beside no statement`); return; }
      const said = `${path.basename(file, "-genome.md")} ${statement(lines, i)}`;
      width.set(said, new Set(refs).size);
      refs.forEach((n) => (of.get(n) ?? of.set(n, new Set()).get(n)).add(said));
    });
    if (!document) unsourced.push(...unsourcedStatements(lines, scope, index.length).map(([i, said]) => ({ said: `${path.basename(file)} ${said}`, told: `  ${path.basename(file)} line ${i + 1}: ${said}` })));
    whole += `${lines.join("\n").replace(REFERENCE, "")}\n`;
  }
  const left = readLeftOut(work, index.length);
  const numbers = index.map((_, i) => i + 1).filter((n) => !scope || scope.has(n));
  const known = (n) => of.has(n) || left.has(n), row = (n, m) => index[m - 1]?.table && index[m - 1].table === index[n - 1].table && known(m);
  const beside = numbers.filter((n) => !known(n) && (row(n, n - 1) || row(n, n + 1)));  // the rest of a row that wraps, or a row of its own: only a reader can tell
  const open = numbers.filter((n) => !known(n) && !beside.includes(n));
  console.log(`Round ${round}: ${numbers.filter((n) => of.has(n)).length} of ${numbers.length} source lines have a statement, ${numbers.filter((n) => !of.has(n) && left.has(n)).length} are left out with a reason, ${open.length} are open.`);
  let name = "";
  for (const n of open) { if (index[n - 1].name !== name) console.log(`OPEN in ${name = index[n - 1].name}`); console.log(`  ${n} ${index[n - 1].text.slice(0, 220)}`); }
  if (beside.length) console.log(`Table lines no statement names; confirm each as the rest of the row above or below it, else write its statement:\n${beside.map((n) => `  ${n} ${index[n - 1].text.trim().slice(0, 220)}`).join("\n")}`);

  if (wrong.length) console.log(`REFERENCE that names no line:\n${wrong.map((w) => `  ${w}`).join("\n")}`);
  const wide = new Map();
  for (const n of numbers) {
    const [most, ...more] = [...(of.get(n) ?? [])];
    if (most && [most, ...more].every((s) => width.get(s) > WIDE && !/^\S+ \[Source Map\b/.test(s)) && !(last.seen[n] ?? "").includes(most)) wide.set(most, [...(wide.get(most) ?? []), n]);
  }
  if (wide.size) console.log(`WIDE: lines that only a statement on more than ${WIDE} of them names\n${[...wide].map(([s, list]) => `  ${ranges(list)} under ${s.slice(0, 160)}`).join("\n")}`);
  const unjudged = unsourced.filter((u) => !last.unsourced.has(u.said)).map((u) => u.told);
  if (unjudged.length) console.log(`UNSOURCED: statements that name no source line\n${unjudged.map((s) => s.slice(0, 260)).join("\n")}`);
  if (twice?.length) console.log(`TWICE: files two projects hold, numbered once; the genome of each project says what they do there, or names the component that does it: ${twice.map((t) => `${t.name} (${t.in.join(", ")})`).join("; ")}`);
  if (unread?.length) console.log(`NOT READ by this script, so compared with nothing here: ${unread.join("; ")}`);

  const flat = (t) => t.replace(/[`*\\]/g, "").replace(/\s+/g, " ").toLowerCase(), body = flat(whole);
  const absent = numbers.filter((n) => of.has(n)).flatMap((n) => (index[n - 1].texts ?? quoted(index[n - 1].text)).flatMap(pieces).filter((t) => !body.includes(flat(t))).map((t) => `  ${n} "${t.slice(0, 160)}"`));
  if (absent.length) console.log(`TEXT the source writes, shows or compares that no genome holds as spelled:\n${[...new Set(absent)].join("\n")}`);

  const paths = !sources.length || checkPaths(sources, files, scope, index.length);
  const check = strictCheck(genome, args, true);
  console.log(`Strict check: ${check.ok ? "" : "\n"}${check.text}`);

  const seen = Object.fromEntries(numbers.map((n) => [n, left.has(n) && !of.has(n) ? `left ${left.get(n)}` : [...(of.get(n) ?? [])].sort().join(BETWEEN)]));
  const wanted = new Set(numbers.filter((n) => seen[n] && seen[n] !== last.seen[n]));
  if (open.length || wrong.length || !paths || !check.ok) {
    console.log(`${document ? "" : "No CHECK file yet: "}Fix what is listed above, then run trace again.`);
    process.exitCode = 1;
    return;
  }
  if (document) return;
  if (!levelOf(genome)) { console.log("Notes get no CHECK file: the readers judge the genome written from them, and its trace writes the files."); return; }
  if (wanted.size || unjudged.length) {
    const readings = names.map((file) => ({ name: path.basename(file, ".txt"), text: fs.readFileSync(path.join(work, path.basename(file)), "utf8").split("\n") }));
    const changed = [...wanted].every((n) => last.seen[n]) && !(unjudged.length && !last.round);  // each was in a reader's file before
    writeChecks(work, `${slug}-${changed ? "changed" : "check"}-${round}`, readings, wanted, of, new Map([...left].filter(([n]) => !of.has(n))), changed, unjudged).forEach((f) => console.log(`${changed ? "CHANGED" : "CHECK"} ${f}`));
    console.log([wanted.size ? `${wanted.size} lines to judge: ${ranges([...wanted])}` : "", unjudged.length ? `${unjudged.length} ${unjudged.length === 1 ? "statement" : "statements"} without a source line to judge` : ""].filter(Boolean).join("; "));
  } else console.log("No line to judge: nothing changed since the last round.");
  fs.writeFileSync(store, JSON.stringify({ round, seen, unsourced: unsourced.map((u) => u.said) }), "utf8");
}

/** The genome as delivered: its source references removed, then the strict check. */
function cmdClose(args) {
  const [genome] = args._;
  let removed = 0;
  const files = genomeFiles(genome);
  if (!levelOf(genome)) { console.log(`FAIL: ${posix(genome)} is not closed, ${NO_MARKER}. Nothing was changed`); process.exitCode = 1; return; }
  for (const file of files) {
    const text = fs.readFileSync(file, "utf8"), clean = text.replace(REFERENCE, () => { removed++; return ""; });
    if (clean !== text) fs.writeFileSync(file, clean, "utf8");
  }
  const check = strictCheck(genome, args, false);
  console.log(`${removed} source references removed. Strict check: ${check.text}`);
  process.exitCode = check.ok ? 0 : 1;
}

// --- Command line -------------------------------------------------------------------

function parse(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    if (!argv[i].startsWith("--")) { args._.push(argv[i]); continue; }
    const name = argv[i].slice(2), values = [];
    while (i + 1 < argv.length && !argv[i + 1].startsWith("--")) { values.push(argv[++i]); if (name === "out") break; }
    args[name] = name === "out" ? values[0] : values;
  }
  return args;
}

// Node gives the module's real path and the command line's as written, which can lead through a linked folder.
if (process.argv[1] && fs.existsSync(process.argv[1]) && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const [command, ...rest] = process.argv.slice(2);
  const run = { read: cmdRead, show: cmdShow, trace: cmdTrace, close: cmdClose, template: cmdTemplate }[command];
  if (!run) fail("Usage: source-reading.mjs read|show|trace|close … (the header of this file states each)");
  run(parse(rest));
}
