"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { MailX } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

type Status = "idle" | "loading" | "success" | "error";

function UnsubscribeContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const [status, setStatus] = useState<Status>("idle");
  const [message, setMessage] = useState<string>("");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("This unsubscribe link is missing a token. Use the link from your reminder email.");
      return;
    }

    let cancelled = false;
    (async () => {
      setStatus("loading");
      try {
        const result = await api.notifications.unsubscribe(token);
        if (cancelled) return;
        setStatus(result.success ? "success" : "error");
        setMessage(result.message);
      } catch {
        if (cancelled) return;
        setStatus("error");
        setMessage("We could not process this unsubscribe link. It may be invalid or expired.");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <CardContent className="space-y-4 text-center text-sm">
      {status === "loading" && <p className="text-muted-foreground">Please wait.</p>}
      {(status === "success" || status === "error") && <p>{message}</p>}
      {status === "idle" && !token && (
        <p className="text-muted-foreground">Open this page from a link in your reminder email.</p>
      )}
      <Button asChild variant="outline" className="w-full">
        <Link href="/">Back to GradPilot</Link>
      </Button>
    </CardContent>
  );
}

export default function UnsubscribePage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-6">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-muted">
            <MailX className="h-6 w-6 text-muted-foreground" aria-hidden />
          </div>
          <CardTitle>Deadline email reminders</CardTitle>
          <CardDescription>Unsubscribe from GradPilot deadline reminder emails</CardDescription>
        </CardHeader>
        <Suspense fallback={<CardContent className="text-center text-sm text-muted-foreground">Loading…</CardContent>}>
          <UnsubscribeContent />
        </Suspense>
      </Card>
    </main>
  );
}