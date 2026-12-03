"use client";
import { ChangeEvent, FormEvent, useState } from "react";
import type { CsvUploadResult, LeadSource } from "@/lib/types";
const samples: Array<{ label: string; source: LeadSource; text: string }> = [
  {
    label: "Qualified sales lead example",
    source: "email",
    text: "Hi, I'm Maya from Northstar Labs (maya@openai.com). We need a workflow automation demo next week. Budget is around $10k.",
  },
  {
    label: "Needs review example",
    source: "form",
    text: "Hey, do you build custom AI agents? We might need one for our clinic soon. Reach me at hello@example.com.",
  },
  {
    label: "Spam example",
    source: "dm",
    text: "BUY CHEAP FOLLOWERS NOW CLICK HERE!!!",
  },
];
type Props = {
  onIngest: (source: LeadSource, rawText: string) => Promise<void>;
  onCsvUpload: (file: File) => Promise<CsvUploadResult>;
  onError: (message: string) => void;
};
export function LeadIntakeForm({ onIngest, onCsvUpload, onError }: Props) {
  const [source, setSource] = useState<LeadSource>("email"),
    [rawText, setRawText] = useState(""),
    [submitting, setSubmitting] = useState(false),
    [uploading, setUploading] = useState(false),
    [csvResult, setCsvResult] = useState<CsvUploadResult | null>(null);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!rawText.trim()) return;
    setSubmitting(true);
    try {
      await onIngest(source, rawText);
      setRawText("");
    } catch (e) {
      onError(e instanceof Error ? e.message : "Lead processing failed.");
    } finally {
      setSubmitting(false);
    }
  }
  async function upload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setCsvResult(null);
    try {
      setCsvResult(await onCsvUpload(file));
    } catch (e) {
      onError(e instanceof Error ? e.message : "CSV upload failed.");
    } finally {
      e.target.value = "";
      setUploading(false);
    }
  }
  return (
    <section className="card intake-card">
      <div className="section-heading">
        <div>
          <p className="eyebrow">01 · INTAKE</p>
          <h2>Process a new lead</h2>
        </div>
        <span className="live-label">Live</span>
      </div>
      <form onSubmit={submit}>
        <label>
          Incoming source
          <select
            value={source}
            onChange={(e) => setSource(e.target.value as LeadSource)}
          >
            <option value="email">Email</option>
            <option value="form">Web form</option>
            <option value="dm">Direct message</option>
            <option value="transcript">Transcript</option>
          </select>
        </label>
        <label>
          Unstructured lead text
          <textarea
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder="Paste an email, form response, DM, or conversation transcript…"
            rows={7}
          />
        </label>
        <div className="sample-row">
          {samples.map((s) => (
            <button
              type="button"
              className="sample-button"
              key={s.label}
              onClick={() => {
                setSource(s.source);
                setRawText(s.text);
              }}
            >
              {s.label}
            </button>
          ))}
        </div>
        <button
          className="button button-primary"
          disabled={submitting || !rawText.trim()}
        >
          {submitting ? "Processing…" : "Run triage pipeline"}
        </button>
      </form>
      <div className="csv-zone">
        <div>
          <strong>Batch CSV intake</strong>
          <p>Headers: source, raw_text, optional external_id</p>
        </div>
        <label className="button button-upload">
          {uploading ? "Uploading…" : "Upload CSV"}
          <input type="file" accept=".csv,text/csv" onChange={upload} />
        </label>
      </div>
      {csvResult && (
        <div className="csv-result" role="status">
          <div className="csv-result-summary">
            <strong>Batch complete</strong>
            <span>{csvResult.total_rows} total</span>
            <span>{csvResult.succeeded} processed</span>
            <span>{csvResult.failed} failed</span>
            <span>{csvResult.duplicates} duplicates</span>
          </div>
          {csvResult.failed > 0 && (
            <div className="csv-errors">
              <strong>Rows needing attention</strong>
              <ul>
                {csvResult.rows
                  .filter((row) => !row.success)
                  .map((row) => (
                    <li key={row.row_number}>
                      Row {row.row_number}: {row.error ?? "Processing failed."}
                    </li>
                  ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
