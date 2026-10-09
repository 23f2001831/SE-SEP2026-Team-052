import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Ban, Cpu, Hash, History, Megaphone, Palette, Pencil, Plug, Plus, Settings2, ShieldAlert, Trash2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Dialog } from "../components/ui/dialog";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { BrandKitForm } from "../features/admin/BrandKitForm";
import { useAuth } from "../lib/auth-context";
import { deleteBrandKit, errMsg, listAudit, listBrandKits, llmCalls, llmHealth } from "../lib/api";
import { parseDate, stagger } from "../lib/motion";

export function Admin() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const { data: kits } = useQuery({ queryKey: ["brandkits"], queryFn: listBrandKits });
  const { data: health } = useQuery({ queryKey: ["llm-health"], queryFn: llmHealth, retry: false, enabled: isAdmin });
  const { data: calls } = useQuery({ queryKey: ["llm-calls"], queryFn: () => llmCalls(100), retry: false, enabled: isAdmin });
  const { data: audit } = useQuery({ queryKey: ["audit"], queryFn: () => listAudit(), retry: false });
  const [editing, setEditing] = useState<null | { mode: "new" } | { mode: "edit"; id: string }>(null);
  const [error, setError] = useState("");

  const del = useMutation({
    mutationFn: deleteBrandKit,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["brandkits"] }),
    onError: (e: unknown) => setError(errMsg(e)),
  });

  const editKit = editing?.mode === "edit" ? kits?.find((k) => k.id === editing.id) : undefined;
  const canEditKits = user?.role === "admin" || user?.role === "creator";

  return (
    <Layout>
      <PageHeader eyebrow="Admin" title={<>control <span className="grad-text">room</span></>} icon={Settings2} />

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 font-display text-xl font-bold"><Palette className="h-5 w-5 text-grape" /> Brand kits</h2>
          {canEditKits && <Button size="sm" onClick={() => setEditing({ mode: "new" })}><Plus className="h-4 w-4" /> New kit</Button>}
        </div>
        <div className="mb-2"><ErrorNote message={error} /></div>
        <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <AnimatePresence>
            {kits?.map((k) => (
              <Card key={k.id} hover layout exit={{ opacity: 0, scale: 0.9 }} className="p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-display text-xl font-bold">{k.name}</p>
                    {k.tone && <p className="mt-1 text-sm text-muted">{k.tone}</p>}
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {k.hashtags.map((h) => (
                        <span key={h} className="inline-flex items-center gap-0.5 rounded-full bg-grape-50 px-2 py-0.5 text-[11px] font-bold text-grape"><Hash className="h-3 w-3" />{h.replace(/^#/, "")}</span>
                      ))}
                      {k.banned_words.map((w) => (
                        <span key={w} className="inline-flex items-center gap-1 rounded-full bg-bubble-50 px-2 py-0.5 text-[11px] font-bold text-bubble line-through"><Ban className="h-3 w-3" />{w}</span>
                      ))}
                    </div>
                    {k.cta_style && <p className="mt-2 flex items-center gap-1 text-xs text-muted"><Megaphone className="h-3.5 w-3.5" /> {k.cta_style}</p>}
                  </div>
                  <div className="flex gap-1">
                    <motion.button whileHover={{ scale: 1.1 }} whileTap={{ scale: 0.9 }} className="rounded-full p-2 text-muted hover:bg-grape-50 hover:text-grape" onClick={() => setEditing({ mode: "edit", id: k.id })} aria-label={`Edit ${k.name}`}><Pencil className="h-4 w-4" /></motion.button>
                    <motion.button whileHover={{ scale: 1.1, rotate: -8 }} whileTap={{ scale: 0.9 }} className="rounded-full p-2 text-muted hover:bg-bubble-50 hover:text-bubble" onClick={() => confirm(`Delete “${k.name}”?`) && del.mutate(k.id)} aria-label={`Delete ${k.name}`}><Trash2 className="h-4 w-4" /></motion.button>
                  </div>
                </div>
              </Card>
            ))}
          </AnimatePresence>
        </motion.div>
        {kits?.length === 0 && <Empty icon={Palette} title="no brand kits yet">Kits steer tone, hashtags and banned words during generation.</Empty>}
      </section>

      <section className="mt-10 grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card initial="hidden" animate="show" className="p-5">
          <h2 className="flex items-center gap-2 font-display text-xl font-bold"><Cpu className="h-5 w-5 text-grape" /> LLM health</h2>
          {!isAdmin && (
            <p className="mt-3 flex items-center gap-2 rounded-2xl bg-tang-50 px-3 py-2 text-sm text-tang"><ShieldAlert className="h-4 w-4" /> Admin only — sign in as admin to view.</p>
          )}
          {health && (
            <div className="mt-3 space-y-2">
              <p className="text-sm text-muted">Mode: <span className="rounded-full bg-ink px-2 py-0.5 text-xs font-bold text-lime">{health.mode}</span></p>
              {health.tiers.map((t, i) => {
                const ok = t.healthy && !t.cooling;
                return (
                  <motion.div key={`${t.provider}/${t.model}`} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }} className="flex items-center justify-between gap-2 rounded-2xl bg-haze px-3 py-2 text-sm">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="text-xs font-bold text-muted">#{i + 1}</span>
                      <span className="truncate"><b>{t.provider}</b> / {t.model}</span>
                    </span>
                    <span className={`flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold ${ok ? "bg-lime text-ink" : "bg-tang-50 text-tang"}`}>
                      <Activity className="h-3 w-3" /> {t.healthy ? (t.cooling ? "cooling" : "healthy") : "down"}
                    </span>
                  </motion.div>
                );
              })}
            </div>
          )}
          {isAdmin && (
            <>
              <h3 className="eyebrow mt-5">Recent LLM calls</h3>
              <div className="scroll-slim mt-2 max-h-64 overflow-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-muted">
                      <th className="py-1 pr-2">Time</th><th className="py-1 pr-2">Provider</th><th className="py-1 pr-2">Tokens</th><th className="py-1 pr-2">Latency</th><th className="py-1">Fallback</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(calls || []).map((c) => (
                      <tr key={c.id} className="border-t border-line">
                        <td className="py-1.5 pr-2">{parseDate(c.created_at).toLocaleTimeString()}</td>
                        <td className="py-1.5 pr-2" title={c.model}>{c.provider}</td>
                        <td className="py-1.5 pr-2">{c.tokens}</td>
                        <td className="py-1.5 pr-2">{c.latency_ms}ms</td>
                        <td className="py-1.5">{c.fallback_used ? <span className="font-bold text-tang">yes</span> : "no"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {(calls || []).length === 0 && <p className="py-2 text-xs text-muted">No calls recorded.</p>}
              </div>
            </>
          )}
        </Card>

        <div className="space-y-5">
          <Card initial="hidden" animate="show" className="p-5">
            <h2 className="flex items-center gap-2 font-display text-xl font-bold"><Plug className="h-5 w-5 text-grape" /> Publishers</h2>
            <div className="mt-3 space-y-2 text-sm">
              {[
                ["Mock publisher", true],
                ["LinkedIn", false],
                ["Meta (Facebook / Instagram)", false],
              ].map(([name, on]) => (
                <div key={String(name)} className="flex items-center justify-between rounded-2xl bg-haze px-3 py-2">
                  <span className="font-medium">{name}</span>
                  {on ? <Badge tone="approved">active</Badge> : <Badge tone="draft">stub</Badge>}
                </div>
              ))}
            </div>
          </Card>
          <Card initial="hidden" animate="show" className="p-5">
            <h2 className="flex items-center gap-2 font-display text-xl font-bold"><History className="h-5 w-5 text-grape" /> Recent audit</h2>
            <ol className="scroll-slim relative mt-3 max-h-64 space-y-2 overflow-y-auto border-l-2 border-line pl-4">
              {(audit || []).slice(0, 30).map((a) => (
                <li key={a.id} className="relative text-xs">
                  <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-grape" />
                  <span className="font-bold">{a.from_status?.replace(/_/g, " ") || "new"} → {a.to_status.replace(/_/g, " ")}</span>
                  {a.comment && <span className="text-muted"> · {a.comment}</span>}
                  <span className="block text-muted">{parseDate(a.created_at).toLocaleString()}</span>
                </li>
              ))}
            </ol>
            {(audit || []).length === 0 && <p className="text-xs text-muted">No audit entries.</p>}
          </Card>
        </div>
      </section>

      <Dialog open={editing !== null} onClose={() => setEditing(null)} title={editing?.mode === "edit" ? "Edit brand kit" : "New brand kit"} icon={<Palette className="h-5 w-5 text-grape" />}>
        <BrandKitForm
          kit={editKit ? { id: editKit.id, name: editKit.name, tone: editKit.tone, banned_words: editKit.banned_words, hashtags: editKit.hashtags, cta_style: editKit.cta_style } : undefined}
          onDone={() => setEditing(null)}
        />
      </Dialog>
    </Layout>
  );
}
