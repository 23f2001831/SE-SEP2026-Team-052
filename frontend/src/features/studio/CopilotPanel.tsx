import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Bot, ClipboardPlus, Pin, PinOff, SendHorizontal } from "lucide-react";
import { Input } from "../../components/ui/input";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { addPin, campaignKey, chat, removePin, updateCampaign, type BriefField, type CampaignDetail } from "./api";
import { ChatText } from "./ChatText";

/** How each brief field is named on screen, matching the brief form. */
const FIELD_LABEL: Record<BriefField, string> = {
  brief: "the goal",
  objectives: "the objective",
  audience: "the audience",
  offer: "the offer",
  cta: "the call to action",
};

/** Campaign copilot: chat about the brief, and pin lines every future draft must follow. */
export function CopilotPanel({ campaign }: { campaign: CampaignDetail }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const box = useRef<HTMLDivElement>(null);
  // After a change, reload the campaign so the chat and the pinned list come from the server.
  const reload = () => qc.invalidateQueries({ queryKey: campaignKey(campaign.id) });
  const send = useMutation({ mutationFn: (m: string) => chat(campaign.id, m), onSuccess: reload });
  const pinIt = useMutation({ mutationFn: (line: string) => addPin(campaign.id, line), onSuccess: reload });
  const unpin = useMutation({ mutationFn: (position: number) => removePin(campaign.id, position), onSuccess: reload });
  // Adding a copilot suggestion saves that field through the normal campaign edit.
  const fill = useMutation({
    mutationFn: (changes: Partial<Record<BriefField, string>>) => updateCampaign(campaign.id, changes),
    onSuccess: (c) => {
      qc.setQueryData(campaignKey(campaign.id), c);
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
  const failed = [send, pinIt, unpin, fill].find((m) => m.error)?.error;

  useEffect(() => {
    // Scroll the chat box only, never the page.
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [campaign.chat.length]);

  return (
    <aside className="glass flex min-w-0 flex-col self-start rounded-3xl p-4 lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)]" aria-label="Campaign copilot">
      <h2 className="flex items-center gap-2 font-display text-lg font-bold">
        <Bot className="h-5 w-5" /> Copilot
      </h2>

      <div className="scroll-slim mt-3 max-h-40 shrink-0 overflow-y-auto">
        <p className="eyebrow mb-1.5">Pinned for every draft</p>
        {campaign.pinned.length === 0 && <p className="text-xs text-muted">Nothing pinned. Pinned lines are added to every generation.</p>}
        <ul className="space-y-1.5">
          <AnimatePresence initial={false}>
            {campaign.pinned.map((p, position) => (
              <motion.li
                key={p}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 8 }}
                className="flex items-start justify-between gap-2 rounded-2xl border-2 border-fg bg-lime px-3 py-1.5 text-xs font-medium text-ink"
              >
                <span>{p}</span>
                {campaign.can_edit && (
                  <button type="button" aria-label={`Unpin ${p}`} onClick={() => unpin.mutate(position)} className="mt-0.5 shrink-0">
                    <PinOff className="h-3.5 w-3.5" />
                  </button>
                )}
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>
      </div>

      <div ref={box} className="scroll-slim mt-4 max-h-96 min-h-[8rem] space-y-2 overflow-y-auto pr-1 lg:max-h-none lg:flex-1">
        {campaign.chat.length === 0 && <p className="text-xs text-muted">Tell me about the campaign and I'll help finish the brief. Once it's complete, ask me to write a post (e.g. "write a LinkedIn post") or press generate drafts.</p>}
        {campaign.chat.map((m) => {
          // Suggestions the brief doesn't already match; once one is added, its button goes away.
          const open = (m.suggestions ?? []).filter((s) => (campaign[s.field] ?? "").trim() !== s.value.trim());
          return (
            <div key={m.id} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
              <div className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${m.role === "user" ? "bg-fg text-card" : "glass-strong"}`}>
                {m.role === "user" ? <p className="whitespace-pre-wrap break-words">{m.content}</p> : <ChatText text={m.content} />}
              </div>

              {m.role === "user" && campaign.can_edit && !campaign.pinned.includes(m.content) && (
                <button
                  type="button"
                  onClick={() => pinIt.mutate(m.content)}
                  className="mt-0.5 inline-flex items-center gap-0.5 px-1 text-[11px] font-semibold text-muted hover:text-fg"
                >
                  <Pin className="h-3 w-3" /> pin to every draft
                </button>
              )}

              {campaign.can_edit && open.length > 0 && (
                <div className="mt-1.5 w-full max-w-[85%] space-y-1.5">
                  {open.map((s) => {
                    const replaces = !!(campaign[s.field] ?? "").trim();
                    return (
                      <button
                        key={s.field}
                        type="button"
                        disabled={fill.isPending}
                        onClick={() => fill.mutate({ [s.field]: s.value })}
                        className="flex w-full items-start gap-2 rounded-2xl border-2 border-dashed border-grape/50 px-3 py-2 text-left text-xs hover:border-grape hover:bg-grape/5 disabled:opacity-50"
                      >
                        <ClipboardPlus className="mt-0.5 h-3.5 w-3.5 shrink-0 text-grape" />
                        <span>
                          <span className="font-semibold">
                            {replaces ? "Replace" : "Add"} {FIELD_LABEL[s.field]} in the brief:
                          </span>{" "}
                          {s.value}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <form
        className="mt-3 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim()) send.mutate(text.trim(), { onSuccess: () => setText("") });
        }}
      >
        <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="e.g. keep it under 100 words" aria-label="Message the copilot" />
        <Button type="submit" size="sm" loading={send.isPending} aria-label="Send" className="shrink-0">
          <SendHorizontal className="h-4 w-4" />
        </Button>
      </form>
      <div className="mt-2">
        <ErrorNote message={failed ? errMsg(failed) : undefined} />
      </div>
    </aside>
  );
}
