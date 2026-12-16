import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Trash2 } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Dialog } from "../../components/ui/dialog";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { deleteCampaign, type CampaignDetail } from "./api";
import { toast } from "../../components/Toaster";

/**
 * Ask before deleting a campaign and its posts. The API refuses (409) once a post is
 * scheduled or published, and that reason is shown here.
 */
export function DeleteCampaignDialog({ campaign, open, onClose }: { campaign: CampaignDetail; open: boolean; onClose: () => void }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const remove = useMutation({
    mutationFn: () => deleteCampaign(campaign.id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["campaigns"] });
      qc.invalidateQueries({ queryKey: ["content"] });
      toast("Campaign deleted");
      nav("/dashboard");
    },
  });

  return (
    <Dialog open={open} onClose={onClose} title="Delete campaign?" icon={<Trash2 className="h-5 w-5" />}>
      <p className="text-sm">
        <strong>{campaign.title}</strong> and its {campaign.pieces.length} post{campaign.pieces.length === 1 ? "" : "s"} will
        be deleted. The audit log keeps a record that it existed.
      </p>
      <ErrorNote message={remove.error ? errMsg(remove.error) : undefined} />
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="outline" onClick={onClose}>
          keep it
        </Button>
        <Button variant="danger" loading={remove.isPending} onClick={() => remove.mutate()}>
          delete
        </Button>
      </div>
    </Dialog>
  );
}
