"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useSession } from "next-auth/react";
import { useCallback, useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { adminApi, type AdminUserDetail } from "@/lib/admin-api";

export default function AdminUserDetailPage() {
  const params = useParams<{ id: string }>();
  const { data: session } = useSession();
  const userId = params.id;

  const [user, setUser] = useState<AdminUserDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const isSelf = session?.user?.id === userId;

  const load = useCallback(async () => {
    if (!session?.accessToken || !userId) return;
    setLoading(true);
    setError(null);
    try {
      setUser(await adminApi.getUser(session, userId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load user");
    } finally {
      setLoading(false);
    }
  }, [session, userId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function save(patch: { is_active?: boolean; role?: "student" | "admin" }) {
    if (!session?.accessToken || !userId) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await adminApi.updateUser(session, userId, patch);
      setUser(updated);
      setMessage("Saved");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Update failed");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <p className="text-muted-foreground">Loading user…</p>;
  }

  if (!user) {
    return (
      <div className="space-y-4">
        <p className="text-destructive">{error ?? "User not found"}</p>
        <Button variant="outline" asChild>
          <Link href="/admin/users">Back to users</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="ghost" size="sm" asChild>
          <Link href="/admin/users">← Users</Link>
        </Button>
        <h2 className="text-2xl font-semibold">{user.full_name}</h2>
        <Badge variant={user.is_active ? "default" : "secondary"}>{user.is_active ? "Active" : "Inactive"}</Badge>
        <Badge variant="outline" className="capitalize">
          {user.role}
        </Badge>
      </div>

      {error && <p className="text-sm text-destructive">{error}</p>}
      {message && <p className="text-sm text-emerald-600 dark:text-emerald-400">{message}</p>}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Account</CardTitle>
            <CardDescription>Support actions for this student or operator.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <dl className="grid gap-2 text-sm">
              <InfoRow label="Email" value={user.email} />
              <InfoRow label="Verified" value={user.is_verified ? "Yes" : "No"} />
              <InfoRow label="Joined" value={new Date(user.created_at).toLocaleString()} />
              <InfoRow label="Applications" value={String(user.application_count)} />
              <InfoRow
                label="Last activity"
                value={user.last_activity_at ? new Date(user.last_activity_at).toLocaleString() : "—"}
              />
            </dl>

            <div className="flex items-center justify-between rounded-lg border p-3">
              <div className="space-y-0.5">
                <Label htmlFor="active">Active account</Label>
                <p className="text-xs text-muted-foreground">
                  {isSelf ? "You cannot deactivate your own admin account." : "Inactive users cannot sign in."}
                </p>
              </div>
              <Switch
                id="active"
                checked={user.is_active}
                disabled={isSelf || saving}
                onCheckedChange={(checked) => void save({ is_active: checked })}
              />
            </div>

            <div className="space-y-2">
              <Label>Role</Label>
              <Select
                value={user.role}
                disabled={isSelf || saving}
                onValueChange={(role) => void save({ role: role as "student" | "admin" })}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="student">Student</SelectItem>
                  <SelectItem value="admin">Admin</SelectItem>
                </SelectContent>
              </Select>
              {isSelf && <p className="text-xs text-muted-foreground">You cannot change your own role here.</p>}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Profile summary</CardTitle>
            <CardDescription>Read-only snapshot from the student profile.</CardDescription>
          </CardHeader>
          <CardContent>
            {!user.profile ? (
              <p className="text-sm text-muted-foreground">No profile created yet.</p>
            ) : (
              <dl className="grid gap-2 text-sm">
                <InfoRow label="Nationality" value={user.profile.nationality ?? "—"} />
                <InfoRow label="Current country" value={user.profile.current_country ?? "—"} />
                <InfoRow label="Education" value={user.profile.education_level ?? "—"} />
                <InfoRow label="Field" value={user.profile.field_of_study ?? "—"} />
                <InfoRow label="Target degree" value={user.profile.target_degree ?? "—"} />
                <InfoRow
                  label="Target countries"
                  value={user.profile.target_countries?.join(", ") || "—"}
                />
              </dl>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-dashed py-1 last:border-0">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium">{value}</dd>
    </div>
  );
}