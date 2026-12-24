"use client";

import Link from "next/link";
import { Bell, BellOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useDeadlineEmailPreferences } from "@/hooks/use-queries";

export function DeadlineReminderBanner() {
  const { data, isLoading } = useDeadlineEmailPreferences();

  if (isLoading || data?.deadline_email_reminders_enabled) {
    return null;
  }

  return (
    <div
      className="mb-6 flex flex-col gap-3 rounded-lg border border-dashed border-primary/40 bg-primary/5 p-4 sm:flex-row sm:items-center sm:justify-between"
      role="status"
    >
      <div className="flex gap-3">
        <BellOff className="h-5 w-5 shrink-0 text-muted-foreground" aria-hidden />
        <div>
          <p className="text-sm font-medium">Deadline email reminders are off</p>
          <p className="text-sm text-muted-foreground">
            Opt in to get reminders 14, 7, and 1 day before application and saved scholarship deadlines.
          </p>
        </div>
      </div>
      <Button asChild size="sm" variant="secondary" className="shrink-0 gap-1.5">
        <Link href="/settings?tab=notifications">
          <Bell className="h-4 w-4" aria-hidden />
          Enable in Settings
        </Link>
      </Button>
    </div>
  );
}

export function DeadlineReminderStatus({ compact }: { compact?: boolean }) {
  const { data, isLoading } = useDeadlineEmailPreferences();

  if (isLoading || !data?.deadline_email_reminders_enabled) {
    return null;
  }

  return (
    <p className={compact ? "text-xs text-muted-foreground" : "text-sm text-muted-foreground"}>
      {data.email_delivery_limited
        ? "Email reminders are on, but emails may not reach students yet."
        : "Email reminders active — you will be notified 14, 7, and 1 day before each due date."}{" "}
      <Link href="/settings?tab=notifications" className="text-primary underline-offset-4 hover:underline">
        Manage
      </Link>
    </p>
  );
}