"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { getSession } from "next-auth/react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";

const REMOVED_DATA = [
  "Your profile, test scores and profile analysis",
  "Applications, with their tasks, notes and deadlines",
  "Uploaded documents and the details read from them",
  "Statements of purpose, saved versions and feedback",
  "AI advisor chats, plans and recommendations",
  "Notifications, saved scholarship deadlines and email reminders",
  "Product feedback you sent while signed in, and any waitlist entry for your email",
];

const schema = z.object({
  password: z.string().min(1, "Enter your current password"),
  confirmation: z
    .string()
    .refine((value) => value.trim().toUpperCase() === "DELETE", "Type DELETE to confirm"),
});

type FormData = z.infer<typeof schema>;

export function DeleteAccountSection() {
  const [open, setOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { password: "", confirmation: "" },
  });

  function handleOpenChange(nextOpen: boolean) {
    if (deleting) return;
    setOpen(nextOpen);
    if (!nextOpen) reset();
  }

  async function onSubmit(data: FormData) {
    setDeleting(true);
    try {
      // Reads the session again so a page left open past the token lifetime still works.
      const session = await getSession();
      await api.auth.deleteAccount(session?.accessToken ?? "", data.password);
    } catch (error) {
      setDeleting(false);
      if (error instanceof ApiError && error.status === 403) {
        setError("password", { message: error.message }, { shouldFocus: true });
      } else {
        setError("root", {
          message:
            error instanceof ApiError
              ? error.message
              : "We could not reach the server, so we can't tell if your account was deleted. Check your connection and try again.",
        });
      }
      return;
    }

    window.location.assign("/api/session-ended?deleted");
  }

  return (
    <section aria-labelledby="delete-account-title" className="border-t pt-6">
      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle id="delete-account-title">Delete my account</CardTitle>
          <CardDescription>
            This permanently removes your account and everything linked to it. It can&apos;t be undone.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="text-sm">
            <p className="font-medium">What gets deleted</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-muted-foreground">
              {REMOVED_DATA.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
          <p className="text-sm text-muted-foreground">
            Save a copy of anything you want to keep first. You can sign up again with the same email, but
            you will start from an empty account.
          </p>

          <Dialog open={open} onOpenChange={handleOpenChange}>
            <DialogTrigger asChild>
              <Button variant="destructive">Delete my account</Button>
            </DialogTrigger>
            <DialogContent className="max-h-[90dvh] w-[calc(100%-2rem)] overflow-y-auto rounded-lg">
              <DialogHeader>
                <DialogTitle>Delete your account?</DialogTitle>
                <DialogDescription>
                  Your account, data and uploaded files will be permanently deleted. We can&apos;t bring them back.
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
                <div className="space-y-2">
                  <Label htmlFor="delete-password">Current password</Label>
                  <Input
                    id="delete-password"
                    type="password"
                    autoComplete="current-password"
                    disabled={deleting}
                    aria-invalid={!!errors.password}
                    aria-describedby={errors.password ? "delete-password-error" : undefined}
                    {...register("password")}
                  />
                  {errors.password && (
                    <p id="delete-password-error" className="text-sm text-destructive" role="alert">
                      {errors.password.message}
                    </p>
                  )}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="delete-confirmation">Type DELETE to confirm</Label>
                  <Input
                    id="delete-confirmation"
                    autoComplete="off"
                    autoCapitalize="characters"
                    spellCheck={false}
                    disabled={deleting}
                    aria-invalid={!!errors.confirmation}
                    aria-describedby={errors.confirmation ? "delete-confirmation-error" : undefined}
                    {...register("confirmation")}
                  />
                  {errors.confirmation && (
                    <p id="delete-confirmation-error" className="text-sm text-destructive" role="alert">
                      {errors.confirmation.message}
                    </p>
                  )}
                </div>
                {errors.root && (
                  <p className="text-sm text-destructive" role="alert">
                    {errors.root.message}
                  </p>
                )}
                <DialogFooter className="gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    disabled={deleting}
                    onClick={() => handleOpenChange(false)}
                  >
                    Keep my account
                  </Button>
                  <Button type="submit" variant="destructive" disabled={deleting}>
                    {deleting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
                    {deleting ? "Deleting…" : "Delete permanently"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        </CardContent>
      </Card>
    </section>
  );
}
