export const ROLES = [
  { value: "TENANT_ADMINISTRATOR", label: "Tenant administrator" },
  { value: "DATA_STEWARD", label: "Data steward" },
  { value: "SALES_REPRESENTATIVE", label: "Sales representative" },
  { value: "SALES_MANAGER", label: "Sales manager" },
  { value: "CAMPAIGN_MANAGER", label: "Campaign manager" },
  { value: "SUPPORT_AGENT", label: "Support agent" },
  { value: "AUDIT_REVIEWER", label: "Audit reviewer" },
  { value: "BUSINESS_ANALYST", label: "Business analyst" },
];
export const roleLabel = (code: string) => ROLES.find((r) => r.value === code)?.label ?? code;

export const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "km", label: "ខ្មែរ" },
];
export const MEDIA = [
  { value: "email", label: "Email" },
  { value: "phone", label: "Phone" },
  { value: "telegram", label: "Telegram" },
];
export const YES_NO = [
  { value: "true", label: "Yes" },
  { value: "false", label: "No" },
];
export const RETENTION = [
  { value: "exports", label: "Audit exports" },
  { value: "imports", label: "Import files" },
  { value: "notifications", label: "Notifications" },
  { value: "contacts", label: "Contacts with no activity or deals" },
];
export const CURRENCIES = [
  { value: "USD", label: "USD" },
  { value: "KHR", label: "KHR" },
];
export const LEAD_STATUSES = [
  { value: "NEW", label: "New" },
  { value: "QUALIFIED", label: "Qualified" },
  { value: "CONVERTED", label: "Converted" },
  { value: "DISQUALIFIED", label: "Disqualified" },
];
export const DEAL_STATUSES = [
  { value: "OPEN", label: "Open" },
  { value: "WON", label: "Won" },
  { value: "LOST", label: "Lost" },
];
export const TASK_STATUSES = [
  { value: "OPEN", label: "Open" },
  { value: "COMPLETED", label: "Completed" },
];
export const REMINDER_STATES = [
  { value: "PENDING", label: "Pending" },
  { value: "SENT", label: "Sent" },
  { value: "CANCELLED", label: "Cancelled" },
];
export const CALL_OUTCOMES = [
  { value: "ANSWERED", label: "Answered" },
  { value: "NO_ANSWER", label: "No answer" },
  { value: "BUSY", label: "Busy" },
  { value: "LEFT_MESSAGE", label: "Left a message" },
  { value: "WRONG_NUMBER", label: "Wrong number" },
];
export const INFLUENCES = [
  { value: "DECISION_MAKER", label: "Decision maker" },
  { value: "APPROVER", label: "Approver" },
  { value: "INFLUENCER", label: "Influencer" },
  { value: "USER", label: "User" },
  { value: "BLOCKER", label: "Blocker" },
];
export const VISIBILITIES = [
  { value: "INTERNAL", label: "Internal" },
  { value: "EXTERNAL", label: "External" },
];
export const QUOTE_STATUSES = [
  { value: "DRAFT", label: "Draft" },
  { value: "APPROVED", label: "Approved" },
  { value: "ISSUED", label: "Issued" },
  { value: "ACCEPTED", label: "Accepted" },
  { value: "EXPIRED", label: "Expired" },
  { value: "DECLINED", label: "Declined" },
];
export const REVIEW_DECISIONS = [
  { value: "APPROVED", label: "Approved" },
  { value: "REJECTED", label: "Rejected" },
];
export const PURPOSES = [
  { value: "MARKETING", label: "Promotions" },
  { value: "SURVEY", label: "Surveys" },
  { value: "SERVICE", label: "Service replies" },
];
export const DECISIONS = [
  { value: "GRANTED", label: "Allowed" },
  { value: "DENIED", label: "Refused" },
];
export const HOLD_STATES = [
  { value: "ACTIVE", label: "Active" },
  { value: "RELEASED", label: "Released" },
];
export const REQUEST_TYPES = [
  { value: "ACCESS", label: "Copy of data" },
  { value: "CORRECTION", label: "Correction" },
  { value: "ERASURE", label: "Erasure" },
];
export const REQUEST_STATUSES = [
  { value: "OPEN", label: "Open" },
  { value: "VERIFIED", label: "Verified" },
  { value: "COMPLETED", label: "Completed" },
];
export const CONNECTOR_PURPOSES = [
  { value: "BILLING", label: "Billing: receives won deals" },
  { value: "ENQUIRIES", label: "Website form: sends new leads" },
  { value: "MESSAGES", label: "Message service: reports delivery" },
  { value: "OTHER", label: "Other" },
];
export const CAMPAIGN_STATUSES = [
  { value: "DRAFT", label: "Draft" },
  { value: "SCHEDULED", label: "Scheduled" },
  { value: "RUNNING", label: "Running" },
  { value: "COMPLETED", label: "Completed" },
];
export const DELIVERY_STATES = [
  { value: "PENDING", label: "Pending" },
  { value: "SENT", label: "Sent" },
  { value: "DELIVERED", label: "Delivered" },
  { value: "BOUNCED", label: "Bounced" },
  { value: "FAILED", label: "Failed" },
  { value: "SUPPRESSED", label: "Suppressed" },
  { value: "STOPPED", label: "Stopped" },
];
export const RESPONSE_OUTCOMES = [
  { value: "DELIVERED", label: "Delivered" },
  { value: "BOUNCED", label: "Bounced" },
  { value: "OPENED", label: "Opened" },
  { value: "CLICKED", label: "Clicked" },
];
export const HELD_BACK = [
  { value: "NO_PERMISSION", label: "No permission any more" },
  { value: "ADDRESS_NOT_USABLE", label: "The address changed or was refused" },
  { value: "STOPPED", label: "The campaign was stopped" },
  { value: "UNSUPPORTED_MEDIUM", label: "The message service does not carry this medium" },
  { value: "UNCERTAIN", label: "Sending was interrupted, so it was not repeated" },
  { value: "NO_ADDRESS", label: "No verified address that accepts service messages" },
  { value: "TOO_LATE", label: "The message waited too long" },
  { value: "REOPENED", label: "The case was reopened first" },
];
export const SEGMENT_FIELDS = [
  { value: "province", label: "Province" },
  { value: "account_id", label: "Account" },
  { value: "preferred_language", label: "Preferred language" },
  { value: "medium", label: "Medium" },
  { value: "deal_status", label: "Has a deal that is" },
];
export const PRIORITIES = [
  { value: "LOW", label: "Low" },
  { value: "NORMAL", label: "Normal" },
  { value: "HIGH", label: "High" },
  { value: "URGENT", label: "Urgent" },
];
export const CASE_STATUSES = [
  { value: "OPEN", label: "Open" },
  { value: "RESOLVED", label: "Resolved" },
  { value: "CLOSED", label: "Closed" },
];
export const RESOLUTIONS = [
  { value: "SOLVED", label: "Solved" },
  { value: "WORKAROUND", label: "Solved another way" },
  { value: "DUPLICATE", label: "Handled in another case" },
  { value: "NO_FAULT", label: "No fault found" },
  { value: "WITHDRAWN", label: "Withdrawn by the customer" },
];
export const REPLY_VISIBILITIES = [
  { value: "PUBLIC", label: "Public" },
  { value: "PRIVATE", label: "Private" },
];
export const AGREEMENT_STATUSES = [
  { value: "DRAFT", label: "Draft" },
  { value: "ACTIVE", label: "Active" },
  { value: "EXPIRED", label: "Expired" },
];
export const RATINGS = [5, 4, 3, 2, 1].map((n) => ({ value: String(n), label: "★".repeat(n) + "☆".repeat(5 - n) }));
export const METRICS = [
  { value: "LEAD_CONVERSION", label: "Lead conversion" },
  { value: "ROUTING_BACKLOG", label: "Routing backlog" },
  { value: "OPEN_PIPELINE", label: "Open pipeline" },
  { value: "WEIGHTED_PIPELINE", label: "Weighted pipeline" },
  { value: "WIN_RATE", label: "Win rate" },
  { value: "LOST_OPPORTUNITIES", label: "Lost opportunities" },
  { value: "OVERDUE_WORK", label: "Overdue work" },
  { value: "QUOTE_EXPOSURE", label: "Quote exposure" },
  { value: "SUPPRESSION", label: "Suppression" },
  { value: "CAMPAIGN_DELIVERY", label: "Campaign delivery" },
  { value: "CASE_RESPONSE", label: "Case response" },
  { value: "ESCALATION_LOAD", label: "Escalation load" },
  { value: "RENEWAL_EXPOSURE", label: "Renewal exposure" },
  { value: "SURVEY_SCORE", label: "Survey score" },
  { value: "IMPORT_ERRORS", label: "Import errors" },
  { value: "PRIVILEGED_CHANGES", label: "Privileged changes" },
  { value: "QUOTA_ATTAINMENT", label: "Quota attainment" },
];
export const PERIODS = [
  { value: "ALL", label: "All time" },
  { value: "THIS_MONTH", label: "This month" },
  { value: "LAST_MONTH", label: "Last month" },
  { value: "THIS_QUARTER", label: "This quarter" },
  { value: "THIS_YEAR", label: "This year" },
  { value: "LAST_30_DAYS", label: "Last 30 days" },
  { value: "CUSTOM", label: "Chosen dates" },
];
export const CADENCES = [
  { value: "DAILY", label: "Every day" },
  { value: "WEEKLY", label: "Every week" },
  { value: "MONTHLY", label: "Every month" },
];
export const labelIn = (list: { value: string; label: string }[], value: string) => list.find((o) => o.value === value)?.label ?? value;
export const JOB_NAMES = [
  { value: "reminders", label: "Reminders" },
  { value: "campaigns", label: "Campaigns" },
  { value: "support", label: "Support deadlines and replies" },
  { value: "connectors", label: "Deliveries to connectors" },
  { value: "quote_expiry", label: "Expired quotes" },
  { value: "hold_review", label: "Legal holds to review" },
  { value: "renewals", label: "Renewals" },
  { value: "milestones", label: "Milestones" },
  { value: "report_delivery", label: "Report subscriptions" },
  { value: "retention", label: "Retention rules" },
  { value: "audit_verification", label: "Audit trail check" },
];
