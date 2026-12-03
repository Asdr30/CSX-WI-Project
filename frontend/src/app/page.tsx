"use client";
import { useEffect, useMemo, useState } from "react";
import { DashboardHeader } from "@/components/DashboardHeader";
import { LeadDetailPanel } from "@/components/LeadDetailPanel";
import { LeadIntakeForm } from "@/components/LeadIntakeForm";
import { LeadTable } from "@/components/LeadTable";
import { WebhookSettings } from "@/components/WebhookSettings";
import { api } from "@/lib/api";
import type {
  CsvUploadResult,
  IngestResponse,
  LeadDetail,
  LeadListItem,
  LeadSource,
  LeadStatus,
} from "@/lib/types";

const filters: Array<{ label: string; value: LeadStatus | "ALL" }> = [
  { label: "All leads", value: "ALL" },
  { label: "Qualified", value: "AUTO_QUALIFIED" },
  { label: "Needs review", value: "NEEDS_REVIEW" },
  { label: "Approved", value: "APPROVED" },
  { label: "Rejected", value: "REJECTED" },
];

export default function Home() {
  const [leads, setLeads] = useState<LeadListItem[]>([]);
  const [selectedLead, setSelectedLead] = useState<LeadDetail | null>(null);
  const [filter, setFilter] = useState<LeadStatus | "ALL">("ALL");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reviewCount = useMemo(
    () => leads.filter((lead) => lead.status === "NEEDS_REVIEW").length,
    [leads],
  );
  async function loadLeads(activeFilter = filter) {
    setLoading(true);
    try {
      setLeads(
        await api.listLeads(activeFilter === "ALL" ? undefined : activeFilter),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load leads.");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void loadLeads();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  async function openLead(leadId: string) {
    try {
      setSelectedLead(await api.getLead(leadId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load lead detail.");
    }
  }
  async function handleIngest(source: LeadSource, rawText: string) {
    const result: IngestResponse = await api.ingest({
      source,
      raw_text: rawText,
    });
    setNotice(`Lead processed as ${result.status.replace("_", " ")}.`);
    await loadLeads();
    await openLead(result.lead_id);
  }
  async function handleCsvUpload(file: File): Promise<CsvUploadResult> {
    const result = await api.uploadCsv(file);
    setNotice(
      `CSV complete: ${result.succeeded} succeeded, ${result.failed} failed, ${result.duplicates} duplicates.`,
    );
    await loadLeads();
    return result;
  }
  async function handleReview(action: "approve" | "reject" | "retry-webhook") {
    if (!selectedLead) return;
    const updated =
      action === "approve"
        ? await api.approveLead(selectedLead.id)
        : action === "reject"
          ? await api.rejectLead(selectedLead.id)
          : await api.retryWebhook(selectedLead.id);
    setSelectedLead(updated);
    setNotice(
      action === "retry-webhook"
        ? "Webhook delivery retried."
        : `Lead ${action}d.`,
    );
    await loadLeads();
  }
  return (
    <main className="app-shell">
      <DashboardHeader leadCount={leads.length} reviewCount={reviewCount} />
      {notice && (
        <div className="notice notice-success" role="status">
          {notice}
          <button
            className="icon-button"
            onClick={() => setNotice(null)}
            aria-label="Dismiss notice"
          >
            ×
          </button>
        </div>
      )}
      {error && (
        <div className="notice notice-error" role="alert">
          {error}
          <button
            className="icon-button"
            onClick={() => setError(null)}
            aria-label="Dismiss error"
          >
            ×
          </button>
        </div>
      )}
      <section className="workspace-grid">
        <LeadIntakeForm
          onIngest={handleIngest}
          onCsvUpload={handleCsvUpload}
          onError={setError}
        />
        <WebhookSettings onNotice={setNotice} onError={setError} />
      </section>
      <LeadTable
        leads={leads}
        loading={loading}
        filters={filters}
        activeFilter={filter}
        onFilterChange={(next) => {
          setFilter(next);
          void loadLeads(next);
        }}
        onSelectLead={(lead) => void openLead(lead.id)}
      />
      {selectedLead && (
        <LeadDetailPanel
          lead={selectedLead}
          onClose={() => setSelectedLead(null)}
          onReview={async (action) => {
            try {
              await handleReview(action);
            } catch (e) {
              setError(e instanceof Error ? e.message : "Action failed.");
            }
          }}
        />
      )}
    </main>
  );
}
