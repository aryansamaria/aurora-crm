"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Mail, Plus, Trash2 } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { relativeTime } from "@/lib/utils";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label, Select } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { Member, Role } from "@/lib/types";

interface Invite { id: string; email: string; status: string; expires_at: string }

export default function MembersPage() {
  const qc = useQueryClient();
  const [inviteOpen, setInviteOpen] = React.useState(false);
  const [email, setEmail] = React.useState("");
  const [roleId, setRoleId] = React.useState("");
  const [sending, setSending] = React.useState(false);

  const members = useQuery({ queryKey: ["members"], queryFn: () => api.get<Member[]>("/members") });
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api.get<Role[]>("/roles") });
  const invites = useQuery({ queryKey: ["invitations"], queryFn: () => api.get<Invite[]>("/invitations") });

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    setSending(true);
    try {
      await api.post("/invitations", { email, role_id: roleId || undefined });
      toast.success(`Invitation sent to ${email}`);
      setInviteOpen(false); setEmail("");
      qc.invalidateQueries({ queryKey: ["invitations"] });
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not send invite");
    } finally {
      setSending(false);
    }
  }

  async function changeRole(membershipId: string, newRoleId: string) {
    await api.patch(`/members/${membershipId}`, { role_id: newRoleId });
    toast.success("Role updated");
    qc.invalidateQueries({ queryKey: ["members"] });
  }

  async function removeMember(id: string) {
    await api.delete(`/members/${id}`);
    toast.success("Member removed");
    qc.invalidateQueries({ queryKey: ["members"] });
  }

  async function revokeInvite(id: string) {
    await api.delete(`/invitations/${id}`);
    qc.invalidateQueries({ queryKey: ["invitations"] });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">{members.data?.length ?? 0} team members</p>
        <Button onClick={() => setInviteOpen(true)}><Plus className="size-4" /> Invite member</Button>
      </div>

      <Card className="divide-y divide-border">
        {members.isLoading
          ? Array.from({ length: 3 }).map((_, i) => <div key={i} className="p-4"><Skeleton className="h-10 w-full" /></div>)
          : members.data?.map((m) => (
              <div key={m.id} className="flex items-center gap-3 p-4">
                <Avatar name={m.user.full_name} src={m.user.avatar_url} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{m.user.full_name}</p>
                  <p className="truncate text-xs text-muted-foreground">{m.user.email}</p>
                </div>
                <Select
                  value={m.role?.id ?? ""}
                  onChange={(e) => changeRole(m.id, e.target.value)}
                  className="h-8 w-36 capitalize"
                  disabled={m.role?.name === "owner"}
                >
                  {roles.data?.map((r) => <option key={r.id} value={r.id} className="capitalize">{r.name}</option>)}
                </Select>
                {m.role?.name !== "owner" && (
                  <Button variant="ghost" size="icon" onClick={() => removeMember(m.id)}>
                    <Trash2 className="size-4 text-muted-foreground" />
                  </Button>
                )}
              </div>
            ))}
      </Card>

      {invites.data && invites.data.length > 0 && (
        <div>
          <h3 className="mb-2 text-sm font-semibold">Pending invitations</h3>
          <Card className="divide-y divide-border">
            {invites.data.map((inv) => (
              <div key={inv.id} className="flex items-center gap-3 p-4">
                <div className="flex size-8 items-center justify-center rounded-full bg-secondary"><Mail className="size-4 text-muted-foreground" /></div>
                <div className="flex-1">
                  <p className="text-sm font-medium">{inv.email}</p>
                  <p className="text-xs text-muted-foreground">Expires {relativeTime(inv.expires_at)}</p>
                </div>
                <Badge variant="warning">Pending</Badge>
                <Button variant="ghost" size="sm" onClick={() => revokeInvite(inv.id)}>Revoke</Button>
              </div>
            ))}
          </Card>
        </div>
      )}

      <Dialog open={inviteOpen} onClose={() => setInviteOpen(false)} title="Invite a team member" description="They'll receive an email to join your workspace.">
        <form onSubmit={invite} className="space-y-4">
          <div className="space-y-2"><Label>Email address</Label><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="teammate@company.com" /></div>
          <div className="space-y-2">
            <Label>Role</Label>
            <Select value={roleId} onChange={(e) => setRoleId(e.target.value)} className="capitalize">
              <option value="">Default (Member)</option>
              {roles.data?.filter((r) => r.name !== "owner").map((r) => <option key={r.id} value={r.id} className="capitalize">{r.name}</option>)}
            </Select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => setInviteOpen(false)}>Cancel</Button>
            <Button type="submit" loading={sending}>Send invitation</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
