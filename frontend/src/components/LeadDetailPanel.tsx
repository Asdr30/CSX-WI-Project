import type { LeadDetail } from "@/lib/types";
import { StatusPill } from "@/components/StatusPill";
type Props = {
  lead: LeadDetail;
  onClose: () => void;
  onReview: (action: "approve" | "reject" | "retry-webhook") => Promise<void>;
};
const formatTime = (value: string) =>
  new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
export function LeadDetailPanel({ lead, onClose, onReview }: Props) {
  return (
    <aside
      className="detail-panel"
      role="dialog"
      aria-modal="true"
      aria-label="Lead trace"
    >
      <div className="detail-header">
        <div>
          <p className="eyebrow">LEAD TRACE</p>
          <h2>
            {lead.extracted.company_name ??
              lead.extracted.contact_name ??
              "Lead detail"}
          </h2>
        </div>
        <button
          className="icon-button"
          onClick={onClose}
          aria-label="Close lead detail"
        >
          ×
        </button>
      </div>
      <StatusPill status={lead.status} />
      <div className="detail-grid">
        <div>
          <span>Contact</span>
          <strong>{lead.extracted.contact_name ?? "Not found"}</strong>
        </div>
        <div>
          <span>Email</span>
          <strong>{lead.extracted.email ?? "Not found"}</strong>
        </div>
        <div>
          <span>Intent</span>
          <strong>{lead.extracted.intent}</strong>
        </div>
        <div>
          <span>Confidence</span>
          <strong>{Math.round(lead.extracted.confidence_score * 100)}%</strong>
        </div>
      </div>
      <section>
        <h3>Original input</h3>
        <p className="raw-text">{lead.raw_text}</p>
      </section>
      <section>
        <h3>Enrichment</h3>
        <div className="enrichment">
          <span>
            MX domain:{" "}
            <b>{lead.enrichment.domain_valid ? "Verified" : "Unverified"}</b>
          </span>
          <span>
            Website:{" "}
            <b>
              {lead.enrichment.website_live
                ? `Live (${lead.enrichment.website_status_code ?? "OK"})`
                : "Unavailable"}
            </b>
          </span>
          <span>
            Free email: <b>{lead.enrichment.is_free_email ? "Yes" : "No"}</b>
          </span>
        </div>
      </section>
      <section>
        <h3>Audit trail</h3>
        <ol className="timeline">
          {lead.events.map((e) => (
            <li key={e.id}>
              <b>{e.event_type.replaceAll("_", " ")}</b>
              <span>{e.message}</span>
              <time>{formatTime(e.created_at)}</time>
            </li>
          ))}
        </ol>
      </section>
      <div className="detail-actions">
        {lead.status === "NEEDS_REVIEW" && (
          <>
            <button
              className="button button-primary"
              onClick={() => void onReview("approve")}
            >
              Approve & deliver
            </button>
            <button
              className="button button-danger"
              onClick={() => void onReview("reject")}
            >
              Reject lead
            </button>
          </>
        )}
        <button
          className="button button-secondary"
          onClick={() => void onReview("retry-webhook")}
        >
          Retry webhook
        </button>
      </div>
    </aside>
  );
}
