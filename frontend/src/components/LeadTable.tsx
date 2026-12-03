import type { LeadListItem, LeadStatus } from "@/lib/types";
import { StatusPill } from "@/components/StatusPill";
import { api } from "@/lib/api";
type Filter = { label: string; value: LeadStatus | "ALL" };
type Props = {
  leads: LeadListItem[];
  loading: boolean;
  filters: Filter[];
  activeFilter: LeadStatus | "ALL";
  onFilterChange: (filter: LeadStatus | "ALL") => void;
  onSelectLead: (lead: LeadListItem) => void;
};
const formatTime = (value: string) =>
  new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
export function LeadTable({
  leads,
  loading,
  filters,
  activeFilter,
  onFilterChange,
  onSelectLead,
}: Props) {
  return (
    <section className="card leads-section">
      <div className="leads-header">
        <div>
          <p className="eyebrow">03 · QUEUE</p>
          <h2>Lead operations</h2>
        </div>
        <div className="leads-actions">
          <div className="filters">
            {filters.map((f) => (
              <button
                key={f.value}
                onClick={() => onFilterChange(f.value)}
                className={activeFilter === f.value ? "is-active" : ""}
              >
                {f.label}
              </button>
            ))}
          </div>
          <a
            className="button button-secondary export-button"
            href={api.exportUrl(
              activeFilter === "ALL" ? undefined : activeFilter,
            )}
          >
            Export CSV
          </a>
        </div>
      </div>
      <div className="lead-table-wrap">
        <table>
          <thead>
            <tr>
              <th>Lead</th>
              <th>Intent</th>
              <th>Confidence</th>
              <th>Status</th>
              <th>Received</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={5} className="empty">
                  Loading leads…
                </td>
              </tr>
            ) : leads.length === 0 ? (
              <tr>
                <td colSpan={5} className="empty">
                  No leads found in this view.
                </td>
              </tr>
            ) : (
              leads.map((lead) => (
                <tr key={lead.id} onClick={() => onSelectLead(lead)}>
                  <td>
                    <strong>
                      {lead.company_name ?? lead.contact_name ?? "Unknown lead"}
                    </strong>
                    <span>{lead.email ?? lead.source}</span>
                  </td>
                  <td>{lead.intent}</td>
                  <td>{Math.round(lead.confidence_score * 100)}%</td>
                  <td>
                    <StatusPill status={lead.status} />
                  </td>
                  <td>{formatTime(lead.created_at)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
