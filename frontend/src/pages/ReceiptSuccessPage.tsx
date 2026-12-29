import { CheckCircle2, Search } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { StatusBadge } from "../components/StatusBadge";
import type { ReceiptUploadResponse } from "../types/portal";

export function ReceiptSuccessPage() {
  const location = useLocation();
  const receiptResult = (location.state as { receiptResult?: ReceiptUploadResponse } | null)?.receiptResult;

  if (!receiptResult) {
    return (
      <section className="page-section">
        <div className="container" style={{ maxWidth: "680px" }}>
          <div className="card" style={{ textAlign: "center" }}>
            <h1 style={{ fontSize: "2rem" }}>Receipt Confirmation</h1>
            <p style={{ color: "var(--brown-muted)" }}>
              Check your application status to view uploaded receipt details.
            </p>
            <Link to="/status" className="btn btn-primary">
              Check Application Status
            </Link>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="page-section">
      <div className="container" style={{ maxWidth: "740px" }}>
        <div className="card">
          <div style={{ display: "flex", alignItems: "center", gap: "0.85rem", marginBottom: "1rem" }}>
            <CheckCircle2 size={36} color="var(--success-text)" />
            <div>
              <h1 style={{ fontSize: "2.1rem", marginBottom: "0.15rem" }}>
                Payment Receipt Submitted
              </h1>
              <StatusBadge status={receiptResult.status} />
            </div>
          </div>

          <p style={{ color: "var(--brown-muted)", marginBottom: "1.5rem" }}>
            Thank you. Your payment receipt has been securely stored and forwarded to the authorised
            payment verification team. An acknowledgement email has been triggered.
          </p>

          <div className="card-muted" style={{ display: "grid", gap: "0.7rem", marginBottom: "1.5rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>Request ID</span>
              <strong>{receiptResult.request_id}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>File Submitted</span>
              <strong>{receiptResult.original_filename}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>Submission Reference</span>
              <strong>#{receiptResult.receipt_id}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>Uploaded At</span>
              <span>{new Date(receiptResult.uploaded_at).toLocaleString()}</span>
            </div>
          </div>

          <div className="alert alert-info">
            <div>
              <strong>Important:</strong> Submitting a receipt does not automatically confirm payment.
              Your payment status will be updated once the verification team completes its review.
            </div>
          </div>

          <Link to="/status" className="btn btn-primary">
            <Search size={17} />
            <span>Return to Application Status</span>
          </Link>
        </div>
      </div>
    </section>
  );
}
