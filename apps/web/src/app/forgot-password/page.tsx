"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { GraduationCap, Loader2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { EmailDeliveryNotice } from "@/components/shared/email-delivery-notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import { SITE_CONFIG } from "@/lib/site-config";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
});

type FormData = z.infer<typeof schema>;

export default function ForgotPasswordPage() {
  const [emailDeliveryAvailable, setEmailDeliveryAvailable] = useState<boolean | null>(null);
  const [emailDeliveryLimited, setEmailDeliveryLimited] = useState(false);
  const [submittedMessage, setSubmittedMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const status = await api.auth.passwordResetStatus();
        if (cancelled) return;
        setEmailDeliveryAvailable(status.email_delivery_available);
        setEmailDeliveryLimited(status.email_delivery_limited ?? false);
      } catch {
        if (!cancelled) setEmailDeliveryAvailable(null);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  async function onSubmit(data: FormData) {
    setSubmittedMessage(null);
    try {
      const result = await api.auth.requestPasswordReset(data.email);
      setSubmittedMessage(result.message);
      setEmailDeliveryAvailable(result.email_delivery_available);
      setEmailDeliveryLimited(result.email_delivery_limited ?? false);
    } catch {
      setSubmittedMessage("Something went wrong. Please try again later.");
    }
  }

  const deliveryUnavailable = emailDeliveryAvailable === false;

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <div className="absolute inset-0 grid-pattern opacity-30" aria-hidden />
      <Card className="relative w-full max-w-md glass">
        <CardHeader className="text-center">
          <div className="mx-auto mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <GraduationCap className="h-5 w-5" aria-hidden />
          </div>
          <CardTitle className="text-2xl">Reset your password</CardTitle>
          <CardDescription>
            Enter your account email and we will send a reset link when email delivery is enabled.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {deliveryUnavailable && (
            <EmailDeliveryNotice className="mb-4">
              Password reset emails are not available on this deployment yet. Contact your administrator if you need
              help signing in.
            </EmailDeliveryNotice>
          )}
          {emailDeliveryLimited && (
            <EmailDeliveryNotice className="mb-4">
              Password reset emails may not reach students yet. If no email arrives, contact{" "}
              <a href={`mailto:${SITE_CONFIG.legalContactEmail}`} className="break-words underline underline-offset-4">
                {SITE_CONFIG.legalContactEmail}
              </a>
              .
            </EmailDeliveryNotice>
          )}
          {submittedMessage && (
            <p className="mb-4 text-sm text-muted-foreground" role="status">
              {submittedMessage}
            </p>
          )}
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                {...register("email")}
                aria-invalid={!!errors.email}
                disabled={deliveryUnavailable}
              />
              {errors.email && (
                <p className="text-sm text-destructive" role="alert">
                  {errors.email.message}
                </p>
              )}
            </div>
            <Button type="submit" className="w-full" disabled={isSubmitting || deliveryUnavailable}>
              {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
              Send reset link
            </Button>
          </form>
          <p className="mt-6 text-center text-sm text-muted-foreground">
            <Link href="/login" className="text-primary hover:underline">
              Back to sign in
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}