import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Link } from "react-router-dom";
import { ArrowRight, Building2, Eye, Palette, Plug, Save, Settings2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { toast } from "../components/Toaster";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { roleLabel } from "../lib/roles";
import { spring } from "../lib/motion";
import { getSettings, patchSettings, SETTINGS_KEY, type Settings, type SettingsPatch } from "../features/admin/api";
import { SocialsSection, WorkspaceSection } from "../features/admin/Sections";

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

  useEffect(() => {
    if (settings.data) setDraft(settings.data);
  }, [settings.data]);

  const save = useMutation({
    mutationFn: (body: SettingsPatch) => patchSettings(body),
    onSuccess: (data, body) => {
      qc.setQueryData(SETTINGS_KEY, data);
      qc.invalidateQueries({ queryKey: SETTINGS_KEY });
      toast(body.socials ? "Social accounts updated" : "Settings saved");
    },
  });

  const dirty = !!draft && !!settings.data && JSON.stringify(draft.workspace) !== JSON.stringify(settings.data.workspace);

  const onSave = () => {
    if (!draft) return;
    const { plan: _plan, ...workspace } = draft.workspace;
    save.mutate({ workspace });
  };

  return (
    <Layout>
      <PageHeader title="Workspace settings" icon={Settings2}>
        {isManager && tab === "workspace" && (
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
          <Eye className="h-5 w-5 text-tang-700" />
          <span>
            You're signed in as <b>{roleLabel(user?.role)}</b>, so these settings are read-only. Ask a Manager to change them.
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
              {tab === "brand" && (
                // Brand kits have their own page now (logos, colours, fonts, voice), so they're edited in one place.
                <div className="glass-strong flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4">
                  <p className="text-sm">
                    Logos, colours, fonts and the brand's voice are on the <b>Brand</b> page, with every kit side by side.
                  </p>
                  <Link to="/brand" className="inline-flex items-center gap-1.5 rounded-full bg-ink px-4 py-2 text-sm font-semibold text-white hover:bg-black">
                    open brand kits <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              )}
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

    </Layout>
  );
}
