export type LeadStatus =
  "PROCESSING" | "AUTO_QUALIFIED" | "NEEDS_REVIEW" | "APPROVED" | "REJECTED";
export type LeadSource = "email" | "form" | "dm" | "transcript";
export type Intent = "SALES" | "PARTNERSHIP" | "SUPPORT" | "SPAM" | "UNKNOWN";
export type Enrichment = {
  domain_valid: boolean;
  is_free_email: boolean;
  website_live: boolean;
  website_status_code: number | null;
  website_title: string | null;
  enrichment_errors: string[];
};
export type Extracted = {
  contact_name: string | null;
  email: string | null;
  company_name: string | null;
  company_domain: string | null;
  intent: Intent;
  urgency: "HIGH" | "MEDIUM" | "LOW";
  budget: string | null;
  summary: string;
  confidence_score: number;
  missing_fields: string[];
};
export type LeadListItem = {
  id: string;
  source: string;
  status: LeadStatus;
  contact_name: string | null;
  email: string | null;
  company_name: string | null;
  intent: Intent;
  urgency: string;
  confidence_score: number;
  is_duplicate: boolean;
  created_at: string;
};
export type AuditEvent = {
  id: string;
  event_type: string;
  message: string;
  event_data: Record<string, unknown>;
  created_at: string;
};
export type WebhookDelivery = {
  id: string;
  destination_url: string;
  trigger: string;
  delivery_status: string;
  response_status_code: number | null;
  response_body: string | null;
  error_message: string | null;
  created_at: string;
};
export type LeadDetail = {
  id: string;
  source: string;
  external_id: string | null;
  raw_text: string;
  status: LeadStatus;
  extracted: Extracted;
  enrichment: Enrichment;
  routing_reason: string | null;
  is_duplicate: boolean;
  processing_error: string | null;
  created_at: string;
  updated_at: string;
  events: AuditEvent[];
  webhook_deliveries: WebhookDelivery[];
};
export type IngestResponse = {
  lead_id: string;
  status: "AUTO_QUALIFIED" | "NEEDS_REVIEW" | "REJECTED";
  extracted: Extracted;
  enrichment: Enrichment;
  routing_reason: string;
};

export type CsvRowResult = {
  row_number: number;
  success: boolean;
  lead_id: string | null;
  status: LeadStatus | null;
  is_duplicate: boolean;
  error: string | null;
};

export type CsvUploadResult = {
  total_rows: number;
  succeeded: number;
  failed: number;
  duplicates: number;
  rows: CsvRowResult[];
};
