import type { LeadStatus } from "@/lib/types";
export function StatusPill({ status }: { status: LeadStatus }) {
  return (
    <span className={`status-pill status-${status.toLowerCase()}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}
