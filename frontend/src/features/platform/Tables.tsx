import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, Check, RotateCcw } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ErrorNote } from "../../components/ui/error";
import { Skeleton } from "../../components/ui/skeleton";
import { errMsg } from "../../lib/api";
import { roleLabel } from "../../lib/roles";
import { ago } from "../../lib/time";
import { useAuth } from "../../lib/auth-context";
import { listAudit, listUsers, listWorkspaces, setUserStatus, updateWorkspace, type PlatformWorkspace } from "./api";
import { toast } from "../../components/Toaster";

const th = "px-3 py-2 text-left text-[11px] font-bold uppercase tracking-wider text-muted";
const td = "px-3 py-2.5 align-middle";

function StatusPill({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-bold capitalize ${
        status === "active" ? "border-lime bg-lime-50 text-lime-800" : "border-bubble/40 bg-bubble-50 text-bubble-700"
      }`}
    >
      {status}
    </span>
  );
}

export function UsersTable() {
  const { user: me } = useAuth();
  const qc = useQueryClient();
  const users = useQuery({ queryKey: ["platform", "users"], queryFn: listUsers });
  const set = useMutation({
    mutationFn: (v: { id: string; status: "active" | "suspended" }) => setUserStatus(v.id, v.status),
    onSuccess: (_, v) => {
      qc.invalidateQueries({ queryKey: ["platform"] });
      toast(v.status === "suspended" ? "User suspended" : "User reactivated");
    },
  });
  if (users.isLoading) return <Skeleton className="h-64 w-full" />;
  return (
    <div className="glass overflow-x-auto rounded-3xl">
      <ErrorNote message={users.error ? errMsg(users.error) : set.error ? errMsg(set.error) : undefined} />
      <table className="w-full text-sm">
        <thead className="border-b border-line">
          <tr>
            <th className={th}>User</th>
            <th className={th}>Workspace</th>
            <th className={th}>Role</th>
            <th className={th}>Status</th>
            <th className={th}>
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {users.data?.map((u) => (
            <tr key={u.id} className="border-b border-line/60 last:border-0">
              <td className={td}>
                <p className="font-semibold">{u.name}</p>
                <p className="text-xs text-muted">{u.email}</p>
              </td>
              <td className={td}>{u.workspace_name}</td>
              <td className={td}>{roleLabel(u.role)}</td>
              <td className={td}>
                <StatusPill status={u.status} />
              </td>
              <td className={`${td} text-right`}>
                {u.id !== me?.id &&
                  (u.status === "active" ? (
                    <Button size="sm" variant="outline" onClick={() => set.mutate({ id: u.id, status: "suspended" })} aria-label={`Suspend ${u.email}`}>
                      <Ban className="h-3.5 w-3.5" /> suspend
                    </Button>
                  ) : (
                    <Button size="sm" variant="outline" onClick={() => set.mutate({ id: u.id, status: "active" })} aria-label={`Reactivate ${u.email}`}>
                      <RotateCcw className="h-3.5 w-3.5" /> reactivate
                    </Button>
                  ))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function QuotaCell({ w }: { w: PlatformWorkspace }) {
  const qc = useQueryClient();
  const [val, setVal] = useState(String(w.generation_quota));
  const save = useMutation({
    mutationFn: () => updateWorkspace(w.id, { generation_quota: Number(val) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["platform"] });
      toast(`${w.name}'s quota saved`);
    },
  });
  return (
    <form
      className="flex items-center gap-1.5"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <span className="tabular-nums text-muted">{w.generations_used} /</span>
      <Input type="number" min={0} value={val} onChange={(e) => setVal(e.target.value)} className="!w-24 !py-1.5" aria-label={`Generation quota for ${w.name}`} />
      {val !== String(w.generation_quota) && (
        <Button type="submit" size="sm" variant="outline" loading={save.isPending} aria-label="Save quota">
          <Check className="h-3.5 w-3.5" />
        </Button>
      )}
      {save.error && <span className="text-xs text-bubble-700">{errMsg(save.error)}</span>}
    </form>
  );
}

export function WorkspacesTable() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["platform", "workspaces"], queryFn: listWorkspaces });
  const toggle = useMutation({
    mutationFn: (w: PlatformWorkspace) => updateWorkspace(w.id, { status: w.status === "active" ? "suspended" : "active" }),
    onSuccess: (_, w) => {
      qc.invalidateQueries({ queryKey: ["platform"] });
      toast(w.status === "active" ? `${w.name} suspended` : `${w.name} reactivated`);
    },
  });
  if (list.isLoading) return <Skeleton className="h-48 w-full" />;
  return (
    <div className="glass overflow-x-auto rounded-3xl">
      <ErrorNote message={list.error ? errMsg(list.error) : undefined} />
      <table className="w-full text-sm">
        <thead className="border-b border-line">
          <tr>
            <th className={th}>Workspace</th>
            <th className={th}>Plan</th>
            <th className={th}>Members</th>
            <th className={th}>Campaigns</th>
            <th className={th}>Generations used / quota</th>
            <th className={th}>Status</th>
            <th className={th}>
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {list.data?.map((w) => (
            <tr key={w.id} className="border-b border-line/60 last:border-0">
              <td className={`${td} font-semibold`}>{w.name}</td>
              <td className={`${td} capitalize`}>{w.plan}</td>
              <td className={td}>{w.members}</td>
              <td className={td}>{w.campaigns}</td>
              <td className={td}>
                <QuotaCell key={w.generation_quota} w={w} />
              </td>
              <td className={td}>
                <StatusPill status={w.status} />
              </td>
              <td className={`${td} text-right`}>
                <Button size="sm" variant="outline" loading={toggle.isPending && toggle.variables?.id === w.id} onClick={() => toggle.mutate(w)}>
                  {w.status === "active" ? (
                    <>
                      <Ban className="h-3.5 w-3.5" /> suspend
                    </>
                  ) : (
                    <>
                      <RotateCcw className="h-3.5 w-3.5" /> reactivate
                    </>
                  )}
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AuditTable() {
  const rows = useQuery({ queryKey: ["platform", "audit"], queryFn: listAudit });
  if (rows.isLoading) return <Skeleton className="h-64 w-full" />;
  return (
    <div className="glass overflow-x-auto rounded-3xl">
      <p className="border-b border-line px-3 py-2 text-xs text-muted">Metadata only. Platform admins never see campaign content.</p>
      <table className="w-full text-sm">
        <thead className="border-b border-line">
          <tr>
            <th className={th}>When</th>
            <th className={th}>Actor</th>
            <th className={th}>Action</th>
            <th className={th}>Workspace</th>
            <th className={th}>Subject</th>
            <th className={th}>Status change</th>
          </tr>
        </thead>
        <tbody>
          {rows.data?.map((a) => (
            <tr key={a.id} className="border-b border-line/60 last:border-0">
              <td className={`${td} whitespace-nowrap text-muted`}>{ago(a.at)}</td>
              <td className={td}>{a.actor}</td>
              <td className={td}>{a.verb}</td>
              <td className={td}>{a.workspace}</td>
              <td className={`${td} text-muted`}>{a.subject}</td>
              <td className={td}>
                {a.to_status && (
                  <span className="flex items-center gap-1">
                    {a.from_status && <Badge tone={a.from_status} />}
                    {a.from_status && "→"}
                    <Badge tone={a.to_status} />
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
