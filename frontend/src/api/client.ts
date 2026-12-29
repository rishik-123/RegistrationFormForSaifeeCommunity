import type {
  ApplicationStatusResponse,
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
