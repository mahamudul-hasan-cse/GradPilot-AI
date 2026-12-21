import type { Metadata } from "next";
import { Check } from "lucide-react";
import Link from "next/link";

import { WaitlistForm } from "@/components/marketing/waitlist-form";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { LAUNCH_OFFERS } from "@/lib/constants";
import { SITE_CONFIG } from "@/lib/site-config";
import { cn } from "@/lib/utils";

export const metadata: Metadata = {
  title: "Plans",
  description: "Free access at launch. Optional paid extras later — no monthly prices shown.",
};

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-4 py-20">
        <div className="mb-16 text-center">
          <Badge variant="secondary" className="mb-4">
            {SITE_CONFIG.launch.freeNowHeadline}
          </Badge>
          <h1 className="text-4xl font-bold tracking-tight md:text-5xl">Free to use today</h1>
          <p className="mx-auto mt-4 max-w-2xl text-lg text-muted-foreground">
            {SITE_CONFIG.launch.paidLaterNote}
          </p>
        </div>

        <div className="grid gap-8 md:grid-cols-2">
          {LAUNCH_OFFERS.map((offer) => (
            <Card
              key={offer.name}
              className={cn("relative flex flex-col", offer.highlighted && "border-primary shadow-glow")}
            >
              {offer.highlighted && (
                <Badge className="absolute -top-3 left-1/2 -translate-x-1/2">Available now</Badge>
              )}
              <CardHeader>
                <CardTitle>{offer.name}</CardTitle>
                <CardDescription>{offer.description}</CardDescription>
              </CardHeader>
              <CardContent className="flex-1">
                <ul className="space-y-3" role="list">
                  {offer.features.map((f) => (
                    <li key={f} className="flex items-start gap-2 text-sm">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden />
                      {f}
                    </li>
                  ))}
                </ul>
              </CardContent>
              <CardFooter>
                <Button className="w-full" variant={offer.highlighted ? "default" : "outline"} asChild>
                  <Link href={offer.ctaHref}>{offer.cta}</Link>
                </Button>
              </CardFooter>
            </Card>
          ))}
        </div>

        <section id="waitlist" className="mx-auto mt-20 max-w-lg scroll-mt-24">
          <Card>
            <CardHeader>
              <CardTitle>{SITE_CONFIG.programmeEligibilityCheck.title}</CardTitle>
              <CardDescription>{SITE_CONFIG.programmeEligibilityCheck.description}</CardDescription>
            </CardHeader>
            <CardContent>
              <WaitlistForm source="pricing" />
            </CardContent>
          </Card>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}