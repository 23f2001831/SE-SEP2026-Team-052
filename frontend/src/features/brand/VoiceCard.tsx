import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ListChecks, MessageSquareQuote, Trash2 } from "lucide-react";
import { Input } from "../../components/ui/input";
import { Textarea } from "../../components/ui/textarea";
import { Button } from "../../components/ui/button";
import { errMsg } from "../../lib/api";
import { Chips } from "../admin/Chips";
import { addCorrection, deleteCorrection, KITS_KEY, type Kit, type KitFields } from "./api";
import { Section } from "./Section";

/** How the brand writes: every draft for a campaign on this kit follows these. */
export function VoiceCard({ draft, readOnly, onChange }: { draft: KitFields; readOnly: boolean; onChange: (d: KitFields) => void }) {
  return (
    <Section icon={MessageSquareQuote} title="Voice" hint="The AI writes every draft with these, and the brand check flags banned words.">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="kit-tone" className="mb-1.5 block text-sm font-semibold">
            tone of voice
          </label>
          <Textarea id="kit-tone" rows={2} maxLength={500} value={draft.tone} disabled={readOnly} placeholder="e.g. playful, confident, no corporate speak" onChange={(e) => onChange({ ...draft, tone: e.target.value })} />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="kit-cta" className="mb-1.5 block text-sm font-semibold">
            call-to-action style
          </label>
          <Input id="kit-cta" maxLength={120} value={draft.cta_style} disabled={readOnly} placeholder="e.g. one punchy imperative" onChange={(e) => onChange({ ...draft, cta_style: e.target.value })} />
        </div>
        <Chips label="hashtags" values={draft.hashtags} readOnly={readOnly} placeholder="#addone + enter" onChange={(hashtags) => onChange({ ...draft, hashtags })} />
        <Chips label="banned words" tone="bubble" values={draft.banned_words} readOnly={readOnly} placeholder="word + enter" onChange={(banned_words) => onChange({ ...draft, banned_words })} />
        <div className="sm:col-span-2">
          <Chips label="glossary" values={draft.glossary} readOnly={readOnly} placeholder='"drop: a product release" + enter' onChange={(glossary) => onChange({ ...draft, glossary })} />
        </div>
      </div>
    </Section>
  );
}

/** Rules saved from reviews ("never say cheap"), added to every later draft for this brand. Saved at once. */
export function CorrectionsCard({ kit, readOnly }: { kit: Kit; readOnly: boolean }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const saved = (k: Kit) => qc.setQueryData<Kit[]>(KITS_KEY, (list) => list?.map((x) => (x.id === k.id ? k : x)));
  const add = useMutation({
    mutationFn: () => addCorrection(kit.id, text),
    onSuccess: (k) => {
      saved(k);
      setText("");
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => deleteCorrection(kit.id, id), onSuccess: saved });

  return (
    <Section icon={ListChecks} title="Saved corrections" hint="Rules every later draft for this brand follows, e.g. “say ‘drop’, never ‘sale’”.">
      <ul className="space-y-1.5">
        {kit.corrections.map((c) => (
          <li key={c.id} className="glass-strong flex items-start gap-2 rounded-xl px-3 py-2 text-sm">
            <span className="flex-1">{c.text}</span>
            <span className="shrink-0 text-[11px] text-muted">{c.created_by.split("@")[0]}</span>
            {!readOnly && (
              <button type="button" disabled={remove.isPending} onClick={() => remove.mutate(c.id)} aria-label={`remove the correction: ${c.text}`} className="rounded-full p-1 text-muted hover:text-bubble-700">
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            )}
          </li>
        ))}
        {!kit.corrections.length && <li className="text-sm text-muted">None yet.</li>}
      </ul>
      {!readOnly && (
        <form
          className="mt-2 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim().length >= 3) add.mutate();
          }}
        >
          <Input aria-label="new correction" value={text} maxLength={300} placeholder="add a rule…" onChange={(e) => setText(e.target.value)} />
          <Button size="sm" type="submit" loading={add.isPending} disabled={text.trim().length < 3}>
            save
          </Button>
        </form>
      )}
      {(add.error || remove.error) && <p className="mt-2 text-xs font-medium text-bubble-700">{errMsg(add.error ?? remove.error)}</p>}
    </Section>
  );
}
