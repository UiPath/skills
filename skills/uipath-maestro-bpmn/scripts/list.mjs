// The one place that names the command serving the element list. ELEMENT_LIST_FILE=<file> reads a saved copy of its JSON
// output instead (tests).
import { readFileSync } from 'node:fs';
import { normalize } from './elements.mjs';
import { fail } from './uip.mjs';

const ELEMENT_LIST = ['maestro', 'bpmn', 'registry', 'catalog', '--output', 'json'];
export async function elementList(run) {
  let r;
  if (process.env.ELEMENT_LIST_FILE)
    try {
      r = { ok: true, data: JSON.parse(readFileSync(process.env.ELEMENT_LIST_FILE, 'utf8')).Data };
    } catch (e) {
      r = { ok: false, detail: String(e) };
    }
  else r = await run(ELEMENT_LIST);
  const list = r.ok ? normalize(r.data) : null;
  if (!list)
    fail('elements', `\`uip ${ELEMENT_LIST.slice(0, 4).join(' ')}\` gave no element list.`, {
      detail: r.detail,
      next: 'Nothing was created. Go on as references/by-hand-guide.md, "Check and compile", says for when the scripts cannot run.',
    });
  return list;
}
