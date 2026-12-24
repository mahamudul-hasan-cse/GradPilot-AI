"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { usePathname } from "next/navigation";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { getVisitorKey, trackEvent } from "@/lib/analytics";
import { submitProductFeedback } from "@/lib/public-api";

const schema = z.object({
  message: z
    .string()
    .min(3, "Please enter at least a few characters")
    .max(2000, "Please keep feedback under 2000 characters"),
});

type FormData = z.infer<typeof schema>;

export function FeedbackForm() {
  const pathname = usePathname();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  async function onSubmit(data: FormData) {
    try {
      await submitProductFeedback({
        message: data.message,
        category: "in_app",
        page_path: pathname,
        visitor_key: getVisitorKey() || undefined,
      });
      trackEvent("feedback_submit", pathname);
      toast.success("Thanks — your feedback was received.");
      reset();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not send feedback");
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      <div className="space-y-2">
        <Label htmlFor="feedback-message">Your feedback</Label>
        <Textarea
          id="feedback-message"
          rows={4}
          placeholder="What’s working or confusing? Do not paste transcripts, SOPs, or other personal documents."
          {...register("message")}
          aria-invalid={!!errors.message}
        />
        {errors.message && (
          <p className="text-sm text-destructive" role="alert">
            {errors.message.message}
          </p>
        )}
      </div>
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
        Send feedback
      </Button>
    </form>
  );
}