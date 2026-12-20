export function Card({ subtle = false, className = "", children, ...props }) {
  return (
    <section
      className={["card", subtle ? "card-subtle" : "", className].filter(Boolean).join(" ")}
      {...props}
    >
      {children}
    </section>
  );
}

export function CardHeader({ title, description, action, className = "" }) {
  return (
    <div className={["card-header", className].filter(Boolean).join(" ")}>
      <div>
        {title && <h2 className="card-title">{title}</h2>}
        {description && <p className="card-description">{description}</p>}
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}

export function CardBody({ className = "", children }) {
  return <div className={["card-body", className].filter(Boolean).join(" ")}>{children}</div>;
}

export function CardFooter({ className = "", children }) {
  return <div className={["card-footer", className].filter(Boolean).join(" ")}>{children}</div>;
}
