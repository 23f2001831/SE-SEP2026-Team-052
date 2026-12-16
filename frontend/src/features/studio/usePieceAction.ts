import { useMutation, useQueryClient } from "@tanstack/react-query";
import { campaignKey, type CampaignDetail, type PieceDetail } from "./api";
import { toast } from "../../components/Toaster";

/** Runs a piece mutation and swaps the updated piece into the cached campaign; `done` is confirmed in a toast. */
export function usePieceAction<A>(campaignId: string, fn: (arg: A) => Promise<PieceDetail>, done?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (piece) => {
      qc.setQueryData<CampaignDetail>(campaignKey(campaignId), (c) =>
        c ? { ...c, pieces: c.pieces.map((p) => (p.id === piece.id ? piece : p)) } : c
      );
      qc.invalidateQueries({ queryKey: ["content"] });
      qc.invalidateQueries({ queryKey: ["review"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
      if (done) toast(done);
    },
  });
}
