import { CheckCircle2, Search } from "lucide-react";
import { useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { StatusBadge } from "../components/StatusBadge";
import type { RegistrationResponse } from "../types/portal";
import { getSavedPendingTicket, savePendingTicket } from "../utils/ticketStorage";

export function RegistrationSuccessPage() {
  const location = useLocation();
  const stateRegistration = (location.state as { registration?: RegistrationResponse } | null)?.registration;
  const registration = stateRegistration || getSavedPendingTicket();

  useEffect(() => {
    if (stateRegistration) {
      savePendingTicket(stateRegistration);
    }
  }, [stateRegistration]);

  if (!registration) {
    return (
      <section className="page-section">
        <div className="container" style={{ maxWidth: "680px" }}>
          <div className="card" style={{ textAlign: "center" }}>
            <h1 style={{ fontSize: "2rem" }}>No Recent Submission Found</h1>
            <p style={{ color: "var(--brown-muted)" }}>
              If you have already submitted an application, you can check its progress using your Request ID and ITS Number.
            </p>
            <div style={{ display: "flex", gap: "0.75rem", justifyContent: "center", marginTop: "1.5rem" }}>
              <Link to="/status" className="btn btn-primary">
                Check Application Status
              </Link>
              <Link to="/register" className="btn btn-secondary">
                New Registration
              </Link>
            </div>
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
                Registration Submitted
              </h1>
              <StatusBadge status={registration.status} />
            </div>
          </div>

          <p style={{ color: "var(--brown-muted)", marginBottom: "1.5rem" }}>
            Your membership request has been recorded and confirmation notifications have been queued for{" "}
            <strong>{registration.email}</strong>. Your ticket details are also saved in this browser until your application is approved.
          </p>

          <div className="card-muted" style={{ display: "grid", gap: "0.75rem", marginBottom: "1.5rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>Request ID</span>
              <strong style={{ fontSize: "1.15rem", letterSpacing: "0.04em" }}>{registration.request_id}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>Marol File No</span>
              <strong>{registration.marol_file_no}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>ITS Number</span>
              <strong>{registration.its_no}</strong>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
              <span style={{ color: "var(--brown-muted)" }}>Consent Recorded</span>
              <span>{new Date(registration.consent_timestamp).toLocaleString()}</span>
            </div>
          </div>

          <div className="alert alert-info">
            <div>
              <strong>Next Step:</strong> Wait for administrative review. Once approved, you will receive an email and WhatsApp message with the official{" "}
              <em>Maktabat Hamidiyah – Marol | Membership Enrollment Guidelines</em> and iJamaat payment instructions.
            </div>
          </div>

          <div style={{ display: "flex", gap: "0.85rem", flexWrap: "wrap", marginTop: "1.5rem" }}>
            <Link to="/status" className="btn btn-primary">
              <Search size={17} />
              <span>Track Application Status</span>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
