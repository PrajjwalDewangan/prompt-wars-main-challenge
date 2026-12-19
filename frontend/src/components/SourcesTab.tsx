import React, { useRef, useState } from "react";
import {
  CheckCircle2,
  FileSpreadsheet,
  Lock,
  Plus,
  Sparkles,
  Trash2,
  Unlock,
  UploadCloud,
} from "lucide-react";
import { api, CsvColumnMapping, CsvPreview, Evidence } from "../api/client";

interface SourcesTabProps {
  wsId: string;
  evidence: Evidence[];
  onEvidenceChange: (items: Evidence[]) => void;
  onRunAnalysis: () => void;
  onToast: (msg: string) => void;
}

export const SourcesTab: React.FC<SourcesTabProps> = ({
  wsId,
  evidence,
  onEvidenceChange,
  onRunAnalysis,
  onToast,
}) => {
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadErr, setUploadErr] = useState<string | null>(null);

  // Auto-Schema Mapper state
  const [pendingCsvFile, setPendingCsvFile] = useState<File | null>(null);
  const [csvPreview, setCsvPreview] = useState<CsvPreview | null>(null);

  // Paste note state
  const [noteTitle, setNoteTitle] = useState("Quick Reflection");
  const [noteType, setNoteType] = useState<"journal" | "project" | "retro" | "note">("journal");
  const [noteDate, setNoteDate] = useState("2026-07-15");
  const [noteText, setNoteText] = useState("");
  const [notePrivate, setNotePrivate] = useState(false);
  const [savingNote, setSavingNote] = useState(false);

  const handleFile = async (file: File) => {
    setUploadErr(null);
    if (file.name.toLowerCase().endsWith(".csv")) {
      setUploading(true);
      try {
        const preview = await api.previewCsv(wsId, file);
        setPendingCsvFile(file);
        setCsvPreview(preview);
        onToast(`Auto-Schema Mapper scanned ${preview.headers.length} columns (${preview.mapping.mode})`);
      } catch (err) {
        setUploadErr(err instanceof Error ? err.message : "Failed to preview CSV.");
      } finally {
        setUploading(false);
      }
      return;
    }
    setUploading(true);
    try {
      const added = await api.uploadFile(wsId, file);
      onEvidenceChange([...evidence, ...added]);
      onToast(`Ingested ${added.length} items from ${file.name}`);
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const confirmCsvIngest = async () => {
    if (!pendingCsvFile || !csvPreview) return;
    setUploading(true);
    setUploadErr(null);
    try {
      const added = await api.uploadFile(wsId, pendingCsvFile, csvPreview.mapping);
      onEvidenceChange([...evidence, ...added]);
      onToast(`Ingested ${added.length} mapped rows from ${pendingCsvFile.name}`);
      setPendingCsvFile(null);
      setCsvPreview(null);
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "CSV ingestion failed.");
    } finally {
      setUploading(false);
    }
  };

  const updateMappingField = (key: keyof CsvColumnMapping, val: string) => {
    if (!csvPreview) return;
    setCsvPreview({
      ...csvPreview,
      mapping: {
        ...csvPreview.mapping,
        [key]: val === "" ? null : val,
      },
    });
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteText.trim()) return;
    setSavingNote(true);
    setUploadErr(null);
    try {
      const added = await api.addNote(wsId, {
        source_name: noteTitle.trim() || "Pasted Note",
        source_type: noteType,
        date: noteDate,
        text: noteText.trim(),
        is_private: notePrivate,
      });
      onEvidenceChange([...evidence, ...added]);
      setNoteText("");
      onToast(`Added ${added.length} note ${added.length === 1 ? "entry" : "entries"}`);
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "Could not save note.");
    } finally {
      setSavingNote(false);
    }
  };

  const togglePrivate = async (ev: Evidence) => {
    try {
      const updated = await api.patchEvidence(wsId, ev.id, { is_private: !ev.is_private });
      onEvidenceChange(evidence.map((item) => (item.id === ev.id ? updated : item)));
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "Could not update privacy flag.");
    }
  };

  const removeEvidence = async (evId: string) => {
    try {
      await api.deleteEvidence(wsId, evId);
      onEvidenceChange(evidence.filter((item) => item.id !== evId));
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "Could not delete entry.");
    }
  };

  const privateCount = evidence.filter((e) => e.is_private).length;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Drop zone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer.files?.[0];
            if (f) void handleFile(f);
          }}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition ${
            dragging
              ? "border-sky-400 bg-sky-500/10"
              : "border-slate-700 bg-slate-900/60 hover:border-slate-500"
          }`}
        >
          <UploadCloud className="h-10 w-10 text-sky-400" aria-hidden="true" />
          <h2 className="mt-3 text-base font-bold text-white">Drop files from your year</h2>
          <p className="mt-1 max-w-sm text-xs text-slate-400">
            Supports journals (<code>.md</code>, <code>.txt</code>), calendars (<code>.ics</code>), and any messy <code>.csv</code> (Auto-Schema Mapper previews columns before ingesting).
          </p>
          <input
            ref={fileRef}
            type="file"
            accept=".md,.txt,.csv,.ics"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleFile(f);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileRef.current?.click()}
            className="mt-4 rounded-xl bg-sky-500 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
          >
            {uploading ? "Scanning file..." : "Choose File"}
          </button>
        </div>

        {/* Paste note form */}
        <form
          onSubmit={handleAddNote}
          className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-white">Paste a Journal, Project Log, or Retro</h2>
            <span className="text-[11px] text-slate-400">Tip: add [private] inline</span>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <input
              type="text"
              aria-label="Note source name"
              value={noteTitle}
              onChange={(e) => setNoteTitle(e.target.value)}
              placeholder="Source name"
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <select
              aria-label="Note source type"
              value={noteType}
              onChange={(e) => setNoteType(e.target.value as typeof noteType)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            >
              <option value="journal">Journal</option>
              <option value="project">Project log</option>
              <option value="retro">Retro</option>
              <option value="note">Note</option>
            </select>
            <input
              type="date"
              aria-label="Note date"
              value={noteDate}
              onChange={(e) => setNoteDate(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
          </div>
          <textarea
            aria-label="Note content"
            value={noteText}
            onChange={(e) => setNoteText(e.target.value)}
            rows={3}
            placeholder="e.g. 2026-07-14: Took a quiet week off — came back energized and finally finished the roadmap draft."
            className="w-full rounded-xl border border-slate-700 bg-slate-950 p-3 text-xs text-white placeholder-slate-500"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={notePrivate}
                onChange={(e) => setNotePrivate(e.target.checked)}
                className="rounded border-slate-600 bg-slate-950 text-rose-500"
              />
              Mark as private (excluded from shareable story)
            </label>
            <button
              type="submit"
              disabled={savingNote || !noteText.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 px-3.5 py-1.5 text-xs font-bold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              {savingNote ? "Saving..." : "Add Note"}
            </button>
          </div>
        </form>
      </div>

      {uploadErr && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-xs text-rose-200">
          {uploadErr}
        </div>
      )}

      {/* LLM Auto-Schema Mapper Live Badge Preview */}
      {csvPreview && (
        <section
          aria-label="CSV Auto-Schema Mapper preview"
          className="rounded-2xl border border-sky-500/50 bg-sky-950/25 p-5 space-y-4"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-300">
                <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                Auto-Schema Mapper Preview · {csvPreview.mapping.mode.toUpperCase()}
              </div>
              <h3 className="mt-1 text-base font-bold text-white">
                {csvPreview.filename} ({csvPreview.total_rows_estimate} rows detected)
              </h3>
              <p className="mt-0.5 text-xs text-slate-300">{csvPreview.mapping.reasoning}</p>
            </div>
            <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-[11px] font-bold uppercase text-emerald-300">
              {csvPreview.mapping.confidence} confidence
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {(
              [
                ["date_col", "Date col"],
                ["text_col", "Text col"],
                ["numeric_col", "Metric col"],
                ["category_col", "Category col"],
                ["private_col", "Private col"],
              ] as const
            ).map(([key, label]) => (
              <div key={key}>
                <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  {label}
                </label>
                <select
                  value={(csvPreview.mapping[key] as string) || ""}
                  onChange={(e) => updateMappingField(key, e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs text-white"
                >
                  <option value="">(none)</option>
                  {csvPreview.headers.map((h) => (
                    <option key={h} value={h}>
                      {h}
                    </option>
                  ))}
                </select>
              </div>
            ))}
            <div>
              <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400">
                Source type
              </label>
              <select
                value={csvPreview.mapping.source_type}
                onChange={(e) => updateMappingField("source_type", e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs text-white"
              >
                <option value="expense">expense</option>
                <option value="calendar">calendar</option>
                <option value="journal">journal</option>
                <option value="project">project</option>
                <option value="retro">retro</option>
                <option value="note">note</option>
              </select>
            </div>
          </div>

          {/* Sample row preview */}
          <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950/60">
            <table className="w-full text-left text-[11px] text-slate-300">
              <thead className="bg-slate-900 text-slate-400">
                <tr>
                  {csvPreview.headers.map((h) => (
                    <th key={h} className="whitespace-nowrap px-3 py-2 font-semibold">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {csvPreview.sample_rows.map((row, idx) => (
                  <tr key={idx} className="border-t border-slate-800/70">
                    {csvPreview.headers.map((h) => (
                      <td key={h} className="max-w-[200px] truncate px-3 py-1.5">
                        {row[h]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setPendingCsvFile(null);
                setCsvPreview(null);
              }}
              className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={uploading}
              onClick={confirmCsvIngest}
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              Ingest Mapped Rows
            </button>
          </div>
        </section>
      )}

      {/* Evidence Ledger */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-white">
              Evidence Ledger ({evidence.length} atoms)
            </h2>
            <p className="text-xs text-slate-400">
              {privateCount} marked private — guaranteed stripped before shareable story generation.
            </p>
          </div>
          <button
            type="button"
            onClick={onRunAnalysis}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-500 px-4 py-2 text-xs font-bold text-white transition hover:bg-indigo-400"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Analyze Year
          </button>
        </div>

        <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
          {evidence.map((ev) => (
            <div
              key={ev.id}
              className={`flex items-start justify-between gap-3 rounded-xl border p-3 ${
                ev.is_private
                  ? "border-rose-500/35 bg-rose-950/15"
                  : "border-slate-800 bg-slate-950/60"
              }`}
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="font-mono text-sky-400">{ev.id}</span>
                  <span className="text-slate-400">{ev.date}</span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 uppercase text-slate-300">
                    {ev.source_type}
                  </span>
                  <span className="text-slate-400">{ev.source_name}</span>
                  {ev.is_private && (
                    <span className="rounded-full bg-rose-500/20 px-2 py-0.5 font-semibold text-rose-300">
                      PRIVATE
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-200">{ev.text}</p>
              </div>
              <div className="flex shrink-0 items-center gap-1">
                <button
                  type="button"
                  onClick={() => void togglePrivate(ev)}
                  aria-label={ev.is_private ? "Mark entry as public" : "Mark entry as private"}
                  title={ev.is_private ? "Private — click to make public" : "Public — click to mark private"}
                  className={`rounded-lg p-1.5 transition ${
                    ev.is_private
                      ? "bg-rose-500/20 text-rose-300 hover:bg-rose-500/30"
                      : "text-slate-400 hover:bg-slate-800 hover:text-white"
                  }`}
                >
                  {ev.is_private ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() => void removeEvidence(ev.id)}
                  aria-label={`Delete evidence ${ev.id}`}
                  className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
