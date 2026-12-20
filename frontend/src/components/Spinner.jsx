export function Spinner({ size = "md", className = "" }) {
  const dimension = size === "sm" ? 15 : size === "lg" ? 28 : 18;
  return (
    <span
      className={["spinner", className].filter(Boolean).join(" ")}
      style={{ width: dimension, height: dimension }}
      aria-hidden="true"
    />
  );
}

export function PageLoader({ label = "Loading..." }) {
  return (
    <div className="page-loader" role="status" aria-live="polite">
      <Spinner size="lg" />
      <span className="text-sm text-muted font-medium">{label}</span>
    </div>
  );
}
