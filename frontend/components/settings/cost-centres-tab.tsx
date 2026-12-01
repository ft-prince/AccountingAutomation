"use client";

import { Plus, Target } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@/components/primitives/empty-state";
import { Field } from "@/components/primitives/field";
import { NativeSelect } from "@/components/primitives/native-select";
import { QueryState } from "@/components/primitives/query-state";
import { StatusBadge } from "@/components/primitives/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { toast } from "@/hooks/use-toast";
import { ICON_STROKE } from "@/lib/constants";
import { COST_CENTRE_KINDS, type CostCentre, type CostCentreKind, useCostCentres, useSaveCostCentre } from "@/lib/cost-centres";
import { toastApiError } from "@/lib/toast";

const kindLabel = (kind: CostCentre["kind"]) => COST_CENTRE_KINDS.find((option) => option.value === kind)?.label ?? "—";

function AddCostCentre() {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<CostCentreKind>("project");
  const save = useSaveCostCentre();
  const submit = () =>
    save.mutate(
      { body: { name: name.trim(), kind } },
      {
        onSuccess: () => {
          toast({ title: "Cost centre added" });
          setName("");
        },
        onError: (error) => toastApiError(error, "Could not add cost centre"),
      },
    );

  return (
    <form
      className="flex flex-wrap items-end gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <Field id="cc-name" label="Name" className="min-w-64 flex-1">
        <Input id="cc-name" placeholder="e.g. Tata Steel retrofit, Pune plant, Sales team" value={name} onChange={(event) => setName(event.target.value)} />
      </Field>
      <Field id="cc-kind" label="Type">
        <NativeSelect id="cc-kind" value={kind} onChange={(event) => setKind(event.target.value as CostCentreKind)}>
          {COST_CENTRE_KINDS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <Button type="submit" disabled={name.trim() === "" || save.isPending}>
        <Plus size={16} strokeWidth={ICON_STROKE} aria-hidden /> Add
      </Button>
    </form>
  );
}

function ArchiveToggle({ centre }: { centre: CostCentre }) {
  const save = useSaveCostCentre();
  const isActive = centre.is_active !== false;
  return (
    <Button
      variant="ghost"
      size="sm"
      disabled={save.isPending}
      onClick={() =>
        save.mutate({ id: centre.id, body: { is_active: !isActive } }, { onError: (error) => toastApiError(error, "Could not update cost centre") })
      }
    >
      {isActive ? "Archive" : "Restore"}
    </Button>
  );
}

/** §17 cost centres. Archive, never delete: tagged invoices keep their centre. */
export function CostCentresTab({ canEdit }: { canEdit: boolean }) {
  const centres = useCostCentres();
  return (
    <div className="space-y-5">
      <p className="max-w-2xl text-sm text-muted">
        Tag invoices to a project, department, site or client job, then see revenue, cost and margin for each one under Reports → Cost centres.
      </p>
      {canEdit && <AddCostCentre />}
      <QueryState isPending={centres.isPending} error={centres.error} onRetry={() => void centres.refetch()}>
        {centres.data && centres.data.length === 0 ? (
          <EmptyState icon={Target} title="No cost centres yet" description="Add your first project or site above." />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Status</TableHead>
                {canEdit && <TableHead className="w-28" />}
              </TableRow>
            </TableHeader>
            <TableBody>
              {centres.data?.map((centre) => (
                <TableRow key={centre.id}>
                  <TableCell className="font-medium">{centre.name}</TableCell>
                  <TableCell>{kindLabel(centre.kind)}</TableCell>
                  <TableCell>
                    <StatusBadge status={centre.is_active === false ? "archived" : "active"} tone={centre.is_active === false ? "muted" : "success"} label={centre.is_active === false ? "Archived" : "Active"} />
                  </TableCell>
                  {canEdit && (
                    <TableCell className="text-right">
                      <ArchiveToggle centre={centre} />
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </QueryState>
    </div>
  );
}
