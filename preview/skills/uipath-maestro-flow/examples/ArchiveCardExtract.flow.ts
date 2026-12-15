/**
 * CAPABILITY: extract structured fields with a published IxP project.
 *
 * The registry supplies the complete project node type: copy it whole from
 * `registry search`, then `registry prepare <node type>` puts its definition in
 * the lock. The tail packs the project version id and the folder key (two GUIDs joined by a
 * hyphen; the value below is synthetic).
 * Extraction results use the nested `ExtractionResult.ResultsDocument.Fields[]`
 * schema.
 *
 * Generic scenario: read the catalog fields on a scanned archive card.
 */
import { flow, ixpExtract, script, out, err, tmpl, types, type FlowVars } from '@uipath/maestro-builder-sdk';

const PROJECT =
  'uipath.ixp.archive-cards.aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa-bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';

export default flow('archive-card-extract')
  .name('ArchiveCardExtract')
  .version('1.0.0')
  .input({ cardFile: types.file })
  .output({ result: types.string })
  .step('extractCard', ixpExtract({
    project: PROJECT,
    modelName: 'Archive Cards',
    name: 'Archive Cards',
    folderName: 'Shared',
    fileRef: out('start', 'cardFile'),
  }))
  .onError((handler) => handler.return({
    result: tmpl`could not extract archive card: ${err('extractCard', 'detail')}`,
  }))
  .step('readCard', script(readCard))
  .return({ result: out('readCard') })
  .build();

function readCard($vars: FlowVars) {
  const doc = $vars.extractCard.output.ExtractionResult.ResultsDocument || {};
  const fields = Array.isArray(doc.Fields) ? doc.Fields : [];
  const first = fields.length ? fields[0] : {};
  return 'type:' + (doc.DocumentTypeName || '?')
    + ' fields:' + fields.length
    + ' first:' + (first.FieldName || '-') + '=' + ((first.Values || [])[0] ?? '-');
}
