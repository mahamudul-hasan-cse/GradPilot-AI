"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { trackEvent } from "@/lib/analytics";
import { submitWaitlist } from "@/lib/public-api";
import { SITE_CONFIG } from "@/lib/site-config";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  consent: z.boolean().refine((value) => value === true, {
    message: "You must agree before joining the waitlist",
  }),
});

type FormData = z.infer<typeof schema>;

type WaitlistFormProps = {
  source?: string;
  className?: string;
};

export function WaitlistForm({ source = "pricing", className }: WaitlistFormProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  async function onSubmit(data: FormData) {
    trackEvent("waitlist_submit");
    try {
      const result = await submitWaitlist({
        email: data.email,
        plan_id: SITE_CONFIG.programmeEligibilityCheck.planId,
        consent: true,
        source,
      });
      trackEvent("waitlist_success");
      toast.success(result.message);
      reset();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not join the waitlist");
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className={className} noValidate>
      <div className="space-y-2">
        <Label htmlFor="waitlist-email">Email</Label>
        <Input
          id="waitlist-email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          {...register("email")}
          aria-invalid={!!errors.email}
          onFocus={() => trackEvent("waitlist_open")}
        />
        {errors.email && (
          <p className="text-sm text-destructive" role="alert">
            {errors.email.message}
          </p>
        )}
      </div>
      <div className="mt-4 flex items-start gap-2">
        <input
          id="waitlist-consent"
          type="checkbox"
          className="mt-1 h-4 w-4 rounded border"
          {...register("consent")}
          aria-invalid={!!errors.consent}
        />
        <Label htmlFor="waitlist-consent" className="text-sm font-normal leading-snug text-muted-foreground">
          I agree to be contacted at this email about optional paid extras (including the{" "}
          {SITE_CONFIG.programmeEligibilityCheck.title.replace(" (paid extra, later)", "").toLowerCase()}).
          Core {SITE_CONFIG.productName} access stays free at launch. No payment today. See our{" "}
          <Link href="/privacy" className="text-primary hover:underline">
            Privacy Policy (draft)
          </Link>
          .
        </Label>
      </div>
      {errors.consent && (
        <p className="mt-2 text-sm text-destructive" role="alert">
          {errors.consent.message}
        </p>
      )}
      <Button type="submit" className="mt-6 w-full" disabled={isSubmitting}>
        {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
        {SITE_CONFIG.programmeEligibilityCheck.waitlistCta}
      </Button>
      <p className="mt-3 text-center text-xs text-muted-foreground">
        Paid extras and pricing are undecided. Joining the waitlist does not charge you or guarantee admission.
      </p>
    </form>
  );
}