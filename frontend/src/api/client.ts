import type {
  AdminActionResponse,
  AdminLoginResponse,
  AdminReceiptUrlResponse,
  AdminRegistrationListResponse,
  ApplicationStatusResponse,
  PaymentVerificationResponse,
  PortalConfig,
  ReceiptUploadResponse,
  RegistrationPayload,
  RegistrationResponse,
} from "../types/portal";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

async function parseJsonOrThrow<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join("; ")
          : "Request failed. Please verify your details and try again.";
    throw new Error(detail);
  }
  return data as T;
}

export async function fetchPortalConfig(): Promise<PortalConfig> {
  const res = await fetch(`${API_BASE}/portal-config`);
  return parseJsonOrThrow<PortalConfig>(res);
}

export async function submitRegistration(
  payload: RegistrationPayload
): Promise<RegistrationResponse> {
  const res = await fetch(`${API_BASE}/registrations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow<RegistrationResponse>(res);
}

export async function lookupApplicationStatus(
  request_id: string,
  its_no: string
): Promise<ApplicationStatusResponse> {
  const res = await fetch(`${API_BASE}/registrations/lookup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request_id, its_no }),
  });
  return parseJsonOrThrow<ApplicationStatusResponse>(res);
}

export function uploadReceiptWithProgress(
  requestId: string,
  itsNo: string,
  file: File,
  onProgress: (percent: number) => void
): Promise<ReceiptUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/registrations/${encodeURIComponent(requestId)}/receipt`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      try {
        const parsed = JSON.parse(xhr.responseText || "{}");
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(parsed as ReceiptUploadResponse);
        } else {
          reject(new Error(parsed?.detail || "Receipt upload failed."));
        }
      } catch {
        reject(new Error("Unexpected response from server during receipt upload."));
      }
    };

    xhr.onerror = () => reject(new Error("Network error while uploading receipt."));

    const formData = new FormData();
    formData.append("its_no", itsNo);
    formData.append("file", file);
    xhr.send(formData);
  });
}

export async function adminLogin(
  username: string,
  password: string
): Promise<AdminLoginResponse> {
  const res = await fetch(`${API_BASE}/admin/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  return parseJsonOrThrow<AdminLoginResponse>(res);
}

export interface AdminFilterParams {
  status?: string;
  date_from?: string;
  date_to?: string;
  search?: string;
}

function buildAdminQuery(params: AdminFilterParams): string {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.date_from) qs.set("date_from", params.date_from);
  if (params.date_to) qs.set("date_to", params.date_to);
  if (params.search) qs.set("search", params.search);
  return qs.toString();
}

export async function fetchAdminRegistrations(
  token: string,
  params: AdminFilterParams
): Promise<AdminRegistrationListResponse> {
  const query = buildAdminQuery(params);
  const res = await fetch(`${API_BASE}/admin/registrations${query ? `?${query}` : ""}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<AdminRegistrationListResponse>(res);
}

export async function downloadAdminExport(
  token: string,
  format: "csv" | "xlsx",
  params: AdminFilterParams
): Promise<void> {
  const query = buildAdminQuery(params);
  const sep = query ? `&${query}` : "";
  const res = await fetch(`${API_BASE}/admin/registrations/export?format=${format}${sep}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.detail || "Export failed.");
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `mhm_registrations.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function approveRegistration(
  token: string,
  requestId: string,
  external_entry_confirmed: boolean,
  applicant_name?: string
): Promise<AdminActionResponse> {
  const res = await fetch(`${API_BASE}/admin/registrations/${encodeURIComponent(requestId)}/approve`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      external_entry_confirmed,
      applicant_name: applicant_name?.trim() || undefined,
    }),
  });
  return parseJsonOrThrow<AdminActionResponse>(res);
}

export async function rejectRegistration(
  token: string,
  requestId: string,
  rejection_reason: string
): Promise<AdminActionResponse> {
  const res = await fetch(`${API_BASE}/admin/registrations/${encodeURIComponent(requestId)}/reject`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ rejection_reason }),
  });
  return parseJsonOrThrow<AdminActionResponse>(res);
}

export async function fetchAdminReceiptUrl(
  token: string,
  requestId: string
): Promise<AdminReceiptUrlResponse> {
  const res = await fetch(`${API_BASE}/admin/registrations/${encodeURIComponent(requestId)}/receipt-url`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<AdminReceiptUrlResponse>(res);
}

export async function verifyAdminPayment(
  token: string,
  requestId: string,
  verification_status: "VERIFIED" | "REJECTED",
  notes?: string,
  verification_reference?: string
): Promise<PaymentVerificationResponse> {
  const res = await fetch(`${API_BASE}/admin/registrations/${encodeURIComponent(requestId)}/verify-payment`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      verification_status,
      notes: notes?.trim() || undefined,
      verification_reference: verification_reference?.trim() || undefined,
    }),
  });
  return parseJsonOrThrow<PaymentVerificationResponse>(res);
}
