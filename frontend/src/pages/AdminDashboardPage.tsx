import {
  AlertCircle,
  CheckCircle2,
  Download,
  Eye,
  FileSpreadsheet,
  LogOut,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  approveRegistration,
  downloadAdminExport,
  fetchAdminReceiptUrl,
  fetchAdminRegistrations,
  rejectRegistration,
  verifyAdminPayment,
} from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { AdminReceiptUrlResponse, AdminRegistrationItem, ApplicationStatus } from "../types/portal";
import { ADMIN_TOKEN_KEY, ADMIN_USER_KEY } from "./AdminLoginPage";

const STATUS_OPTIONS: { value: "" | ApplicationStatus; label: string }[] = [
  { value: "", label: "All Statuses" },
  { value: "PENDING_ADMIN_APPROVAL", label: "Pending Admin Approval" },
  { value: "APPROVED", label: "Approved" },
  { value: "REJECTED", label: "Rejected" },
  { value: "RECEIPT_SUBMITTED", label: "Receipt Submitted" },
  { value: "PAYMENT_VERIFIED", label: "Payment Verified" },
  { value: "PAYMENT_REJECTED", label: "Payment Rejected" },
];

export function AdminDashboardPage() {
  const navigate = useNavigate();
  const token = sessionStorage.getItem(ADMIN_TOKEN_KEY);
  const adminUser = sessionStorage.getItem(ADMIN_USER_KEY) || "Administrator";

  const [items, setItems] = useState<AdminRegistrationItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState("");
  const [exporting, setExporting] = useState<"csv" | "xlsx" | null>(null);

  // Approve modal state
  const [approveTarget, setApproveTarget] = useState<AdminRegistrationItem | null>(null);
  const [externalConfirmed, setExternalConfirmed] = useState(false);
  const [applicantName, setApplicantName] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  // Reject modal state
  const [rejectTarget, setRejectTarget] = useState<AdminRegistrationItem | null>(null);
  const [rejectionReason, setRejectionReason] = useState("");

  // Receipt preview & payment verification state
  const [receiptPreview, setReceiptPreview] = useState<AdminReceiptUrlResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [paymentTarget, setPaymentTarget] = useState<{
    item: AdminRegistrationItem;
    action: "VERIFIED" | "REJECTED";
  } | null>(null);
  const [paymentRef, setPaymentRef] = useState("");
  const [paymentNotes, setPaymentNotes] = useState("");

  const loadData = useCallback(async () => {
    if (!token) {
      navigate("/admin/login");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAdminRegistrations(token, {
        status: statusFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        search: search.trim() || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to load applications.";
      if (msg.toLowerCase().includes("expired") || msg.toLowerCase().includes("authentication")) {
        sessionStorage.removeItem(ADMIN_TOKEN_KEY);
        navigate("/admin/login");
        return;
      }
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [token, navigate, statusFilter, dateFrom, dateTo, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleLogout = () => {
    sessionStorage.removeItem(ADMIN_TOKEN_KEY);
    sessionStorage.removeItem(ADMIN_USER_KEY);
    navigate("/admin/login");
  };

  const handleExport = async (format: "csv" | "xlsx") => {
    if (!token) return;
    setExporting(format);
    setError(null);
    try {
      await downloadAdminExport(token, format, {
        status: statusFilter || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        search: search.trim() || undefined,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  const openApproveModal = (item: AdminRegistrationItem) => {
    setApproveTarget(item);
    setExternalConfirmed(false);
    setApplicantName(item.applicant_name || "");
    setModalError(null);
  };

  const openRejectModal = (item: AdminRegistrationItem) => {
    setRejectTarget(item);
    setRejectionReason("");
    setModalError(null);
  };

  const handleViewReceipt = async (item: AdminRegistrationItem) => {
    if (!token) return;
    setPreviewLoading(true);
    setError(null);
    try {
      const data = await fetchAdminReceiptUrl(token, item.request_id);
      setReceiptPreview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load receipt preview.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const openPaymentModal = (item: AdminRegistrationItem, action: "VERIFIED" | "REJECTED") => {
    setPaymentTarget({ item, action });
    setPaymentRef("");
    setPaymentNotes("");
    setModalError(null);
  };

  const handleConfirmPaymentDecision = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !paymentTarget) return;
    if (paymentTarget.action === "REJECTED" && paymentNotes.trim().length < 3) {
      setModalError("Please provide a rejection reason (at least 3 characters).");
      return;
    }
    setActionBusy(true);
    setModalError(null);
    try {
      const res = await verifyAdminPayment(
        token,
        paymentTarget.item.request_id,
        paymentTarget.action,
        paymentNotes,
        paymentRef
      );
      setNotice(res.message);
      setPaymentTarget(null);
      await loadData();
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Payment verification failed.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleConfirmApprove = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !approveTarget) return;
    if (!externalConfirmed) {
      setModalError("Please confirm that manual entry in the existing admin platform is complete.");
      return;
    }
    setActionBusy(true);
    setModalError(null);
    try {
      const res = await approveRegistration(
        token,
        approveTarget.request_id,
        true,
        applicantName
      );
      setNotice(res.message);
      setApproveTarget(null);
      await loadData();
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setActionBusy(false);
    }
  };

  const handleConfirmReject = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !rejectTarget) return;
    if (rejectionReason.trim().length < 3) {
      setModalError("Please enter a clear rejection reason (at least 3 characters).");
      return;
    }
    setActionBusy(true);
    setModalError(null);
    try {
      const res = await rejectRegistration(token, rejectTarget.request_id, rejectionReason.trim());
      setNotice(res.message);
      setRejectTarget(null);
      await loadData();
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Rejection failed.");
    } finally {
      setActionBusy(false);
    }
  };

  return (
    <section className="page-section">
      <div className="container">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem", marginBottom: "1.25rem" }}>
            <div>
              <h1 style={{ fontSize: "2.15rem", marginBottom: "0.2rem" }}>
                Admin Membership Dashboard
              </h1>
              <p style={{ color: "var(--brown-muted)", margin: 0, fontSize: "0.92rem" }}>
                Signed in as <strong>{adminUser}</strong> • Export applications, complete manual entry in the existing admin platform, then approve or reject here.
              </p>
            </div>
            <button type="button" className="btn btn-secondary" onClick={handleLogout}>
              <LogOut size={16} />
              <span>Sign Out</span>
            </button>
          </div>

          {notice && (
            <div className="alert alert-success">
              <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{notice}</span>
            </div>
          )}

          {error && (
            <div className="alert alert-error">
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>{error}</span>
            </div>
          )}

          {/* Filters & Export */}
          <div className="card-muted" style={{ marginBottom: "1.5rem" }}>
            <div className="admin-filters-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="filter_status">STATUS</label>
                <select
                  id="filter_status"
                  className="form-input"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  {STATUS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="filter_from">FROM DATE</label>
                <input
                  id="filter_from"
                  type="date"
                  className="form-input"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="filter_to">TO DATE</label>
                <input
                  id="filter_to"
                  type="date"
                  className="form-input"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="filter_search">SEARCH</label>
                <input
                  id="filter_search"
                  className="form-input"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Request ID, ITS, Marol File, Email"
                />
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem", marginTop: "1rem" }}>
              <span style={{ fontSize: "0.88rem", color: "var(--brown-muted)" }}>
                Showing <strong>{total}</strong> application{total === 1 ? "" : "s"}
              </span>
              <div style={{ display: "flex", gap: "0.65rem", flexWrap: "wrap" }}>
                <button type="button" className="btn btn-secondary" onClick={loadData} disabled={loading}>
                  <RefreshCw size={15} />
                  <span>Refresh</span>
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => handleExport("csv")}
                  disabled={exporting !== null}
                >
                  <Download size={15} />
                  <span>{exporting === "csv" ? "Exporting..." : "Export CSV"}</span>
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => handleExport("xlsx")}
                  disabled={exporting !== null}
                >
                  <FileSpreadsheet size={15} />
                  <span>{exporting === "xlsx" ? "Exporting..." : "Export Excel (.xlsx)"}</span>
                </button>
              </div>
            </div>
          </div>

          {/* Applications Table */}
          <div className="table-scroll">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Request ID</th>
                  <th>Marol File / ITS</th>
                  <th>Address</th>
                  <th>Contact</th>
                  <th>Submitted</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: "center", padding: "2rem", color: "var(--brown-muted)" }}>
                      Loading applications...
                    </td>
                  </tr>
                ) : items.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ textAlign: "center", padding: "2rem", color: "var(--brown-muted)" }}>
                      No applications match the selected filters.
                    </td>
                  </tr>
                ) : (
                  items.map((item) => (
                    <tr key={item.request_id}>
                      <td>
                        <strong>{item.request_id}</strong>
                        <div style={{ fontSize: "0.78rem", color: "var(--brown-muted)" }}>
                          Consent: {item.consent_accepted ? "Accepted" : "No"}
                        </div>
                      </td>
                      <td>
                        <div><strong>{item.marol_file_no}</strong></div>
                        <div style={{ fontSize: "0.82rem", color: "var(--brown-muted)" }}>ITS: {item.its_no}</div>
                      </td>
                      <td style={{ fontSize: "0.85rem" }}>
                        {(item.sector || item.subsector) && (
                          <div>{[item.sector, item.subsector].filter(Boolean).join(" / ")}</div>
                        )}
                        <div style={{ color: "var(--brown-muted)" }}>{item.flat_floor_wing}</div>
                      </td>
                      <td style={{ fontSize: "0.85rem" }}>
                        <div>{item.email}</div>
                        <div style={{ color: "var(--brown-muted)" }}>M: {item.mobile_number}</div>
                        <div style={{ color: "var(--brown-muted)" }}>WA: {item.whatsapp_number}</div>
                      </td>
                      <td style={{ fontSize: "0.82rem", whiteSpace: "nowrap" }}>
                        {new Date(item.created_at).toLocaleString()}
                      </td>
                      <td>
                        <StatusBadge status={item.status} />
                        {item.admin_reference && (
                          <div style={{ fontSize: "0.76rem", color: "var(--brown-muted)", marginTop: "0.25rem" }}>
                            By {item.admin_reference}
                          </div>
                        )}
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap", alignItems: "center" }}>
                          {item.latest_receipt && (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => handleViewReceipt(item)}
                              disabled={previewLoading}
                            >
                              <Eye size={14} />
                              <span>View Receipt</span>
                            </button>
                          )}

                          {item.status === "PENDING_ADMIN_APPROVAL" && (
                            <>
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => openApproveModal(item)}
                              >
                                <CheckCircle2 size={14} />
                                <span>Approve</span>
                              </button>
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={() => openRejectModal(item)}
                              >
                                <XCircle size={14} />
                                <span>Reject</span>
                              </button>
                            </>
                          )}

                          {item.status === "RECEIPT_SUBMITTED" && (
                            <>
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => openPaymentModal(item, "VERIFIED")}
                              >
                                <CheckCircle2 size={14} />
                                <span>Verify Payment</span>
                              </button>
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={() => openPaymentModal(item, "REJECTED")}
                              >
                                <XCircle size={14} />
                                <span>Reject Payment</span>
                              </button>
                            </>
                          )}

                          {item.status !== "PENDING_ADMIN_APPROVAL" &&
                            item.status !== "RECEIPT_SUBMITTED" &&
                            !item.latest_receipt && (
                              <span style={{ fontSize: "0.8rem", color: "var(--brown-muted)" }}>
                                Decision recorded
                              </span>
                            )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Approve Confirmation Dialog */}
      {approveTarget && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="approve-title">
          <div className="modal-card">
            <h2 id="approve-title" style={{ fontSize: "1.65rem", marginBottom: "0.35rem" }}>
              Confirm External Entry &amp; Approve
            </h2>
            <p style={{ color: "var(--brown-muted)", fontSize: "0.9rem", marginTop: 0 }}>
              Request <strong>{approveTarget.request_id}</strong> (ITS: {approveTarget.its_no}, Marol File:{" "}
              {approveTarget.marol_file_no})
            </p>

            {modalError && (
              <div className="alert alert-error">
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleConfirmApprove} style={{ display: "grid", gap: "1rem" }}>
              <div className="form-field">
                <label className="form-label" htmlFor="approve_applicant_name">
                  RECIPIENT NAME (OPTIONAL — FOR PERSONALIZED GUIDELINES EMAIL)
                </label>
                <input
                  id="approve_applicant_name"
                  className="form-input"
                  value={applicantName}
                  onChange={(e) => setApplicantName(e.target.value)}
                  placeholder="e.g. Hussain Bhai"
                />
              </div>

              <label className="consent-box" htmlFor="confirm_external_entry">
                <input
                  id="confirm_external_entry"
                  type="checkbox"
                  checked={externalConfirmed}
                  onChange={(e) => setExternalConfirmed(e.target.checked)}
                />
                <span style={{ fontSize: "0.9rem" }}>
                  I confirm that I have manually entered this applicant&apos;s details into the existing
                  independent admin platform and wish to approve this application and send the official
                  Membership Enrollment Guidelines email.
                </span>
              </label>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.65rem", marginTop: "0.5rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setApproveTarget(null)}
                  disabled={actionBusy}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={actionBusy}>
                  {actionBusy ? "Approving..." : "Confirm & Approve"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject Reason Dialog */}
      {rejectTarget && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="reject-title">
          <div className="modal-card">
            <h2 id="reject-title" style={{ fontSize: "1.65rem", marginBottom: "0.35rem" }}>
              Reject Membership Application
            </h2>
            <p style={{ color: "var(--brown-muted)", fontSize: "0.9rem", marginTop: 0 }}>
              Request <strong>{rejectTarget.request_id}</strong> (ITS: {rejectTarget.its_no})
            </p>

            {modalError && (
              <div className="alert alert-error">
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleConfirmReject} style={{ display: "grid", gap: "1rem" }}>
              <div className="form-field">
                <label className="form-label" htmlFor="reject_reason">
                  REJECTION REASON (REQUIRED) *
                </label>
                <textarea
                  id="reject_reason"
                  className="form-input"
                  rows={3}
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                  placeholder="Enter the authorised reason for rejection..."
                  required
                />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.65rem", marginTop: "0.5rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setRejectTarget(null)}
                  disabled={actionBusy}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-danger" disabled={actionBusy}>
                  {actionBusy ? "Rejecting..." : "Confirm Rejection"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Receipt Preview Modal */}
      {receiptPreview && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="receipt-preview-title"
          onClick={() => setReceiptPreview(null)}
        >
          <div
            className="modal-card"
            style={{ maxWidth: "680px" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "1rem" }}>
              <div>
                <h2 id="receipt-preview-title" style={{ fontSize: "1.65rem", marginBottom: "0.25rem" }}>
                  Payment Receipt — {receiptPreview.request_id}
                </h2>
                <p style={{ color: "var(--brown-muted)", fontSize: "0.88rem", marginTop: 0 }}>
                  {receiptPreview.original_filename} ({receiptPreview.mime_type})
                </p>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                aria-label="Close receipt preview"
                onClick={() => setReceiptPreview(null)}
              >
                ✕ Close
              </button>
            </div>

            {receiptPreview.mime_type.startsWith("image/") ? (
              <div style={{ textAlign: "center", background: "var(--bg-beige-soft)", padding: "0.75rem", borderRadius: "10px", border: "1px solid var(--border-warm)" }}>
                <img
                  src={receiptPreview.signed_url}
                  alt={receiptPreview.original_filename}
                  style={{ maxWidth: "100%", maxHeight: "55vh", objectFit: "contain", borderRadius: "6px" }}
                />
              </div>
            ) : (
              <div className="alert alert-info">
                <div>
                  PDF receipt ready.{" "}
                  <a
                    href={receiptPreview.signed_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ textDecoration: "underline", fontWeight: 700 }}
                  >
                    Open PDF Receipt in New Tab
                  </a>
                </div>
              </div>
            )}

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.65rem", marginTop: "1rem" }}>
              <a
                href={receiptPreview.signed_url}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-secondary"
              >
                Open Original
              </a>
              <button type="button" className="btn btn-primary" onClick={() => setReceiptPreview(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Payment Verification Modal */}
      {paymentTarget && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="payment-modal-title">
          <div className="modal-card">
            <h2 id="payment-modal-title" style={{ fontSize: "1.65rem", marginBottom: "0.35rem" }}>
              {paymentTarget.action === "VERIFIED" ? "Verify Payment Receipt" : "Reject Payment Receipt"}
            </h2>
            <p style={{ color: "var(--brown-muted)", fontSize: "0.9rem", marginTop: 0 }}>
              Request <strong>{paymentTarget.item.request_id}</strong> (ITS: {paymentTarget.item.its_no})
            </p>

            {modalError && (
              <div className="alert alert-error">
                <AlertCircle size={17} style={{ flexShrink: 0, marginTop: "2px" }} />
                <span>{modalError}</span>
              </div>
            )}

            <form onSubmit={handleConfirmPaymentDecision} style={{ display: "grid", gap: "1rem" }}>
              {paymentTarget.action === "VERIFIED" && (
                <div className="form-field">
                  <label className="form-label" htmlFor="pay_ref">
                    VERIFICATION / TRANSACTION REFERENCE (OPTIONAL)
                  </label>
                  <input
                    id="pay_ref"
                    className="form-input"
                    value={paymentRef}
                    onChange={(e) => setPaymentRef(e.target.value)}
                    placeholder="Auto-generated if left blank"
                  />
                </div>
              )}

              <div className="form-field">
                <label className="form-label" htmlFor="pay_notes">
                  {paymentTarget.action === "REJECTED" ? "REJECTION REASON (REQUIRED) *" : "VERIFICATION NOTES (OPTIONAL)"}
                </label>
                <textarea
                  id="pay_notes"
                  className="form-input"
                  rows={3}
                  value={paymentNotes}
                  onChange={(e) => setPaymentNotes(e.target.value)}
                  placeholder={
                    paymentTarget.action === "REJECTED"
                      ? "Explain why the receipt was rejected (applicant can re-upload)..."
                      : "Optional notes..."
                  }
                  required={paymentTarget.action === "REJECTED"}
                />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.65rem", marginTop: "0.5rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setPaymentTarget(null)}
                  disabled={actionBusy}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className={`btn ${paymentTarget.action === "VERIFIED" ? "btn-primary" : "btn-danger"}`}
                  disabled={actionBusy}
                >
                  {actionBusy
                    ? "Saving..."
                    : paymentTarget.action === "VERIFIED"
                      ? "Confirm Payment Verified"
                      : "Confirm Payment Rejected"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </section>
  );
}
