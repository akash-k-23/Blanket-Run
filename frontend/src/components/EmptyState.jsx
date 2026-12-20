export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="empty-state">
      {Icon && (
        <div className="empty-state-icon" aria-hidden="true">
          <Icon size={24} />
        </div>
      )}
      {title && <h3>{title}</h3>}
      {description && (
        <p className="text-sm text-muted" style={{ maxWidth: "42ch" }}>
          {description}
        </p>
      )}
      {action && <div style={{ marginTop: "0.5rem" }}>{action}</div>}
    </div>
  );
}
