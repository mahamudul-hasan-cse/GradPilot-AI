"use client";

import { useSession } from "next-auth/react";
import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { adminApi, type AdminScholarshipListItem, type AdminScholarshipUpdate } from "@/lib/admin-api";

const DEADLINE_STATUSES = ["open", "upcoming", "expected", "unannounced", "closed"] as const;

export default function AdminScholarshipsPage() {
  const { data: session } = useSession();
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [items, setItems] = useState<AdminScholarshipListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState<AdminScholarshipListItem | null>(null);
  const [form, setForm] = useState<AdminScholarshipUpdate>({});
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    if (!session?.accessToken) return;
    setLoading(true);
    setError(null);
    try {
      const page = await adminApi.listScholarships(session, {
        q: query || undefined,
        deadline_status: statusFilter === "all" ? undefined : statusFilter,
        limit: 50,
      });
      setItems(page.items);
      setTotal(page.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load scholarships");
    } finally {
      setLoading(false);
    }
  }, [session, query, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  function openEditor(row: AdminScholarshipListItem) {
    setEditing(row);
    setForm({
      title: row.title,
      provider: row.provider,
      deadline: row.deadline,
      opens_on: row.opens_on,
      deadline_status: (row.deadline_status as AdminScholarshipUpdate["deadline_status"]) ?? undefined,
      is_active: row.is_active,
    });
  }

  async function saveEditor() {
    if (!session?.accessToken || !editing) return;
    setSaving(true);
    setError(null);
    try {
      await adminApi.updateScholarship(session, editing.id, form);
      setEditing(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save scholarship");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Scholarships</h2>
        <p className="text-sm text-muted-foreground">{total} catalogue rows · edits apply immediately</p>
      </div>

      <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
        <form
          className="flex flex-1 gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setQuery(q.trim());
          }}
        >
          <Input placeholder="Search title or provider" value={q} onChange={(e) => setQ(e.target.value)} />
          <Button type="submit">Search</Button>
        </form>
        <div className="w-full max-w-xs space-y-1">
          <Label>Stored deadline status</Label>
          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All statuses</SelectItem>
              {DEADLINE_STATUSES.map((s) => (
                <SelectItem key={s} value={s}>
                  {s}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}

      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full min-w-[800px] text-sm">
          <thead className="border-b bg-muted/40 text-left text-muted-foreground">
            <tr>
              <th className="px-4 py-3 font-medium">Title</th>
              <th className="px-4 py-3 font-medium">Provider</th>
              <th className="px-4 py-3 font-medium">Live status</th>
              <th className="px-4 py-3 font-medium">Stored status</th>
              <th className="px-4 py-3 font-medium">Visible</th>
              <th className="px-4 py-3 font-medium" />
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">
                  Loading…
                </td>
              </tr>
            )}
            {!loading &&
              items.map((row) => (
                <tr key={row.id} className="border-b last:border-0 hover:bg-muted/20">
                  <td className="px-4 py-3 font-medium">{row.title}</td>
                  <td className="px-4 py-3">{row.provider}</td>
                  <td className="px-4 py-3">
                    <Badge variant="outline">{row.status_label}</Badge>
                  </td>
                  <td className="px-4 py-3 capitalize">{row.deadline_status ?? "—"}</td>
                  <td className="px-4 py-3">{row.is_active ? "Yes" : "Hidden"}</td>
                  <td className="px-4 py-3 text-right">
                    <Button type="button" size="sm" variant="outline" onClick={() => openEditor(row)}>
                      Edit
                    </Button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      <Dialog open={!!editing} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Edit scholarship</DialogTitle>
            <DialogDescription>Align dates with the official page. Validation follows catalogue rules.</DialogDescription>
          </DialogHeader>
          {editing && (
            <div className="space-y-4 py-2">
              <div className="space-y-2">
                <Label htmlFor="title">Title</Label>
                <Input
                  id="title"
                  value={form.title ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="provider">Provider</Label>
                <Input
                  id="provider"
                  value={form.provider ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, provider: e.target.value }))}
                />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="opens_on">Opens on</Label>
                  <Input
                    id="opens_on"
                    type="date"
                    value={form.opens_on ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, opens_on: e.target.value || null }))}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="deadline">Deadline</Label>
                  <Input
                    id="deadline"
                    type="date"
                    value={form.deadline ?? ""}
                    onChange={(e) => setForm((f) => ({ ...f, deadline: e.target.value || null }))}
                  />
                </div>
              </div>
              <div className="space-y-2">
                <Label>Stored deadline status</Label>
                <Select
                  value={form.deadline_status ?? editing.deadline_status ?? "unannounced"}
                  onValueChange={(value) =>
                    setForm((f) => ({
                      ...f,
                      deadline_status: value as AdminScholarshipUpdate["deadline_status"],
                    }))
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {DEADLINE_STATUSES.map((s) => (
                      <SelectItem key={s} value={s}>
                        {s}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="opens_text">Opens text</Label>
                <Input
                  id="opens_text"
                  value={form.opens_text ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, opens_text: e.target.value || null }))}
                  placeholder="e.g. Autumn 2026"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="dates_vary_by">Dates vary by</Label>
                <Input
                  id="dates_vary_by"
                  value={form.dates_vary_by ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, dates_vary_by: e.target.value || null }))}
                  placeholder="university, course…"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="dates_note">Operator notes</Label>
                <Textarea
                  id="dates_note"
                  value={form.dates_note ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, dates_note: e.target.value || null }))}
                  rows={3}
                />
              </div>
              <div className="flex items-center justify-between rounded-lg border p-3">
                <div>
                  <Label htmlFor="visible">Visible in catalogue</Label>
                  <p className="text-xs text-muted-foreground">Maps to `is_active` in the database.</p>
                </div>
                <Switch
                  id="visible"
                  checked={form.is_active ?? true}
                  onCheckedChange={(checked) => setForm((f) => ({ ...f, is_active: checked }))}
                />
              </div>
            </div>
          )}
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => setEditing(null)}>
              Cancel
            </Button>
            <Button type="button" onClick={() => void saveEditor()} disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}