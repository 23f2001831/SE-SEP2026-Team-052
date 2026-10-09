import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createBrandKit, updateBrandKit } from "../../lib/api";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Textarea } from "../../components/ui/textarea";

export function BrandKitForm({ kit, onDone }: { kit?: { id: string; name: string; tone?: string | null; banned_words: string[]; hashtags: string[]; cta_style?: string | null }; onDone: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState(kit?.name || "");
  const [tone, setTone] = useState(kit?.tone || "");
  const [banned, setBanned] = useState((kit?.banned_words || []).join(", "));
  const [tags, setTags] = useState((kit?.hashtags || []).join(", "));
  const [cta, setCta] = useState(kit?.cta_style || "");
  const [error, setError] = useState("");
  const m = useMutation({
    mutationFn: async () => {
      const payload = {
        name,
        tone: tone || undefined,
        banned_words: banned.split(",").map((s) => s.trim()).filter(Boolean),
        hashtags: tags.split(",").map((s) => s.trim()).filter(Boolean),
        cta_style: cta || undefined,
      };
      if (kit) return updateBrandKit(kit.id, payload);
      return createBrandKit(payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["brandkits"] });
      onDone();
    },
    onError: (e: unknown) => setError(e instanceof Error ? e.message : "Save failed"),
  });
  return (
    <div className="space-y-3">
      <div>
        <label className="text-xs font-semibold uppercase tracking-wide text-muted">Name</label>
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Acme — Product voice" />
      </div>
      <div>
        <label className="text-xs font-semibold uppercase tracking-wide text-muted">Tone</label>
        <Textarea rows={2} value={tone} onChange={(e) => setTone(e.target.value)} placeholder="Dry, precise, no hype…" />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="text-xs font-semibold uppercase tracking-wide text-muted">Banned words (comma-sep)</label>
          <Input value={banned} onChange={(e) => setBanned(e.target.value)} placeholder="synergy, leverage" />
        </div>
        <div>
          <label className="text-xs font-semibold uppercase tracking-wide text-muted">Hashtags (comma-sep)</label>
          <Input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="#buildinpublic" />
        </div>
      </div>
      <div>
        <label className="text-xs font-semibold uppercase tracking-wide text-muted">CTA style</label>
        <Input value={cta} onChange={(e) => setCta(e.target.value)} placeholder="Short imperative, one link" />
      </div>
      {error && <p className="text-sm text-red-700">{error}</p>}
      <Button disabled={!name.trim() || m.isPending} onClick={() => m.mutate()}>
        {m.isPending ? "Saving…" : kit ? "Save changes" : "Create kit"}
      </Button>
    </div>
  );
}
