import type { ApplicationStatus } from "../types/portal";

const STATUS_META: Record<ApplicationStatus, { label: string; className: string }> = {
  PENDING_ADMIN_APPROVAL: {
    label: "Pending Admin Approval",
    className: "status-badge status-pending",
  },
  APPROVED: {
    label: "Approved – Awaiting Payment Receipt",
    className: "status-badge status-approved",
  },
  REJECTED: {
    label: "Application Rejected",
    className: "status-badge status-rejected",
  },
  RECEIPT_SUBMITTED: {
    label: "Receipt Submitted – Pending Verification",
    className: "status-badge status-pending",
  },
  PAYMENT_VERIFIED: {
    label: "Payment Verified",
    className: "status-badge status-verified",
  },
  PAYMENT_REJECTED: {
    label: "Payment Receipt Rejected – Re-upload Required",
    className: "status-badge status-rejected",
  },
};

export function StatusBadge({ status }: { status: ApplicationStatus }) {
  const meta = STATUS_META[status] || {
    label: status,
    className: "status-badge status-pending",
  };
  return <span className={meta.className}>{meta.label}</span>;
}
