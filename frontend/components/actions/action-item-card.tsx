"use client";

import { Check, MessageSquare } from "lucide-react";
import { useState } from "react";
import { QueryState } from "@/components/primitives/query-state";
import { StatusBadge } from "@/components/primitives/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "@/hooks/use-toast";
import { ICON_STROKE } from "@/lib/constants";
import { formatDate, humanize, timeAgo } from "@/lib/format";
import { useActionComments, useAddComment, useCompleteActionItem } from "@/lib/practice";
import { canCommentOnActions, canCompleteActions } from "@/lib/roles";
import { toastApiError } from "@/lib/toast";
import type { ActionItem } from "@/lib/types";

function CommentThread({ itemId, canComment }: { itemId: string; canComment: boolean }) {
  const comments = useActionComments(itemId, true);
  const add = useAddComment(itemId);
  const [body, setBody] = useState("");
  const submit = () => add.mutate(body.trim(), { onSuccess: () => setBody(""), onError: (error) => toastApiError(error, "Could not post comment") });

  return (
    <div className="space-y-3 border-t border-border pt-3">
      <QueryState isPending={comments.isPending} error={comments.error} onRetry={() => void comments.refetch()} skeletonClassName="h-12 w-full">
        {comments.data?.length === 0 ? (
          <p className="text-sm text-muted">No comments yet.</p>
        ) : (
          <ul className="space-y-2">
            {comments.data?.map((comment) => (
              <li key={comment.id} className="text-sm">
                <span className="font-medium">{comment.author_email ?? "Removed user"}</span> <span className="text-xs text-muted">{timeAgo(comment.created_at)}</span>
                <p className="whitespace-pre-wrap">{comment.body}</p>
              </li>
            ))}
          </ul>
        )}
      </QueryState>
      {canComment && (
        <form
          className="flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <Input aria-label="Comment" placeholder="Write a comment" value={body} onChange={(event) => setBody(event.target.value)} />
          <Button type="submit" variant="outline" disabled={body.trim() === "" || add.isPending}>
            Post
          </Button>
        </form>
      )}
    </div>
  );
}

/** One §16.2 action item: complete (client/owner) and the comment thread. */
export function ActionItemCard({ item, role }: { item: ActionItem; role: string | null | undefined }) {
  const complete = useCompleteActionItem();
  const [isThreadOpen, setIsThreadOpen] = useState(false);
  const isOpen = item.status === "open";

  const markDone = () =>
    complete.mutate(item.id, { onSuccess: () => toast({ title: "Marked done" }), onError: (error) => toastApiError(error, "Could not complete") });

  return (
    <article className="space-y-3 rounded-card border border-border bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <h3 className="font-semibold">{item.title}</h3>
          <p className="text-xs text-muted">
            {humanize(item.kind)}
            {item.due_date && (
              <>
                {" · "}
                <span className={item.is_overdue ? "text-danger" : undefined}>
                  due {formatDate(item.due_date)}
                  {item.is_overdue && " (overdue)"}
                </span>
              </>
            )}
            {item.created_by_email && ` · from ${item.created_by_email}`}
            {item.completed_at && ` · done ${formatDate(item.completed_at)}${item.completed_by_email ? ` by ${item.completed_by_email}` : ""}`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={item.status} />
          <Button variant="ghost" size="sm" onClick={() => setIsThreadOpen((current) => !current)} aria-expanded={isThreadOpen}>
            <MessageSquare size={14} strokeWidth={ICON_STROKE} aria-hidden /> Comments
          </Button>
          {isOpen && canCompleteActions(role) && (
            <Button size="sm" onClick={markDone} disabled={complete.isPending}>
              <Check size={14} strokeWidth={ICON_STROKE} aria-hidden /> Mark done
            </Button>
          )}
        </div>
      </div>
      {item.body && <p className="whitespace-pre-wrap text-sm">{item.body}</p>}
      {isThreadOpen && <CommentThread itemId={item.id} canComment={canCommentOnActions(role)} />}
    </article>
  );
}
