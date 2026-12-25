#!/usr/bin/env node
// TEST ONLY, not for main. Prints `uip maestro bpmn registry catalog` from @uipath/maestro-layout, the way
// UiPath/cli#8232 does, until a published CLI has the command. element-list-uip.sh sends that one call here.
import { createRequire } from 'node:module';

const args = process.argv.slice(2);
const { BPMN_ELEMENT_CATALOG, BPMN_REGISTRY_VERSION } = createRequire('/opt/element-list/package.json')('@uipath/maestro-layout/registry');
const opt = (name) => { const i = args.findIndex((a) => a === name || a.startsWith(`${name}=`)); return i < 0 ? undefined : args[i].includes('=') ? args[i].split('=')[1] : args[i + 1]; };
const kind = opt('--kind'), placement = opt('--placement');
const Entries = BPMN_ELEMENT_CATALOG.flatMap((e) => {
  if ((kind && e.kind !== kind) || (args.includes('--executable') && !e.executes)) return [];
  const targets = e.placements.filter((t) => !placement || t.placement === placement);
  if (!targets.length) return [];
  return [{
    Id: e.id, Kind: e.kind, Label: e.label, Category: e.category,
    Placements: targets.map((t) => ({
      Placement: t.placement, BpmnElement: t.bpmnElement, EventDefinition: t.eventDefinition, Scope: t.scope,
      Interrupting: t.interrupting, Attributes: t.attributes, ShapeAttributes: t.shapeAttributes,
    })),
    Executes: e.executes, Version: e.version, VersionVaries: e.versionVaries || undefined,
    SavedAs: e.savedAs && { ExtensionType: e.savedAs.extensionType, Version: e.savedAs.version, ServiceTypeField: e.savedAs.serviceTypeField },
    VariantOf: e.variantOf, SavedContext: e.savedContext?.map((c) => ({ Name: c.name, Type: c.type, Value: c.value })),
  }];
});
console.log(JSON.stringify({ Result: 'Success', Code: 'RegistryCatalogSuccess', Data: { Version: BPMN_REGISTRY_VERSION, Entries } }, null, 2));
