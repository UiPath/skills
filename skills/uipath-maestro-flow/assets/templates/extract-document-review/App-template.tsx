import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  configureValidationStationWc,
  ValidationStation,
  type IValidationStationOptions,
  type IxpDocumentArtifacts,
  type IXPReviewedExtraction,
  type SelectAndFocusFieldValueByPath,
  type SetFieldValueByPath,
} from '@uipath/ui-widgets-validation-station'
import { Badge } from '@uipath/apollo-wind/components/ui/badge'
import { Toaster, toast } from '@uipath/apollo-wind/components/ui/sonner'
import { ToggleGroup, ToggleGroupItem } from '@uipath/apollo-wind/components/ui/toggle-group'
import type { DocumentReview, DocumentSummary, ReviewCommand, ReviewFlag, Status } from '../vite.config'
import './index.css'

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/${path}`, init)
  const body = await response.json()
  if (!response.ok) throw new Error(body.error ?? response.statusText)
  return body
}

const STATUS: Record<Status, { label: string; variant: 'secondary' | 'info' | 'warning' | 'success' | 'outline' }> = {
  empty: { label: 'not annotated', variant: 'outline' },
  annotating: { label: 'annotating', variant: 'secondary' },
  ready: { label: 'to review', variant: 'info' },
  draft: { label: 'draft', variant: 'warning' },
  reviewed: { label: 'reviewed', variant: 'success' },
}

function App() {
  const [documents, setDocuments] = useState<DocumentSummary[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [review, setReview] = useState<DocumentReview | null>(null)
  const [nonce, setNonce] = useState(0) // remounts the station on every fresh load
  const [showAll, setShowAll] = useState(false) // opened without the flagged-fields filter
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  const [queue, setQueue] = useState<ReviewCommand[]>([])
  const [active, setActive] = useState<string | null>(null) // the note last opened
  const [opened, setOpened] = useState<ReadonlySet<string>>(new Set())
  const requested = useRef<string | null>(null)
  const dirty = useRef(false)
  const edited = useRef<IXPReviewedExtraction | null>(null) // the station's state, carried over a reopen

  const refreshList = useCallback(
    () =>
      call<DocumentSummary[]>('documents')
        .then((docs) => {
          setDocuments(docs)
          setSelected((s) => s ?? (docs.find((d) => d.status === 'ready') ?? docs[0])?.documentId ?? null)
        })
        .catch((e) => toast.error(String(e))),
    [],
  )

  const load = useCallback((id: string) => {
    requested.current = id
    call<DocumentReview>(`documents/${encodeURIComponent(id)}`)
      .then((next) => {
        if (requested.current !== id) return // a later selection won
        setReview(next)
        setNonce((n) => n + 1)
        setShowAll(false)
        setQueue((q) => q.filter((c) => c.documentId === id))
        setActive(null)
        setOpened(new Set())
        dirty.current = false
        edited.current = null
      })
      .catch((e) => toast.error(String(e)))
  }, [])

  useEffect(() => { refreshList() }, [refreshList])
  useEffect(() => { if (selected) load(selected) }, [selected, load])

  const enqueue = useCallback((command: ReviewCommand) => {
    setSelected(command.documentId)
    if (command.type !== 'open') setQueue((q) => [...q, command])
  }, [])

  // The agent rewrites files and sends commands through the dev server.
  useEffect(() => {
    const hot = import.meta.hot
    if (!hot) return
    const onChanged = ({ documentId }: { documentId: string }) => {
      refreshList()
      if (documentId !== requested.current) return
      if (dirty.current) toast.warning('The annotator changed this document. Save or discard your edits, then reopen it to see the change.')
      else load(documentId)
    }
    hot.on('review:changed', onChanged)
    hot.on('review:command', enqueue)
    return () => {
      hot.off('review:changed', onChanged)
      hot.off('review:command', enqueue)
    }
  }, [load, refreshList, enqueue])

  // Paths resolve only against a loaded document, and the station acts on each new command
  // object: hand it the next command once it has loaded, and the one after when it reports back.
  const stationKey = review ? `${review.documentId}:${nonce}:${showAll}` : ''
  const head = loadedKey === stationKey ? queue.find((c) => c.documentId === review?.documentId) : undefined
  const focus = useMemo<SelectAndFocusFieldValueByPath | undefined>(
    () => (head?.type === 'focus' && head.path ? { path: head.path } : undefined),
    [head],
  )
  // A value the agent sets stays unconfirmed, so the reviewer sees it.
  const setValue = useMemo<SetFieldValueByPath | undefined>(
    () => (head?.type === 'set' && head.path ? { path: head.path, update: { Value: head.value ?? '', OperatorConfirmed: false } } : undefined),
    [head],
  )
  const advance = () => setQueue((q) => q.filter((c) => c !== head))
  // A failed focus only costs a scroll; a failed set drops the agent's value, so that one says so.
  const reported = (what: 'Focus' | 'Set value') => (result: { success: boolean; error?: string }) => {
    if (!result.success) {
      if (what === 'Set value') toast.error(`Set value failed: ${result.error}`)
      else console.warn(`Focus failed: ${result.error}`)
    }
    advance()
  }
  // The station sends no result for some focus commands (a value its filter hides, or one sent
  // just after it reopens), so move on after a while instead of waiting forever.
  useEffect(() => {
    if (head?.type !== 'focus') return
    const timer = setTimeout(advance, 2000)
    return () => clearTimeout(timer)
  }, [head])

  const artifacts = useMemo<IxpDocumentArtifacts | null>(
    () =>
      review && {
        ...review.artifacts,
        customizationInfo: {
          FeatureCustomization: {
            // "Show only specific fields" keeps a value listed after the reviewer edits it, which
            // confirms it; "Hide confirmed" would drop it. With no flags, every value is confirmed.
            FieldListFilters: showAll ? {} : review.fieldIds.length ? { SelectedFieldIds: review.fieldIds } : { HideConfirmed: true },
            DistinguishUnconfirmedValues: true,
            // The annotator writes no confidences; without this every value would count as an issue.
            IgnoreConfidence: true,
            EnablePredictionDiff: true,
          },
        },
      },
    [review, showAll],
  )
  const options = useMemo<IValidationStationOptions>(
    () => ({
      intendedUse: 'document-annotation',
      emitDtoStateChanges: true,
      hideReportAsExceptionButton: true,
      // The station raises no issues of its own here (no confidences, no rules), so "Hide fields:
      // With no flagged issues" would hide every field. Hiding "Confirmed" would also turn its filter off.
      fieldFilterOptions: { hideNoFlaggedIssues: true },
      defaultFieldsAreaPercentage: 45,
      documentViewerOptions: { documentName: review?.documentName },
    }),
    [review?.documentName],
  )

  // The station applies its field filter only when it opens a document: reopen it on the
  // reviewer's edits so far, so switching loses nothing.
  const showFields = (all: boolean) => {
    if (all === showAll) return
    const current = edited.current
    if (current) setReview((r) => r && { ...r, artifacts: { ...r.artifacts, extractionResult: current } })
    setShowAll(all)
  }

  const openNote = (flag: ReviewFlag) => {
    if (!review) return
    setActive(flag.pointer)
    setOpened((o) => new Set(o).add(flag.pointer))
    enqueue({ type: 'focus', documentId: review.documentId, path: flag.path })
  }

  const next = () => {
    const index = documents.findIndex((d) => d.documentId === selected)
    const after = [...documents.slice(index + 1), ...documents.slice(0, index)].find((d) => d.status === 'ready' || d.status === 'draft')
    if (after) setSelected(after.documentId)
  }

  const save = (kind: 'draft' | 'submit') => ({ validatedData }: { validatedData: unknown }) => {
    if (!review) return
    call(`documents/${encodeURIComponent(review.documentId)}/${kind}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ validatedData }),
    })
      .then(() => {
        dirty.current = false
        toast.success(kind === 'draft' ? 'Draft saved' : 'Review submitted')
        refreshList()
        if (kind === 'submit') next()
      })
      .catch((e) => toast.error(`${kind === 'draft' ? 'Draft' : 'Review'} not saved: ${e}`))
  }

  const reviewed = documents.filter((d) => d.status === 'reviewed').length
  const flags = review?.flags ?? []

  return (
    <div className="flex h-screen flex-col bg-background text-foreground">
      <header className="flex items-center gap-3 border-b border-border px-4 py-2">
        <h1 className="shrink-0 text-base font-semibold">Review</h1>
        <span className="ml-auto shrink-0 text-sm text-muted-foreground">
          {reviewed} of {documents.length} reviewed
        </span>
      </header>

      <div className="flex min-h-0 flex-1">
        <aside className="flex w-80 shrink-0 flex-col border-r border-border">
          <div className="flex flex-col gap-2 border-b border-border p-3">
            <div className="flex items-baseline justify-between">
              <h2 className="text-sm font-semibold">Review notes</h2>
              {flags.length > 0 && <span className="text-xs text-muted-foreground">{opened.size} of {flags.length} opened</span>}
            </div>
            <ToggleGroup
              type="single"
              variant="outline"
              size="sm"
              className="w-full"
              value={showAll ? 'all' : 'flagged'}
              onValueChange={(value) => value && showFields(value === 'all')}
            >
              <ToggleGroupItem value="flagged" className="flex-1">Flagged fields</ToggleGroupItem>
              <ToggleGroupItem value="all" className="flex-1">All fields</ToggleGroupItem>
            </ToggleGroup>
            <p className="text-xs text-muted-foreground">
              {showAll
                ? 'Every field is listed. Values the annotator was sure of show as confirmed.'
                : 'Only the fields the annotator flagged are listed, on every row of their group. Values you edit stay listed.'}
            </p>
          </div>

          {review && flags.length === 0 && <p className="p-3 text-sm text-muted-foreground">The annotator flagged nothing on this document.</p>}
          <ol className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-3">
            {flags.map((flag, i) => {
              const isActive = flag.pointer === active
              return (
                <li key={flag.pointer}>
                  <button
                    onClick={() => openNote(flag)}
                    className={`w-full rounded-md border p-3 text-left hover:bg-muted ${isActive ? 'border-primary bg-muted' : 'border-border'}`}
                  >
                    <span className="flex items-start gap-2">
                      <span
                        className={`flex size-5 shrink-0 items-center justify-center rounded-full text-xs font-medium ${isActive ? 'bg-primary text-primary-foreground' : 'bg-muted'}`}
                      >
                        {i + 1}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block break-words text-sm font-medium">
                          {flag.title}
                          {opened.has(flag.pointer) && <span className="ml-1 text-muted-foreground" aria-label="opened">✓</span>}
                        </span>
                        <span className="block text-xs text-muted-foreground">
                          {[flag.where, flag.page && `page ${flag.page}`].filter(Boolean).join(' · ')}
                        </span>
                      </span>
                      {(flag.records || flag.empty) && (
                        <Badge variant="outline" className="shrink-0">{flag.records ? 'rows' : 'empty'}</Badge>
                      )}
                    </span>
                    <span className="mt-2 block break-words text-sm">{flag.reason}</span>
                    {flag.readings && flag.readings.length > 1 && (
                      <span className="mt-2 flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
                        Readings:
                        {flag.readings.map((reading, j) => (
                          <Badge key={j} variant="secondary">{reading ?? '(empty)'}</Badge>
                        ))}
                      </span>
                    )}
                    {flag.records && (
                      <span className="mt-2 block text-xs text-muted-foreground">Each row is listed by its first field. Check which rows belong in this group; All fields shows their other values.</span>
                    )}
                    {flag.empty && (
                      <span className="mt-2 block text-xs text-muted-foreground">Left empty: it shows as Not extracted. Add a value there if one applies.</span>
                    )}
                  </button>
                </li>
              )
            })}
          </ol>

          <div className="flex max-h-[45%] shrink-0 flex-col border-t border-border">
            <h2 className="px-3 pt-3 text-sm font-semibold">Documents</h2>
            <ul className="flex flex-col gap-1 overflow-y-auto p-2">
              {documents.map((d, i) => (
                <li key={d.documentId}>
                  <button
                    onClick={() => setSelected(d.documentId)}
                    title={d.documentName}
                    className={`flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left hover:bg-muted ${d.documentId === selected ? 'bg-muted font-medium' : ''}`}
                  >
                    <span className="min-w-0 flex-1 truncate font-mono text-xs">{i + 1}. {d.documentId.slice(0, 16)}…</span>
                    {d.flags > 0 && <span className="shrink-0 text-xs text-muted-foreground">{d.flags} notes</span>}
                    <Badge variant={STATUS[d.status].variant} className="shrink-0">{STATUS[d.status].label}</Badge>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </aside>

        <main className="flex min-w-0 flex-1 flex-col">
          <div className="validation-host">
            {artifacts && review && (
              <ValidationStation
                key={stationKey}
                artifacts={artifacts}
                documentId={review.documentId}
                theme="light"
                options={options}
                selectAndFocusFieldValueByPath={focus}
                setFieldValueByPath={setValue}
                onLoaded={(loaded) => setLoadedKey(loaded ? stationKey : null)}
                onDirtyChange={(value) => { if (value) dirty.current = true }}
                onExtractionResultChanged={(result) => (edited.current = result as IXPReviewedExtraction)}
                onSelectAndFocusFieldValueByPathResult={reported('Focus')}
                onSetFieldValueByPathResult={reported('Set value')}
                onSaveAsDraft={save('draft')}
                onSubmit={save('submit')}
              />
            )}
          </div>
        </main>
      </div>
      <Toaster />
    </div>
  )
}

// Loads the web component the dev server serves at /du-vs-wc; without it the station renders nothing.
configureValidationStationWc({ includeFonts: true }).catch((error) => console.error('Validation Station web component failed to load', error))

createRoot(document.getElementById('root')!).render(<App />)
