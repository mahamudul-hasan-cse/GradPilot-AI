/**
 * Public product identity — single place for name, domain, and legal placeholders.
 * GradPilot name is kept for launch; rebrand can update this file only.
 */
export const SITE_CONFIG = {
  productName: "GradPilot AI",
  /** Marketing site the app is served from (not gradpilot.com). */
  publicSiteHost: "gradpilot-ai.vercel.app",
  publicSiteUrl: "https://gradpilot-ai.vercel.app",
  /** Placeholders until the owner supplies real legal identity. */
  legalEntityName: "[LEGAL_ENTITY_NAME]",
  legalContactEmail: "[LEGAL_CONTACT_EMAIL]",
  privacyDraftNotice:
    "Draft for owner review — not legal advice. Replace placeholders before relying on this in production.",
  launch: {
    /** Core product is free at launch; paid extras come later. */
    freeNowHeadline: "Free access while we launch",
    paidLaterNote:
      "Core tools are free for now. Optional paid extras (such as a human-reviewed programme eligibility check) may be offered later — no monthly subscription prices are shown because pricing is undecided.",
    registerCta: "Create free account",
  },
  programmeEligibilityCheck: {
    planId: "programme_eligibility_check",
    title: "Programme eligibility check (paid extra, later)",
    description:
      "Optional human-reviewed check against published programme requirements. Not available yet — join the waitlist to hear when it opens. It will not replace official university decisions.",
    waitlistCta: "Join waitlist for paid extras",
  },
} as const;

export type WaitlistPlanId = (typeof SITE_CONFIG.programmeEligibilityCheck)["planId"];