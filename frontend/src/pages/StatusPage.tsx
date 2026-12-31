import { AlertCircle, Clock, Search, Upload } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { lookupApplicationStatus } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { ApplicationStatusResponse } from "../types/portal";
import { clearSavedPendingTicket, getSavedPendingTicket } from "../utils/ticketStorage";

export function StatusPage() {
  const savedTicket = getSavedPendingTicket();
  const [requestId, setRequestId] = useState(savedTicket?.request_id || "");
  const [itsNo, setItsNo] = useState(savedTicket?.its_no || "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ApplicationStatusResponse | null>(null);

  const runLookup = useCallback(async (reqId: string, its: string) => {
    setError(null);
    setResult(null);
    setLoading(true);
    try {
      const data = await lookupApplicationStatus(reqId.trim(), its.trim());
      setResult(data);
      if (data.status !== "PENDING_ADMIN_APPROVAL") {
        clearSavedPendingTicket();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to find application.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (savedTicket?.request_id && savedTicket?.its_no) {
      runLookup(savedTicket.request_id, savedTicket.its_no);
    }
  }, [runLookup]);

  const handleLookup = async (e: FormEvent) => {
    e.preventDefault();
    if (!requestId.trim() || !/^[0-9]{8}$/.test(itsNo.trim())) {
      setError("Please enter both your Request ID and 8-digit ITS Number.");
      return;
    }
    await runLookup(requestId, itsNo);
  };

  return (
    <section className="page-section">
      <div className="container" style={{ maxWidth: "820px" }}>
        <div className="card">
          <h1 style={{ fontSize: "2.1rem", marginBottom: "0.35rem" }}>
            Application Status Lookup
          </h1>
          <p style={{ color: "var(--brown-muted)", marginTop: 0, marginBottom: "1.5rem" }}>
            Enter both your Request ID and 8-digit ITS Number to securely view your membership progress.
            Pending tickets submitted from this browser are automatically restored here until approved.
          </p>

          <form onSubmit={handleLookup} className="form-grid" style={{ alignItems: "end" }}>
            <div className="form-field">
              <label className="form-label" htmlFor="lookup_request_id">
                REQUEST ID *
              </label>
              <input
                id="lookup_request_id"
                className="form-input"
                value={requestId}
                onChange={(e) => setRequestId(e.target.value)}
                placeholder="e.g. MHM-2026-A1B2C3D4"
                required
              />
            </div>

            <div className="form-field">
              <label className="form-label" htmlFor="lookup_its_no">
                ITS NO *
              </label>
              <input
                id="lookup_its_no"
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
              <button type="submit" className="btn btn-primary" disabled={loading}>
                <Search size={17} />
                <span>{loading ? "Checking..." : "View Application Status"}</span>
              </button>
            </div>
          </form>

          {error && (
            <div className="alert alert-error" style={{ marginTop: "1.25rem", marginBottom: 0 }}>
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div style={{ marginTop: "2rem", borderTop: "1px solid var(--border-warm)", paddingTop: "1.75rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem", marginBottom: "1.25rem" }}>
                <div>
                  <div style={{ fontSize: "0.85rem", color: "var(--brown-muted)" }}>Request ID</div>
                  <strong style={{ fontSize: "1.25rem" }}>{result.request_id}</strong>
                </div>
                <StatusBadge status={result.status} />
              </div>

              {result.rejection_reason && (
                <div className="alert alert-error">
                  <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
                  <div>
                    <strong>Remarks / Reason:</strong> {result.rejection_reason}
                  </div>
                </div>
              )}

              <div className="card-muted" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem", marginBottom: "1.5rem" }}>
                <div>
                  <div style={{ fontSize: "0.78rem", color: "var(--brown-muted)" }}>MAROL FILE NO</div>
                  <strong>{result.marol_file_no}</strong>
                </div>
                <div>
                  <div style={{ fontSize: "0.78rem", color: "var(--brown-muted)" }}>ITS NO</div>
                  <strong>{result.its_no}</strong>
                </div>
                {result.sector && (
                  <div>
                    <div style={{ fontSize: "0.78rem", color: "var(--brown-muted)" }}>SECTOR / SUBSECTOR</div>
                    <strong>{result.sector}{result.subsector ? ` / ${result.subsector}` : ""}</strong>
                  </div>
                )}
                <div>
                  <div style={{ fontSize: "0.78rem", color: "var(--brown-muted)" }}>RESIDENCE</div>
                  <strong>{result.flat_floor_wing}</strong>
                </div>
              </div>

              {result.latest_receipt && (
                <div className="alert alert-info">
                  <div>
                    <strong>Latest Receipt Uploaded:</strong> {result.latest_receipt.original_filename} (
                    {Math.round(result.latest_receipt.file_size_bytes / 1024)} KB) on{" "}
                    {new Date(result.latest_receipt.uploaded_at).toLocaleString()}
                  </div>
                </div>
              )}

              {result.can_upload_receipt && (
                <div style={{ display: "flex", gap: "0.85rem", flexWrap: "wrap", marginBottom: "1.75rem" }}>
                  <Link
                    to="/receipt-upload"
                    state={{ requestId: result.request_id, itsNo: result.its_no }}
                    className="btn btn-primary"
                  >
                    <Upload size={17} />
                    <span>Upload Payment Receipt</span>
                  </Link>
                </div>
              )}

              <h3 style={{ fontSize: "1.35rem", marginBottom: "0.75rem" }}>Status Audit Timeline</h3>
              <div style={{ display: "grid", gap: "0.65rem" }}>
                {result.audit_history.map((item, idx) => (
                  <div
                    key={idx}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      gap: "1rem",
                      padding: "0.8rem 1rem",
                      background: "var(--bg-beige-soft)",
                      borderRadius: "10px",
                      border: "1px solid var(--border-warm)",
                      fontSize: "0.88rem",
                    }}
                  >
                    <div>
                      <strong>{item.to_status}</strong>
                      {item.remarks && <div style={{ color: "var(--brown-muted)" }}>{item.remarks}</div>}
                    </div>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem", color: "var(--brown-muted)", whiteSpace: "nowrap" }}>
                      <Clock size={14} />
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
