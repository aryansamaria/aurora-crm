export interface Page<T> {
  items: T[];
  meta: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
    has_next: boolean;
    has_prev: boolean;
  };
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface MfaChallenge {
  mfa_required: boolean;
  mfa_token: string;
}

export interface OrgSummary {
  id: string;
  name: string;
  slug: string;
  logo_url: string | null;
  role: string | null;
}

export interface SessionResponse {
  user: {
    id: string;
    email: string;
    full_name: string;
    avatar_url: string | null;
    is_email_verified: boolean;
    mfa_enabled: boolean;
  };
  organizations: OrgSummary[];
  active_organization_id: string | null;
  permissions: string[];
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  logo_url: string | null;
  primary_color: string;
  default_currency: string;
  timezone: string;
  plan: string;
}

export type Priority = "low" | "medium" | "high" | "urgent";
export type LeadStatus = "new" | "contacted" | "qualified" | "unqualified" | "converted";
export type OppStatus = "open" | "won" | "lost";

export interface Company {
  id: string;
  name: string;
  domain: string | null;
  website: string | null;
  industry: string | null;
  size: string | null;
  phone: string | null;
  city: string | null;
  country: string | null;
  owner_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Contact {
  id: string;
  first_name: string;
  last_name: string | null;
  full_name: string | null;
  email: string | null;
  phone: string | null;
  mobile: string | null;
  job_title: string | null;
  company_id: string | null;
  owner_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  title: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  phone: string | null;
  company_name: string | null;
  job_title: string | null;
  status: LeadStatus;
  source: string;
  priority: Priority;
  score: number;
  estimated_value: string;
  currency: string;
  owner_id: string | null;
  converted_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Stage {
  id: string;
  pipeline_id: string;
  name: string;
  position: number;
  probability: number;
  color: string;
  is_won: boolean;
  is_lost: boolean;
}

export interface Pipeline {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  position: number;
  stages: Stage[];
}

export interface Opportunity {
  id: string;
  name: string;
  pipeline_id: string;
  stage_id: string;
  contact_id: string | null;
  company_id: string | null;
  amount: string;
  currency: string;
  probability: number;
  status: OppStatus;
  priority: Priority;
  board_position: number;
  expected_revenue: string;
  expected_close_date: string | null;
  owner_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface KanbanCard {
  id: string;
  name: string;
  amount: string;
  currency: string;
  probability: number;
  expected_revenue: string;
  board_position: number;
  priority: Priority;
  owner_id: string | null;
  contact_id: string | null;
  company_id: string | null;
  expected_close_date: string | null;
}

export interface KanbanColumn {
  stage: Stage;
  cards: KanbanCard[];
  total_amount: string;
  weighted_amount: string;
  count: number;
}

export interface KanbanBoard {
  pipeline: Pipeline;
  columns: KanbanColumn[];
}

export interface Activity {
  id: string;
  type: "call" | "meeting" | "email" | "task";
  subject: string;
  notes: string | null;
  status: "planned" | "done" | "cancelled" | "overdue";
  priority: Priority;
  due_at: string | null;
  contact_id: string | null;
  opportunity_id: string | null;
  owner_id: string | null;
  created_at: string;
}

export interface DashboardKpis {
  total_open_pipeline: number;
  weighted_pipeline: number;
  won_value_this_month: number;
  new_leads_this_month: number;
  open_opportunities: number;
  activities_due_today: number;
  win_rate: number;
  avg_deal_size: number;
}

export interface Notification {
  id: string;
  type: string;
  title: string;
  body: string | null;
  link: string | null;
  is_read: boolean;
  created_at: string;
}

export interface Member {
  id: string;
  status: string;
  is_default: boolean;
  user: { id: string; email: string; full_name: string; avatar_url: string | null };
  role: { id: string; name: string; permissions: string[] } | null;
}

export interface Role {
  id: string;
  name: string;
  description: string | null;
  is_system: boolean;
  permissions: string[];
}
