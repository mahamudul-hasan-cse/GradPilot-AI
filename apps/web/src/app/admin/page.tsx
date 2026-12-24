"use client";

import Link from "next/link";
import { useSession } from "next-auth/react";
import { useCallback, useEffect, useState } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { adminApi, type AdminOverview } from "@/lib/admin-api";

const SECTIONS = [
  { href: "/admin/users", title: "Users", blurb: "Support accounts, roles, and activation." },
  { href: "/admin/scholarships", title: "Scholarships", blurb: "Edit catalogue deadlines and visibility." },
  { href: "/admin/ingestion", title: "Ingestion", blurb: "University pipeline health and jobs." },
  { href: "/admin/applications", title: "Applications", blurb: "Workspace analytics across students." },
  { href: "/admin/profile-intelligence", title: "Profile AI", blurb: "Readiness analysis usage and scores." },
] as const;

export default function AdminOverviewPage() {
  const { data: session } = useSession();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    if (!session?.accessToken) return;
    setLoading(true);
    setError(null);
    try {
      setOverview(await adminApi.overview(session));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load overview");
    } finally {
      setLoading(false);
    }
  }, [session]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-8">
      <p className="max-w-2xl text-sm text-muted-foreground">
        Operator tools for GradPilot: manage student accounts, tune the scholarship catalogue, and monitor ingestion
        and AI analytics.
      </p>

      {error && (
        <p className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <MetricCard label="Users" value={overview?.users_total} loading={loading} sub={`${overview?.users_active ?? "—"} active`} />
        <MetricCard label="Applications" value={overview?.applications_total} loading={loading} />
        <MetricCard label="Scholarships" value={overview?.scholarships_total} loading={loading} />
        <MetricCard label="Open scholarships" value={overview?.scholarships_open} loading={loading} />
        <MetricCard label="Sections" value={SECTIONS.length} loading={false} sub="ops dashboards" />
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {SECTIONS.map((section) => (
          <Link key={section.href} href={section.href} className="block rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            <Card className="h-full transition-colors hover:border-primary/40 hover:bg-muted/20">
              <CardHeader>
                <CardTitle className="text-lg">{section.title}</CardTitle>
                <CardDescription>{section.blurb}</CardDescription>
              </CardHeader>
              <CardContent>
                <span className="text-sm font-medium text-primary">Open →</span>
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}

function MetricCard({
  label,
  value,
  sub,
  loading,
}: {
  label: string;
  value?: number;
  sub?: string;
  loading: boolean;
}) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardDescription>{label}</CardDescription>
        <CardTitle className="text-3xl tabular-nums">{loading ? "…" : (value ?? "—")}</CardTitle>
      </CardHeader>
      {sub && (
        <CardContent>
          <p className="text-xs text-muted-foreground">{sub}</p>
        </CardContent>
      )}
    </Card>
  );
}