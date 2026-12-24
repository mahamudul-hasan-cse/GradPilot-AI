export type User = {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  role: string;
  created_at: string;
};

export type TokenResponse = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
};

export type University = {
  id: string;
  name: string;
  country: string;
  city: string | null;
  website: string | null;
  ranking: number | null;
  description: string | null;
  logo_url: string | null;
  is_active: boolean;
  created_at: string;
};

export type Scholarship = {
  id: string;
  title: string;
  provider: string;
  country: string | null;
  amount: string | null;
  currency: string | null;
  description: string | null;
  eligibility: string | null;
  deadline: string | null;
  application_url: string | null;
  source_url: string | null;
  last_checked_at: string | null;
  deadline_status: string | null;
  status: "open" | "upcoming" | "not_announced" | "closed";
  status_label: string;
  dates_note: string | null;
  dates_vary_by: string | null;
  degree_level: string | null;
  funding_type: string | null;
  minimum_gpa: string | null;
  minimum_ielts: string | null;
  research_required: boolean;
  work_experience_required_years: number | null;
  eligible_nationalities: string[] | null;
  eligible_majors: string[] | null;
  is_active: boolean;
  is_expired: boolean;
  is_stale: boolean;
  created_at: string;
};

export type ApplicationStatus =
  | "planning"
  | "preparing"
  | "ready"
  | "submitted"
  | "interview"
  | "accepted"
  | "rejected"
  | "deferred"
  | "withdrawn";

export type Application = {
  id: string;
  user_id: string;
  program_id: string | null;
  university_id: string | null;
  scholarship_id: string | null;
  status: ApplicationStatus;
  notes: string | null;
  submitted_at: string | null;
  deadline: string | null;
  created_at: string;
  updated_at: string;
};

export type PaginatedResponse<T> = {
  items: T[];
  total: number;
  skip: number;
  limit: number;
};
