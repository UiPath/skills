// Does a step of a compiled process still stand for an action that has no resource? True when it kept the mark model.mjs gives
// such a step, or when its action names no resource, or when the step is not there to look at.
const text = (v) =>
  v
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, '&')
    .trim();
const attr = (tag, name) => {
  const m = new RegExp(`\\s${name}="([^"]*)"`).exec(tag);
  return m ? text(m[1]) : undefined;
};
const RESOURCE = new Set(['name', 'queueName', 'url']); // inputs that name what an action calls; a folder alone names nothing
// The element with this id, from its opening tag to its closing one, or null.
function stepXml(xml, id) {
  const open = new RegExp(`<bpmn:(\\w+)(?=[^>]*\\sid="${id}")[^>]*>`).exec(xml);
  if (!open) return null;
  const from = open.index,
    end = xml.indexOf(`</bpmn:${open[1]}>`, from);
  return open[0].endsWith('/>') || end < 0 ? open[0] : xml.slice(from, end);
}
export function stillUnbound(xml, id) {
  const step = stepXml(xml, id);
  if (!step) return true;
  if (/key="unboundType"|, not bound\)/.test(step)) return true;
  const defaults = new Map(
    [...xml.matchAll(/<uipath:binding\s[^>]*>/g)].map((m) => [attr(m[0], 'id'), attr(m[0], 'default') ?? '']),
  );
  for (const [tag, body] of [...step.matchAll(/<uipath:input\s[^>]*?(?:\/>|>([\s\S]*?)<\/uipath:input>)/g)].map((m) => [
    m[0].slice(0, m[0].indexOf('>') + 1),
    m[1],
  ])) {
    const name = attr(tag, 'name'),
      raw = attr(tag, 'value') ?? text((body ?? '').replace(/^<!\[CDATA\[|\]\]>$/g, '')),
      ref = /^=bindings\.(.+)$/.exec(raw);
    if (name === 'folderPath' || !(RESOURCE.has(name) || ref)) continue;
    const value = ref ? (defaults.get(ref[1]) ?? '') : raw;
    if (value && value !== 'UNBOUND') return false;
  }
  return true;
}
const outputs = (part) => [...part.matchAll(/<uipath:output\s[^>]*>/g)].map((m) => m[0]);
// The variables this element should fill, once it is connected, and does not.
export const notFilledBy = (xml, id, names) => {
  const own = new Set(outputs(stepXml(xml, id) ?? '').map((o) => attr(o, 'var')));
  return names.filter((n) => !own.has(n));
};
// The variables that are declared and that no output of any element writes.
export const unfilled = (xml, names) => {
  const set = new Set(outputs(xml).map((o) => attr(o, 'var'))),
    all = new Set([...xml.matchAll(/<uipath:inputOutput\s[^>]*>/g)].map((m) => attr(m[0], 'id')));
  return names.filter((n) => all.has(n) && !set.has(n));
};
