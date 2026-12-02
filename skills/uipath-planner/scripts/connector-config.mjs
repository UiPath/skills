#!/usr/bin/env node
// Print the configuration of each generic connector activity in a UiPath XAML file
// (Node.js built-ins only, every platform).
//
//   node connector-config.mjs <file.xaml>
//
// A generic connector activity (`isactr:ConnectorActivity`) holds its connector, object,
// operation, path and page size only in a `Configuration="H4sI..."` attribute: base64 of gzip
// JSON. Prints one JSON line per activity, in file order, without the `FieldsContainer` schema.
// Reads only the file named; writes nothing.
//
// Exit codes: 0 success (no activity prints nothing) · 1 usage error · 2 a configuration
// could not be decoded

import { existsSync, readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';

const USAGE = 'Usage: node connector-config.mjs <file.xaml>';

function fail(code, message) {
    console.error(message);
    process.exit(code);
}

const file = process.argv[2];
if (!file || process.argv.length > 3) fail(1, USAGE);
if (!existsSync(file)) fail(1, `ERROR: file not found: ${file}`);

const xaml = readFileSync(file, 'utf8');
let index = 0;
for (const match of xaml.matchAll(/Configuration="(H4sI[^"]+)"/g)) {
    index++;
    let config;
    try {
        config = JSON.parse(gunzipSync(Buffer.from(match[1], 'base64')).toString('utf8'));
    } catch (error) {
        fail(2, `ERROR: configuration ${index} could not be decoded: ${error.message}`);
    }
    delete config.FieldsContainer;
    console.log(JSON.stringify(config));
}
