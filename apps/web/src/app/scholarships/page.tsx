"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Award, Calendar, ExternalLink, Globe, Search, SlidersHorizontal, Wallet, X } from "lucide-react";

import { AppShell } from "@/components/layout/app-shell";
import { EmptyState } from "@/components/shared/empty-state";
import { ListSkeleton } from "@/components/shared/loading-skeletons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  useRemoveSavedScholarshipDeadline,
  useSaveScholarshipDeadline,
  useSavedScholarshipDeadlines,
  useScholarshipsInfinite,
  useDeadlineEmailPreferences,
} from "@/hooks/use-queries";
import type { Scholarship } from "@gradpilot/shared";

const DEGREE_FILTERS = ["All", "masters", "phd", "undergraduate"];
const FUNDING_FILTERS = ["All", "full", "partial"];

function fundingBadge(type: string | null | undefined) {
  if (type === "full") return <Badge className="bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200 text-xs">Fully Funded</Badge>;
  if (type === "partial") return <Badge variant="secondary" className="text-xs">Partial</Badge>;
  return null;
}

const SECTIONS = [
  { status: "open", title: "Open now", badge: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200" },
  { status: "upcoming", title: "Upcoming", badge: "bg-sky-100 text-sky-800 dark:bg-sky-900 dark:text-sky-200" },
  { status: "not_announced", title: "Dates not announced", badge: "bg-muted text-muted-foreground" },
] as const;

// The website can go live minutes before the API that sends `status`.
function sectionFor(s: Scholarship) {
  return SECTIONS.find((section) => section.status === s.status) ?? SECTIONS[2];
}

function StatusBadge({ s }: { s: Scholarship }) {
  const section = sectionFor(s);
  return (
    <Badge className={`gap-1 text-xs ${section.badge}`}>
      <Calendar className="h-2.5 w-2.5" aria-hidden />
      {s.status_label ?? section.title}
    </Badge>
  );
}

function StaleBadge({ s }: { s: Scholarship }) {
  if (!s.is_stale) return null;
  return (
    <Badge variant="outline" className="text-xs gap-1 border-amber-400 text-amber-800 dark:text-amber-200">
      <AlertTriangle className="h-2.5 w-2.5" aria-hidden />
      Verify on official site
    </Badge>
  );
}

function ScholarshipCard({ s, onClick }: { s: Scholarship; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="group w-full text-left" aria-label={`View ${s.title} details`}>
      <Card className="h-full transition-all hover:shadow-md hover:border-primary/30">
        <CardHeader className="pb-2">
          <div className="flex items-start justify-between gap-2">
            <CardTitle className="text-sm font-semibold leading-snug line-clamp-2 group-hover:text-primary transition-colors">
              {s.title}
            </CardTitle>
            {fundingBadge(s.funding_type)}
          </div>
          <p className="text-xs text-muted-foreground">{s.provider}</p>
          <div className="flex flex-wrap gap-1">
            <StatusBadge s={s} />
            <StaleBadge s={s} />
          </div>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {s.description && (
            <p className="text-xs text-muted-foreground line-clamp-2">{s.description}</p>
          )}
          <div className="flex flex-wrap gap-1.5">
            {s.amount && (
              <Badge variant="outline" className="text-xs gap-1">
                <Wallet className="h-2.5 w-2.5" />
                {Number(s.amount).toLocaleString()} {s.currency ?? "USD"}
              </Badge>
            )}
            {s.country && (
              <Badge variant="secondary" className="text-xs gap-1">
                <Globe className="h-2.5 w-2.5" />
                {s.country}
              </Badge>
            )}
            {s.degree_level && (
              <Badge variant="outline" className="text-xs capitalize">
                {s.degree_level}
              </Badge>
            )}
          </div>
        </CardContent>
      </Card>
    </button>
  );
}

function ScholarshipModal({ s, open, onClose }: { s: Scholarship | null; open: boolean; onClose: () => void }) {
  const { data: saved } = useSavedScholarshipDeadlines();
  const { data: emailPrefs } = useDeadlineEmailPreferences();
  const saveDeadline = useSaveScholarshipDeadline();
  const removeSaved = useRemoveSavedScholarshipDeadline();

  if (!s) return null;
  const isOpen = s.status === "open";
  const canApply = isOpen && Boolean(s.application_url);
  const officialUrl = s.source_url ?? s.application_url;
  const checkedText = s.last_checked_at
    ? new Date(s.last_checked_at).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })
    : null;
  const isSaved = saved?.some((row) => row.scholarship_id === s.id) ?? false;
  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-h-[90dvh] max-w-lg overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-base leading-snug">{s.title}</DialogTitle>
          <DialogDescription>{s.provider}</DialogDescription>
        </DialogHeader>
        <div className="space-y-4 text-sm">
          <div className="flex flex-wrap gap-1.5">
            <StatusBadge s={s} />
            <StaleBadge s={s} />
          </div>
          {s.dates_note && <p className="rounded-lg border bg-muted/40 p-3">{s.dates_note}</p>}
          {s.description && <p className="text-muted-foreground">{s.description}</p>}
          {s.is_stale && (
            <p className="text-xs text-amber-700 dark:text-amber-300 flex items-start gap-1.5">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" aria-hidden />
              This entry has not been re-checked recently. Confirm the deadline and eligibility on the official source before applying.
            </p>
          )}

          <div className="grid grid-cols-2 gap-3">
            {s.amount && (
              <div className="rounded-lg border p-3">
                <p className="text-xs text-muted-foreground mb-1">Award Amount</p>
                <p className="font-semibold">{Number(s.amount).toLocaleString()} {s.currency ?? "USD"}</p>
              </div>
            )}
            {s.country && (
              <div className="rounded-lg border p-3">
                <p className="text-xs text-muted-foreground mb-1">Study Country</p>
                <p className="font-semibold">{s.country}</p>
              </div>
            )}
            {s.degree_level && (
              <div className="rounded-lg border p-3">
                <p className="text-xs text-muted-foreground mb-1">Degree Level</p>
                <p className="font-semibold capitalize">{s.degree_level}</p>
              </div>
            )}
            {checkedText && (
              <div className="rounded-lg border p-3 col-span-2">
                <p className="text-xs text-muted-foreground mb-1">Data last checked</p>
                <p className="font-semibold">{checkedText}</p>
              </div>
            )}
          </div>

          {(s.minimum_gpa || s.minimum_ielts || (s.work_experience_required_years != null)) && (
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted-foreground">Structured eligibility</p>
              <ul className="text-sm space-y-0.5 list-disc pl-4">
                {s.minimum_gpa && <li>Minimum GPA / CGPA: {s.minimum_gpa}</li>}
                {s.minimum_ielts && <li>Minimum IELTS: {s.minimum_ielts}</li>}
                {s.work_experience_required_years != null && (
                  <li>Work experience: {s.work_experience_required_years}+ years</li>
                )}
              </ul>
            </div>
          )}

          {s.eligibility && (
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted-foreground">Eligibility Requirements</p>
              <p className="text-sm">{s.eligibility}</p>
            </div>
          )}

          {s.funding_type && (
            <div className="flex items-center gap-2">
              {fundingBadge(s.funding_type)}
              <span className="text-xs text-muted-foreground">
                {s.funding_type === "full" ? "Covers tuition + living expenses" : "Partial tuition support"}
              </span>
            </div>
          )}

          {s.deadline && (isOpen || s.status === "upcoming") && (
            <div>
              {!emailPrefs?.deadline_email_reminders_enabled ? (
                <p className="text-xs text-muted-foreground rounded-md border border-dashed p-3">
                  Turn on deadline email reminders in{" "}
                  <a href="/settings?tab=notifications" className="text-primary underline-offset-4 hover:underline">
                    Settings
                  </a>{" "}
                  before saving this deadline.
                </p>
              ) : (
                <Button
                  type="button"
                  variant={isSaved ? "outline" : "secondary"}
                  className="w-full gap-2"
                  disabled={saveDeadline.isPending || removeSaved.isPending}
                  onClick={() => (isSaved ? removeSaved.mutate(s.id) : saveDeadline.mutate(s.id))}
                >
                  <Calendar className="h-4 w-4" aria-hidden />
                  {isSaved ? "Remove saved deadline reminder" : "Save deadline for email reminders"}
                </Button>
              )}
            </div>
          )}

          <div className="flex flex-col gap-2">
            {canApply && (
              <Button asChild className="w-full gap-2">
                <a href={s.application_url!} target="_blank" rel="noopener noreferrer">
                  <ExternalLink className="h-4 w-4" aria-hidden />
                  {s.dates_vary_by ? "Find your deadline and apply" : "Apply now"}
                </a>
              </Button>
            )}
            {officialUrl && !(canApply && officialUrl === s.application_url) && (
              <Button asChild variant={canApply ? "outline" : "default"} className="w-full gap-2">
                <a href={officialUrl} target="_blank" rel="noopener noreferrer">
                  <ExternalLink className="h-4 w-4" aria-hidden />
                  View official page
                </a>
              </Button>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export default function ScholarshipsPage() {
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [degreeFilter, setDegreeFilter] = useState("All");
  const [fundingFilter, setFundingFilter] = useState("All");
  const [showFilters, setShowFilters] = useState(false);
  const [selected, setSelected] = useState<Scholarship | null>(null);
  const observer = useRef<IntersectionObserver | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setSearch(query), 350);
    return () => clearTimeout(t);
  }, [query]);

  const { data, isLoading, fetchNextPage, hasNextPage, isFetchingNextPage } = useScholarshipsInfinite(search);
  const allScholarships = data?.pages.flatMap((p) => p.items) ?? [];

  // Client-side filter by degree/funding type (API doesn't support these params yet)
  const scholarships = allScholarships.filter((s) => {
    if (degreeFilter !== "All" && s.degree_level !== degreeFilter) return false;
    if (fundingFilter !== "All" && s.funding_type !== fundingFilter) return false;
    return true;
  });
  // Degree and funding filters only apply to loaded rows, so the API total does not cover them.
  const total =
    degreeFilter === "All" && fundingFilter === "All" ? (data?.pages.at(-1)?.total ?? 0) : scholarships.length;

  const lastRef = useCallback(
    (node: HTMLDivElement | null) => {
      if (isFetchingNextPage) return;
      if (observer.current) observer.current.disconnect();
      observer.current = new IntersectionObserver((entries) => {
        if (entries[0]?.isIntersecting && hasNextPage) fetchNextPage();
      });
      if (node) observer.current.observe(node);
    },
    [fetchNextPage, hasNextPage, isFetchingNextPage],
  );

  const activeFilters =
    (degreeFilter !== "All" ? 1 : 0) + (fundingFilter !== "All" ? 1 : 0);

  return (
    <AppShell title="Scholarship Explorer" description="Find real funding opportunities worldwide">
      {/* Search bar */}
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            placeholder="Search scholarships by name, country, or provider…"
            className="pl-9"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search scholarships"
          />
          {query && (
            <button type="button" onClick={() => setQuery("")} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground">
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        <Button
          variant={showFilters ? "default" : "outline"}
          size="sm"
          onClick={() => setShowFilters((v) => !v)}
          className="gap-1.5 shrink-0"
        >
          <SlidersHorizontal className="h-4 w-4" />
          Filters
          {activeFilters > 0 && <span className="ml-1 rounded-full bg-primary-foreground text-primary px-1.5 text-xs font-semibold">{activeFilters}</span>}
        </Button>
      </div>

      {/* Filters */}
      {showFilters && (
        <div className="mb-5 space-y-3">
          <div>
            <p className="mb-2 text-xs font-medium text-muted-foreground">Degree Level</p>
            <div className="flex flex-wrap gap-2">
              {DEGREE_FILTERS.map((d) => (
                <button key={d} type="button" onClick={() => setDegreeFilter(d)}
                  className={`rounded-full border px-3 py-1 text-xs capitalize transition-colors ${degreeFilter === d ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background hover:bg-muted"}`}>
                  {d}
                </button>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-2 text-xs font-medium text-muted-foreground">Funding Type</p>
            <div className="flex flex-wrap gap-2">
              {FUNDING_FILTERS.map((f) => (
                <button key={f} type="button" onClick={() => setFundingFilter(f)}
                  className={`rounded-full border px-3 py-1 text-xs capitalize transition-colors ${fundingFilter === f ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background hover:bg-muted"}`}>
                  {f === "full" ? "Fully Funded" : f === "partial" ? "Partial" : f}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {!isLoading && scholarships.length > 0 && (
        <p className="mb-4 text-sm text-muted-foreground">
          {total} {total === 1 ? "scholarship" : "scholarships"} found
          {" · "}
          <span className="text-foreground">Click any card for details and the official page</span>
        </p>
      )}

      {isLoading ? (
        <ListSkeleton />
      ) : scholarships.length === 0 ? (
        <EmptyState icon={Award} title="No scholarships found" description="Try adjusting your search or filters."
          action={(search || activeFilters > 0) ? { label: "Clear all filters", onClick: () => { setQuery(""); setDegreeFilter("All"); setFundingFilter("All"); } } : undefined} />
      ) : (
        <div className="space-y-8">
          {SECTIONS.map((section) => {
            const rows = scholarships.filter((s) => sectionFor(s) === section);
            if (rows.length === 0) return null;
            return (
              <section key={section.status} aria-labelledby={`section-${section.status}`}>
                <h2 id={`section-${section.status}`} className="mb-3 text-base font-semibold">
                  {section.title} <span className="font-normal text-muted-foreground">({rows.length})</span>
                </h2>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {rows.map((s) => (
                    <ScholarshipCard key={s.id} s={s} onClick={() => setSelected(s)} />
                  ))}
                </div>
              </section>
            );
          })}
          <div ref={lastRef} />
        </div>
      )}

      {isFetchingNextPage && <ListSkeleton count={3} />}

      <ScholarshipModal s={selected} open={!!selected} onClose={() => setSelected(null)} />
    </AppShell>
  );
}
