/**
 * Response types for the FastAPI backend (see backend/app/schemas.py).
 * Missing values arrive as `undefined`: the API client strips JSON nulls.
 */

export type Role = "intake" | "reviewer" | "supervisor";

/** The signed-in staff member. */
export interface User {
  userId: number;
  username: string;
  fullName?: string;
  role: Role;
}

export interface Page<T> {
  items: T[];
  /** Opaque token for the next page; undefined when there are no more records. */
  nextCursor?: string;
}

export interface LicenseType {
  code: string;
  name: string;
  termMonths: number;
  feeCents: number;
  renewalFeeCents: number;
  requiredHours: number;
  renewalHours: number;
}

export interface Person {
  applicantId: number;
  fullName: string;
}

export interface Application {
  applicationId: number;
  number: string;
  kind: "NEW" | "RENEWAL";
  status: string;
  /** Calendar date, YYYY-MM-DD. */
  submittedOn: string;
  assignedTo?: string;
  applicant: Person;
  licenseType: LicenseType;
}

export interface AuditEvent {
  eventId: number;
  /** ISO 8601 timestamp. */
  occurredAt: string;
  actor: string;
  actorRole: string;
  action: string;
  entityType: string;
  entityNumber: string;
  fromStatus?: string;
  toStatus?: string;
  comment?: string;
  /** field → [before, after] */
  changes?: Record<string, unknown[]>;
}

export interface AvailableAction {
  action: string;
  label: string;
  commentRequired: boolean;
  /** Reasons it cannot be done yet; empty when it can. */
  blockers: string[];
}

export type Check = "fee_paid" | "education_hours" | "background_check";

export interface ApplicationDetail extends Application {
  licenseId?: number;
  licenseNumber?: string;
  feePaid: boolean;
  educationHours: number;
  requiredHours: number;
  backgroundCheck: "PENDING" | "CLEAR" | "FLAGGED";
  recommendedBy?: string;
  /** Sent back with every change so a stale screen cannot overwrite newer work. */
  version: number;
  actions: AvailableAction[];
  editableChecks: Check[];
  history: AuditEvent[];
}

export interface StatusCount {
  status: string;
  count: number;
}

export interface License {
  licenseId: number;
  number: string;
  status: string;
  issuedOn: string;
  expiresOn: string;
  applicant: Person;
  licenseType: LicenseType;
  /** Why it cannot be renewed today; undefined when it can. */
  renewalBlock?: string;
}

export interface Notification {
  notificationId: number;
  template: string;
  subject: string;
  body: string;
  status: string;
  createdAt: string;
  applicant: Person;
}

export interface BatchResult {
  expired: number;
  reminded: number;
}

export interface PipelineAging {
  status: string;
  open_count: number;
  average_age_days: number;
  oldest_age_days: number;
}

export interface NewApplication {
  typeCode: string;
  firstName: string;
  lastName: string;
  email: string;
}
