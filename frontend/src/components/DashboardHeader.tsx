type Props = { leadCount: number; reviewCount: number };
export function DashboardHeader({ leadCount, reviewCount }: Props) {
  return (
    <>
      <header className="topbar">
        <div>
          <p className="eyebrow">FORWARD DEPLOYED ENGINEER TAKE-HOME</p>
          <h1>
            Lead Triage <span>Control Room</span>
          </h1>
        </div>
        <div className="live-chip">
          <i /> Pipeline online
        </div>
      </header>
      <section className="metric-grid" aria-label="Lead overview">
        <article className="metric-card">
          <span>Leads in view</span>
          <strong>{leadCount}</strong>
          <small>Current filter</small>
        </article>
        <article className="metric-card">
          <span>Human review</span>
          <strong>{reviewCount}</strong>
          <small>Action required</small>
        </article>
        <article className="metric-card">
          <span>Ingestion modes</span>
          <strong>3</strong>
          <small>Form · CSV · API</small>
        </article>
      </section>
    </>
  );
}
