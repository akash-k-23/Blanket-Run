import { useId, useState } from "react";
import { Eye, EyeOff } from "lucide-react";

export function Input({
  label,
  type = "text",
  error,
  hint,
  required = false,
  className = "",
  inputClassName = "",
  id,
  ...props
}) {
  const generatedId = useId();
  const fieldId = id || generatedId;
  const [showPassword, setShowPassword] = useState(false);

  const isPassword = type === "password";
  const resolvedType = isPassword ? (showPassword ? "text" : "password") : type;

  return (
    <div className={["field", className].filter(Boolean).join(" ")}>
      {label && (
        <label htmlFor={fieldId} className="field-label">
          {label}
          {required && (
            <span className="field-required" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}
      <div className="input-wrap">
        <input
          id={fieldId}
          type={resolvedType}
          className={[
            "input",
            error ? "input-error" : "",
            isPassword ? "input-with-toggle" : "",
            inputClassName,
          ]
            .filter(Boolean)
            .join(" ")}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${fieldId}-err` : hint ? `${fieldId}-hint` : undefined}
          required={required}
          {...props}
        />
        {isPassword && (
          <button
            type="button"
            className="input-toggle-btn"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? "Hide password" : "Show password"}
          >
            {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        )}
      </div>
      {error ? (
        <span id={`${fieldId}-err`} className="field-error">
          {error}
        </span>
      ) : hint ? (
        <span id={`${fieldId}-hint`} className="field-hint">
          {hint}
        </span>
      ) : null}
    </div>
  );
}

export function Textarea({
  label,
  error,
  hint,
  required = false,
  className = "",
  id,
  ...props
}) {
  const generatedId = useId();
  const fieldId = id || generatedId;

  return (
    <div className={["field", className].filter(Boolean).join(" ")}>
      {label && (
        <label htmlFor={fieldId} className="field-label">
          {label}
          {required && (
            <span className="field-required" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}
      <textarea
        id={fieldId}
        className={["textarea", error ? "input-error" : ""].filter(Boolean).join(" ")}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${fieldId}-err` : hint ? `${fieldId}-hint` : undefined}
        required={required}
        {...props}
      />
      {error ? (
        <span id={`${fieldId}-err`} className="field-error">
          {error}
        </span>
      ) : hint ? (
        <span id={`${fieldId}-hint`} className="field-hint">
          {hint}
        </span>
      ) : null}
    </div>
  );
}

export function Select({
  label,
  error,
  hint,
  required = false,
  className = "",
  id,
  children,
  ...props
}) {
  const generatedId = useId();
  const fieldId = id || generatedId;

  return (
    <div className={["field", className].filter(Boolean).join(" ")}>
      {label && (
        <label htmlFor={fieldId} className="field-label">
          {label}
          {required && (
            <span className="field-required" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}
      <select
        id={fieldId}
        className={["select", error ? "input-error" : ""].filter(Boolean).join(" ")}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${fieldId}-err` : hint ? `${fieldId}-hint` : undefined}
        required={required}
        {...props}
      >
        {children}
      </select>
      {error ? (
        <span id={`${fieldId}-err`} className="field-error">
          {error}
        </span>
      ) : hint ? (
        <span id={`${fieldId}-hint`} className="field-hint">
          {hint}
        </span>
      ) : null}
    </div>
  );
}
