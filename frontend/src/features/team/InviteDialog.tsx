import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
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
  const m = useMutation({
    mutationFn: createInvite,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["team"] });
      setEmail("");
      onClose();
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    m.mutate({ email, role: role || roles[0] });
  };
  return (
    <Dialog open={open} onClose={onClose} title="invite a teammate" icon={<UserPlus className="h-5 w-5" />}>
      <form onSubmit={submit} className="space-y-4">
        <label className="block text-sm font-semibold">
          email
          <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="bestie@studio.dev" className="mt-1" />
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
          <Button type="button" variant="ghost" onClick={onClose}>nvm</Button>
          <Button type="submit" variant="lime" loading={m.isPending}>send invite</Button>
        </div>
      </form>
    </Dialog>
  );
}
