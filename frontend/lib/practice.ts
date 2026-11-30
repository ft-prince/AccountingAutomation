"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { ME_QUERY_KEY } from "@/lib/auth";
import { buildQuery, type Paginated } from "@/lib/query";
import type { ActionItem, ActionItemComment, ActionItemStatus, ClientOrgCreate, ClientRow } from "@/lib/types";

// PROJECT_SPECS §16 — CA practice grid and action items.
export const PRACTICE_KEY = "practice";
const CLIENTS_URL = "/api/practice/clients";
const ACTIONS_URL = "/api/practice/action-items/";

export type ActionItemInput = Pick<ActionItem, "title" | "body" | "kind" | "due_date">;

export function useClients() {
  return useQuery({ queryKey: [PRACTICE_KEY, "clients"], queryFn: () => api<ClientRow[]>(CLIENTS_URL) });
}

export function useCreateClient() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ClientOrgCreate) => api<ClientRow>(CLIENTS_URL, { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: [PRACTICE_KEY, "clients"] });
      void client.invalidateQueries({ queryKey: ME_QUERY_KEY }); // the org switcher lists the new org
    },
  });
}

/** ponytail: first cursor page only (50 items) — a client's open list is short. */
export function useActionItems(status?: ActionItemStatus) {
  return useQuery({
    queryKey: [PRACTICE_KEY, "actions", status ?? "all"],
    queryFn: async () => (await api<Paginated<ActionItem>>(`${ACTIONS_URL}${buildQuery({ status })}`)).results,
  });
}

function useInvalidateActions() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: [PRACTICE_KEY] });
}

export function useCreateActionItem() {
  const invalidate = useInvalidateActions();
  return useMutation({
    mutationFn: (body: ActionItemInput) => api<ActionItem>(ACTIONS_URL, { method: "POST", body: JSON.stringify(body) }),
    onSuccess: invalidate,
  });
}

export function useCompleteActionItem() {
  const invalidate = useInvalidateActions();
  return useMutation({
    mutationFn: (id: string) => api<ActionItem>(`${ACTIONS_URL}${id}/complete/`, { method: "POST" }),
    onSuccess: invalidate,
  });
}

export function useActionComments(id: string, enabled: boolean) {
  return useQuery({
    queryKey: [PRACTICE_KEY, "comments", id],
    queryFn: () => api<ActionItemComment[]>(`${ACTIONS_URL}${id}/comments/`),
    enabled,
  });
}

export function useAddComment(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: string) => api<ActionItemComment>(`${ACTIONS_URL}${id}/comments/`, { method: "POST", body: JSON.stringify({ body }) }),
    onSuccess: () => client.invalidateQueries({ queryKey: [PRACTICE_KEY, "comments", id] }),
  });
}
