"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useSession } from "next-auth/react";
import Link from "next/link";

import { DeleteAccountSection } from "@/components/settings/delete-account-section";
import { FeedbackForm } from "@/components/marketing/feedback-form";
import { AppShell } from "@/components/layout/app-shell";
import { EmailDeliveryNotice } from "@/components/shared/email-delivery-notice";
import { ThemeToggle } from "@/components/shared/theme-toggle";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  useDeadlineEmailPreferences,
  useDeadlineRemindersPreview,
  useUpdateDeadlineEmailPreferences,
} from "@/hooks/use-queries";

function SettingsTabs() {
  const { data: session } = useSession();
  const searchParams = useSearchParams();
  const defaultTabParam = searchParams.get("tab");
  const defaultTab =
    defaultTabParam === "notifications" || defaultTabParam === "feedback"
      ? defaultTabParam
      : "account";

  const { data: prefs, isLoading: prefsLoading } = useDeadlineEmailPreferences();
  const { data: preview } = useDeadlineRemindersPreview();
  const updatePrefs = useUpdateDeadlineEmailPreferences();

  return (
    <Tabs defaultValue={defaultTab} className="max-w-2xl">
      <TabsList>
        <TabsTrigger value="account">Account</TabsTrigger>
        <TabsTrigger value="appearance">Appearance</TabsTrigger>
        <TabsTrigger value="notifications">Notifications</TabsTrigger>
        <TabsTrigger value="feedback">Feedback</TabsTrigger>
      </TabsList>

      <TabsContent value="account" className="mt-6 space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Account</CardTitle>
            <CardDescription>Your account information</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <Label className="text-muted-foreground">Name</Label>
              <p className="font-medium">{session?.user?.name}</p>
            </div>
            <div>
              <Label className="text-muted-foreground">Email</Label>
              <p className="font-medium">{session?.user?.email}</p>
            </div>
            <div>
              <Label className="text-muted-foreground">Role</Label>
              <p className="font-medium capitalize">{session?.user?.role}</p>
            </div>
          </CardContent>
        </Card>
        <DeleteAccountSection />
      </TabsContent>

      <TabsContent value="appearance" className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Customize how GradPilot looks</CardDescription>
          </CardHeader>
          <CardContent className="flex items-center justify-between">
            <div>
              <Label>Theme</Label>
              <p className="text-sm text-muted-foreground">Toggle between light and dark mode</p>
            </div>
            <ThemeToggle />
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="feedback" className="mt-6">
        <Card>
          <CardHeader>
            <CardTitle>Send feedback</CardTitle>
            <CardDescription>
              Tell us what to improve. Do not paste transcripts, SOPs, or other personal documents.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <FeedbackForm />
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="notifications" className="mt-6 space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Notification Preferences</CardTitle>
            <CardDescription>Choose what you want to be notified about</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="flex items-center justify-between gap-4">
                <div>
                  <Label htmlFor="deadlines">Deadline reminders</Label>
                  <p className="text-sm text-muted-foreground">
                    Email reminders 14, 7, and 1 day before application workspace deadlines and saved
                    scholarship deadlines.
                  </p>
                </div>
                <Switch
                  id="deadlines"
                  checked={prefs?.deadline_email_reminders_enabled ?? false}
                  disabled={prefsLoading || updatePrefs.isPending}
                  onCheckedChange={(checked) => updatePrefs.mutate(checked)}
                  aria-label="Deadline email reminders"
                />
              </div>
              {prefs?.email_delivery_limited && (
                <EmailDeliveryNotice className="mt-3">
                  Reminder emails may not reach students yet. You can save this preference now, but keep checking your
                  deadlines in GradPilot.
                </EmailDeliveryNotice>
              )}
              <p className="mt-2 text-xs text-muted-foreground">
                Each email includes an unsubscribe link. You can also turn reminders off here anytime.
              </p>
              <Separator className="mt-4" />
            </div>

            {[
              { id: "documents", label: "Document processing", desc: "When documents are parsed and validated" },
              { id: "ai", label: "AI insights", desc: "New recommendations and profile analysis" },
            ].map((pref) => (
              <div key={pref.id}>
                <div className="flex items-center justify-between">
                  <div>
                    <Label htmlFor={pref.id}>{pref.label}</Label>
                    <p className="text-sm text-muted-foreground">{pref.desc}</p>
                  </div>
                  <Switch id={pref.id} defaultChecked aria-label={pref.label} disabled />
                </div>
                <Separator className="mt-4" />
              </div>
            ))}
          </CardContent>
        </Card>

        {prefs?.deadline_email_reminders_enabled && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Upcoming email reminders</CardTitle>
              <CardDescription>Based on your applications and saved scholarships (preview only)</CardDescription>
            </CardHeader>
            <CardContent>
              {!preview?.length ? (
                <p className="text-sm text-muted-foreground">
                  No reminders scheduled yet. Add deadlines in an{" "}
                  <Link href="/applications" className="text-primary underline-offset-4 hover:underline">
                    application workspace
                  </Link>{" "}
                  or{" "}
                  <Link href="/scholarships" className="text-primary underline-offset-4 hover:underline">
                    save a scholarship deadline
                  </Link>
                  .
                </p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {preview.map((item) => (
                    <li key={`${item.source}-${item.id}-${item.days_before}`} className="flex justify-between gap-2">
                      <span>{item.title}</span>
                      <span className="text-muted-foreground shrink-0">
                        {item.days_before}d before · {new Date(item.due_date).toLocaleDateString()}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        )}
      </TabsContent>
    </Tabs>
  );
}

export default function SettingsPage() {
  return (
    <AppShell title="Settings" description="Manage your account and preferences">
      <Suspense fallback={<p className="text-sm text-muted-foreground">Loading settings…</p>}>
        <SettingsTabs />
      </Suspense>
    </AppShell>
  );
}