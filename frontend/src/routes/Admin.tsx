import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Layout } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Dialog } from "../components/ui/dialog";
import { BrandKitForm } from "../features/admin/BrandKitForm";
import { deleteBrandKit, errMsg, listAudit, listBrandKits, llmCalls, llmHealth } from "../lib/api";

export function Admin() {
  const qc = useQueryClient();
  const { data: kits } = useQuery({ queryKey: ["brandkits"], queryFn: listBrandKits });
  const { data: health } = useQuery({ queryKey: ["llm-health"], queryFn: llmHealth, retry: false });
  const { data: calls } = useQuery({ queryKey: ["llm-calls"], queryFn: () => llmCalls(100), retry: false });
  const { data: audit } = useQuery({ queryKey: ["audit"], queryFn: () => listAudit(), retry: false });
  const [editing, setEditing] = useState<null | { mode: "new" } | { mode: "edit"; id: string }>(null);
  const [error, setError] = useState("");

  const del = useMutation({
    mutationFn: deleteBrandKit,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["brandkits"] }),
    onError: (e: unknown) => setError(errMsg(e)),
  });

  const editKit = editing?.mode === "edit" ? kits?.find((k) => k.id === editing.id) : undefined;

  return (
    <Layout>
      <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">Admin</p>
      <h1 className="font-display text-3xl">Press room</h1>

      <section className="mt-5">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Brand kits</h2>
          <Button size="sm" onClick={() => setEditing({ mode: "new" })}>New kit</Button>
        </div>
        {error && <p className="mb-2 text-sm text-red-700">{error}</p>}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {kits?.map((k) => (
            <Card key={k.id} className="p-4">
              <div className="flex items-start justify-between">
                <div>
                  <p className="font-display text-xl">{k.name}</p>
                  {k.tone && <p className="mt-1 text-sm text-muted">{k.tone}</p>}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {k.hashtags.map((h) => (
                      <Badge key={h} tone="blog">{h}</Badge>
                    ))}
                    {k.banned_words.map((w) => (
                      <span key={w} className="rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] text-red-800">¬{w}</span>
                    ))}
                  </div>
                  {k.cta_style && <p className="mt-2 text-xs text-muted">CTA: {k.cta_style}</p>}
                </div>
                <div className="flex gap-1">
                  <Button size="sm" variant="outline" onClick={() => setEditing({ mode: "edit", id: k.id })}>Edit</Button>
                  <Button size="sm" variant="ghost" className="text-red-700" onClick={() => del.mutate(k.id)}>Delete</Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
        {kits?.length === 0 && <p className="text-sm text-muted">No brand kits yet.</p>}
      </section>

      <section className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="text-lg font-semibold">LLM health</h2>
          {!health && <p className="mt-2 text-sm text-muted">Requires admin role. Sign in as admin to view.</p>}
          {health && (
            <div className="mt-2 space-y-2">
              <p className="text-sm text-muted">Mode: <span className="font-semibold text-ink">{health.mode}</span></p>
              {health.tiers.map((t) => (
                <div key={`${t.provider}/${t.model}`} className="flex items-center justify-between rounded-md border border-line px-3 py-2 text-sm">
                  <span>{t.provider} / {t.model}</span>
                  <Badge tone={t.healthy && !t.cooling ? "approved" : "in_review"}>
                    {t.healthy ? (t.cooling ? "cooling" : "healthy") : "down"}
                  </Badge>
                </div>
              ))}
            </div>
          )}
          <h3 className="mt-4 text-sm font-semibold">Recent LLM calls</h3>
          <div className="mt-2 max-h-64 overflow-y-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-muted">
                  <th className="py-1 pr-2">Time</th>
                  <th className="py-1 pr-2">Provider</th>
                  <th className="py-1 pr-2">Model</th>
                  <th className="py-1 pr-2">Tokens</th>
                  <th className="py-1 pr-2">Latency</th>
                  <th className="py-1">Fallback</th>
                </tr>
              </thead>
              <tbody>
                {(calls || []).map((c) => (
                  <tr key={c.id} className="border-t border-line">
                    <td className="py-1 pr-2">{new Date(c.created_at).toLocaleString()}</td>
                    <td className="py-1 pr-2">{c.provider}</td>
                    <td className="py-1 pr-2">{c.model}</td>
                    <td className="py-1 pr-2">{c.tokens}</td>
                    <td className="py-1 pr-2">{c.latency_ms}ms</td>
                    <td className="py-1">{c.fallback_used ? "yes" : "no"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {(calls || []).length === 0 && <p className="py-2 text-xs text-muted">No calls recorded.</p>}
          </div>
        </Card>

        <div className="space-y-4">
          <Card className="p-4">
            <h2 className="text-lg font-semibold">Publisher status</h2>
            <div className="mt-2 space-y-2 text-sm">
              <div className="flex items-center justify-between rounded-md border border-line px-3 py-2">
                <span>Mock publisher</span><Badge tone="approved">active</Badge>
              </div>
              <div className="flex items-center justify-between rounded-md border border-line px-3 py-2">
                <span>LinkedIn</span><Badge tone="draft">stub — not connected</Badge>
              </div>
              <div className="flex items-center justify-between rounded-md border border-line px-3 py-2">
                <span>Meta (Facebook / Instagram)</span><Badge tone="draft">stub — not connected</Badge>
              </div>
            </div>
          </Card>
          <Card className="p-4">
            <h2 className="text-lg font-semibold">Users</h2>
            <p className="mt-1 text-sm text-muted">User listing is not exposed by the API. Roles are assigned at registration (creator / reviewer / admin) and enforced server-side on approve, reject, and request-changes.</p>
            <h2 className="mt-4 text-lg font-semibold">Recent audit</h2>
            <div className="mt-2 max-h-56 space-y-1 overflow-y-auto">
              {(audit || []).slice(0, 30).map((a) => (
                <p key={a.id} className="text-xs text-muted">
                  {new Date(a.created_at).toLocaleString()} — {a.from_status || "∅"} → {a.to_status}{a.comment ? ` · ${a.comment}` : ""}
                </p>
              ))}
              {(audit || []).length === 0 && <p className="text-xs text-muted">No audit entries.</p>}
            </div>
          </Card>
        </div>
      </section>

      <Dialog open={editing !== null} onClose={() => setEditing(null)} title={editing?.mode === "edit" ? "Edit brand kit" : "New brand kit"}>
        <BrandKitForm
          kit={editKit ? { id: editKit.id, name: editKit.name, tone: editKit.tone, banned_words: editKit.banned_words, hashtags: editKit.hashtags, cta_style: editKit.cta_style } : undefined}
          onDone={() => setEditing(null)}
        />
      </Dialog>
    </Layout>
  );
}
