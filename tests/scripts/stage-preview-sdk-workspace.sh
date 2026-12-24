#!/usr/bin/env bash
set -euo pipefail

# PREVIEW_SDK_MIN_MAJOR (optional): an experiment that must measure a given
# major version of the SDK sets it (flow-v2-preview.yaml sets 7). The script then
# fails when the staged package is older, instead of silently staging the version
# the image happened to bake. Unset: no version check, as before.
# A staged SDK of major version 7 or later does not read the connector library or
# the connector registry provenance, so both are optional for it; below 7 they are
# required, as before.
sdk_root=${PREVIEW_FLOW_SDK_ROOT:-/opt/preview-flow-sdk}
assets_root=${PREVIEW_FLOW_SDK_ASSETS_ROOT:-/opt/preview-flow-sdk-assets}
# The package name is a knob, because the rename split the published history:
# `@uipath/maestro-builder-sdk` starts at 5.0.0 and everything at or below 4.0.0
# exists only under `@uipath/flow-sdk`. Measuring a pre-rename published build —
# which a baseline comparison legitimately wants — needs the old name, and the
# image's own default must match whatever it installed. The CLI resolves either
# (UiPath/cli#4009).
sdk_package=${FLOW_SDK_PKG_NAME:-@uipath/maestro-builder-sdk}
package_dir=$sdk_root/node_modules/$sdk_package
library_json=${FLOW_SDK_LIBRARY_JSON:-$assets_root/library-json}
registry_root=${UIP_MAESTRO_REGISTRY_HOME:-$assets_root/registry}
registry_current=$registry_root/current.json

[[ -f "$package_dir/package.json" ]] || {
  echo "stage-preview-sdk-workspace: missing $package_dir/package.json" >&2
  exit 1
}
[[ ! -e node_modules ]] || {
  echo "stage-preview-sdk-workspace: node_modules already exists" >&2
  exit 1
}
sdk_version=$(node - "$package_dir/package.json" <<'NODE'
const fs = require('node:fs');
console.log(JSON.parse(fs.readFileSync(process.argv[2], 'utf8')).version);
NODE
)
sdk_major=${sdk_version%%.*}
[[ "$sdk_major" =~ ^[0-9]+$ ]] || {
  echo "stage-preview-sdk-workspace: cannot read a major version from '$sdk_version' in $package_dir/package.json" >&2
  exit 1
}
min_major=${PREVIEW_SDK_MIN_MAJOR:-}
if [[ -n "$min_major" ]]; then
  [[ "$min_major" =~ ^[0-9]+$ ]] || {
    echo "stage-preview-sdk-workspace: PREVIEW_SDK_MIN_MAJOR must be a whole number, got '$min_major'" >&2
    exit 1
  }
  (( sdk_major >= min_major )) || {
    echo "stage-preview-sdk-workspace: this experiment needs $sdk_package of major version $min_major or later, but the staged package at $package_dir is $sdk_version; bake or mount the version $min_major preview (for example 7.0.0-alpha.N) into the image, or point PREVIEW_FLOW_SDK_ROOT at it" >&2
    exit 1
  }
fi

connector_library=false
registry_hash=
if (( sdk_major < 7 )); then
  connector_library=true
  [[ -f "$library_json/index.json" ]] || {
    echo "stage-preview-sdk-workspace: missing connector library index at $library_json" >&2
    exit 1
  }
  [[ -f "$registry_current" ]] || {
    echo "stage-preview-sdk-workspace: missing connector registry provenance at $registry_current" >&2
    exit 1
  }

  node - "$library_json/index.json" <<'NODE'
const fs = require('node:fs');
const index = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const required = 'uipath.connector.uipath-uipath-dataservice.query-entity-records';
if (!index.entries?.some(({ nodeType }) => nodeType === required)) {
  throw new Error(`connector library is missing ${required}`);
}
NODE
fi

sdk_gitref=$(node - "$package_dir/package.json" <<'NODE'
const fs = require('node:fs');
console.log(JSON.parse(fs.readFileSync(process.argv[2], 'utf8')).gitref || '');
NODE
)
if [[ "$connector_library" == true ]]; then
  registry_hash=$(node - "$registry_current" <<'NODE'
const fs = require('node:fs');
const {libraryHash} = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (typeof libraryHash !== 'string' || !libraryHash) {
  throw new Error('connector registry provenance is missing libraryHash');
}
console.log(libraryHash);
NODE
)
fi

ln -s "$sdk_root/node_modules" node_modules
node - "$sdk_version" "$sdk_gitref" "$registry_hash" "$sdk_package" "$connector_library" <<'NODE'
const fs = require('node:fs');
const version = process.argv[2];
const gitref = process.argv[3];
const connectorLibraryHash = process.argv[4];
const sdkPackage = process.argv[5];
const connectorLibrary = process.argv[6] === 'true';
let packageJson = {};
if (fs.existsSync('package.json')) {
  packageJson = JSON.parse(fs.readFileSync('package.json', 'utf8'));
}
packageJson.private = true;
packageJson.type = 'module';
packageJson.devDependencies = {
  ...(packageJson.devDependencies || {}),
  [sdkPackage]: version,
};
fs.writeFileSync('package.json', `${JSON.stringify(packageJson, null, 2)}\n`);
fs.writeFileSync(
  'preview-sdk-provenance.json',
  `${JSON.stringify({
    package: sdkPackage,
    version,
    gitref: gitref || null,
    connector_library: connectorLibrary,
    connector_library_hash: connectorLibrary ? connectorLibraryHash : null,
  }, null, 2)}\n`,
);
NODE

node -e "import('$sdk_package')"
uip maestro flow compile --help >/dev/null
printf 'stage-preview-sdk-workspace: %s@%s, connector library %s\n' \
  "$sdk_package" \
  "$sdk_version" "${registry_hash:-not used}"
