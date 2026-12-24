"use client";

import { Activity } from "lucide-react";
import { ResourcePage } from "@/components/resource-page";

const OUTCOMES = ["LOGIN_SUCCEEDED", "LOGIN_FAILED", "LOGIN_BLOCKED", "ACCOUNT_LOCKED", "MFA_ENROLLED", "MFA_FAILED", "MFA_RESET", "BRANCH_SWITCHED", "BRANCH_DENIED", "NO_BRANCH_ACCESS", "SESSIONS_REVOKED", "REFRESH_REUSED", "TEMPORARY_PASSWORD_ENDED", "PASSWORD_RESET_BY_OPERATOR", "LOGOUT"];

export default function AccessEventsPage() {
  return (
    <ResourcePage
      config={{
        path: "access-events", module: "iam", title: "Access events", noun: "access event", icon: Activity, history: false,
        subtitle: "Sign-ins, refusals and session changes. Passwords and codes are never stored.",
        columns: [
          { key: "outcome", label: "Outcome", kind: "status", sort: true },
          { key: "user_name", label: "User" },
          { key: "attempted_login", label: "Login used" },
          { key: "ip_address", label: "IP address", kind: "code" },
          { key: "created_at", label: "Time", kind: "datetime", sort: true },
          { key: "correlation_id", label: "Request ID", kind: "code", detail: true },
        ],
        filters: [{ name: "outcome", label: "Outcome", options: OUTCOMES.map((o) => ({ value: o, label: o.replaceAll("_", " ") })) }],
      }}
    />
  );
}
