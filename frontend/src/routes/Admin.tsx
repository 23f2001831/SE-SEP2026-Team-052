import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Building2, CheckCircle2, Eye, Palette, Plug, Save, Settings2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { roleLabel } from "../lib/roles";
import { spring } from "../lib/motion";
import { getSettings, patchSettings, SETTINGS_KEY, type Settings, type SettingsPatch } from "../features/admin/api";
import { BrandSection, SocialsSection, WorkspaceSection } from "../features/admin/Sections";

const TABS = [
  { id: "workspace", label: "workspace", icon: Building2 },
  { id: "brand", label: "brand kit", icon: Palette },
  { id: "socials", label: "socials", icon: Plug },
] as const;
type TabId = (typeof TABS)[number]["id"];

export function Admin() {
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const qc = useQueryClient();
  const settings = useQuery({ queryKey: SETTINGS_KEY, queryFn: getSettings });
  const [tab, setTab] = useState<TabId>("workspace");
  const [draft, setDraft] = useState<Settings | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (settings.data) setDraft(settings.data);
  }, [settings.data]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 2400);
    return () => clearTimeout(t);
  }, [toast]);

  const save = useMutation({
    mutationFn: (body: SettingsPatch) => patchSettings(body),
    onSuccess: (data, body) => {
      qc.setQueryData(SETTINGS_KEY, data);
      qc.invalidateQueries({ queryKey: SETTINGS_KEY });
      setToast(body.socials ? "socials synced ✨" : "saved, looking fresh ✨");
    },
  });

  const dirty = !!draft && !!settings.data && JSON.stringify(draft) !== JSON.stringify(settings.data);

  const onSave = () => {
    if (!draft) return;
    const { plan: _plan, ...workspace } = draft.workspace;
    save.mutate({ workspace, brand: draft.brand });
  };

  return (
    <Layout>
      <PageHeader eyebrow="Settings" title="Workspace settings" icon={Settings2}>
        {isManager && tab !== "socials" && (
          <Button onClick={onSave} loading={save.isPending} disabled={!dirty} aria-label="save settings">
            <Save className="h-4 w-4" /> save changes
          </Button>
        )}
      </PageHeader>

      {!isManager && (
        <motion.div
          initial={{ opacity: 0, y: -8, rotate: -1 }}
          animate={{ opacity: 1, y: 0, rotate: 0 }}
          transition={spring}
          role="status"
          className="glass mb-4 flex items-center gap-3 rounded-2xl border-2 border-tang/40 p-3 text-sm"
        >
          <Eye className="h-5 w-5 text-tang" />
          <span>
            look, don't touch 👀 you're a <b>{roleLabel(user?.role)}</b>, so this page is read-only. ping your Manager to change stuff.
          </span>
        </motion.div>
      )}

      {settings.isLoading && <Skeleton className="h-64 w-full" />}
      {settings.error && <ErrorNote message={errMsg(settings.error)} />}
      {save.error && <ErrorNote message={errMsg(save.error)} />}

      {draft && (
        <div className="glass rounded-3xl p-4 md:p-6">
          <div role="tablist" aria-label="settings sections" className="glass-strong mb-6 inline-flex flex-wrap gap-1 rounded-full p-1">
            {TABS.map((t) => {
              const on = t.id === tab;
              return (
                <button
                  key={t.id}
                  role="tab"
                  id={`tab-${t.id}`}
                  aria-selected={on}
                  aria-controls={`panel-${t.id}`}
                  onClick={() => setTab(t.id)}
                  className="relative flex items-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-grape/30"
                >
                  {on && <motion.span layoutId="admin-tab" transition={spring} className="absolute inset-0 rounded-full bg-ink" />}
                  <t.icon className={`relative h-4 w-4 ${on ? "text-lime" : ""}`} />
                  <span className={`relative ${on ? "text-white" : ""}`}>{t.label}</span>
                </button>
              );
            })}
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={tab}
              role="tabpanel"
              id={`panel-${tab}`}
              aria-labelledby={`tab-${tab}`}
              initial={{ opacity: 0, x: 16 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -16 }}
              transition={spring}
            >
              {tab === "workspace" && (
                <WorkspaceSection value={draft.workspace} readOnly={!isManager} onChange={(workspace) => setDraft({ ...draft, workspace })} />
              )}
              {tab === "brand" && <BrandSection value={draft.brand} readOnly={!isManager} onChange={(brand) => setDraft({ ...draft, brand })} />}
              {tab === "socials" && (
                <SocialsSection
                  value={draft.socials}
                  readOnly={!isManager}
                  busyId={save.isPending ? save.variables?.socials?.[0]?.id : undefined}
                  onToggle={(id, connected) => {
                    setDraft({ ...draft, socials: draft.socials.map((s) => (s.id === id ? { ...s, connected } : s)) });
                    save.mutate({ socials: [{ id, connected }] });
                  }}
                />
              )}
            </motion.div>
          </AnimatePresence>
        </div>
      )}

      <div className="pointer-events-none fixed inset-x-0 bottom-6 z-50 flex justify-center">
      <AnimatePresence>
        {toast && (
          <motion.div
            role="status"
            aria-live="polite"
            initial={{ opacity: 0, y: 30, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 30, scale: 0.9 }}
            transition={spring}
            className="flex items-center gap-2 rounded-full border-2 border-fg bg-lime px-4 py-2 text-sm font-bold text-ink shadow-pop"
          >
            <CheckCircle2 className="h-4 w-4" /> {toast}
          </motion.div>
        )}
      </AnimatePresence>
      </div>
    </Layout>
  );
}
