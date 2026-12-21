"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Download, Loader2, PenLine, Sparkles, Trash2 } from "lucide-react";
import { useSession } from "next-auth/react";
import { toast } from "sonner";

import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { api, ApiError, type SOPDocument, type SOPFeedbackPoint, type SOPFeedbackResult } from "@/lib/api";

const CATEGORY_LABELS: Record<string, string> = {
  clarity: "Clarity",
  evidence: "Evidence",
  programme_fit: "Programme fit",
  structure: "Structure",
  cliches: "Clichés",
  missing_information: "Missing information",
};

export default function SopStudioPage() {
  const { data: session } = useSession();
  const token = session?.accessToken;

  const [documents, setDocuments] = useState<SOPDocument[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [editorText, setEditorText] = useState("");
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);

  const [university, setUniversity] = useState("");
  const [program, setProgram] = useState("");
  const [programDetails, setProgramDetails] = useState("");
  const [statement, setStatement] = useState("");
  const [overview, setOverview] = useState<Awaited<ReturnType<typeof api.sopStudio.feedbackOverview>> | null>(
    null,
  );
  const [reviewing, setReviewing] = useState(false);
  const [result, setResult] = useState<SOPFeedbackResult | null>(null);

  const selected = useMemo(
    () => documents.find((doc) => doc.id === selectedId) ?? null,
    [documents, selectedId],
  );

  const wordCount = useMemo(() => statement.trim().split(/\s+/).filter(Boolean).length, [statement]);

  const loadDocuments = useCallback(async () => {
    if (!token) return;
    setLoadingDocs(true);
    try {
      const docs = await api.sopStudio.listDocuments(token);
      setDocuments(docs);
      if (!selectedId && docs[0]) setSelectedId(docs[0].id);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not load SOP documents");
    } finally {
      setLoadingDocs(false);
    }
  }, [token, selectedId]);

  const loadOverview = useCallback(async () => {
    if (!token) return;
    try {
      const data = await api.sopStudio.feedbackOverview(token);
      setOverview(data);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not load feedback allowance");
    }
  }, [token]);

  useEffect(() => {
    void loadDocuments();
    void loadOverview();
  }, [loadDocuments, loadOverview]);

  useEffect(() => {
    if (!token || !selectedId) return;
    const authToken = token;
    const docId = selectedId;
    let cancelled = false;

    async function loadSelectedContent() {
      try {
        const doc = await api.sopStudio.getDocument(authToken, docId);
        if (cancelled) return;
        setDocuments((prev) => prev.map((d) => (d.id === doc.id ? doc : d)));
        setEditorText(doc.current_content_plain ?? "");
        setUniversity(doc.university_name ?? "");
        setProgram(doc.program_name ?? "");
        setStatement(doc.current_content_plain ?? "");
      } catch (err) {
        toast.error(err instanceof ApiError ? err.message : "Could not load SOP content");
      }
    }

    void loadSelectedContent();
    return () => {
      cancelled = true;
    };
  }, [selectedId, token]);

  async function createDocument() {
    if (!token) return;
    try {
      const doc = await api.sopStudio.createDocument(token, {
        title: "My Statement of Purpose",
        target_word_count: 750,
      });
      setDocuments((prev) => [doc, ...prev]);
      setSelectedId(doc.id);
      toast.success("SOP created");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not create SOP");
    }
  }

  async function saveEditor() {
    if (!token || !selectedId) return;
    setSaving(true);
    try {
      const doc = await api.sopStudio.autosave(token, selectedId, editorText);
      setDocuments((prev) => prev.map((d) => (d.id === doc.id ? doc : d)));
      setStatement(editorText);
      toast.success("Saved");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Autosave failed");
    } finally {
      setSaving(false);
    }
  }

  async function exportPdf() {
    if (!token || !selectedId) return;
    setExporting(true);
    try {
      const file = await api.sopStudio.exportDocument(token, selectedId, "pdf");
      if (!file.content_base64) {
        throw new Error("No PDF returned");
      }
      const binary = atob(file.content_base64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
      const blob = new Blob([bytes], { type: file.mime_type });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      link.click();
      URL.revokeObjectURL(url);
      toast.success("PDF downloaded");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "PDF export failed");
    } finally {
      setExporting(false);
    }
  }

  async function submitFeedback() {
    if (!token) return;
    setReviewing(true);
    setResult(null);
    try {
      const data = await api.sopStudio.createFeedback(token, {
        statement,
        university_name: university,
        program_name: program,
        program_details: programDetails || undefined,
        document_id: selectedId ?? undefined,
      });
      setResult(data);
      await loadOverview();
      toast.success("Feedback ready");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Review failed");
    } finally {
      setReviewing(false);
    }
  }

  return (
    <AppShell
      title="SOP Studio"
      description="Draft your statement and get structured feedback before you submit."
    >
      <Tabs defaultValue="feedback" className="space-y-6">
        <TabsList>
          <TabsTrigger value="feedback">Get feedback</TabsTrigger>
          <TabsTrigger value="editor">My SOPs</TabsTrigger>
        </TabsList>

        <TabsContent value="editor" className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Button type="button" onClick={createDocument}>
              <PenLine className="h-4 w-4" aria-hidden />
              New SOP
            </Button>
            <Button type="button" variant="outline" onClick={() => void loadDocuments()} disabled={loadingDocs}>
              Refresh
            </Button>
          </div>

          <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
            <div className="space-y-2">
              {documents.map((doc) => (
                <button
                  key={doc.id}
                  type="button"
                  onClick={() => setSelectedId(doc.id)}
                  className={`w-full rounded-lg border px-3 py-2 text-left text-sm transition-colors ${
                    selectedId === doc.id ? "border-primary bg-primary/5" : "hover:bg-muted/50"
                  }`}
                >
                  <div className="font-medium line-clamp-1">{doc.title}</div>
                  <div className="text-xs text-muted-foreground">{doc.word_count} words</div>
                </button>
              ))}
              {!documents.length && !loadingDocs && (
                <p className="text-sm text-muted-foreground">No SOP documents yet.</p>
              )}
            </div>

            {selected && (
              <Card>
                <CardHeader>
                  <CardTitle>{selected.title}</CardTitle>
                  <CardDescription>
                    Autosave updates the version you see. Target {selected.target_word_count} words.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <Textarea
                    value={editorText}
                    onChange={(e) => setEditorText(e.target.value)}
                    rows={14}
                    className="min-h-[280px] font-mono text-sm"
                    aria-label="SOP draft"
                  />
                  <div className="flex flex-wrap gap-2">
                    <Button type="button" onClick={saveEditor} disabled={saving}>
                      {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : "Save draft"}
                    </Button>
                    <Button type="button" variant="outline" onClick={exportPdf} disabled={exporting}>
                      {exporting ? (
                        <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                      ) : (
                        <Download className="h-4 w-4" aria-hidden />
                      )}
                      Export PDF
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )}
          </div>
        </TabsContent>

        <TabsContent value="feedback" className="space-y-4">
          {overview && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-base flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-primary" aria-hidden />
                  Free review allowance
                </CardTitle>
                <CardDescription>
                  {overview.usage.daily_remaining} of {overview.usage.daily_limit} free reviews left today ·{" "}
                  {overview.usage.monthly_remaining} of {overview.usage.monthly_limit} left this 30-day period
                </CardDescription>
              </CardHeader>
              <CardContent className="text-sm text-muted-foreground space-y-2">
                <p>{overview.ai_use_reminder}</p>
                {overview.privacy_notice && <p className="text-amber-700 dark:text-amber-400">{overview.privacy_notice}</p>}
                {overview.provider && (
                  <p>
                    Reviews run on <strong>{overview.provider}</strong>
                    {overview.model ? ` (${overview.model})` : ""}.
                  </p>
                )}
                {!overview.ai_available && (
                  <p className="text-destructive">AI feedback is temporarily unavailable (no provider key).</p>
                )}
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Your statement</CardTitle>
                <CardDescription>
                  Minimum {overview?.min_words ?? 50} words · up to {overview?.max_chars ?? 15000} characters
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <Label htmlFor="university">University</Label>
                    <Input id="university" value={university} onChange={(e) => setUniversity(e.target.value)} />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="program">Programme</Label>
                    <Input id="program" value={program} onChange={(e) => setProgram(e.target.value)} />
                  </div>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="details">Programme notes (optional)</Label>
                  <Input
                    id="details"
                    value={programDetails}
                    onChange={(e) => setProgramDetails(e.target.value)}
                    placeholder="Required courses, lab, deadline context…"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="statement">Statement text</Label>
                  <Textarea
                    id="statement"
                    value={statement}
                    onChange={(e) => setStatement(e.target.value)}
                    rows={12}
                    className="min-h-[240px]"
                  />
                  <p className="text-xs text-muted-foreground">{wordCount} words</p>
                </div>
                <Button
                  type="button"
                  onClick={submitFeedback}
                  disabled={reviewing || !overview?.ai_available || (overview?.usage.remaining ?? 0) <= 0}
                >
                  {reviewing && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
                  Get feedback
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Feedback</CardTitle>
                <CardDescription>Each point quotes your text and suggests a fix — it does not rewrite the essay.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {!result && <p className="text-sm text-muted-foreground">Run a review to see structured points here.</p>}
                {result?.points.map((point, index) => (
                  <FeedbackPointCard key={`${point.quote}-${index}`} point={point} />
                ))}
              </CardContent>
            </Card>
          </div>

          {overview && overview.reviews.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Saved reviews</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2">
                {overview.reviews.map((review) => (
                  <div
                    key={review.id}
                    className="flex items-center justify-between rounded-lg border px-3 py-2 text-sm"
                  >
                    <div>
                      <span className="font-medium">
                        {review.university_name} · {review.program_name}
                      </span>
                      <p className="text-xs text-muted-foreground">
                        {review.point_count} points · {new Date(review.created_at).toLocaleString()}
                      </p>
                    </div>
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      aria-label="Delete review"
                      onClick={async () => {
                        if (!token) return;
                        await api.sopStudio.deleteFeedback(token, review.id);
                        await loadOverview();
                        toast.success("Review deleted");
                      }}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
    </AppShell>
  );
}

function FeedbackPointCard({ point }: { point: SOPFeedbackPoint }) {
  return (
    <div className="rounded-lg border p-3 space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="secondary">{CATEGORY_LABELS[point.category] ?? point.category}</Badge>
        <Badge variant={point.priority === "high" ? "destructive" : "outline"}>{point.priority}</Badge>
      </div>
      <blockquote className="border-l-2 border-primary/40 pl-3 text-sm italic text-muted-foreground">
        “{point.quote}”
      </blockquote>
      <p className="text-sm">{point.issue}</p>
      <p className="text-sm text-muted-foreground">
        <strong className="text-foreground font-medium">Suggestion:</strong> {point.suggestion}
      </p>
    </div>
  );
}