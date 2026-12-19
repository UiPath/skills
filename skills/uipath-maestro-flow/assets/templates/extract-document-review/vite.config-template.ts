/**
 * The review app's dev server. Besides the page, it serves the review workspace (REVIEW_WORKSPACE:
 * the folder holding `dataset/`, `digitization/` and the annotator's `review/` flags), writes the
 * reviewer's results back to it, relays the annotator agent's commands to the open page, and tells
 * the page when the agent rewrites a file.
 *
 *   GET  /api/documents             every document with its status, flag and change counts
 *   GET  /api/documents/:id         the flags and the artifacts the Validation Station renders
 *   POST /api/documents/:id/draft   { validatedData } → drafts/<id>.json
 *   POST /api/documents/:id/submit  { validatedData } → validated/<id>.json, with the reviewer's changes
 *   POST /api/commands              { type: 'open' | 'focus' | 'set', documentId, pointer?, value? }
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import type { ServerResponse } from 'node:http'
import { basename, dirname, join, resolve } from 'node:path'
import { json } from 'node:stream/consumers'
import { isDeepStrictEqual } from 'node:util'
import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import type { IxpDocumentArtifacts, SelectAndFocusFieldValueByPath } from '@uipath/ui-widgets-validation-station'

export type Status = 'empty' | 'annotating' | 'ready' | 'draft' | 'reviewed'

/** A value the annotator flagged, as it writes it in review/<id>.json. */
interface Flag {
  pointer: string
  page?: number
  reason: string
  readings?: (string | null)[]
  /** The record count is in question, not the values under the pointer. */
  records?: boolean
}

type PathSegment = SelectAndFocusFieldValueByPath['path'][number]

/** A flag as the page gets it: where the station finds it, and how to name it. */
export interface ReviewFlag extends Flag {
  path: PathSegment[]
  empty: boolean
  title: string
  where: string
}

export interface DocumentSummary {
  documentId: string
  documentName: string
  status: Status
  flags: number
  /** Values the reviewer changed, once submitted. */
  changes: number | null
}

export interface DocumentReview {
  documentId: string
  documentName: string
  flags: ReviewFlag[]
  /** The flagged fields' ids, for the station's "Show only specific fields" filter. */
  fieldIds: string[]
  /** The station's artifacts, without `customizationInfo`, which the page sets. */
  artifacts: Omit<IxpDocumentArtifacts, 'customizationInfo'>
}

/** A command relayed to the open page, its pointer resolved to a station path. */
export interface ReviewCommand {
  type: 'open' | 'focus' | 'set'
  documentId: string
  path?: PathSegment[]
  value?: string
}

type Json = any

const escape = (key: string) => key.replace(/~/g, '~0').replace(/\//g, '~1')
const segments = (pointer: string) => pointer.split('/').slice(1).map((s) => s.replace(/~1/g, '/').replace(/~0/g, '~'))
const isRow = (segment: string) => /^\d+$/.test(segment)
const covers = (flag: string, pointer: string) => pointer === flag || pointer.startsWith(`${flag}/`)

/** Pointer → value for every value in `output`; an empty group or a null single group is one entry. */
function leaves(output: Json): Map<string, unknown> {
  const out = new Map<string, unknown>()
  for (const [group, value] of Object.entries(output ?? {})) {
    const g = `/${escape(group)}`
    const records = Array.isArray(value) ? value : value == null ? [] : [value]
    if (records.length === 0) out.set(g, Array.isArray(value) ? [] : null)
    records.forEach((record: Json, i: number) => {
      const prefix = Array.isArray(value) ? `${g}/${i}` : g
      for (const [field, v] of Object.entries(record ?? {})) out.set(`${prefix}/${escape(field)}`, v)
    })
  }
  return out
}

/** No value: null, empty, missing, or a group with no records. */
const isEmpty = (value: unknown) => value == null || value === '' || (Array.isArray(value) && value.length === 0)
const isEmptyAt = (output: Json, pointer: string) => isEmpty(segments(pointer).reduce<Json>((node, key) => node?.[key], output))

/** A group's fields in the schema. The first is the label the station lists each record by. */
function fieldsOf(taxonomy: Json, group: string): Record<string, Json> {
  const schema = taxonomy.properties?.[group]
  return schema?.items?.properties ?? schema?.properties ?? {}
}
const labelField = (taxonomy: Json, group: string): string | undefined => Object.keys(fieldsOf(taxonomy, group))[0]

/**
 * `/Group/Field` or `/Group/<row>/Field` → the station's path. A pointer to a whole group or row
 * addresses its group. A field or group with no value takes `valueIndex: -1`, the only index the
 * station finds it by.
 */
function toPath(pointer: string, empty: boolean): PathSegment[] {
  const [group, second, third] = segments(pointer)
  const field = (fieldName: string) => ({ fieldName, valueIndex: empty ? -1 : 0 })
  if (second === undefined) return [field(group)]
  if (!isRow(second)) return [{ fieldName: group, valueIndex: 0 }, field(second)]
  const row = { fieldName: group, valueIndex: Number(second) }
  return third === undefined ? [row] : [row, field(third)]
}

/** A group's pointer → its first record's label field; any other pointer as is. */
function labelPointer(taxonomy: Json, output: Json, pointer: string): string {
  const [group, ...rest] = segments(pointer)
  const field = labelField(taxonomy, group)
  const value = output[group]
  if (rest.length || !field || isEmpty(value)) return pointer
  return `${pointer}${Array.isArray(value) ? '/0' : ''}/${escape(field)}`
}

/** `/Paystub > Earnings/2/Earnings hours` → `{ title: 'Earnings hours', where: 'Earnings · row 3' }`. */
function describe(pointer: string): { title: string; where: string } {
  const [group, ...rest] = segments(pointer)
  const field = rest.find((s) => !isRow(s))
  const row = rest.find(isRow)
  const groupName = group.split(' > ').at(-1) ?? group
  const rowName = row === undefined ? '' : `row ${Number(row) + 1}`
  if (!field) return { title: groupName, where: rowName }
  return { title: field, where: [groupName, rowName].filter(Boolean).join(' · ') }
}

/**
 * The station's ids (the schema's `x-uipath-field-id` / `x-uipath-field-group-id`) of the flagged
 * fields. A records flag selects its group's first field, so every record is listed by its label;
 * a flag on a whole group selects the group.
 */
function flaggedFieldIds(taxonomy: Json, flags: Flag[]): string[] {
  const ids = flags.map((flag) => {
    const [group, ...rest] = segments(flag.pointer)
    const field = rest.find((s) => !isRow(s)) ?? (flag.records ? labelField(taxonomy, group) : undefined)
    return field ? fieldsOf(taxonomy, group)[field]?.['x-uipath-field-id'] : taxonomy.properties?.[group]?.['x-uipath-field-group-id']
  })
  return [...new Set<string>(ids.filter(Boolean))]
}

/**
 * The values a document opens unconfirmed: every value under a flag. A records flag questions
 * which records a group holds, not their values, so only each record's label field opens, which
 * keeps the records listed in the flagged view.
 */
function unconfirmed(taxonomy: Json, output: Json, flags: Flag[]): Set<string> {
  const opens = (flag: Flag, pointer: string) =>
    covers(flag.pointer, pointer) && (!flag.records || pointer.endsWith(`/${escape(labelField(taxonomy, segments(flag.pointer)[0]) ?? '')}`))
  return new Set([...leaves(output).keys()].filter((pointer) => flags.some((flag) => opens(flag, pointer))))
}

/**
 * The station only takes words from each section's `WordGroups`, but the digitizer puts the words of
 * table, form and visual cells in those cells. Moving them into `WordGroups` lets the reviewer hover,
 * click and draw boxes on table words too.
 */
function withCellWords(dom: Json): Json {
  for (const page of dom.Pages)
    for (const section of page.Sections) {
      const cells = [...(section.Table?.Cells ?? []), ...(section.Form?.Cells ?? []), ...(section.Visuals ?? [])]
      section.WordGroups = [...section.WordGroups, ...cells.map((c: Json) => c.WordGroup).filter((g: Json) => g?.Words?.length)]
      section.WordGroups.sort((a: Json, b: Json) => a.Words[0].IndexInText - b.Words[0].IndexInText)
    }
  return dom
}

function reviewServer(workspaceArg: string | undefined): Plugin {
  if (!workspaceArg) throw new Error('Set REVIEW_WORKSPACE to the folder that holds dataset/ and digitization/.')
  const workspace = resolve(workspaceArg)
  const dataset = join(workspace, 'dataset')

  const fileOf = (dir: 'review' | 'drafts' | 'validated', id: string) => join(workspace, dir, `${id}.json`)
  const read = (path: string): Json => JSON.parse(readFileSync(path, 'utf8'))
  const readIf = (path: string): Json => (existsSync(path) ? read(path) : null)
  const write = (path: string, value: Json) => {
    mkdirSync(dirname(path), { recursive: true })
    writeFileSync(path, JSON.stringify(value, null, 2) + '\n')
  }
  const manifest = () => read(join(dataset, 'manifest.json'))
  const flagsOf = (id: string): Flag[] => readIf(fileOf('review', id))?.flags ?? []
  const annotationOf = (doc: Json) => read(join(dataset, doc.annotationPath))
  const taxonomyOf = (schemaPath: string) => read(join(dataset, schemaPath))

  function summary(doc: Json): DocumentSummary {
    const id = doc.documentId
    const validated = readIf(fileOf('validated', id))
    let status: Status
    if (validated) status = 'reviewed'
    else if (existsSync(fileOf('drafts', id))) status = 'draft'
    else if ([...leaves(annotationOf(doc).output).values()].every(isEmpty)) status = 'empty'
    else status = existsSync(fileOf('review', id)) ? 'ready' : 'annotating'
    return { documentId: id, documentName: basename(doc.documentPath), status, flags: flagsOf(id).length, changes: validated?.changes.length ?? null }
  }

  /** What the station opens: the submitted review, else the draft, else the annotation with only the flags unconfirmed. */
  function extractionOf(doc: Json, flags: Flag[], annotation: Json, taxonomy: Json): Json {
    const reviewed = readIf(fileOf('validated', doc.documentId))
    // A submit confirms every value, and a group's pointer confirms everything under it.
    if (reviewed) return { output: reviewed.output, attribution: reviewed.attribution, confirmations: Object.keys(reviewed.output).map((g) => `/${escape(g)}`) }
    const draft = readIf(fileOf('drafts', doc.documentId))
    if (draft) return draft
    const { output, attribution = {} } = annotation
    const open = unconfirmed(taxonomy, output, flags)
    return { output, attribution, confirmations: [...leaves(output).keys()].filter((p) => !open.has(p)) }
  }

  function review(doc: Json, schemaPath: string): DocumentReview {
    const id = doc.documentId
    const flags = flagsOf(id)
    const annotation = annotationOf(doc)
    const taxonomy = taxonomyOf(schemaPath)
    const extractionResult = extractionOf(doc, flags, annotation, taxonomy)
    const { output } = extractionResult
    const digitization = join(workspace, 'digitization', id)
    return {
      documentId: id,
      documentName: basename(doc.documentPath),
      fieldIds: flaggedFieldIds(taxonomy, flags),
      flags: flags.map((flag) => {
        // A records flag opens its records' labels unconfirmed, so it focuses the first label.
        const pointer = flag.records ? labelPointer(taxonomy, output, flag.pointer) : flag.pointer
        const empty = isEmptyAt(output, pointer)
        return { ...flag, ...describe(flag.pointer), empty: !flag.records && empty, path: toPath(pointer, empty) }
      }),
      artifacts: {
        taxonomy,
        extractionResult,
        // The annotator's values are the prediction, so a reopened review shows what the reviewer changed.
        predictedExtractionResult: { output: annotation.output, attribution: annotation.attribution ?? {} },
        dom: withCellWords(read(join(digitization, 'dom.json'))),
        text: readFileSync(join(digitization, 'text.txt'), 'utf8'),
        original: `data:application/pdf;base64,${readFileSync(join(dataset, doc.documentPath)).toString('base64')}`,
      },
    }
  }

  function changes(id: string, before: Json, after: Json) {
    const flags = flagsOf(id)
    const a = leaves(before)
    const b = leaves(after)
    return [...new Set([...a.keys(), ...b.keys()])].flatMap((pointer) => {
      const agent = a.get(pointer) ?? null
      const reviewer = b.get(pointer) ?? null
      return isDeepStrictEqual(agent, reviewer) ? [] : [{ pointer, agent, reviewer, flagged: flags.some((f) => covers(f.pointer, pointer)) }]
    })
  }

  const send = (res: ServerResponse, code: number, value: Json) => {
    res.statusCode = code
    res.setHeader('Content-Type', 'application/json')
    res.end(JSON.stringify(value))
  }

  return {
    name: 'review-server',
    configureServer(server) {
      // Tell the page when the agent rewrites a document's annotation or flags. An agent writes
      // both, and an editor may save in several events: announce each document once they settle.
      const watched = [join(dataset, 'annotations'), join(workspace, 'review')]
      const pending = new Map<string, ReturnType<typeof setTimeout>>()
      const onFile = (file: string) => {
        if (!watched.some((dir) => file.startsWith(dir))) return
        const documentId = basename(file, '.json')
        clearTimeout(pending.get(documentId))
        pending.set(documentId, setTimeout(() => {
          pending.delete(documentId)
          server.ws.send({ type: 'custom', event: 'review:changed', data: { documentId } })
        }, 150))
      }
      server.watcher.add(watched)
      server.watcher.on('change', onFile)
      server.watcher.on('add', onFile)

      server.middlewares.use('/api', async (req, res) => {
        // Only JSON writes: another site's page cannot send one without a CORS preflight, which Vite refuses.
        if (req.method !== 'GET' && !req.headers['content-type']?.startsWith('application/json')) {
          return send(res, 415, { error: 'send Content-Type: application/json' })
        }
        try {
          const parts = new URL(req.url ?? '/', 'http://local').pathname.split('/').filter(Boolean).map(decodeURIComponent)
          const { documents, schemaPath = 'schema.json' } = manifest()
          const documentOf = (id: string) => documents.find((d: Json) => d.documentId === id)
          if (req.method === 'GET' && parts[0] === 'documents' && parts.length === 1) return send(res, 200, documents.map(summary))
          if (parts[0] === 'documents' && parts[1]) {
            const doc = documentOf(parts[1])
            if (!doc) return send(res, 404, { error: `no document ${parts[1]}` })
            if (req.method === 'GET' && parts.length === 2) return send(res, 200, review(doc, schemaPath))
            if (req.method === 'POST' && (parts[2] === 'draft' || parts[2] === 'submit')) {
              const { validatedData } = (await json(req)) as Json
              if (!validatedData?.output) return send(res, 400, { error: 'validatedData.output is required' })
              const id = doc.documentId
              if (parts[2] === 'draft') write(fileOf('drafts', id), validatedData)
              else
                write(fileOf('validated', id), {
                  output: validatedData.output,
                  attribution: validatedData.attribution ?? {},
                  reviewedAt: new Date().toISOString(),
                  changes: changes(id, annotationOf(doc).output, validatedData.output),
                })
              return send(res, 200, { ok: true })
            }
          }
          if (req.method === 'POST' && parts[0] === 'commands') {
            const { type, documentId, pointer, value } = (await json(req)) as Json
            const doc = documentOf(documentId)
            if (!['open', 'focus', 'set'].includes(type) || !doc || (type !== 'open' && !pointer)) {
              return send(res, 400, { error: 'type must be open, focus or set, with a known documentId, and a pointer for focus and set' })
            }
            const command: ReviewCommand = { type, documentId }
            if (type === 'focus') {
              const { output } = extractionOf(doc, flagsOf(documentId), annotationOf(doc), taxonomyOf(schemaPath))
              command.path = toPath(pointer, isEmptyAt(output, pointer))
            }
            // A set on an empty field fails: the station needs a box on the page for a new value.
            if (type === 'set') Object.assign(command, { path: toPath(pointer, false), value })
            server.ws.send({ type: 'custom', event: 'review:command', data: command })
            return send(res, 200, { sent: command })
          }
          send(res, 404, { error: 'not found' })
        } catch (error) {
          send(res, 500, { error: String(error) })
        }
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), reviewServer(process.env.REVIEW_WORKSPACE)],
})
