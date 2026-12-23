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
export const labelIn = (list: { value: string; label: string }[], value: string) => list.find((o) => o.value === value)?.label ?? value;
