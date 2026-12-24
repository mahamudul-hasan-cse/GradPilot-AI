import type { Metadata } from "next";
import Link from "next/link";

import { LegalDraftBanner } from "@/components/marketing/legal-draft-banner";
import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { SITE_CONFIG } from "@/lib/site-config";

export const metadata: Metadata = {
  title: "Privacy Policy (draft)",
  description: `Draft privacy policy for ${SITE_CONFIG.productName}.`,
};

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-background">
      <SiteHeader />
      <main className="mx-auto max-w-3xl px-4 py-16">
        <LegalDraftBanner />
        <h1 className="text-3xl font-bold tracking-tight">Privacy Policy (draft)</h1>
        <p className="text-muted-foreground">
          Last updated: 22 December 2025 · Data controller: {SITE_CONFIG.legalEntityName} · Contact:{" "}
          <span className="font-mono text-sm">{SITE_CONFIG.legalContactEmail}</span>
        </p>

        <section className="mt-10 space-y-4 text-base leading-relaxed">
          <h2 className="text-xl font-semibold">What this app collects</h2>
          <p>
            When you register, we store your name, email address, and password (stored hashed on the API). If you build a
            student profile, we store the fields you enter (for example nationality, education level, test scores, and
            goals). If you upload documents, we store the file and derived parsing results on the API&apos;s configured
            storage.
          </p>
          <p>
            If you join a waitlist for optional paid extras, we store your email, the offering you selected, consent
            timestamp, and consent version. Product feedback you submit stores your message and the page you were on; do
            not include transcripts or other sensitive documents in feedback.
          </p>

          <h2 className="text-xl font-semibold">Third-party services</h2>
          <p>Depending on how the product is deployed, data may be processed by:</p>
          <ul className="list-disc pl-6">
            <li>
              <strong>OpenRouter</strong> (when <code>OPENROUTER_API_KEY</code> is set) — chat and text generation for
              advisor, planner, knowledge, SOP, and related features. Requests include your prompts and relevant profile
              or document excerpts needed to answer.
            </li>
            <li>
              <strong>Google Gemini API</strong> (when <code>GEMINI_API_KEY</code> is set and OpenRouter is not used) —
              same categories of generative features as OpenRouter.
            </li>
            <li>
              <strong>Hosting providers</strong> — for example Vercel (frontend) and Azure App Service or similar (API),
              as described in the project deployment docs.
            </li>
            <li>
              <strong>PostgreSQL</strong> — for example Neon or self-hosted Postgres — stores account and application
              data.
            </li>
            <li>
              <strong>Qdrant</strong> (optional) — vector search for universities when configured; embeddings are
              derived from university text, not from your uploads by default.
            </li>
            <li>
              <strong>Redis</strong> (optional) — caching and queues when enabled in configuration.
            </li>
          </ul>
          <p>
            We do <strong>not</strong> state here that providers will refrain from using your content for model training.
            Their treatment of API data is governed by their own terms and your API key tier. Review{" "}
            <a href="https://openrouter.ai/privacy" className="text-primary">
              OpenRouter
            </a>{" "}
            and{" "}
            <a href="https://ai.google.dev/gemini-api/terms" className="text-primary">
              Google Gemini API
            </a>{" "}
            policies before uploading sensitive documents.
          </p>

          <h2 className="text-xl font-semibold">Analytics</h2>
          <p>
            We may record anonymous usage events (event name and page path, plus a random session identifier in{" "}
            <code>sessionStorage</code>, not a cookie) when analytics is enabled. We do not send document text or email
            addresses in these events. If <code>NEXT_PUBLIC_PLAUSIBLE_DOMAIN</code> is set, Plausible may also collect
            aggregated page views without cookies.
          </p>

          <h2 className="text-xl font-semibold">Your choices</h2>
          <p>
            You can sign out and stop using the service, or delete your account yourself in Settings under
            &quot;Delete my account&quot;. You will be asked for your current password.
          </p>
          <p>
            Deleting your account removes your profile, applications, uploaded documents, statements of purpose, AI
            chats, plans, recommendations, notifications, reminders, password reset links, feedback sent while signed
            in, and any waitlist entry for your email from our live database and file storage. If your files can&apos;t
            be removed at that moment, the account is kept and you are asked to try again.
          </p>
          <p>
            Some things are not removed straight away. Temporary cached copies expire within about a day, and hosting
            providers may keep backups and logs until their own retention period ends. Deleting your account does not
            recall text already sent to the AI providers above. Anonymous usage events and feedback sent while signed
            out are not linked to an account, so we can&apos;t find them to delete them. Questions:{" "}
            {SITE_CONFIG.legalContactEmail}.
          </p>

          <p className="text-sm text-muted-foreground">
            See also our{" "}
            <Link href="/terms" className="text-primary hover:underline">
              Terms of Service (draft)
            </Link>
            .
          </p>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}