export type ApplicationStatus =
  | "PENDING_ADMIN_APPROVAL"
  | "APPROVED"
  | "REJECTED"
  | "RECEIPT_SUBMITTED"
  | "PAYMENT_VERIFIED"
  | "PAYMENT_REJECTED";

export interface PortalConfig {
  portal_name: string;
  whatsapp_number: string;
  consent_statement: string;
  max_receipt_file_size_mb: number;
  allowed_receipt_types: string[];
  ijaamat_url: string;
  contact_email: string;
  contact_phone: string;
  venue: string;
  library_timings: string;
}

export interface RegistrationPayload {
  marol_file_no: string;
  its_no: string;
  sector?: string | null;
  subsector?: string | null;
  flat_floor_wing: string;
  mobile_number: string;
  whatsapp_number: string;
  email: string;
  consent_accepted: boolean;
}

export interface RegistrationResponse {
  request_id: string;
  status: ApplicationStatus;
  marol_file_no: string;
  its_no: string;
  email: string;
  consent_timestamp: string;
  created_at: string;
  whatsapp_click_to_chat_url: string;
  message: string;
}

export interface AuditLogItem {
  from_status: string | null;
  to_status: string;
  actor_type: string;
  remarks: string | null;
  created_at: string;
}

export interface ReceiptSummary {
  id: number;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  uploaded_at: string;
}

export interface ApplicationStatusResponse {
  request_id: string;
  marol_file_no: string;
  its_no: string;
  sector: string | null;
  subsector: string | null;
  flat_floor_wing: string;
  email: string;
  applicant_name: string | null;
  status: ApplicationStatus;
  can_upload_receipt: boolean;
  rejection_reason: string | null;
  latest_receipt: ReceiptSummary | null;
  created_at: string;
  updated_at: string;
  audit_history: AuditLogItem[];
  whatsapp_click_to_chat_url: string;
}

export interface ReceiptUploadResponse {
  request_id: string;
  status: ApplicationStatus;
  receipt_id: number;
  original_filename: string;
  file_size_bytes: number;
  mime_type: string;
  uploaded_at: string;
  message: string;
}

export interface AdminLoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  username: string;
}

export interface AdminRegistrationItem {
  request_id: string;
  marol_file_no: string;
  its_no: string;
  sector: string | null;
  subsector: string | null;
  flat_floor_wing: string;
  mobile_number: string;
  whatsapp_number: string;
  email: string;
  applicant_name: string | null;
  consent_accepted: boolean;
  consent_timestamp: string;
  status: ApplicationStatus;
  rejection_reason: string | null;
  admin_reference: string | null;
  decision_timestamp: string | null;
  external_entry_confirmed: boolean;
  latest_receipt: ReceiptSummary | null;
  created_at: string;
  updated_at: string;
}

export interface AdminReceiptUrlResponse {
  request_id: string;
  receipt_id: number;
  original_filename: string;
  mime_type: string;
  signed_url: string;
}

export interface PaymentVerificationResponse {
  request_id: string;
  verification_status: string;
  new_status: ApplicationStatus;
  processed_at: string;
  duplicate: boolean;
  receipt_handoff_ready: boolean;
  message: string;
}

export interface AdminRegistrationListResponse {
  total: number;
  items: AdminRegistrationItem[];
}

export interface AdminActionResponse {
  request_id: string;
  decision: string;
  new_status: ApplicationStatus;
  admin_reference: string;
  decision_timestamp: string;
  external_entry_confirmed: boolean;
  message: string;
}
