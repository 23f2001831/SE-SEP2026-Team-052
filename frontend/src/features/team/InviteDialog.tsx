import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, UserPlus } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { roleLabel } from "../../lib/roles";
import { createInvite } from "./api";

export function InviteDialog({ open, onClose, roles }: { open: boolean; onClose: () => void; roles: string[] }) {
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState(roles[0] || "");
  const [link, setLink] = useState("");
  const [copied, setCopied] = useState(false);
  const m = useMutation({
    mutationFn: createInvite,
    onSuccess: (invite) => {
      qc.invalidateQueries({ queryKey: ["team"] });
      // The token is shown once, here: the Manager copies the link and sends it to the person.
      setLink(`${window.location.origin}/join?token=${encodeURIComponent(invite.token ?? "")}`);
    },
  });
  const close = () => {
    setEmail("");
    setLink("");
    setCopied(false);
    m.reset();
    onClose();
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
    } catch {
      setCopied(false); // the link stays selectable to copy by hand
    }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    m.mutate({ email, role: role || roles[0] });
  };
  return (
    <Dialog open={open} onClose={close} title="Invite a teammate" icon={<UserPlus className="h-5 w-5" />}>
      {link ? (
        <div className="space-y-3">
          <p className="text-sm">
            Invite created for <span className="font-semibold">{email}</span>. Send them this link; it works once and expires in 7 days.
          </p>
          <div className="flex gap-2">
            <Input readOnly value={link} onFocus={(e) => e.target.select()} aria-label="Invite link" />
            <Button type="button" variant="lime" onClick={copy} className="shrink-0">
              {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />} {copied ? "copied" : "copy"}
            </Button>
          </div>
          <div className="flex justify-end">
            <Button type="button" variant="outline" onClick={close}>
              done
            </Button>
          </div>
        </div>
      ) : (
      <form onSubmit={submit} className="space-y-4">
        <label className="block text-sm font-semibold">
          email
          <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" className="mt-1" />
        </label>
        <fieldset>
          <legend className="text-sm font-semibold">role</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {roles.map((r) => (
              <label
                key={r}
                className={`cursor-pointer rounded-full border-2 px-3 py-1.5 text-sm font-semibold transition-colors ${
                  (role || roles[0]) === r ? "border-fg bg-lime text-ink" : "border-line hover:border-grape"
                }`}
              >
                <input type="radio" name="role" value={r} checked={(role || roles[0]) === r} onChange={() => setRole(r)} className="sr-only" />
                {roleLabel(r)}
              </label>
            ))}
          </div>
        </fieldset>
        {m.error && <ErrorNote message={errMsg(m.error)} />}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="ghost" onClick={close}>cancel</Button>
          <Button type="submit" variant="lime" loading={m.isPending}>create invite link</Button>
        </div>
      </form>
      )}
    </Dialog>
  );
}
