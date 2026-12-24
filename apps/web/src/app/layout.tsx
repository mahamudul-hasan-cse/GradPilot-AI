import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { PlausibleScript } from "@/components/marketing/plausible-script";
import { Providers } from "@/components/providers";
import { SITE_CONFIG } from "@/lib/site-config";

import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: `${SITE_CONFIG.productName} — Study Abroad Copilot`,
    template: `%s | ${SITE_CONFIG.productName}`,
  },
  description:
    "Free at launch: university discovery, scholarships, AI guidance, and application tracking. Optional paid extras later.",
  keywords: ["study abroad", "university", "scholarship", "AI advisor", "graduate school"],
  openGraph: {
    title: SITE_CONFIG.productName,
    description: "Free study abroad tools at launch",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      {/* suppressHydrationWarning prevents false hydration errors from browser extensions
          (e.g. Grammarly) that inject data attributes into the <body> tag. */}
      <body className={`${geistSans.variable} ${geistMono.variable}`} suppressHydrationWarning>
        <PlausibleScript />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
