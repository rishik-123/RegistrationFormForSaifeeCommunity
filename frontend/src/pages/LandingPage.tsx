import { ArrowRight, BookMarked, CheckCircle2, FileCheck2, Search, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

export function LandingPage() {
  return (
    <section className="page-section">
      <div className="container">
        <div className="hero-card">
          <div className="hero-eyebrow">
            <BookMarked size={15} />
            <span>Maktabat Hamidiyah – Marol</span>
          </div>
          <h1 className="hero-title">
            Community Library Membership Enrollment &amp; Receipt Portal
          </h1>
          <p style={{ maxWidth: "680px", color: "var(--brown-muted)", fontSize: "1.05rem", marginBottom: "1.75rem" }}>
            Welcome to the official digital enrollment desk for Maktabat Hamidiyah – Marol.
            Submit your membership application, track administrative approval, and upload your
            iJamaat payment receipt securely in one place.
          </p>

          <div style={{ display: "flex", gap: "0.9rem", flexWrap: "wrap" }}>
            <Link to="/register" className="btn btn-primary">
              <span>Start Membership Registration</span>
              <ArrowRight size={18} />
            </Link>
            <Link to="/status" className="btn btn-secondary">
              <Search size={17} />
              <span>Check Application Status</span>
            </Link>
            <Link to="/receipt-upload" className="btn btn-secondary">
              <FileCheck2 size={17} />
              <span>Submit Payment Receipt</span>
            </Link>
          </div>
        </div>

        <div style={{ marginTop: "3rem" }}>
          <h2 style={{ fontSize: "1.9rem", marginBottom: "0.35rem" }}>
            How Membership Enrollment Works
          </h2>
          <p style={{ color: "var(--brown-muted)", marginTop: 0 }}>
            A transparent four-stage process designed for community members.
          </p>

          <div className="steps-grid">
            <div className="step-card">
              <div className="step-num">1</div>
              <h3 style={{ fontSize: "1.25rem", marginBottom: "0.4rem" }}>Submit Registration</h3>
              <p style={{ fontSize: "0.9rem", color: "var(--brown-muted)", margin: 0 }}>
                Enter your Marol File No, ITS No, residential details, and contact information to receive a unique Request ID.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">2</div>
              <h3 style={{ fontSize: "1.25rem", marginBottom: "0.4rem" }}>Admin Review</h3>
              <p style={{ fontSize: "0.9rem", color: "var(--brown-muted)", margin: 0 }}>
                The authorised administration verifies your details and sends the official Membership Enrollment Guidelines by email.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">3</div>
              <h3 style={{ fontSize: "1.25rem", marginBottom: "0.4rem" }}>Pay via iJamaat</h3>
              <p style={{ fontSize: "0.9rem", color: "var(--brown-muted)", margin: 0 }}>
                Complete the applicable membership fee externally through the official iJamaat App or iJamaat web portal.
              </p>
            </div>

            <div className="step-card">
              <div className="step-num">4</div>
              <h3 style={{ fontSize: "1.25rem", marginBottom: "0.4rem" }}>Upload Receipt</h3>
              <p style={{ fontSize: "0.9rem", color: "var(--brown-muted)", margin: 0 }}>
                Return here to upload your payment receipt for verification by the authorised payment verification team.
              </p>
            </div>
          </div>
        </div>

        <div className="card-muted" style={{ marginTop: "2.5rem", display: "flex", gap: "1rem", alignItems: "flex-start" }}>
          <ShieldCheck size={24} color="var(--brown-primary)" style={{ flexShrink: 0, marginTop: "2px" }} />
          <div style={{ fontSize: "0.92rem" }}>
            <strong style={{ display: "block", marginBottom: "0.2rem" }}>Security &amp; Privacy Notice</strong>
            This portal never collects or stores card, UPI, or iJamaat login credentials. Uploaded payment receipts are stored privately with restricted access and are only reviewed by authorised verification personnel.
          </div>
        </div>

        <div style={{ marginTop: "1.5rem", display: "flex", gap: "1.5rem", flexWrap: "wrap", fontSize: "0.88rem", color: "var(--brown-muted)" }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
            <CheckCircle2 size={16} color="var(--brown-primary)" /> Instant Request ID generation
          </span>
          <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
            <CheckCircle2 size={16} color="var(--brown-primary)" /> Email updates at every milestone
          </span>
          <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
            <CheckCircle2 size={16} color="var(--brown-primary)" /> WhatsApp click-to-chat assistance
          </span>
        </div>
      </div>
    </section>
  );
}
