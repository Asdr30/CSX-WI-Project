"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
type Props = {
  onNotice: (message: string) => void;
  onError: (message: string) => void;
};
export function WebhookSettings({ onNotice, onError }: Props) {
  const [url, setUrl] = useState(""),
    [saving, setSaving] = useState(false);
  useEffect(() => {
    void api
      .getWebhook()
      .then((d) => setUrl(d.outbound_webhook_url ?? ""))
      .catch(() => undefined);
  }, []);
  async function save() {
    setSaving(true);
    try {
      await api.saveWebhook(url.trim() || null);
      onNotice(
        url.trim()
          ? "Webhook destination saved."
          : "Webhook destination cleared.",
      );
    } catch (e) {
      onError(
        e instanceof Error ? e.message : "Could not save webhook settings.",
      );
    } finally {
      setSaving(false);
    }
  }
  return (
    <aside className="card settings-card">
      <p className="eyebrow">02 · DELIVERY</p>
      <h2>Outbound webhook</h2>
      <p className="muted">
        Qualified and manually approved leads are posted to this destination.
      </p>
      <label>
        HTTPS destination URL
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://webhook.site/…"
        />
      </label>
      <button
        className="button button-secondary"
        onClick={() => void save()}
        disabled={saving}
      >
        {saving ? "Saving…" : "Save webhook"}
      </button>
    </aside>
  );
}
