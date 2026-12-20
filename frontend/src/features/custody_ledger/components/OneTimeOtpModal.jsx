import { useEffect, useState } from "react";
import { Check, Copy, ShieldAlert } from "lucide-react";
import { Alert, Button, Modal } from "../../../components";

function formatRemaining(ms) {
  if (ms <= 0) return "Expired";
  const totalSec = Math.floor(ms / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function OneTimeOtpModal({ open, otpData, onClose }) {
  const [remainingMs, setRemainingMs] = useState(0);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!open || !otpData?.expires_at) return undefined;
    const expiryMs = new Date(otpData.expires_at).getTime();
    const tick = () => setRemainingMs(Math.max(0, expiryMs - Date.now()));
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [open, otpData]);

  useEffect(() => {
    if (!open) setCopied(false);
  }, [open]);

  if (!otpData) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(otpData.otp_code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="One-Time Handover OTP"
      description="Share this 6-digit code directly with the receiving shelter."
      footer={
        <div className="cl-actions-row">
          <Button variant="secondary" onClick={handleCopy}>
            {copied ? <Check size={16} /> : <Copy size={16} />}
            {copied ? "Copied" : "Copy OTP"}
          </Button>
          <Button variant="primary" onClick={onClose}>
            I have saved / shared this OTP
          </Button>
        </div>
      }
    >
      <div className="cl-page">
        <Alert variant="warning" title="Shown ONLY ONCE">
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <ShieldAlert size={16} />
            <span>
              {otpData.warning ||
                "Plaintext OTP is never stored in MongoDB or logs. Closing this window hides it permanently."}
            </span>
          </div>
        </Alert>

        <div className="cl-otp-box">
          <div className="text-sm" style={{ opacity: 0.85 }}>
            Verification Code
          </div>
          <div className="cl-otp-code" data-testid="one-time-otp-code">
            {otpData.otp_code}
          </div>
          <div className="cl-otp-countdown">
            Expires in <strong>{formatRemaining(remainingMs)}</strong> · Max{" "}
            {otpData.max_attempts || 5} attempts
          </div>
        </div>
      </div>
    </Modal>
  );
}
