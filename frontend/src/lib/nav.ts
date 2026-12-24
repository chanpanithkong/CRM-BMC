// Sidebar, quick-create menu and search. Labels are English source strings; Khmer comes from
// lib/locales/km.json through tr(). `module` is a key of backend app/core/rbac.py MODULES.
import type { LucideIcon } from "lucide-react";
import {
  Activity, AtSign, Banknote, Building2, Contact, FileDown, FileUp, GitMerge, IdCard, Inbox, Landmark, LayoutDashboard, MapPin,
  Percent, Plug, Rows3, Send, ShieldCheck, Timer, Users,
  ArrowRightLeft, BellRing, CalendarClock, CircleX, ClipboardCheck, Handshake, History, ListTodo, Megaphone, Milestone, Phone, Route, StickyNote,
  UserPlus, UsersRound,
  BadgeCheck, FileSignature, FileText, Gavel, ListOrdered, Package, ReceiptText, ShieldQuestion, ToggleRight, Undo2,
  AlarmClock, ArrowLeftRight, Camera, Cog, ChartColumn, ChartPie, FileCheck, Filter, Flag, Goal, Layers, LayoutTemplate, LifeBuoy, MailCheck, MailPlus,
  Headset, MessagesSquare, MousePointerClick, RefreshCw, Rocket, Siren, Star,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  module: string;
  /** Needed in place of "view". */
  action?: string;
}

export interface NavGroup {
  key: string;
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  { key: "main", label: "Main", items: [{ href: "/", label: "Dashboard", icon: LayoutDashboard, module: "dashboard" }] },
  {
    key: "acc",
    label: "Accounts",
    items: [
      { href: "/accounts", label: "Accounts", icon: Building2, module: "acc" },
      { href: "/sites", label: "Sites", icon: MapPin, module: "acc" },
      { href: "/contacts", label: "Contacts", icon: Contact, module: "acc" },
      { href: "/channels", label: "Channels", icon: AtSign, module: "acc" },
      { href: "/merges", label: "Merges", icon: GitMerge, module: "acc" },
    ],
  },
  {
    key: "lea",
    label: "Leads",
    items: [
      { href: "/leads", label: "Leads", icon: UserPlus, module: "lea" },
      { href: "/sources", label: "Sources", icon: Megaphone, module: "lea" },
      { href: "/routing-rules", label: "Routing rules", icon: Route, module: "lea" },
      { href: "/qualifications", label: "Qualifications", icon: ClipboardCheck, module: "lea" },
      { href: "/conversions", label: "Conversions", icon: ArrowRightLeft, module: "lea" },
    ],
  },
  {
    key: "opp",
    label: "Pipeline",
    items: [
      { href: "/opportunities", label: "Opportunities", icon: Handshake, module: "opp" },
      { href: "/stages", label: "Stages", icon: Milestone, module: "opp" },
      { href: "/stage-events", label: "Stage events", icon: History, module: "opp" },
      { href: "/losses", label: "Losses", icon: CircleX, module: "opp" },
      { href: "/stakeholders", label: "Stakeholders", icon: UsersRound, module: "opp" },
    ],
  },
  {
    key: "act",
    label: "Activities",
    items: [
      { href: "/tasks", label: "Tasks", icon: ListTodo, module: "act" },
      { href: "/calls", label: "Calls", icon: Phone, module: "act" },
      { href: "/meetings", label: "Meetings", icon: CalendarClock, module: "act" },
      { href: "/reminders", label: "Reminders", icon: BellRing, module: "act" },
      { href: "/notes", label: "Notes", icon: StickyNote, module: "act" },
    ],
  },
  {
    key: "qte",
    label: "Quotations",
    items: [
      { href: "/quotes", label: "Quotes", icon: FileText, module: "qte" },
      { href: "/products", label: "Products", icon: Package, module: "qte" },
      { href: "/quote-lines", label: "Quote lines", icon: ListOrdered, module: "qte" },
      { href: "/approvals", label: "Approvals", icon: BadgeCheck, module: "qte" },
      { href: "/acceptances", label: "Acceptances", icon: FileSignature, module: "qte" },
      { href: "/invoices", label: "External invoices", icon: ReceiptText, module: "qte" },
    ],
  },
  {
    key: "cns",
    label: "Preferences",
    items: [
      { href: "/preferences", label: "Preferences", icon: ToggleRight, module: "cns" },
      { href: "/proofs", label: "Proofs", icon: ReceiptText, module: "cns" },
      { href: "/withdrawals", label: "Withdrawals", icon: Undo2, module: "cns" },
      { href: "/holds", label: "Holds", icon: Gavel, module: "cns" },
      { href: "/privacy-requests", label: "Privacy requests", icon: ShieldQuestion, module: "cns" },
    ],
  },
  {
    key: "mkt",
    label: "Campaigns",
    items: [
      { href: "/campaigns", label: "Campaigns", icon: Rocket, module: "mkt" },
      { href: "/segments", label: "Segments", icon: Filter, module: "mkt" },
      { href: "/templates", label: "Templates", icon: LayoutTemplate, module: "mkt" },
      { href: "/recipients", label: "Recipients", icon: MailCheck, module: "mkt" },
      { href: "/responses", label: "Responses", icon: MousePointerClick, module: "mkt" },
    ],
  },
  {
    key: "sup",
    label: "Support",
    items: [
      { href: "/cases", label: "Cases", icon: LifeBuoy, module: "sup" },
      { href: "/queues", label: "Queues", icon: Layers, module: "sup" },
      { href: "/targets", label: "Response targets", icon: AlarmClock, module: "sup" },
      { href: "/replies", label: "Replies", icon: MessagesSquare, module: "sup" },
      { href: "/escalations", label: "Escalations", icon: Siren, module: "sup" },
    ],
  },
  {
    key: "ren",
    label: "Renewals",
    items: [
      { href: "/agreements", label: "Agreements", icon: FileCheck, module: "ren" },
      { href: "/milestones", label: "Milestones", icon: Flag, module: "ren" },
      { href: "/renewals", label: "Renewals", icon: RefreshCw, module: "ren" },
      { href: "/surveys", label: "Surveys", icon: Star, module: "ren" },
      { href: "/handoffs", label: "Handoffs", icon: ArrowLeftRight, module: "ren" },
    ],
  },
  {
    key: "rpt",
    label: "Analytics",
    items: [
      { href: "/reports", label: "Reports", icon: ChartColumn, module: "rpt" },
      { href: "/subscriptions", label: "Subscriptions", icon: MailPlus, module: "rpt" },
      { href: "/snapshots", label: "Snapshots", icon: Camera, module: "rpt" },
      { href: "/targets-sales", label: "Sales targets", icon: Goal, module: "rpt" },
      { href: "/attributions", label: "Campaign credit", icon: ChartPie, module: "rpt" },
    ],
  },
  {
    key: "iam",
    label: "Access",
    items: [
      { href: "/tenants", label: "Tenants", icon: Landmark, module: "iam" },
      { href: "/branches", label: "Branches", icon: Building2, module: "iam" },
      { href: "/users", label: "Users", icon: Users, module: "iam" },
      { href: "/memberships", label: "Memberships", icon: IdCard, module: "iam" },
      { href: "/access-events", label: "Access events", icon: Activity, module: "iam" },
      { href: "/support-grants", label: "Support access", icon: Headset, module: "iam" },
    ],
  },
  {
    key: "int",
    label: "Integration",
    items: [
      { href: "/imports", label: "Imports", icon: FileUp, module: "int" },
      { href: "/import-rows", label: "Import rows", icon: Rows3, module: "int" },
      { href: "/connectors", label: "Connectors", icon: Plug, module: "int" },
      { href: "/outbox", label: "Outbox", icon: Send, module: "int" },
      { href: "/receipts", label: "Receipts", icon: Inbox, module: "int" },
      { href: "/jobs", label: "Background work", icon: Cog, module: "int", action: "manage" },
    ],
  },
  {
    key: "aud",
    label: "Governance",
    items: [
      { href: "/audit-events", label: "Audit events", icon: ShieldCheck, module: "aud" },
      { href: "/exports", label: "Exports", icon: FileDown, module: "aud" },
      { href: "/rate-cards", label: "Rate cards", icon: Banknote, module: "aud" },
      { href: "/tax-codes", label: "Tax codes", icon: Percent, module: "aud" },
      { href: "/retention-rules", label: "Retention rules", icon: Timer, module: "aud" },
    ],
  },
];

// Pages open their create form when `?create=1` is present.
export const QUICK_ACTIONS: { href: string; label: string; module: string }[] = [
  { href: "/leads?create=1", label: "New lead", module: "lea" },
  { href: "/opportunities?create=1", label: "New opportunity", module: "opp" },
  { href: "/quotes?create=1", label: "New quote", module: "qte" },
  { href: "/preferences?create=1", label: "New preference", module: "cns" },
  { href: "/privacy-requests?create=1", label: "New privacy request", module: "cns" },
  { href: "/cases?create=1", label: "New case", module: "sup" },
  { href: "/campaigns?create=1", label: "New campaign", module: "mkt" },
  { href: "/agreements?create=1", label: "New agreement", module: "ren" },
  { href: "/reports?create=1", label: "New report", module: "rpt" },
  { href: "/tasks?create=1", label: "New task", module: "act" },
  { href: "/calls?create=1", label: "New call", module: "act" },
  { href: "/contacts?create=1", label: "New contact", module: "acc" },
  { href: "/sites?create=1", label: "New site", module: "acc" },
  { href: "/users?create=1", label: "New user", module: "iam" },
  { href: "/imports?create=1", label: "New import", module: "int" },
  { href: "/rate-cards?create=1", label: "New rate card", module: "aud" },
];

// Ctrl+K: a document number jumps to its list; other text searches the first of these the user may open.
export const SEARCH_PREFIX_ROUTES: { prefix: string; href: string; module: string }[] = [
  { prefix: "LEA-", href: "/leads", module: "lea" },
  { prefix: "OPP-", href: "/opportunities", module: "opp" },
  { prefix: "QTE-", href: "/quotes", module: "qte" },
  { prefix: "PRQ-", href: "/privacy-requests", module: "cns" },
  { prefix: "CMP-", href: "/campaigns", module: "mkt" },
  { prefix: "CAS-", href: "/cases", module: "sup" },
  { prefix: "AGR-", href: "/agreements", module: "ren" },
  { prefix: "TSK-", href: "/tasks", module: "act" },
  { prefix: "IMP-", href: "/imports", module: "int" },
];
export const SEARCH_ROUTES: { href: string; module: string }[] = [
  { href: "/accounts", module: "acc" },
  { href: "/users", module: "iam" },
  { href: "/audit-events", module: "aud" },
];

