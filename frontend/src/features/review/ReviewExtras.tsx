import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { SendHorizontal } from "lucide-react";
import { Input } from "../../components/ui/input";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { commentOnPost, type ReviewPost } from "./api";
import { toast } from "../../components/Toaster";

/** Add a comment on the post's current version; it shows up in the version tree. */
export function CommentBox({ post }: { post: ReviewPost }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const add = useMutation({
    mutationFn: () => commentOnPost(post.id, text.trim()),
    onSuccess: () => {
      setText("");
      qc.invalidateQueries({ queryKey: ["review"] });
      toast("Comment added");
    },
  });
  return (
    <div>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim().length >= 2) add.mutate();
        }}
      >
        <Input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={`Comment on v${post.current_version ?? ""}`}
          aria-label={`Comment on ${post.campaign_title} ${post.channel} post`}
          className="!py-1.5"
        />
        <Button type="submit" size="sm" variant="outline" loading={add.isPending} aria-label="Post comment" className="shrink-0">
          <SendHorizontal className="h-3.5 w-3.5" />
        </Button>
      </form>
      <ErrorNote message={add.error ? errMsg(add.error) : undefined} />
    </div>
  );
}
