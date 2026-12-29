import { AlertCircle, CheckCircle2, FileUp, Search } from "lucide-react";
import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { lookupApplicationStatus, uploadReceiptWithProgress } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { ApplicationStatusResponse } from "../types/portal";

const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp", "application/pdf"];
const MAX_BYTES = 5 * 1024 * 1024;

export function ReceiptUploadPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const prefill = location.state as { requestId?: string; itsNo?: string } | null;

  const [requestId, setRequestId] = useState(prefill?.requestId || "");
  const [itsNo, setItsNo] = useState(prefill?.itsNo || "");
  const [application, setApplication] = useState<ApplicationStatusResponse | null>(null);
  const [lookupError, setLookupError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);

  const verifyApplication = async (reqId: string, its: string) => {
    setLookupError(null);
    setApplication(null);
    setVerifying(true);
    try {
      const res = await lookupApplicationStatus(reqId.trim(), its.trim());
      setApplication(res);
    } catch (err) {
      setLookupError(err instanceof Error ? err.message : "Could not verify application.");
    } finally {
      setVerifying(false);
    }
  };

  useEffect(() => {
    if (prefill?.requestId && prefill?.itsNo) {
      verifyApplication(prefill.requestId, prefill.itsNo);
    }
  }, [prefill?.requestId, prefill?.itsNo]);

  const handleLookupSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!requestId.trim() || !/^[0-9]{8}$/.test(itsNo.trim())) {
      setLookupError("Enter both a valid Request ID and 8-digit ITS Number.");
      return;
    }
    verifyApplication(requestId, itsNo);
  };

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setUploadError(null);
    const file = e.target.files?.[0] || null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (!ALLOWED_TYPES.includes(file.type)) {
      setUploadError("Invalid file type. Please select a JPEG, PNG, WEBP image or PDF document.");
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_BYTES) {
      setUploadError("File exceeds the 5 MB size limit.");
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!application || !selectedFile) return;
    setUploadError(null);
    setUploading(true);
    setProgress(0);

    try {
      const result = await uploadReceiptWithProgress(
        application.request_id,
        application.its_no,
        selectedFile,
        setProgress
      );
      navigate("/receipt-upload/success", { state: { receiptResult: result } });
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to upload receipt.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <section className="page-section">
      <div className="container" style={{ maxWidth: "820px" }}>
        <div className="card">
          <h1 style={{ fontSize: "2.1rem", marginBottom: "0.35rem" }}>
            Payment Receipt Submission
          </h1>
          <p style={{ color: "var(--brown-muted)", marginTop: 0, marginBottom: "1.5rem" }}>
            After completing your membership fee payment via the official iJamaat App or Portal,
            identify your approved application below and upload your receipt.
          </p>

          <form onSubmit={handleLookupSubmit} className="form-grid" style={{ alignItems: "end" }}>
            <div className="form-field">
              <label className="form-label" htmlFor="receipt_req_id">
                REQUEST ID *
              </label>
              <input
                id="receipt_req_id"
                className="form-input"
                value={requestId}
                onChange={(e) => setRequestId(e.target.value)}
                placeholder="e.g. MHM-2026-A1B2C3D4"
                required
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="receipt_its_no">
                ITS NO *
              </label>
              <input
                id="receipt_its_no"
                className="form-input"
                inputMode="numeric"
                maxLength={8}
                value={itsNo}
                onChange={(e) => setItsNo(e.target.value)}
                placeholder="8-digit ITS number"
                required
              />
            </div>

            <div className="form-field full-width">
              <button type="submit" className="btn btn-secondary" disabled={verifying}>
                <Search size={17} />
                <span>{verifying ? "Verifying Application..." : "Verify Application"}</span>
              </button>
            </div>
          </form>

          {lookupError && (
            <div className="alert alert-error" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{lookupError}</span>
            </div>
          )}

          {application && (
            <div style={{ marginTop: "2rem", borderTop: "1px solid var(--border-warm)", paddingTop: "1.5rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem", marginBottom: "1rem" }}>
                <div>
                  <span style={{ fontSize: "0.85rem", color: "var(--brown-muted)", display: "block" }}>
                    Application Verified
                  </span>
                  <strong>{application.request_id}</strong> • Marol File: {application.marol_file_no}
                </div>
                <StatusBadge status={application.status} />
              </div>

              {!application.can_upload_receipt ? (
                <div className="alert alert-info">
                  <div>
                    Receipt upload is only enabled when your application status is{" "}
                    <strong>APPROVED</strong> or <strong>PAYMENT_REJECTED</strong>. Current status:{" "}
                    <strong>{application.status}</strong>.
                  </div>
                </div>
              ) : (
                <form onSubmit={handleUpload} style={{ marginTop: "1.25rem" }}>
                  <div className="card-muted" style={{ marginBottom: "1.25rem" }}>
                    <label className="form-label" htmlFor="receipt_file" style={{ display: "block", marginBottom: "0.5rem" }}>
                      SELECT PAYMENT RECEIPT (JPEG, PNG, WEBP, or PDF — Max 5 MB) *
                    </label>
                    <input
                      id="receipt_file"
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
                      onChange={handleFileChange}
                      disabled={uploading}
                    />
                    {selectedFile && (
                      <div style={{ marginTop: "0.75rem", display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.88rem", color: "var(--success-text)" }}>
                        <CheckCircle2 size={16} />
                        <span>
                          Ready: <strong>{selectedFile.name}</strong> ({Math.round(selectedFile.size / 1024)} KB)
                        </span>
                      </div>
                    )}
                  </div>

                  {uploading && (
                    <div style={{ marginBottom: "1rem" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.85rem" }}>
                        <span>Uploading securely...</span>
                        <span>{progress}%</span>
                      </div>
                      <div className="progress-track">
                        <div className="progress-fill" style={{ width: `${progress}%` }} />
                      </div>
                    </div>
                  )}

                  {uploadError && (
                    <div className="alert alert-error">
                      <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                      <span>{uploadError}</span>
                    </div>
                  )}

                  <button type="submit" className="btn btn-primary" disabled={!selectedFile || uploading}>
                    <FileUp size={18} />
                    <span>{uploading ? "Submitting Receipt..." : "Submit Payment Receipt"}</span>
                  </button>
                </form>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
