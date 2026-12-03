import type {
  CsvUploadResult,
  IngestResponse,
  LeadDetail,
  LeadListItem,
  LeadSource,
  LeadStatus,
} from "@/lib/types";
const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options?.headers,
    },
    cache: "no-store",
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? "Request failed.");
  }
  return response.json() as Promise<T>;
}
export const api = {
  listLeads: (status?: LeadStatus) =>
    request<LeadListItem[]>(`/api/leads${status ? `?status=${status}` : ""}`),
  getLead: (id: string) => request<LeadDetail>(`/api/leads/${id}`),
  ingest: (body: { source: LeadSource; raw_text: string }) =>
    request<IngestResponse>("/api/ingest", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  uploadCsv: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<CsvUploadResult>("/api/leads/bulk", {
      method: "POST",
      body: form,
    });
  },
  getWebhook: () =>
    request<{ outbound_webhook_url: string | null }>("/api/settings/webhook"),
  saveWebhook: (outbound_webhook_url: string | null) =>
    request<{ outbound_webhook_url: string | null }>("/api/settings/webhook", {
      method: "PUT",
      body: JSON.stringify({ outbound_webhook_url }),
    }),
  approveLead: (id: string) =>
    request<LeadDetail>(`/api/leads/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  rejectLead: (id: string) =>
    request<LeadDetail>(`/api/leads/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  retryWebhook: (id: string) =>
    request<LeadDetail>(`/api/leads/${id}/retry-webhook`, { method: "POST" }),
  exportUrl: (status?: LeadStatus) =>
    `${baseUrl}/api/leads/export.csv${status ? `?status=${status}` : ""}`,
};
