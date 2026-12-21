"use client";

import { Wallet } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/shared/empty-state";
import { ScholarshipMatchEligibility } from "@/components/dashboard/scholarship-match-eligibility";
import { useScholarshipMatches } from "@/hooks/use-queries";

export function ScholarshipMatchesWidget() {
  const { data, isLoading, isError } = useScholarshipMatches();
  const matches = data?.matches ?? [];

  return (
    <Card className="glass lg:col-span-2">
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="text-sm font-medium">Scholarship Matches</CardTitle>
        <Link href="/scholarships" className="text-xs text-primary hover:underline">
          Explore
        </Link>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="space-y-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-20 w-full" />
            ))}
          </div>
        ) : isError || matches.length === 0 ? (
          <EmptyState
            icon={Wallet}
            title="No scholarships found"
            description="Update your profile and we'll surface funding opportunities."
            action={{ label: "Find scholarships", href: "/scholarships" }}
            className="border-0 p-4"
          />
        ) : (
          <ul className="space-y-3" role="list">
            {matches.slice(0, 4).map((m) => (
              <li key={m.scholarship.id} className="rounded-lg border p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-medium text-sm line-clamp-2">{m.scholarship.title}</p>
                  <Badge variant="secondary" className="shrink-0">
                    {Math.round(m.score.scholarship_score)}%
                  </Badge>
                </div>
                <ScholarshipMatchEligibility
                  fitReasons={m.fit_reasons ?? []}
                  gaps={m.gaps ?? []}
                  unknowns={m.unknowns ?? []}
                />
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
