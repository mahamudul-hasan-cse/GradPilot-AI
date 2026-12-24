import type { Session } from "next-auth";

import type { PaginatedResponse } from "@gradpilot/shared";

import { ApiError, type Scholarship } from "./api";
import { apiErrorMessage } from "./api-error-message";
import { getApiV1Url } from "./utils";

type AdminFetchOptions = {
  session: Session | null;
  method?: string;
  body?: unknown;
};

async function adminFetch<T>(path: string, options: AdminFetchOptions): Promise<T> {
  const token = options.session?.accessToken;
  if (!token) {
    throw new ApiError(401, "Not authenticated");
  }

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };

  const response = await fetch(`${getApiV1Url()}${path}`, {
    method: options.method ?? "GET",
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    cache: "no-store",
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    throw new ApiError(response.status, apiErrorMessage(errorBody, response.status));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export type AdminOverview = {
  users_total: number;
  users_active: number;
  applications_total: number;
  scholarships_total: number;
  scholarships_open: number;
};

export type AdminUserListItem = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
};

export type AdminProfileSummary = {
  nationality: string | null;
  current_country: string | null;
  education_level: string | null;
  field_of_study: string | null;
  target_countries: string[] | null;
  target_degree: string | null;
  updated_at: string | null;
};

export type AdminUserDetail = AdminUserListItem & {
  updated_at: string;
  profile: AdminProfileSummary | null;
  application_count: number;
  last_activity_at: string | null;
};

export type AdminUserUpdate = {
  is_active?: boolean;
  role?: "student" | "admin";
};

export type AdminScholarshipListItem = {
  id: string;
  title: string;
  provider: string;
  country: string | null;
  deadline: string | null;
  opens_on: string | null;
  deadline_status: string | null;
  is_active: boolean;
  created_at: string;
  status: string;
  status_label: string;
};

export type AdminScholarshipUpdate = {
  title?: string;
  provider?: string;
  deadline?: string | null;
  opens_on?: string | null;
  opens_text?: string | null;
  dates_vary_by?: string | null;
  status_until?: string | null;
  dates_note?: string | null;
  deadline_status?: "open" | "upcoming" | "expected" | "unannounced" | "closed";
  is_active?: boolean;
};

export const adminApi = {
  overview(session: Session | null) {
    return adminFetch<AdminOverview>("/admin/overview", { session });
  },
  listUsers(session: Session | null, params?: { q?: string; skip?: number; limit?: number }) {
    const search = new URLSearchParams();
    if (params?.q) search.set("q", params.q);
    if (params?.skip) search.set("skip", String(params.skip));
    if (params?.limit) search.set("limit", String(params.limit));
    const qs = search.toString();
    return adminFetch<PaginatedResponse<AdminUserListItem>>(`/admin/users${qs ? `?${qs}` : ""}`, { session });
  },
  getUser(session: Session | null, userId: string) {
    return adminFetch<AdminUserDetail>(`/admin/users/${userId}`, { session });
  },
  updateUser(session: Session | null, userId: string, body: AdminUserUpdate) {
    return adminFetch<AdminUserDetail>(`/admin/users/${userId}`, { session, method: "PATCH", body });
  },
  listScholarships(
    session: Session | null,
    params?: { q?: string; deadline_status?: string; skip?: number; limit?: number },
  ) {
    const search = new URLSearchParams();
    if (params?.q) search.set("q", params.q);
    if (params?.deadline_status) search.set("deadline_status", params.deadline_status);
    if (params?.skip) search.set("skip", String(params.skip));
    if (params?.limit) search.set("limit", String(params.limit));
    const qs = search.toString();
    return adminFetch<PaginatedResponse<AdminScholarshipListItem>>(
      `/admin/scholarships${qs ? `?${qs}` : ""}`,
      { session },
    );
  },
  getScholarship(session: Session | null, scholarshipId: string) {
    return adminFetch<Scholarship & { status_until?: string | null; updated_at: string }>(
      `/admin/scholarships/${scholarshipId}`,
      { session },
    );
  },
  updateScholarship(session: Session | null, scholarshipId: string, body: AdminScholarshipUpdate) {
    return adminFetch<Scholarship>(`/admin/scholarships/${scholarshipId}`, {
      session,
      method: "PATCH",
      body,
    });
  },
  ingestionDashboard(session: Session | null) {
    return adminFetch<{
      total_sources: number;
      active_sources: number;
      total_universities: number;
      avg_quality_score: number;
      failed_sources: number;
      recent_jobs: Array<{
        id: string;
        job_type: string;
        status: string;
        processed: number;
        succeeded: number;
        failed: number;
        duplicates_merged: number;
        embeddings_indexed: number;
        started_at: string | null;
        completed_at: string | null;
      }>;
    }>("/ingestion/dashboard", { session });
  },
  triggerIngestionJob(session: Session | null, jobType: "incremental" | "full") {
    return adminFetch<unknown>("/ingestion/jobs/trigger", {
      session,
      method: "POST",
      body: { job_type: jobType },
    });
  },
  applicationAnalytics(session: Session | null) {
    return adminFetch<{
      total_applications: number;
      status_distribution: Record<string, number>;
      acceptance_rate: number;
      completion_rate: number;
      country_distribution: Record<string, number>;
      upcoming_deadlines: number;
      recent_applications: Array<{
        id: string;
        status: string;
        progress_percent: number;
        title: string | null;
        created_at: string;
      }>;
    }>("/applications/analytics", { session });
  },
  profileIntelligenceAnalytics(session: Session | null) {
    return adminFetch<{
      total_analyses: number;
      avg_admission_readiness_score: number;
      avg_scholarship_readiness_score: number;
      avg_employability_score: number;
      cache_hit_rate: number;
      tier_distribution: Record<string, number>;
      analyzer_distribution: Record<string, number>;
      recent_analyses: Array<{
        id: string;
        admission_score: number;
        scholarship_score: number;
        employability_score: number;
        tier: string | null;
        analyzer_type: string;
        cache_hit: boolean;
        created_at: string;
      }>;
    }>("/profile/analyze/analytics", { session });
  },
};

export { adminFetch };