import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { gzipSync } from "node:zlib";

const SCRIPT = resolve("skills/uipath-planner/scripts/connector-config.mjs");

function encode(config) {
  return gzipSync(Buffer.from(JSON.stringify(config))).toString("base64");
}

function xamlFile(t, body) {
  const dir = mkdtempSync(join(tmpdir(), "connector-config-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const file = join(dir, "Main.xaml");
  writeFileSync(file, `<Activity>${body}</Activity>`);
  return file;
}

function run(...args) {
  return spawnSync(process.execPath, [SCRIPT, ...args], { encoding: "utf-8" });
}

test("prints one line per connector activity in file order, without FieldsContainer", (t) => {
  const first = { connector: "uipath-salesforce", operation: "GET", FieldsContainer: { big: true } };
  const second = { connector: "uipath-servicenow", object: "incident", pageSize: 50 };
  const file = xamlFile(
    t,
    `<isactr:ConnectorActivity Configuration="${encode(first)}" />` +
      `<isactr:ConnectorActivity Configuration="${encode(second)}" />`,
  );

  const result = run(file);

  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(
    result.stdout.trim().split("\n").map((line) => JSON.parse(line)),
    [{ connector: "uipath-salesforce", operation: "GET" }, second],
  );
});

test("prints nothing for a file with no connector activity", (t) => {
  const result = run(xamlFile(t, "<Sequence />"));

  assert.equal(result.status, 0);
  assert.equal(result.stdout, "");
});

test("exits 2 when a configuration does not decode", (t) => {
  const result = run(xamlFile(t, `<isactr:ConnectorActivity Configuration="H4sInotgzip" />`));

  assert.equal(result.status, 2);
  assert.match(result.stderr, /configuration 1 could not be decoded/);
});

test("exits 1 without a file argument or with a missing file", () => {
  assert.equal(run().status, 1);
  assert.equal(run(join(tmpdir(), "no-such-file.xaml")).status, 1);
});
