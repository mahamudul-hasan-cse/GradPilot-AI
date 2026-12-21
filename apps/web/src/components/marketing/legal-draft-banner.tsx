import { SITE_CONFIG } from "@/lib/site-config";

export function LegalDraftBanner() {
  return (
    <div
      className="mb-8 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-950 dark:text-amber-100"
      role="status"
    >
      <strong>Draft — owner review required.</strong> {SITE_CONFIG.privacyDraftNotice}
    </div>
  );
}