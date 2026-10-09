import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { createBrandKit, errMsg, updateBrandKit } from "../../lib/api";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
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
      return kit ? updateBrandKit(kit.id, payload) : createBrandKit(payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["brandkits"] });
      onDone();
    },
    onError: (e: unknown) => setError(errMsg(e)),
  });
  return (
    <div className="space-y-3">
      <label className="block">
        <span className="eyebrow">Name</span>
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Acme — product voice" className="mt-1" />
      </label>
      <label className="block">
        <span className="eyebrow">Tone</span>
        <Textarea rows={2} value={tone} onChange={(e) => setTone(e.target.value)} placeholder="Upbeat, clear, zero corporate fluff…" className="mt-1" />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <span className="eyebrow">Banned words</span>
          <Input value={banned} onChange={(e) => setBanned(e.target.value)} placeholder="synergy, leverage" className="mt-1" />
        </label>
        <label className="block">
          <span className="eyebrow">Hashtags</span>
          <Input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="#buildinpublic" className="mt-1" />
        </label>
      </div>
      <label className="block">
        <span className="eyebrow">CTA style</span>
        <Input value={cta} onChange={(e) => setCta(e.target.value)} placeholder="One punchy imperative" className="mt-1" />
      </label>
      <ErrorNote message={error} />
      <Button className="w-full" disabled={!name.trim()} loading={m.isPending} onClick={() => m.mutate()}>
        <Save className="h-4 w-4" /> {kit ? "Save changes" : "Create kit"}
      </Button>
    </div>
  );
}
