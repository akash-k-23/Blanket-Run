import { AlertCircle, CheckCircle2, Info, AlertTriangle } from "lucide-react";

const ICON_MAP = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  danger: AlertCircle,
};

export function Alert({ variant = "info", title, className = "", children, action }) {
  const Icon = ICON_MAP[variant] || Info;
  return (
    <div
      className={["alert", `alert-${variant}`, className].filter(Boolean).join(" ")}
      role={variant === "danger" ? "alert" : "status"}
    >
      <Icon size={18} className="alert-icon" aria-hidden="true" />
      <div className="alert-content">
        {title && <div className="alert-title">{title}</div>}
        <div>{children}</div>
      </div>
      {action && <div>{action}</div>}
    </div>
  );
}
