// Finds the resource a step names after "->", and what that resource takes and gives. Read-only, but for a connector's
// operation, which `registry prepare` records in .flow-sdk beside the source. What was learned is kept in the result file,
// so the next run asks for none of it again.
import { mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join } from 'node:path';
import { all } from './elements.mjs';
import { inSolution, kindOf, words } from './lookup.mjs';
import { JOB } from './recipes.mjs';

const same = (a, b) =>
  String(a ?? '')
    .trim()
    .toLowerCase() ===
  String(b ?? '')
    .trim()
    .toLowerCase();
// An event of an app is written in the source, not named on a line.
export const byHand = (type) => /^Intsvc\.(EventTrigger|WaitForEvent)$/.test(type ?? '');
const keyOf = (kind, r) => `${kind}|${r.id ?? r.key ?? ''}|${r.folder ?? ''}|${r.name}`;
export const place = (r) => (r.folder ? `${r.name} (${r.folder})` : r.name);
const typeOf = (p) =>
  ['string', 'number', 'integer', 'boolean', 'object', 'array'].includes(p?.type)
    ? p.type
    : Array.isArray(p?.type)
      ? (p.type.find((t) => t !== 'null') ?? 'string')
      : 'any';
const read = (schema) => {
  try {
    return typeof schema === 'string' ? JSON.parse(schema || '{}') : (schema ?? {});
  } catch {
    return {};
  }
};
const fields = (schema) => {
  const s = read(schema),
    need = new Set(s.required ?? []);
  return Object.fromEntries(
    Object.entries(s.properties ?? {}).map(([k, p]) => [
      k,
      { type: typeOf(p), ...(need.has(k) ? { required: true } : {}), ...(p?.enum ? { choices: p.enum } : {}) },
    ]),
  );
};
// A rule's results are keyed by decision: { decision: { column } } -> "decision.column".
const columns = (schema) =>
  Object.fromEntries(
    Object.entries(read(schema).properties ?? {}).flatMap(([d, p]) =>
      p?.properties
        ? Object.entries(p.properties).map(([c, x]) => [`${d}.${c}`, { type: typeOf(x) }])
        : [[d, { type: typeOf(p) }]],
    ),
  );

// The page `registry describe` prints for a connector's operation -> { takes }.
export function operationPage(page) {
  const takes = {},
    matches = {};
  let part = '';
  for (const l of page.split('\n')) {
    if (/^#+ /.test(l)) {
      part = l.replace(/^#+ /, '').trim();
      continue;
    }
    const m = /^- `([^`]+)` \(([^)]*)\)(?:\s+—\s+(.*))?$/.exec(l);
    if (m && /^(Required|Optional) inputs$/.test(part)) {
      const bits = m[2].split(/,\s*/),
        look = /lookup:\s*([^,)]+)/.exec(m[2])?.[1].trim(),
        pick = /enum:\s*([^,)]+)/
          .exec(m[2])?.[1]
          .split('|')
          .map((x) => x.trim());
      takes[m[1]] = {
        type: bits[0],
        ...(part.startsWith('Required') ? { required: true } : {}),
        ...(look ? { lookup: look } : {}),
        ...(pick ? { choices: pick } : {}),
        ...(m[3] && part.startsWith('Required') ? { help: m[3].slice(0, 90) } : {}),
      };
    }
    const row = /^\| `([^`]+)` \|[^|]*\|([^|]*)\|/.exec(l);
    if (row && part === 'Resolving lookups') matches[row[1]] = /`([^`]+)`/.exec(row[2])?.[1];
  }
  for (const [k, t] of Object.entries(takes)) if (t.lookup) t.by = matches[k] ?? 'name';
  return { takes };
}

// The Maestro processes of a solution on this computer, by project name. Only these run without being deployed first.
const MAESTRO = 'processorchestration',
  HERE = 'solution_folder';
export function siblings(solution) {
  const json = (f) => {
    try {
      return JSON.parse(readFileSync(f, 'utf8').replace(/^\uFEFF/, ''));
    } catch {
      return {};
    }
  };
  let files = [];
  try {
    files = readdirSync(solution).filter((f) => f.endsWith('.uipx'));
  } catch {}
  return files
    .flatMap((f) => json(join(solution, f)).Projects ?? [])
    .filter((p) => same(p.Type, MAESTRO) && typeof p.ProjectRelativePath === 'string')
    .map((p) => {
      const file = join(solution, p.ProjectRelativePath.replace(/\\/g, '/')),
        start = json(join(dirname(file), 'entry-points.json')).entryPoints?.[0],
        takes = fields(start?.input),
        gives = fields(start?.output);
      // a process with nothing in and nothing out may only be unfinished, so that is not held against the step
      return {
        name: json(file).Name ?? basename(dirname(file)),
        local: true,
        ...(Object.keys({ ...takes, ...gives }).length ? { takes, gives } : {}),
      };
    });
}
// The folder of the solution a project is in, if any.
export function solutionOf(dir) {
  for (let d = dirname(dir); ; d = dirname(d)) {
    try {
      if (readdirSync(d).some((f) => f.endsWith('.uipx'))) return d;
    } catch {}
    if (d === dirname(d)) return undefined;
  }
}

// `seen` is what earlier runs learned: { kind, name, folder, key | id, connectorKey, folderKey, takes, gives }.
// It holds for the account it was read with: `trust` takes it in once that is known to be the same one.
// `solution` is the folder of the process's own solution, and `self` the process's name in it.
export function binder(run, cwd, { solution, self } = {}) {
  const known = new Map(),
    asked = new Map();
  const ask = (args, at) => {
    const k = args.join(' ');
    if (!asked.has(k)) asked.set(k, run(args, at));
    return asked.get(k);
  };
  const add = (kind, r) => {
    const k = keyOf(kind, r);
    if (!known.has(k)) known.set(k, { kind, ...r });
    return known.get(k);
  };

  // What a resource takes and gives.
  async function detail(r) {
    if (r.takes || r.unread || r.local) return r;
    if (r.kind.startsWith('Process') && r.key) {
      const g = await ask(['or', 'processes', 'get', r.key, '--output', 'json']);
      if (g.ok)
        Object.assign(r, { takes: fields(g.data.InputArgumentsSchema), gives: fields(g.data.OutputArgumentsSchema) });
      else r.unread = g.message ?? 'its arguments could not be read';
    } else if (r.kind === 'Rule') {
      const g = await ask(['rules', 'describe', r.name, '--folder-path', r.folder ?? '', '--output', 'json']),
        e = Array.isArray(g.data) ? g.data[0] : null;
      if (g.ok && e) Object.assign(r, { takes: fields(e.InputArguments), gives: columns(e.OutputArguments) });
      else r.unread = g.message ?? 'its columns could not be read';
    }
    return r;
  }
  // The operations of a connector that could do a step: the search takes words, so the step's own go in without the service's.
  // What a message says is no help in finding who sends it. When none of the words finds one, the words of the operation that was asked for do, and then what most steps do.
  async function operations(connectorKey, step, limit = 5, wanted = '') {
    // the words of an operation asked for, "send-message", find the one that was meant
    if (wanted) {
      const meant = await search(
        connectorKey,
        wanted
          .toLowerCase()
          .split(/[^a-z0-9]+/)
          .filter((w) => w.length > 2),
        3,
      );
      if (meant.length)
        return [
          ...meant,
          ...(await search(connectorKey, words(step.replace(/"[^"]*"|\{[^{}]*\}/g, ' ')), limit)).filter(
            (o) => !meant.some((x) => x.operation === o.operation),
          ),
        ].slice(0, limit);
    }
    for (const terms of [words(step.replace(/"[^"]*"|\{[^{}]*\}/g, ' ')), ['send', 'create', 'get', 'list']]) {
      const found = await search(connectorKey, terms, limit);
      if (!found.length) continue;
      // "post the news" finds what says "news": when nothing found does what the step's first word says, the ones that send a message go between
      const verb = words(step)[0];
      if (found.some((o) => words(`${o.does} ${o.operation}`).includes(verb))) return found;
      const send = (await search(connectorKey, ['send', 'message'], 2)).filter(
        (o) => !found.some((f) => f.operation === o.operation),
      );
      return found.flatMap((o, i) => (send[i] ? [send[i], o] : [o])).slice(0, limit);
    }
    return [];
  }
  async function search(connectorKey, all_, limit) {
    const own = new Set(connectorKey.split('-')),
      terms = all_.filter((w) => ![...own].some((o) => o.startsWith(w)));
    const find = async (t) => {
      const r = await ask([
        'maestro',
        'registry',
        'search',
        ...t,
        '--connector',
        connectorKey,
        '--limit',
        '20',
        '--output',
        'json',
      ]);
      return r.ok ? (r.data.Operations ?? []) : [];
    };
    const hits = new Map(),
      lists = await Promise.all(terms.slice(0, 4).map((w) => find([w])));
    lists.flat().forEach((o) => {
      const h = hits.get(o.NodeType) ?? { o, n: 0 };
      h.n++;
      hits.set(o.NodeType, h);
    });
    const says = (o) => words(o.Label).filter((w) => terms.includes(w)).length;
    return [...hits.values()]
      .sort((a, b) => b.n - a.n || says(b.o) - says(a.o) || a.o.Label.length - b.o.Label.length)
      .slice(0, limit)
      .map(({ o }) => ({ operation: o.NodeType.split('.').pop(), does: o.Label }));
  }
  async function operation(connectorKey, name) {
    const r = add('Operation', { name, key: connectorKey });
    if (!r.takes) {
      const g = await ask([
        'maestro',
        'registry',
        'describe',
        `uipath.connector.${connectorKey}.${name}`,
        '--output',
        'plain',
      ]);
      const page = operationPage(g.text ?? '');
      if (g.ok && Object.keys(page.takes).length) r.takes = page.takes;
      else r.unread = g.message ?? 'its inputs could not be read';
    }
    return r;
  }
  // The values a lookup input can take, when they are few enough to choose from.
  async function choices(connectorKey, connectionId, takes) {
    await Promise.all(
      Object.values(takes ?? {})
        .filter((t) => t.required && t.lookup && !t.choices)
        .map(async (t) => {
          const r = await ask([
            'is',
            'resources',
            'run',
            'list',
            connectorKey,
            t.lookup,
            '--connection-id',
            connectionId,
            '--output',
            'json',
          ]);
          const items = (r.data?.items ?? []).map((x) => x[t.by]).filter((x) => typeof x === 'string'),
            more = !/^false$/i.test(String(r.data?.Pagination?.HasMore ?? 'true'));
          if (r.ok && items.length && items.length <= 20 && !more) t.choices = items;
        }),
    );
  }

  // The enabled connections a process may use: not another person's own.
  async function connections() {
    const r = await ask(['is', 'connections', 'list', '--all-folders', '--output', 'json']);
    if (!r.ok || !Array.isArray(r.data)) return { why: r.message ?? 'the lookup failed' };
    const me = (await ask(['user', '--output', 'json'])).data,
      mine = (x) => [me?.UserId, me?.Email].some((y) => y && same(y, x.Owner));
    const others = r.data.filter((x) => /['’]s workspace$/i.test(x.Folder ?? '') && !mine(x)),
      rest = r.data.filter((x) => !others.includes(x));
    return {
      others,
      rest,
      own: rest.filter((x) => /['’]s workspace$/i.test(x.Folder ?? '')),
      rows: rest.filter((x) => x.State === 'Enabled'),
    };
  }

  // The one row a step names, or why there is not one.
  async function named(kind, type, b, noun) {
    const fits = (r) => r.kind === kind && same(r.name, b.name) && (b.folder === undefined || same(r.folder, b.folder));
    const [base] = kind.split(':'),
      here = b.folder === undefined || same(b.folder, HERE);
    // one in the process's own solution goes first: it is there before anything is deployed
    const own =
      type === MAESTRO && here && solution
        ? siblings(solution).filter((x) => same(x.name, b.name) && !same(x.name, self))
        : [];
    if (own.length) return { row: add(kind, own[0]) };
    let rows = [...known.values()].filter((r) => fits(r) && !r.local);
    if (!rows.length) {
      const r =
        base === 'Rule'
          ? await ask(['rules', 'list', '--all-folders', '--limit', '10000', '--output', 'json'])
          : base === 'Connection'
            ? await connections().then((c) => ({ ok: !c.why, message: c.why, data: c.rows, ...c }))
            : await ask([
                'solution',
                'resources',
                'list',
                '--kind',
                base,
                '--search',
                b.name,
                '--limit',
                '100',
                ...inSolution(solution),
                '--output',
                'json',
              ]);
      if (!r.ok || !Array.isArray(r.data))
        return { why: `"${b.name}" could not be looked up: ${r.message ?? 'the lookup failed'}` };
      let list = r.data.filter((x) => base !== 'Process' || same(x.Type, type));
      if (
        base === 'Connection' &&
        r.others.some((x) => same(x.Name, b.name) && (b.folder === undefined || same(x.Folder, b.folder))) &&
        !r.rest.some((x) => same(x.Name, b.name))
      )
        return { why: `"${b.name}" is another person's own connection, which a process may not use` };
      const local = list.filter((x) => same(x.Source, 'local') && !same(x.Name, self));
      list = list.filter((x) => !same(x.Source, 'local'));
      const mine = here && !list.some((x) => same(x.Name, b.name)) && local.find((x) => same(x.Name, b.name));
      if (mine && type === MAESTRO) return { row: add(kind, { name: mine.Name, local: true }) };
      if (mine)
        return {
          why: `"${b.name}" is in this solution, but it can be used only once it is deployed (references/bpmn-runtime.md#http-and-orchestrator-work)`,
        };
      const all = list.map((x) => ({
        name: x.Name,
        folder: x.Folder ?? x.FolderPath,
        ...(base === 'Connection'
          ? { id: x.Id, connectorKey: x.ConnectorKey, folderKey: x.FolderKey }
          : { key: x.Key }),
      }));
      rows = all.filter((x) => fits({ kind, ...x })).map((x) => add(kind, x));
      if (!rows.length) {
        const near = all.slice(0, 5).map(place);
        return {
          why: `there is no ${noun.replace(/^an? /, '')} "${place(b)}"${near.length ? `; there is ${near.join(', ')}` : ''}`,
        };
      }
    }
    // the user's own account acts only when they ask for it: beside a shared connection it takes the folder to say so
    if (base === 'Connection' && b.folder === undefined) {
      const c = await connections(),
        row = rows[0],
        shared = (c.rows ?? []).filter((x) => !c.own.includes(x) && x.ConnectorKey === row.connectorKey);
      if (shared.length && c.own?.some((x) => x.Id === row.id))
        return {
          why: `"${b.name}" is the user's own connection, and ${shared
            .slice(0, 5)
            .map((x) => place({ name: x.Name, folder: x.Folder }))
            .join(
              ', ',
            )} is shared: take a shared one. Only when the request asks for the user's own account, write "-> ${place(row)}${b.operation ? `: ${b.operation}` : ''}"`,
        };
    }
    if (rows.length > 1) return { why: `"${b.name}" is in several folders; name one: ${rows.map(place).join(', ')}` };
    return { row: rows[0] };
  }
  const kindFor = (type) => {
    const k = kindOf(type);
    return k.kind === 'Process' ? `Process:${k.type}` : k.kind;
  };

  // Gives every step that names a resource what it `uses`; returns one line for each that cannot be bound.
  async function bind(ir) {
    const errors = [],
      steps = all(ir).filter((s) => s.bind),
      bindings = new Map();
    const bound = async (s) => {
      const type = s.asked ?? s.el.variantOf ?? s.el.id,
        at = `line ${s.n} "${s.src}"`,
        kind = kindFor(type),
        b = s.bind;
      const can =
        JOB[type] ||
        [
          'Orchestrator.CreateQueueItem',
          'Orchestrator.CreateAndWaitForQueueItem',
          'Orchestrator.BusinessRules',
          'Intsvc.ActivityExecution',
        ].includes(type);
      if (s.asked || !can)
        return errors.push(
          `${at}: a ${s.asked ?? type} step is connected by hand. Leave out "-> …" here and connect everything else first; then edit the source as references/${/^Intsvc\./.test(type) ? 'connectors.md' : 'bpmn-runtime.md'} says and run finish.mjs --name <Name>`,
        );
      const { row, why } = await named(kind, kind.split(':')[1], b, kindOf(type).noun);
      if (!row) return errors.push(`${at}: ${why}`);
      if (kind === 'Connection') {
        if (!b.operation) {
          const ops = await operations(row.connectorKey, s.text);
          return errors.push(
            `${at}: say what it does there, as "-> ${place(row)}: <operation>"${ops.length ? `; ${ops.map((o) => `${o.operation} (${o.does})`).join(', ')}` : ''}`,
          );
        }
        const op = await operation(row.connectorKey, b.operation);
        if (!op.takes) {
          const ops = await operations(row.connectorKey, s.text, 5, b.operation);
          return errors.push(
            `${at}: ${row.connectorKey} has no operation "${b.operation}" that can be read${ops.length ? `; it has ${ops.map((o) => `${o.operation} (${o.does})`).join(', ')}` : `, and this uip lists none for it. Take the "-> …" off this line: the user connects the step`}`,
          );
        }
        if (
          Object.entries(op.takes).some(([k, t]) => t.required && t.lookup && !s.values?.some((x) => same(x.name, k)))
        )
          await choices(row.connectorKey, row.id, op.takes);
        s.uses = {
          kind: 'connector',
          name: b.operation,
          operation: b.operation,
          connectorKey: row.connectorKey,
          connectionId: row.id,
          takes: op.takes,
          row,
        };
      } else {
        await detail(row);
        if (row.unread) return errors.push(`${at}: ${place(row)}: ${row.unread}`);
        s.uses = {
          kind: kind.startsWith('Process') ? 'job' : kind.toLowerCase(),
          name: row.name,
          folder: row.folder,
          takes: row.takes,
          gives: row.gives,
          row,
          subType: JOB[type]?.[1],
        };
      }
    };
    await Promise.all(steps.map(bound));
    // one binding pair per resource, however many steps use it
    for (const { uses: w } of steps) {
      if (!w || w.kind === 'rule' || (w.kind === 'job' && !w.subType)) continue;
      const k = keyOf(w.kind + (w.subType ?? ''), w.row);
      if (!bindings.has(k))
        bindings.set(
          k,
          `${w.kind === 'connector' ? 'connection' : w.kind === 'queue' ? 'queue' : 'process'}${bindings.size + 1}`,
        );
      w.binding = bindings.get(k);
      if (w.kind === 'connector') continue; // `registry prepare` records a connection's binding itself
      const o = (attr, value) => ({
        name: attr,
        value,
        resource: w.kind === 'queue' ? 'queue' : 'process',
        propertyAttribute: attr,
        resourceKey: w.row.local ? w.name : `${w.folder}.${w.name}`,
        ...(w.subType ? { resourceSubType: w.subType } : {}),
      });
      // one in the same solution is bound by its project's name, with no folder: deploying fills that in
      w.rows = [
        [w.binding, o('name', w.name)],
        [`${w.binding}Folder`, o('folderPath', w.row.local ? undefined : w.folder)],
      ];
    }
    return errors;
  }
  // A value may be missing on one connection and there on another. The same step is tried on the connector's other
  // connections, each in a folder of its own that is thrown away, so nothing of theirs is recorded. The user's own ones are
  // tried only when the step is on one of them already.
  async function elsewhere(w, args) {
    const c = await connections(),
      own = new Set((c.own ?? []).map((x) => x.Id)),
      tried = (c.rows ?? [])
        .filter(
          (x) =>
            (!own.has(x.Id) || own.has(w.connectionId)) && x.ConnectorKey === w.connectorKey && x.Id !== w.connectionId,
        )
        .slice(0, 5)
        .map((x) => ({ name: x.Name, folder: x.Folder, id: x.Id }));
    const got = await Promise.all(
      tried.map(async (x) => {
        const dir = mkdtempSync(join(tmpdir(), 'bpmn-try-'));
        try {
          return (await run(args(x.id), dir)).ok;
        } finally {
          rmSync(dir, { recursive: true, force: true });
        }
      }),
    );
    return { tried, has: tried.filter((_, i) => got[i]) };
  }
  // Records each connector operation, with the values its lookups stand for, where compile and check read it. One at a time:
  // every call adds to the same files. Returns one line for each that is refused.
  async function prepare(ir) {
    const errors = [],
      todo = all(ir).filter((x) => x.uses?.kind === 'connector');
    for (const s of todo) {
      const w = s.uses,
        resolve = (s.values ?? [])
          .filter((x) => w.takes[x.name]?.lookup)
          .flatMap((x) => ['--resolve', `${x.name}:${w.takes[x.name].by}=${x.value.lit}`]);
      const args = (id) => [
        'maestro',
        'registry',
        'prepare',
        w.connectorKey,
        '--action',
        w.operation,
        '--connection-id',
        id,
        '--bind-connection',
        w.binding,
        '--bind-folder',
        `${w.binding}Folder`,
        ...resolve,
        '--output',
        'json',
      ];
      const r = await run(args(w.connectionId), cwd);
      if (r.ok) continue;
      // This uip refuses to read connections at all: that says nothing about the step, and no other one would do better. The
      // step stays open and the user is told why.
      if (/connections list' is not available through/i.test(`${r.message} ${r.detail}`)) {
        for (const x of todo) x.refused = place(x.uses.row);
        return errors;
      }
      const says = `line ${s.n} "${s.src}": ${(r.message ?? r.detail).replace(/^uip maestro registry prepare: /, '').replace(/\.$/, '')}`,
        on = resolve.length ? await elsewhere(w, args) : { has: [], tried: [] };
      errors.push(
        on.has.length
          ? `${says}. ${on.has.map(place).join(' and ')} ${on.has.length > 1 ? 'have' : 'has'} it: name that connection on the step's line, if the request allows it`
          : `${says}${on.tried.length ? `. Not found on ${on.tried.map(place).join(', ')} either` : ''}${r.instructions ? `. ${r.instructions.trim().slice(0, 400)}` : ''}`,
      );
    }
    return errors;
  }

  // Adds to each need with rows what those rows take and give, and to one that needs a connection what could be done with it.
  async function describe(needs) {
    await Promise.all(
      needs.map(async (n) => {
        const kind = kindFor(n.type),
          near = solution && n.found?.some((r) => r.local) ? siblings(solution) : [],
          rows = (n.found ?? []).map((r) =>
            add(kind, { ...r, ...(r.local ? near.find((x) => same(x.name, r.name)) : {}) }),
          );
        if (!rows.length) return;
        if (kind === 'Connection') {
          if (byHand(n.type)) return; // an app's event is no operation
          n.operations = await operations(rows[0].connectorKey, n.step, 4);
          await Promise.all(
            n.operations.slice(0, 2).map(async (o) => {
              const op = await operation(rows[0].connectorKey, o.operation);
              if (op.takes) {
                await choices(rows[0].connectorKey, rows[0].id, op.takes);
                o.takes = op.takes;
              }
            }),
          );
        } else if (kind !== 'Entity' && kind !== 'Queue') await Promise.all(rows.slice(0, 3).map(detail));
      }),
    );
  }
  const say = (o, all = true) =>
    Object.entries(o ?? {})
      .filter(([, t]) => all || t.required)
      .map(
        ([k, t]) =>
          `${k}${t.required ? '*' : ''}: ${t.type}${
            t.choices
              ? ` one of ${t.choices
                  .slice(0, 20)
                  .map((c) => JSON.stringify(c))
                  .join(' | ')}`
              : t.lookup
                ? ' (fixed text)'
                : ''
          }`,
      );
  // A need as the agent reads it: what can go after "->", with the values under it.
  const offer = (n) => {
    const kind = kindFor(n.type),
      rows = (n.found ?? []).map((r) => known.get(keyOf(kind, r)) ?? r);
    return rows.map((r, i) => ({
      write: `-> ${place(r)}${kind === 'Connection' ? ': <operation>' : ''}`,
      ...(n.found[i].default ? { default: true } : {}),
      ...(n.found[i].personal ? { personal: true } : {}),
      ...(r.takes ? { takes: say(r.takes) } : {}),
      ...(r.gives ? { gives: say(r.gives) } : {}),
      ...(r.unread ? { note: r.unread } : {}),
    }));
  };
  const offerOperations = (n) =>
    n.operations?.map((o) => ({ operation: o.operation, does: o.does, ...(o.takes ? { takes: say(o.takes) } : {}) }));
  const trust = (rows, account, then) => {
    if (account && account === then) for (const r of rows) known.set(keyOf(r.kind, r), r);
  };
  return {
    trust,
    bind,
    prepare,
    describe,
    offer,
    offerOperations,
    seen: () => [...known.values()].filter((r) => !r.local),
  };
}
