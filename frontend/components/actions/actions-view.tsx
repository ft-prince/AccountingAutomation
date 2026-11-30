"use client";

import { ListChecks, Plus } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@/components/primitives/empty-state";
import { Field } from "@/components/primitives/field";
import { NativeSelect } from "@/components/primitives/native-select";
import { PageHeader } from "@/components/primitives/page-header";
import { QueryState } from "@/components/primitives/query-state";
import { Tabs } from "@/components/primitives/tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { toast } from "@/hooks/use-toast";
import { useUser } from "@/lib/auth";
import { ICON_STROKE } from "@/lib/constants";
import { humanize } from "@/lib/format";
import { type ActionItemInput, useActionItems, useCreateActionItem } from "@/lib/practice";
import { canManageActions } from "@/lib/roles";
import { toastApiError } from "@/lib/toast";
import type { ActionItemKind, ActionItemStatus } from "@/lib/types";
import { ActionItemCard } from "./action-item-card";

type StatusFilter = ActionItemStatus | "all";

const STATUS_TABS: readonly { value: StatusFilter; label: string }[] = [
  { value: "open", label: "Open" },
  { value: "done", label: "Done" },
  { value: "all", label: "All" },
];
const KINDS: readonly ActionItemKind[] = ["task", "suggestion", "document_request"];
const EMPTY: ActionItemInput = { title: "", body: "", kind: "task", due_date: null };
const TEXTAREA_CLASS = "min-h-[4rem] w-full rounded-card border border-input bg-surface p-3 text-sm focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring";

function CreateActionForm({ onDone }: { onDone: () => void }) {
  const create = useCreateActionItem();
  const [form, setForm] = useState(EMPTY);
  const submit = () =>
    create.mutate(
      { ...form, title: form.title.trim() },
      {
        onSuccess: () => {
          toast({ title: "Action item created" });
          setForm(EMPTY);
          onDone();
        },
        onError: (error) => toastApiError(error, "Could not create action item"),
      },
    );
  return (
    <form
      className="grid gap-3 rounded-card border border-border bg-surface p-4 sm:grid-cols-[1fr_auto_auto]"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <Field id="action-title" label="Title" required>
        <Input id="action-title" value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} />
      </Field>
      <Field id="action-kind" label="Kind">
        <NativeSelect id="action-kind" value={form.kind} onChange={(event) => setForm({ ...form, kind: event.target.value as ActionItemKind })}>
          {KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {humanize(kind)}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <Field id="action-due" label="Due date">
        <Input id="action-due" type="date" value={form.due_date ?? ""} onChange={(event) => setForm({ ...form, due_date: event.target.value || null })} />
      </Field>
      <Field id="action-body" label="Details" className="sm:col-span-3">
        <textarea id="action-body" className={TEXTAREA_CLASS} value={form.body ?? ""} onChange={(event) => setForm({ ...form, body: event.target.value })} />
      </Field>
      <div className="flex gap-2 sm:col-span-3">
        <Button type="submit" disabled={form.title.trim() === "" || create.isPending}>
          {create.isPending ? "Creating…" : "Create"}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

/** §16.2 — the CA's suggestions, tasks and document requests for the current org. */
export function ActionsView() {
  const { data: me } = useUser();
  const [status, setStatus] = useState<StatusFilter>("open");
  const [isCreating, setIsCreating] = useState(false);
  const items = useActionItems(status === "all" ? undefined : status);
  const canManage = canManageActions(me?.role);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Action"
        emphasis="items"
        description={me?.org ? `Suggestions, tasks and document requests for ${me.org.name}` : undefined}
        actions={
          <>
            <Tabs items={STATUS_TABS} value={status} onChange={setStatus} ariaLabel="Status" />
            {canManage && !isCreating && (
              <Button onClick={() => setIsCreating(true)}>
                <Plus size={16} strokeWidth={ICON_STROKE} aria-hidden /> New action
              </Button>
            )}
          </>
        }
      />
      {isCreating && <CreateActionForm onDone={() => setIsCreating(false)} />}
      <QueryState isPending={items.isPending} error={items.error} onRetry={() => void items.refetch()}>
        {items.data?.length === 0 ? (
          <EmptyState icon={ListChecks} title={status === "open" ? "Nothing to do" : "No action items"} description="Your accountant's suggestions and requests appear here." />
        ) : (
          <div className="space-y-3">
            {items.data?.map((item) => (
              <ActionItemCard key={item.id} item={item} role={me?.role} />
            ))}
          </div>
        )}
      </QueryState>
    </div>
  );
}
