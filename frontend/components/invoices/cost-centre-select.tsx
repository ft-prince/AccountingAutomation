"use client";

import { NativeSelect } from "@/components/primitives/native-select";
import { toast } from "@/hooks/use-toast";
import { useCostCentres } from "@/lib/cost-centres";
import { useSetCostCentre } from "@/lib/invoice-queries";
import { toastApiError } from "@/lib/toast";

interface CostCentreSelectProps {
  invoiceId: string;
  value: string | null | undefined;
  name: string | null | undefined;
  canEdit: boolean;
}

/** §17: one cost centre per invoice; saved on change. Read-only roles see the name. */
export function CostCentreSelect({ invoiceId, value, name, canEdit }: CostCentreSelectProps) {
  const centres = useCostCentres();
  const setCentre = useSetCostCentre(invoiceId);
  if (!canEdit) return <>{name ?? "—"}</>;
  // Keep an archived centre selectable for the invoice that already carries it.
  const options = (centres.data ?? []).filter((centre) => centre.is_active !== false || centre.id === value);
  return (
    <NativeSelect
      aria-label="Cost centre"
      className="h-8 max-w-48 text-sm"
      value={value ?? ""}
      disabled={setCentre.isPending || centres.isPending}
      onChange={(event) =>
        setCentre.mutate(event.target.value || null, {
          onSuccess: () => toast({ title: event.target.value ? "Cost centre set" : "Cost centre cleared" }),
          onError: (error) => toastApiError(error, "Could not set cost centre"),
        })
      }
    >
      <option value="">Untagged</option>
      {options.map((centre) => (
        <option key={centre.id} value={centre.id}>
          {centre.name}
        </option>
      ))}
    </NativeSelect>
  );
}
