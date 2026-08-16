import type { PageDataSource } from "@ailos/contracts";

export function SourceBadge({ source }: { source: PageDataSource }) {
  return (
    <aside className="source-badge" aria-label="数据来源">
      <span className="source-mode">数据来源：{source.mode}</span>
      <span className="source-pending">待对接：{source.pending_tps.join("、")}</span>
    </aside>
  );
}
