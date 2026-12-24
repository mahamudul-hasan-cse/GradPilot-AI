import { SITE_CONFIG } from "@/lib/site-config";

export const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: "LayoutDashboard" },
  { href: "/profile", label: "Profile", icon: "User" },
  { href: "/universities", label: "Universities", icon: "GraduationCap" },
  { href: "/scholarships", label: "Scholarships", icon: "Wallet" },
  { href: "/advisor", label: "AI Advisor", icon: "Bot" },
  { href: "/sop-studio", label: "SOP Studio", icon: "PenLine" },
  { href: "/planner", label: "Planner", icon: "CalendarCheck" },
  { href: "/applications", label: "Applications", icon: "FolderOpen" },
  { href: "/documents", label: "Documents", icon: "FileText" },
  { href: "/timeline", label: "Timeline", icon: "GitBranch" },
  { href: "/notifications", label: "Notifications", icon: "Bell" },
  { href: "/settings", label: "Settings", icon: "Settings" },
] as const;

export const DOCUMENT_TYPES = [
  { value: "passport", label: "Passport" },
  { value: "transcript", label: "Transcript" },
  { value: "degree_certificate", label: "Degree Certificate" },
  { value: "cv", label: "CV / Resume" },
  { value: "ielts_trf", label: "IELTS TRF" },
  { value: "toefl", label: "TOEFL Score Report" },
  { value: "gre", label: "GRE Score Report" },
  { value: "lor", label: "Recommendation Letter" },
  { value: "sop", label: "Statement of Purpose" },
] as const;

/** Launch tiers — no monthly prices; free core now, optional paid extras later. */
export const LAUNCH_OFFERS = [
  {
    name: "Free (launch)",
    description: "Everything you need to explore and organize your study abroad search.",
    features: [
      "University & scholarship catalog in the app",
      "Profile builder and application workspaces",
      "AI advisor and planner (subject to fair usage)",
      "Document uploads and parsing",
    ],
    cta: "Start free",
    ctaHref: "/register",
    highlighted: true,
  },
  {
    name: "Paid extras (later)",
    description: SITE_CONFIG.programmeEligibilityCheck.description,
    features: [
      "Programme eligibility check (human-reviewed, when available)",
      "Pricing not finalized — no checkout today",
      "Waitlist only; we email you before anything is charged",
    ],
    cta: "Join waitlist",
    ctaHref: "/pricing#waitlist",
    highlighted: false,
  },
] as const;