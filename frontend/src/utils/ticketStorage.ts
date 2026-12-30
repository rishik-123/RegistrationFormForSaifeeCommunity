import type { RegistrationResponse } from "../types/portal";

const SAVED_TICKET_KEY = "mhm_pending_ticket";

export function savePendingTicket(ticket: RegistrationResponse): void {
  try {
    localStorage.setItem(SAVED_TICKET_KEY, JSON.stringify(ticket));
  } catch {
    // Ignore storage quota errors
  }
}

export function getSavedPendingTicket(): RegistrationResponse | null {
  try {
    const raw = localStorage.getItem(SAVED_TICKET_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as RegistrationResponse;
  } catch {
    return null;
  }
}

export function clearSavedPendingTicket(): void {
  try {
    localStorage.removeItem(SAVED_TICKET_KEY);
  } catch {
    // Ignore storage errors
  }
}
