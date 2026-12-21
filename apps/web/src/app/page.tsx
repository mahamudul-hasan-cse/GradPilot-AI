import {
  ArrowRight,
  Bot,
  FileText,
  GraduationCap,
  Search,
  Shield,
  Sparkles,
  Wallet,
  Zap,
} from "lucide-react";
import Link from "next/link";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchCatalogStats } from "@/lib/public-api";
import { SITE_CONFIG } from "@/lib/site-config";

const features = [
  {
    icon: Search,
    title: "University Explorer",
    description: "Search and filter programs using the catalog loaded in your deployment.",
  },
  {
    icon: Wallet,
    title: "Scholarship Matching",
    description: "Browse scholarships with funding type and deadline fields from the dataset.",
  },
  {
    icon: Bot,
    title: "AI Advisor",
    description: "Chat for study-abroad guidance when an AI provider is configured on the API.",
  },
  {
    icon: FileText,
    title: "Document Intelligence",
    description: "Upload admission documents for parsing and validation in your workspace.",
  },
  {
    icon: Sparkles,
    title: "Application Workspace",
    description: "Track tasks, deadlines, and progress for each application.",
  },
  {
    icon: Shield,
    title: "Profile Intelligence",
    description: "Readiness-style scores from your profile inputs — not a guarantee of admission.",
  },
];

export default async function LandingPage() {
  const stats = await fetchCatalogStats();
  const catalogLine = stats
    ? `${stats.universities} universities and ${stats.scholarships} scholarships in the catalog${
        stats.source === "database" ? "" : " (bundled seed data until your database is seeded)"
      }`
    : "University and scholarship counts load from your API when it is running";

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />

      <main>
        <section className="relative overflow-hidden">
          <div className="absolute inset-0 grid-pattern opacity-40" aria-hidden />
          <div className="absolute inset-0 bg-gradient-to-b from-primary/5 via-transparent to-transparent" aria-hidden />
          <div className="relative mx-auto max-w-6xl px-4 py-24 md:py-32">
            <div className="mx-auto max-w-3xl text-center">
              <Badge variant="secondary" className="mb-4">
                <Zap className="mr-1 h-3 w-3" aria-hidden />
                {SITE_CONFIG.launch.freeNowHeadline}
              </Badge>
              <h1 className="text-4xl font-bold tracking-tight md:text-6xl lg:text-7xl">
                Navigate your <span className="gradient-text">global education</span> journey
              </h1>
              <p className="mt-6 text-lg text-muted-foreground md:text-xl">
                {SITE_CONFIG.productName} helps you search programs, track applications, and use AI guidance —{" "}
                <strong className="font-medium text-foreground">free at launch</strong>. Optional paid extras may come
                later; no monthly prices are shown while pricing is undecided.
              </p>
              <div className="mt-10 flex flex-col items-center justify-center gap-3 sm:flex-row">
                <Button size="lg" asChild className="shadow-glow">
                  <Link href="/register">
                    {SITE_CONFIG.launch.registerCta} <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
                <Button size="lg" variant="outline" asChild>
                  <Link href="/pricing">Plans & waitlist</Link>
                </Button>
              </div>
            </div>
          </div>
        </section>

        <section className="border-y bg-muted/30 py-12">
          <div className="mx-auto max-w-3xl px-4 text-center">
            <p className="text-lg font-medium">{catalogLine}</p>
            <p className="mt-2 text-sm text-muted-foreground">
              We do not publish satisfaction scores or user totals without verified measurement.
            </p>
          </div>
        </section>

        <section id="features" className="py-24">
          <div className="mx-auto max-w-6xl px-4">
            <div className="mb-16 text-center">
              <GraduationCap className="mx-auto mb-4 h-8 w-8 text-primary" aria-hidden />
              <h2 className="text-3xl font-bold md:text-4xl">Tools in one place</h2>
              <p className="mt-3 text-muted-foreground">
                Built for students organizing a study abroad search — not a substitute for official admissions offices.
              </p>
            </div>
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              {features.map((f) => (
                <Card key={f.title} className="h-full transition-shadow hover:shadow-md">
                  <CardHeader>
                    <f.icon className="mb-2 h-6 w-6 text-primary" aria-hidden />
                    <CardTitle>{f.title}</CardTitle>
                    <CardDescription>{f.description}</CardDescription>
                  </CardHeader>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section className="border-t bg-primary/5 py-24">
          <div className="mx-auto max-w-3xl px-4 text-center">
            <h2 className="text-3xl font-bold">Ready to get started?</h2>
            <p className="mt-4 text-muted-foreground">
              Create a free account today. Join the waitlist on the plans page if you want email when paid extras launch.
            </p>
            <Button size="lg" className="mt-8" asChild>
              <Link href="/register">{SITE_CONFIG.launch.registerCta}</Link>
            </Button>
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}