"use client";

import { getApiV1Url } from "@/lib/utils";

const VISITOR_KEY_STORAGE = "gp_analytics_vid";

export type AnalyticsEventName =
  | "page_view"
  | "waitlist_open"
  | "waitlist_submit"
  | "waitlist_success"
  | "register_start"
  | "register_complete"
  | "login"
  | "feedback_submit"
  | "pricing_view"
  | "home_cta_click";

function analyticsEnabled(): boolean {
  return process.env.NEXT_PUBLIC_ANALYTICS_ENABLED !== "false";
}

export function getVisitorKey(): string {
  if (typeof window === "undefined") return "";
  try {
    let key = sessionStorage.getItem(VISITOR_KEY_STORAGE);
    if (!key) {
      key = crypto.randomUUID();
      sessionStorage.setItem(VISITOR_KEY_STORAGE, key);
    }
    return key;
  } catch {
    return "";
  }
}

/** Cookie-free, anonymous event — no email, names, or document content. */
export function trackEvent(event: AnalyticsEventName, pagePath?: string): void {
  if (!analyticsEnabled()) return;
  const path = pagePath ?? (typeof window !== "undefined" ? window.location.pathname : undefined);
  const visitor_key = getVisitorKey();
  void fetch(`${getApiV1Url()}/public/analytics`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ event, page_path: path, visitor_key: visitor_key || undefined }),
    keepalive: true,
  }).catch(() => undefined);

  const plausibleDomain = process.env.NEXT_PUBLIC_PLAUSIBLE_DOMAIN;
  if (plausibleDomain && typeof window !== "undefined") {
    const plausible = (window as Window & { plausible?: (name: string, opts?: { props?: Record<string, string> }) => void })
      .plausible;
    plausible?.(event, path ? { props: { path } } : undefined);
  }
}

export function trackPageView(path?: string): void {
  trackEvent("page_view", path);
}