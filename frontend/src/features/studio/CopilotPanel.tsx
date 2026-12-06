import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Bot, Pin, PinOff, SendHorizontal } from "lucide-react";
import { Input } from "../../components/ui/input";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { addPin, campaignKey, chat, removePin, type CampaignDetail } from "./api";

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
  const failed = [send, pinIt, unpin].find((m) => m.error)?.error;

  useEffect(() => {
    // Scroll the chat box only, never the page.
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [campaign.chat.length]);

  return (
    <aside className="glass flex min-w-0 flex-col self-start rounded-3xl p-5 lg:sticky lg:top-24" aria-label="Campaign copilot">
      <h2 className="flex items-center gap-2 font-display text-lg font-bold">
        <Bot className="h-5 w-5" /> Copilot
      </h2>

      <div className="mt-3">
        <p className="eyebrow mb-1.5">Pinned context</p>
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

      <div ref={box} className="scroll-slim mt-4 max-h-80 min-h-[8rem] space-y-2 overflow-y-auto pr-1">
        {campaign.chat.length === 0 && <p className="text-xs text-muted">Ask about the audience, the CTA or hashtags.</p>}
        {campaign.chat.map((m) => (
          <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`group max-w-[85%] rounded-2xl px-3 py-2 text-sm ${
                m.role === "user" ? "bg-fg text-card" : "glass-strong"
              }`}
            >
              {m.content}
              {m.role === "user" && campaign.can_edit && !campaign.pinned.includes(m.content) && (
                <button
                  type="button"
                  onClick={() => pinIt.mutate(m.content)}
                  className="ml-2 inline-flex items-center gap-0.5 text-[11px] font-semibold opacity-70 hover:opacity-100"
                >
                  <Pin className="h-3 w-3" /> pin
                </button>
              )}
            </div>
          </div>
        ))}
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
