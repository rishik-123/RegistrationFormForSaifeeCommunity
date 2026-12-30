import { AlertCircle, ArrowRight } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { submitRegistration } from "../api/client";
import type { RegistrationPayload } from "../types/portal";
import { savePendingTicket } from "../utils/ticketStorage";

const CONSENT_TEXT =
  "I have provided accurate information and agree to abide by the applicable rules, regulations and membership guidelines of Maktabat Hamidiyah – Marol.";

const INITIAL_FORM: RegistrationPayload = {
  marol_file_no: "",
  its_no: "",
  sector: "",
  subsector: "",
  flat_floor_wing: "",
  mobile_number: "",
  whatsapp_number: "",
  email: "",
  consent_accepted: false,
};

export function RegisterPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState<RegistrationPayload>(INITIAL_FORM);
  const [errors, setErrors] = useState<Partial<Record<keyof RegistrationPayload, string>>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const validate = (): boolean => {
    const next: Partial<Record<keyof RegistrationPayload, string>> = {};
    if (!form.marol_file_no.trim() || form.marol_file_no.trim().length < 2) {
      next.marol_file_no = "Please enter a valid Marol File No.";
    }
    if (!/^[0-9]{8}$/.test(form.its_no.trim())) {
      next.its_no = "ITS No must be exactly 8 digits.";
    }
    if (!form.sector.trim()) {
      next.sector = "Sector is required.";
    }
    if (!form.subsector.trim()) {
      next.subsector = "Subsector is required.";
    }
    if (!form.flat_floor_wing.trim()) {
      next.flat_floor_wing = "Flat / Floor Number and Wing is required.";
    }
    const cleanMobile = form.mobile_number.replace(/[\s\-()]/g, "");
    if (!/^\+?[0-9]{10,15}$/.test(cleanMobile)) {
      next.mobile_number = "Enter a valid 10–15 digit mobile number.";
    }
    const cleanWa = form.whatsapp_number.replace(/[\s\-()]/g, "");
    if (!/^\+?[0-9]{10,15}$/.test(cleanWa)) {
      next.whatsapp_number = "Enter a valid 10–15 digit WhatsApp number.";
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      next.email = "Enter a valid email address.";
    }
    if (!form.consent_accepted) {
      next.consent_accepted = "You must accept the consent declaration before submitting.";
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitError(null);
    if (!validate()) return;

    setSubmitting(true);
    try {
      const response = await submitRegistration(form);
      savePendingTicket(response);
      navigate("/register/success", { state: { registration: response } });
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Unable to submit registration.");
    } finally {
      setSubmitting(false);
    }
  };

  const updateField = <K extends keyof RegistrationPayload>(key: K, value: RegistrationPayload[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    if (errors[key]) {
      setErrors((prev) => ({ ...prev, [key]: undefined }));
    }
  };

  return (
    <section className="page-section">
      <div className="container" style={{ maxWidth: "820px" }}>
        <div className="card">
          <h1 style={{ fontSize: "2.15rem", marginBottom: "0.35rem" }}>
            Membership Registration Form
          </h1>
          <p style={{ color: "var(--brown-muted)", marginTop: 0, marginBottom: "1.75rem" }}>
            Please complete all required fields accurately. Your application will be reviewed by
            the Maktabat Hamidiyah – Marol administration.
          </p>

          {submitError && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{submitError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="marol_file_no">
                  MAROL FILE NO *
                </label>
                <input
                  id="marol_file_no"
                  className="form-input"
                  value={form.marol_file_no}
                  onChange={(e) => updateField("marol_file_no", e.target.value)}
                  placeholder="e.g. MRL-1042"
                  required
                />
                {errors.marol_file_no && <span className="field-error">{errors.marol_file_no}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="its_no">
                  ITS NO *
                </label>
                <input
                  id="its_no"
                  className="form-input"
                  inputMode="numeric"
                  maxLength={8}
                  value={form.its_no}
                  onChange={(e) => updateField("its_no", e.target.value)}
                  placeholder="8-digit ITS number"
                  required
                />
                {errors.its_no && <span className="field-error">{errors.its_no}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="sector">
                  SECTOR *
                </label>
                <input
                  id="sector"
                  className="form-input"
                  value={form.sector}
                  onChange={(e) => updateField("sector", e.target.value)}
                  placeholder="Enter sector"
                  required
                />
                {errors.sector && <span className="field-error">{errors.sector}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="subsector">
                  SUBSECTOR *
                </label>
                <input
                  id="subsector"
                  className="form-input"
                  value={form.subsector}
                  onChange={(e) => updateField("subsector", e.target.value)}
                  placeholder="Enter subsector"
                  required
                />
                {errors.subsector && <span className="field-error">{errors.subsector}</span>}
              </div>

              <div className="form-field full-width">
                <label className="form-label" htmlFor="flat_floor_wing">
                  FLAT / FLOOR NUMBER AND WING *
                </label>
                <input
                  id="flat_floor_wing"
                  className="form-input"
                  value={form.flat_floor_wing}
                  onChange={(e) => updateField("flat_floor_wing", e.target.value)}
                  placeholder="e.g. Flat 402, 4th Floor, A Wing"
                  required
                />
                {errors.flat_floor_wing && <span className="field-error">{errors.flat_floor_wing}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="mobile_number">
                  MOBILE NUMBER *
                </label>
                <input
                  id="mobile_number"
                  className="form-input"
                  type="tel"
                  value={form.mobile_number}
                  onChange={(e) => updateField("mobile_number", e.target.value)}
                  placeholder="e.g. +919820012345"
                  required
                />
                {errors.mobile_number && <span className="field-error">{errors.mobile_number}</span>}
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="whatsapp_number">
                  WHATSAPP NUMBER *
                </label>
                <input
                  id="whatsapp_number"
                  className="form-input"
                  type="tel"
                  value={form.whatsapp_number}
                  onChange={(e) => updateField("whatsapp_number", e.target.value)}
                  placeholder="e.g. +919820012345"
                  required
                />
                {errors.whatsapp_number && <span className="field-error">{errors.whatsapp_number}</span>}
              </div>

              <div className="form-field full-width">
                <label className="form-label" htmlFor="email">
                  EMAIL ID *
                </label>
                <input
                  id="email"
                  className="form-input"
                  type="email"
                  value={form.email}
                  onChange={(e) => updateField("email", e.target.value)}
                  placeholder="name@example.com"
                  required
                />
                {errors.email && <span className="field-error">{errors.email}</span>}
              </div>

              <div className="form-field full-width">
                <label className="consent-box" htmlFor="consent_accepted">
                  <input
                    id="consent_accepted"
                    type="checkbox"
                    checked={form.consent_accepted}
                    onChange={(e) => updateField("consent_accepted", e.target.checked)}
                  />
                  <span style={{ fontSize: "0.92rem" }}>{CONSENT_TEXT}</span>
                </label>
                {errors.consent_accepted && <span className="field-error">{errors.consent_accepted}</span>}
              </div>
            </div>

            <div style={{ marginTop: "1.75rem", display: "flex", justifyContent: "flex-end" }}>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                <span>{submitting ? "Submitting Application..." : "Submit Membership Request"}</span>
                <ArrowRight size={18} />
              </button>
            </div>
          </form>
        </div>
      </div>
    </section>
  );
}
