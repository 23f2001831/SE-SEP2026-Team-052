import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, Palette, Plus, Save, Trash2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { toast } from "../components/Toaster";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { createKit, deleteKit, KITS_KEY, listKits, logoUrl, updateKit, type Kit, type KitFields } from "../features/brand/api";
import { LogosCard } from "../features/brand/LogosCard";
import { ColoursCard } from "../features/brand/ColoursCard";
import { FontsCard } from "../features/brand/FontsCard";
import { CorrectionsCard, VoiceCard } from "../features/brand/VoiceCard";
import { KitPreview } from "../features/brand/KitPreview";
import { useLogoUrl } from "../features/studio/useImageUrl";

const fieldsOf = (k: Kit): KitFields => ({
  name: k.name, tone: k.tone, cta_style: k.cta_style, glossary: k.glossary,
  banned_words: k.banned_words, hashtags: k.hashtags, palette: k.palette, fonts: k.fonts,
});

/** The workspace's brand kits: logos, colours, fonts and voice. Everyone can look; Managers change them. */
export function Brand() {
  const { user } = useAuth();
  const readOnly = user?.role !== "manager";
  const qc = useQueryClient();
  const kits = useQuery({ queryKey: KITS_KEY, queryFn: listKits });
  const [params, setParams] = useSearchParams();
  const kit = kits.data?.find((k) => String(k.id) === params.get("kit")) ?? kits.data?.[0];
  const dirty = useRef(false); // the open kit has unsaved changes
  const [adding, setAdding] = useState(false);

  const open = (id: string) => {
    if (dirty.current && !confirm("This kit has unsaved changes. Leave without saving?")) return;
    dirty.current = false;
    setParams({ kit: String(id) }, { replace: true });
  };

  return (
    <Layout>
      <PageHeader title="Brand kits" icon={Palette}>
        {!readOnly && (
          <Button variant="outline" onClick={() => setAdding(true)}>
            <Plus className="h-4 w-4" /> new kit
          </Button>
        )}
      </PageHeader>

      {readOnly && (
        <p role="status" className="glass mb-4 flex items-center gap-2 rounded-2xl border-2 border-tang/40 p-3 text-sm">
          <Eye className="h-4 w-4 text-tang-700" /> Only Managers change brand kits. You can look, and every draft you write follows them.
        </p>
      )}
      {kits.isLoading && <Skeleton className="h-96 w-full" />}
      {kits.error && <ErrorNote message={errMsg(kits.error)} />}

      {kit && (
        <div className="grid items-start gap-5 lg:grid-cols-[200px_1fr]">
          <nav aria-label="brand kits" className="flex gap-2 overflow-x-auto lg:flex-col">
            {kits.data!.map((k) => (
              <KitButton key={k.id} kit={k} on={k.id === kit.id} onClick={() => open(k.id)} />
            ))}
          </nav>
          <KitEditor
            key={kit.id}
            kit={kit}
            readOnly={readOnly}
            canDelete={kits.data!.length > 1}
            onDirty={(d) => {
              dirty.current = d;
            }}
            onDeleted={() => {
              dirty.current = false;
              setParams({}, { replace: true });
              qc.invalidateQueries({ queryKey: KITS_KEY });
            }}
          />
        </div>
      )}

      <NewKitDialog
        open={adding}
        onClose={() => setAdding(false)}
        onCreated={(k) => {
          qc.setQueryData<Kit[]>(KITS_KEY, (list) => [...(list ?? []), k]);
          setAdding(false);
          open(k.id);
        }}
      />
    </Layout>
  );
}

function KitButton({ kit, on, onClick }: { kit: Kit; on: boolean; onClick: () => void }) {
  const logo = useLogoUrl(kit.logos[0] ? logoUrl(kit.id, kit.logos[0].id) : null);
  return (
    <button
      type="button"
      onClick={onClick}
      aria-current={on}
      className={`flex min-w-[180px] items-center gap-3 rounded-2xl border-2 p-2.5 text-left transition ${on ? "border-fg bg-card shadow-pop-sm" : "border-transparent hover:bg-card/60"}`}
    >
      <span className="checker flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-xl">
        {logo ? <img src={logo} alt="" className="max-h-8 max-w-8 object-contain" /> : <span className="h-full w-full" style={{ background: kit.palette[0] ?? "#E9E7F2" }} />}
      </span>
      <span className="min-w-0">
        <span className="block truncate text-sm font-semibold">{kit.name}</span>
        <span className="mt-1 flex gap-0.5">
          {kit.palette.slice(0, 6).map((c, i) => (
            <span key={i} className="h-2.5 w-2.5 rounded-full border border-fg/20" style={{ background: c }} />
          ))}
        </span>
      </span>
    </button>
  );
}

/** One kit: text fields are kept as a draft until "save changes"; logos, fonts and corrections save at once. */
function KitEditor({ kit, readOnly, canDelete, onDirty, onDeleted }: {
  kit: Kit; readOnly: boolean; canDelete: boolean; onDirty: (d: boolean) => void; onDeleted: () => void;
}) {
  const qc = useQueryClient();
  const [draft, setDraft] = useState(() => fieldsOf(kit));
  const [fromLogo, setFromLogo] = useState<string[]>([]);
  const dirty = JSON.stringify(draft) !== JSON.stringify(fieldsOf(kit));
  useEffect(() => {
    onDirty(dirty);
  }, [dirty, onDirty]);

  const save = useMutation({
    mutationFn: () => updateKit(kit.id, draft),
    onSuccess: (k) => {
      qc.setQueryData<Kit[]>(KITS_KEY, (list) => list?.map((x) => (x.id === k.id ? k : x)));
      setDraft(fieldsOf(k));
      toast("Brand kit saved. The next drafts and images use it.");
    },
  });
  const remove = useMutation({
    mutationFn: () => deleteKit(kit.id),
    onSuccess: () => {
      toast(`${kit.name} deleted`);
      onDeleted();
    },
  });

  return (
    <div className="min-w-0 space-y-4">
      <div className="glass flex flex-wrap items-center gap-3 rounded-3xl p-3 pl-4">
        <input
          aria-label="kit name"
          value={draft.name}
          disabled={readOnly}
          maxLength={80}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
          className="min-w-0 flex-1 bg-transparent font-display text-2xl font-bold tracking-tight focus:outline-none disabled:opacity-100"
        />
        {!readOnly && (
          <>
            <Button
              variant="ghost"
              size="sm"
              disabled={!canDelete}
              loading={remove.isPending}
              title={canDelete ? undefined : "A workspace keeps at least one brand kit"}
              onClick={() => confirm(`Delete ${kit.name}? Campaigns that use it keep their posts and lose the link.`) && remove.mutate()}
            >
              <Trash2 className="h-4 w-4" /> delete kit
            </Button>
            <Button onClick={() => save.mutate()} loading={save.isPending} disabled={!dirty || !draft.name.trim()} aria-label="save brand kit">
              <Save className="h-4 w-4" /> save changes
            </Button>
          </>
        )}
      </div>
      {(save.error || remove.error) && <ErrorNote message={errMsg(save.error ?? remove.error)} />}

      <div className="grid items-start gap-4 xl:grid-cols-[1fr_300px]">
        <div className="min-w-0 space-y-4">
          <LogosCard kit={kit} readOnly={readOnly} onColours={setFromLogo} />
          <ColoursCard palette={draft.palette} readOnly={readOnly} onChange={(palette) => setDraft({ ...draft, palette })} suggested={fromLogo} onClearSuggested={() => setFromLogo([])} />
          <FontsCard kit={kit} fonts={draft.fonts} readOnly={readOnly} onChange={(fonts) => setDraft({ ...draft, fonts })} />
          <VoiceCard draft={draft} readOnly={readOnly} onChange={setDraft} />
          <CorrectionsCard kit={kit} readOnly={readOnly} />
        </div>
        <div className="xl:sticky xl:top-4">
          <KitPreview kit={kit} draft={draft} />
        </div>
      </div>
    </div>
  );
}

function NewKitDialog({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (k: Kit) => void }) {
  const [name, setName] = useState("");
  const create = useMutation({
    mutationFn: () => createKit(name.trim()),
    onSuccess: (k) => {
      setName("");
      onCreated(k);
    },
  });
  return (
    <Dialog open={open} onClose={onClose} title="New brand kit" icon={<Palette className="h-5 w-5 text-grape" />}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) create.mutate();
        }}
        className="space-y-3"
      >
        <p className="text-sm text-muted">For a second brand, a sub-brand or a partner. Add its logos, colours and fonts next.</p>
        <Input aria-label="new kit name" autoFocus value={name} maxLength={80} placeholder="e.g. Partner co-marketing" onChange={(e) => setName(e.target.value)} />
        {create.error && <ErrorNote message={errMsg(create.error)} />}
        <div className="flex justify-end">
          <Button type="submit" loading={create.isPending} disabled={!name.trim()}>
            create kit
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
