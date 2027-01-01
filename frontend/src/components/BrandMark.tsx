/** Product mark and wordmark for Licensing Operations Console. */
export default function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`brand${compact ? " brand--compact" : ""}`}>
      <span className="brand__mark" aria-hidden="true">
        L<span>o</span>
      </span>
      {!compact && (
        <span className="brand__words">
          <span className="brand__name">Licensing Operations</span>
          <span className="brand__product">Console</span>
        </span>
      )}
    </div>
  );
}
