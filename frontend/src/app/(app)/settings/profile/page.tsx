"use client";

import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ShieldCheck, ShieldOff } from "lucide-react";
import { api, apiFetch, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";

export default function ProfilePage() {
  const { session, refetch } = useAuth();
  const qc = useQueryClient();
  const user = session?.user;

  const [name, setName] = React.useState("");
  const [phone, setPhone] = React.useState("");
  const [jobTitle, setJobTitle] = React.useState("");
  const [savingProfile, setSavingProfile] = React.useState(false);

  const [current, setCurrent] = React.useState("");
  const [next, setNext] = React.useState("");
  const [savingPw, setSavingPw] = React.useState(false);

  const [mfaOpen, setMfaOpen] = React.useState(false);
  const [mfaSecret, setMfaSecret] = React.useState("");
  const [mfaQr, setMfaQr] = React.useState("");
  const [mfaCode, setMfaCode] = React.useState("");
  const [backupCodes, setBackupCodes] = React.useState<string[] | null>(null);

  React.useEffect(() => {
    if (user) {
      setName(user.full_name);
    }
  }, [user]);

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await api.patch("/users/me", { full_name: name, phone: phone || undefined, job_title: jobTitle || undefined });
      toast.success("Profile updated");
      refetch();
    } catch {
      toast.error("Could not update profile");
    } finally {
      setSavingProfile(false);
    }
  }

  async function changePassword(e: React.FormEvent) {
    e.preventDefault();
    setSavingPw(true);
    try {
      await api.post("/auth/change-password", { current_password: current, new_password: next });
      toast.success("Password changed");
      setCurrent(""); setNext("");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not change password");
    } finally {
      setSavingPw(false);
    }
  }

  async function startMfa() {
    try {
      const res = await api.post<{ secret: string; qr_svg: string }>("/auth/mfa/setup");
      setMfaSecret(res.secret);
      setMfaQr(res.qr_svg);
      setMfaOpen(true);
    } catch {
      toast.error("Could not start 2FA setup");
    }
  }

  async function enableMfa() {
    try {
      const res = await apiFetch<{ backup_codes: string[] }>("/auth/mfa/enable", {
        method: "POST",
        body: { code: mfaCode },
        headers: { "x-mfa-secret": mfaSecret },
      });
      setBackupCodes(res.backup_codes);
      toast.success("Two-factor authentication enabled");
      refetch();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid code");
    }
  }

  async function disableMfa() {
    await api.post("/auth/mfa/disable");
    toast.success("2FA disabled");
    refetch();
    qc.invalidateQueries();
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader><CardTitle>Profile</CardTitle><CardDescription>Update your personal details.</CardDescription></CardHeader>
        <CardContent>
          <form onSubmit={saveProfile} className="space-y-4">
            <div className="space-y-2"><Label>Full name</Label><Input value={name} onChange={(e) => setName(e.target.value)} /></div>
            <div className="space-y-2"><Label>Email</Label><Input value={user?.email ?? ""} disabled /></div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-2"><Label>Phone</Label><Input value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
              <div className="space-y-2"><Label>Job title</Label><Input value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} /></div>
            </div>
            <Button type="submit" loading={savingProfile}>Save changes</Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-6">
        <Card>
          <CardHeader><CardTitle>Password</CardTitle><CardDescription>Choose a strong, unique password.</CardDescription></CardHeader>
          <CardContent>
            <form onSubmit={changePassword} className="space-y-4">
              <div className="space-y-2"><Label>Current password</Label><Input type="password" value={current} onChange={(e) => setCurrent(e.target.value)} required /></div>
              <div className="space-y-2"><Label>New password</Label><Input type="password" minLength={8} value={next} onChange={(e) => setNext(e.target.value)} required /></div>
              <Button type="submit" variant="outline" loading={savingPw}>Update password</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Two-factor authentication</CardTitle><CardDescription>Add an extra layer of security.</CardDescription></CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {user?.mfa_enabled ? <ShieldCheck className="size-5 text-success" /> : <ShieldOff className="size-5 text-muted-foreground" />}
                <span className="text-sm">{user?.mfa_enabled ? "Enabled" : "Not enabled"}</span>
                {user?.mfa_enabled && <Badge variant="success">Active</Badge>}
              </div>
              {user?.mfa_enabled ? (
                <Button variant="outline" onClick={disableMfa}>Disable</Button>
              ) : (
                <Button onClick={startMfa}>Enable 2FA</Button>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      <Dialog open={mfaOpen} onClose={() => { setMfaOpen(false); setBackupCodes(null); }} title="Set up two-factor authentication">
        {backupCodes ? (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">Save these backup codes somewhere safe. Each can be used once.</p>
            <div className="grid grid-cols-2 gap-2 rounded-lg bg-secondary p-4 font-mono text-sm">
              {backupCodes.map((c) => <span key={c}>{c}</span>)}
            </div>
            <Button className="w-full" onClick={() => { setMfaOpen(false); setBackupCodes(null); }}>Done</Button>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">Scan this QR code with your authenticator app, then enter the 6-digit code.</p>
            <div className="mx-auto w-40 rounded-lg bg-white p-2 [&_svg]:h-full [&_svg]:w-full" dangerouslySetInnerHTML={{ __html: mfaQr }} />
            <Input inputMode="numeric" maxLength={6} placeholder="000000" value={mfaCode} onChange={(e) => setMfaCode(e.target.value.replace(/\D/g, ""))} className="text-center text-lg tracking-[0.4em]" />
            <Button className="w-full" onClick={enableMfa}>Verify & enable</Button>
          </div>
        )}
      </Dialog>
    </div>
  );
}
