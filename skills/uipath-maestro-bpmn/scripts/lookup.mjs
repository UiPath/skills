// Which of the tenant's resources could do each unbound step. Read-only. The words searched for come from the step's own
// name; whether a row really does the step is the caller's judgement, so rows are only narrowed here, never picked.
const JOBS = [
  [/^Orchestrator\.StartJob/, 'process', 'an RPA workflow', 'uipath-rpa'],
  [/^Orchestrator\.StartAgentJob/, 'agent', 'an agent', 'uipath-agents'],
  [/^Orchestrator\.ExecuteApiWorkflow/, 'api', 'an API workflow', 'uipath-api-workflow'],
  [/^Orchestrator\.StartAgenticProcess/, 'processorchestration', 'a Maestro process', 'uipath-maestro-bpmn'],
  [/^Orchestrator\.StartCaseMgmtProcess/, 'casemanagement', 'a case', 'uipath-maestro-case'],
  [/^Orchestrator\.StartFlowProcess/, 'flow', 'a flow', 'uipath-maestro-flow'],
  [/^Orchestrator\.ExecuteFunction/, 'function', 'a function', 'uipath-functions'],
];
const QUEUE = /^(Orchestrator\..*(Queue|Transaction)|Queue\.)/;
// what a step needs: the kind of lookup that finds it, its name in plain words, and the skill that makes a new one
export function kindOf(type) {
  const job = JOBS.find(([re]) => re.test(type));
  if (job) return { kind: 'Process', type: job[1], noun: job[2], maker: job[3] };
  if (QUEUE.test(type)) return { kind: 'Queue', noun: 'a queue', maker: 'uipath-platform' };
  if (/^DataFabric\./.test(type))
    return { kind: 'Entity', noun: 'a Data Fabric entity and connection', maker: 'uipath-platform' };
  if (/^Orchestrator\.BusinessRules/.test(type))
    return { kind: 'Rule', noun: 'a business rule', maker: 'uipath-rules' };
  if (/^Intsvc\./.test(type)) return { kind: 'Connection', noun: 'a connection', maker: 'uipath-platform' };
  return /^IXP\./.test(type)
    ? { kind: null, noun: 'a document extraction model', maker: 'uipath-ixp' }
    : { kind: null, noun: 'its resource' };
}
const SKIP = new Set(
  'a an and any are as at be by can do each for from get has have if in into is it its make new of on or out run send set start step that the their them then this to up use wait when with event task process'.split(
    ' ',
  ),
);
// The words of a name that can tell one resource from another, without their endings: "Classifying invoices" -> classify, invoic
export const words = (name) => [
  ...new Set(
    name
      .replace(/([a-z])([A-Z])/g, '$1 $2')
      .toLowerCase()
      .split(/[^\p{L}\p{N}]+/u)
      .filter((w) => w.length > 2 && !SKIP.has(w))
      .map((w) => (w.length > 5 ? w.replace(/(ations?|ings?|ions?|ers?|ed|es|e|s|y)$/, '') : w.replace(/s$/, '')))
      .filter((w) => w.length > 2),
  ),
];
// what a step does to a record, or a word for the record itself, says nothing about which entity holds it
const ACTION = new Set(
  'add creat delet entri entry fetch find insert list load look query read record regist remov row sav search stor updat writ'.split(
    ' ',
  ),
);
const flat = (s) =>
  String(s ?? '')
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, '');
// The rows whose names hold most of the words, and a reason that shows how far the search went, so nobody repeats a complete one.
function best(rows, stems, tried = stems, max = 3) {
  const hits = rows
    .map((r) => ({ r, n: stems.filter((w) => flat(r.name).includes(w)).length }))
    .filter((x) => x.n)
    .sort((a, b) => b.n - a.n)
    .map((x) => x.r);
  return {
    rows: hits.slice(0, max),
    why: !hits.length
      ? `none found; searched the tenant for names with ${tried.map((w) => `"${w}"`).join(' or ')}`
      : hits.length > max
        ? `${max} of ${hits.length} shown`
        : undefined,
  };
}

// words of a connector's name that say nothing about which service it is
const GENERIC = new Set(
  'uipath microsoft google amazon apache cloud data api service services web http app apps platform online server business management connector for and of the events email mail 365'.split(
    ' ',
  ),
);
const MAIL = /\b(e-?mails?|mails?|mailbox|inbox)\b/i,
  MAILERS = new Set(['Gmail', 'Microsoft Outlook 365', 'Mail', 'Exchange Server']);
const personal = (row) => /['’]s workspace$/i.test(row.Folder ?? '');
// Every working shared connection is given, the only default first. The user's own personal ones are used only when the request
// names them, so beside a shared one they are named apart from the choices (`own`); other people's are never given.
function connections(rows, text, fabric, me) {
  const isMe = (r) =>
    [me?.UserId, me?.Email].some((x) => x && String(x).toLowerCase() === String(r.Owner).toLowerCase());
  // a connection is its owner's identity, so a personal one is given only when it is surely the user's; when the user owns
  // none of the list, the ids may not be comparable, and the reason says that personal ones were left out
  const known = rows.some(isMe);
  const said = new Set(
    text
      .toLowerCase()
      .split(/[^\p{L}\p{N}]+/u)
      .flatMap((w) => [w, w.replace(/s$/, '')]),
  );
  let hits = rows.filter((r) =>
    fabric
      ? r.ConnectorName === 'UiPath Data Fabric'
      : String(r.ConnectorName)
          .toLowerCase()
          .split(/[^\p{L}\p{N}]+/u)
          .some((w) => w && !GENERIC.has(w) && said.has(w)),
  );
  if (!hits.length && !fabric && MAIL.test(text)) hits = rows.filter((r) => MAILERS.has(r.ConnectorName));
  if (!hits.length) return { rows: [], why: 'none found' };
  const kinds = [...new Set(hits.map((r) => r.ConnectorName))].join(', '),
    on = hits.filter((r) => r.State === 'Enabled'),
    shared = on.filter((r) => !personal(r)),
    own = on.filter((r) => personal(r) && isMe(r)),
    left = !known && on.some(personal) ? 'personal ones not checked: their owner is unknown' : '';
  if (!on.length) return { rows: [], why: `the ${kinds} connections found have to be signed in again` };
  if (!shared.length && !own.length)
    return {
      rows: [],
      why: left
        ? `no shared ${kinds} connection works; ${left}`
        : `the only working ${kinds} connections are other people's personal ones`,
    };
  const main = shared.filter((r) => r.IsDefault === 'Yes'),
    first = main.length === 1 ? main : [],
    rest = shared.filter((r) => !first.includes(r)),
    rows_ = shared.length ? [...first, ...rest] : own,
    n = rows_.length;
  const row = (r) => ({
    name: r.Name,
    folder: r.Folder,
    ...(first.includes(r) ? { default: true } : {}),
    ...(personal(r) ? { personal: true } : {}),
    connector: r.ConnectorName,
    connectorKey: r.ConnectorKey,
    id: r.Id,
    folderKey: r.FolderKey,
  });
  return {
    rows: rows_.slice(0, 10).map(row),
    ...(shared.length && own.length ? { own: own.map((r) => r.Name) } : {}),
    why: [n > 1 ? `${n} ${kinds} connections to choose from` : '', left].filter(Boolean).join('; ') || undefined,
  };
}

// Where a search looks: the tenant, and the process's own solution when it has one.
export const inSolution = (solution) => (solution ? ['--solution-folder', solution] : ['--source', 'remote']);
const LIMIT = 8; // searches a run makes at most
// Starts every lookup the needs ask for, at once. `read()` gives each need its rows and why, from what has answered by
// then; `done` settles when all have.
export function lookup(run, needs, solution, self) {
  const got = new Map(),
    waiting = [];
  const ask = (key, args) => {
    if (!got.has(key)) {
      got.set(key, null);
      waiting.push(run([...args, '--output', 'json']).then((r) => got.set(key, r)));
    }
  };
  const text = (n) => `${n.step} ${n.asked ?? ''}`;
  const parts = needs.map((n) => {
    const k = kindOf(n.asked ?? n.type),
      all = words(n.step),
      stems = k.kind === 'Entity' ? all.filter((w) => !ACTION.has(w)) : all;
    return { n, ...k, stems };
  });
  const SEARCHED = new Set(['Process', 'Queue', 'Entity']);
  const search = (p, w) => [
    `${p.kind} ${w}`,
    ['solution', 'resources', 'list', '--kind', p.kind, '--search', w, '--limit', '100', ...inSolution(solution)],
  ];
  // each step's first word before any step's second, so no step goes without
  const searched = new Set();
  for (let i = 0; i < 3; i++)
    for (const p of parts)
      if (SEARCHED.has(p.kind) && p.stems[i] && (searched.size < LIMIT || searched.has(`${p.kind} ${p.stems[i]}`))) {
        const [key, args] = search(p, p.stems[i]);
        searched.add(key);
        ask(key, args);
      }
  if (parts.some((p) => p.kind === 'Connection' || p.kind === 'Entity')) {
    ask('Connection', ['is', 'connections', 'list', '--all-folders']);
    ask('User', ['user']);
  }
  // the search covers entities in folders; this short list, those of the tenant itself
  if (parts.some((p) => p.kind === 'Entity')) ask('Entity', ['df', 'entities', 'list']);
  if (parts.some((p) => p.kind === 'Rule')) ask('Rule', ['rules', 'list', '--all-folders', '--limit', '10000']);
  const rowsOf = (key) => {
    const r = got.get(key);
    return !r
      ? { bad: 'the lookup took too long' }
      : !r.ok || !Array.isArray(r.data)
        ? { bad: r.message ?? 'the lookup failed' }
        : { rows: r.data };
  };
  const read = (p) => {
    const me = got.get('User')?.ok ? got.get('User').data : null;
    if (!p.kind) return { rows: [], why: 'not checked: this script has no lookup for it' };
    if (p.kind === 'Process' || p.kind === 'Queue') {
      const tried = p.stems.filter((w) => searched.has(`${p.kind} ${w}`)),
        keys = tried.map((w) => `${p.kind} ${w}`),
        all = keys.map(rowsOf),
        bad = all.find((a) => a.bad);
      if (bad || !keys.length)
        return { rows: [], why: `not checked: ${bad?.bad ?? 'its name gives no word to search for'}` };
      // what is only in the solution cannot be used before it is deployed, but for another Maestro process
      const local = (r) => String(r.Source).toLowerCase() === 'local';
      const usable = all
        .flatMap((a) => a.rows)
        .filter(
          (r) =>
            (p.kind === 'Queue' || String(r.Type).toLowerCase() === p.type) &&
            (!local(r) || (p.type === 'processorchestration' && r.Name !== self)),
        );
      const seen = new Map(
        usable.map((r) => [
          r.Key || `${r.Folder}/${r.Name}`,
          local(r) ? { name: r.Name, local: true } : { name: r.Name, folder: r.Folder, key: r.Key },
        ]),
      );
      return best([...seen.values()], p.stems, tried);
    }
    if (p.kind === 'Entity') {
      const tried = p.stems.filter((w) => searched.has(`Entity ${w}`)),
        all = ['Entity', ...tried.map((w) => `Entity ${w}`)].map(rowsOf),
        bad = all.find((x) => x.bad);
      const seen = new Map(
        all
          .flatMap((x) => x.rows ?? [])
          .map((r) => [
            `${r.Folder ?? ''}/${r.Name}`,
            { name: r.Name, folder: r.Folder, folderKey: r.FolderKey ?? r.FolderId },
          ]),
      );
      if (!tried.length) return { rows: [], why: 'not checked: its name gives no word to search for' };
      const { rows: entities, why } = best([...seen.values()], p.stems, tried),
        c = rowsOf('Connection');
      if (!entities.length) return { rows: [], why: bad ? `not checked: ${bad.bad}` : why };
      const link = c.bad ? { rows: [], why: `not checked: ${c.bad}` } : connections(c.rows, '', true, me);
      return link.rows.length
        ? {
            rows: entities.map((e) => ({ ...e, connections: link.rows })),
            ...(link.own ? { own: link.own } : {}),
            why: [why, link.why].filter(Boolean).join('; ') || undefined,
          }
        : link;
    }
    const key = p.kind,
      a = rowsOf(key);
    if (a.bad) return { rows: [], why: `not checked: ${a.bad}` };
    if (key === 'Connection') return connections(a.rows, text(p.n), false, me);
    return best(
      a.rows.map((r) => ({ name: r.Name, folder: r.FolderPath, key: r.Key })),
      p.stems,
    );
  };
  return { done: Promise.all(waiting), read: () => parts.map(read) };
}
const place = (r) => (r.folder ? `${r.name} (${r.folder})` : r.name);
// One line of the list of what is missing. `found` rows are only possibilities until the outline names one.
export const need = (n, r) => ({
  step: n.step,
  id: n.id,
  type: n.asked ?? n.type,
  missing: kindOf(n.asked ?? n.type).noun,
  why: r.rows.length
    ? `not connected; ${r.why ? r.why + ', such as' : 'possible:'} ${r.rows.map(place).join(', ')}`
    : (r.why ?? 'none found'),
  ...(n.sets ? { sets: n.sets } : {}),
  ...(n.given ? { given: n.given } : {}),
  ...(r.rows.length ? { found: r.rows } : {}),
  ...(r.own ? { own: r.own } : {}),
});
