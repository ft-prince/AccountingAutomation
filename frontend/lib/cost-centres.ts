"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Paginated } from "@/lib/query";
import type { components } from "@/lib/types.gen";

// §17: projects, departments, sites or client jobs that invoices are tagged to.
export type CostCentre = components["schemas"]["CostCentre"];
export type CostCentreKind = NonNullable<CostCentre["kind"]>;

export const COST_CENTRE_KINDS: readonly { value: CostCentreKind; label: string }[] = [
  { value: "project", label: "Project" },
  { value: "department", label: "Department" },
  { value: "site", label: "Site" },
  { value: "client_job", label: "Client job" },
];

export const COST_CENTRES_KEY = "cost-centres";

export function useCostCentres() {
  return useQuery({
    queryKey: [COST_CENTRES_KEY],
    queryFn: async () => (await api<Paginated<CostCentre>>("/api/cost-centres/?page_size=200")).results,
    staleTime: 5 * 60_000,
  });
}

export function useSaveCostCentre() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: { id?: string; body: Partial<Pick<CostCentre, "name" | "code" | "kind" | "is_active">> }) =>
      input.id
        ? api<CostCentre>(`/api/cost-centres/${input.id}/`, { method: "PATCH", body: JSON.stringify(input.body) })
        : api<CostCentre>("/api/cost-centres/", { method: "POST", body: JSON.stringify(input.body) }),
    onSuccess: () => client.invalidateQueries({ queryKey: [COST_CENTRES_KEY] }),
  });
}
