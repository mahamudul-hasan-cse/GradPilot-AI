import { getApiV1Url } from "@/lib/utils";
import { apiErrorMessage } from "@/lib/api-error-message";

export type CatalogStats = {
  universities: number;
  scholarships: number;
  source: "database" | "seed" | string;
};

export async function fetchCatalogStats(): Promise<CatalogStats | null> {
  try {
    const response = await fetch(`${getApiV1Url()}/public/catalog-stats`, {
      next: { revalidate: 300 },
    });
    if (!response.ok) return null;
    return (await response.json()) as CatalogStats;
  } catch {
    return null;
  }
}

type WaitlistPayload = {
  email: string;
  plan_id: string;
  consent: boolean;
  source?: string;
};

export async function submitWaitlist(payload: WaitlistPayload): Promise<{ status: string; message: string }> {
  const response = await fetch(`${getApiV1Url()}/public/waitlist`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(apiErrorMessage(body, response.status));
  }
  return body as { status: string; message: string };
}

export async function submitProductFeedback(payload: {
  message: string;
  category?: string;
  page_path?: string;
  visitor_key?: string;
}): Promise<void> {
  const response = await fetch(`${getApiV1Url()}/public/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(apiErrorMessage(body, response.status));
  }
}