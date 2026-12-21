import type { Metadata } from "next";
import Link from "next/link";

import { LegalDraftBanner } from "@/components/marketing/legal-draft-banner";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { SITE_CONFIG } from "@/lib/site-config";

export const metadata: Metadata = {
  title: "Terms of Service (draft)",
  description: `Draft terms for ${SITE_CONFIG.productName}.`,
};

export default function TermsPage() {
  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-3xl px-4 py-16">
        <LegalDraftBanner />
        <h1 className="text-3xl font-bold tracking-tight">Terms of Service (draft)</h1>
        <p className="mt-2 text-muted-foreground">
          Last updated: 22 December 2025 · {SITE_CONFIG.legalEntityName} · {SITE_CONFIG.legalContactEmail}
        </p>

        <div className="mt-10 space-y-6 text-base leading-relaxed">
          <section>
            <h2 className="text-xl font-semibold">Service</h2>
            <p>
              {SITE_CONFIG.productName} provides software to search programs, organize applications, and receive AI-assisted
              guidance. It is not an education agency and does not guarantee admission, scholarships, visas, or employment
              outcomes. Universities and governments make final decisions.
            </p>
          </section>

          <section>
            <h2 className="text-xl font-semibold">Free launch; paid extras later</h2>
            <p>
              Core features are offered free at launch. Optional paid extras (such as a human-reviewed programme
              eligibility check) may be introduced later with separate terms and pricing. Joining a waitlist does not
              create a charge. No monthly subscription prices are published until pricing is finalized.
            </p>
          </section>

          <section>
            <h2 className="text-xl font-semibold">Accounts</h2>
            <p>
              You are responsible for your account credentials and for information you submit. You must be able to form a
              binding contract in your jurisdiction and meet any age rules that apply where you live.
            </p>
          </section>

          <section>
            <h2 className="text-xl font-semibold">Acceptable use</h2>
            <p>
              Do not misuse the service, attempt unauthorized access, or upload content you do not have rights to share.
              Follow your target institutions&apos; rules on AI assistance for applications and essays.
            </p>
          </section>

          <section>
            <h2 className="text-xl font-semibold">Disclaimer</h2>
            <p>
              The service is provided &quot;as is&quot; without warranties. AI outputs may be inaccurate; verify requirements
              against official sources before you apply or pay fees.
            </p>
          </section>

          <p className="text-sm text-muted-foreground">
            Privacy:{" "}
            <Link href="/privacy" className="text-primary hover:underline">
              Privacy Policy (draft)
            </Link>
          </p>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}