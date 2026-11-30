"use client";

import { useState } from "react";
import { Field } from "@/components/primitives/field";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { toast } from "@/hooks/use-toast";
import { useCreateClient } from "@/lib/practice";
import { toastApiError } from "@/lib/toast";
import type { ClientOrgCreate } from "@/lib/types";

const EMPTY: Required<ClientOrgCreate> = { name: "", legal_name: "", pan: "", gstin: "", client_email: "" };

interface AddClientDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** §16.3 POST /api/practice/clients — the server validates PAN/GSTIN and creates everything in one transaction. */
export function AddClientDialog({ open, onOpenChange }: AddClientDialogProps) {
  const create = useCreateClient();
  const [form, setForm] = useState(EMPTY);
  const set = (key: keyof ClientOrgCreate, value: string) => setForm((current) => ({ ...current, [key]: value }));

  const submit = () =>
    create.mutate(
      { ...form, name: form.name.trim(), gstin: form.gstin.trim(), client_email: form.client_email.trim() },
      {
        onSuccess: (row) => {
          toast({ title: `${row.name} added`, description: form.client_email ? `${form.client_email} can now be given access.` : undefined });
          setForm(EMPTY);
          onOpenChange(false);
        },
        onError: (error) => toastApiError(error, "Could not add client"),
      },
    );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add client</DialogTitle>
          <DialogDescription>You join as owner, so you can invite their team and manage settings. Invite the client by email to let them upload and see their reports.</DialogDescription>
        </DialogHeader>
        <form
          id="add-client"
          className="grid gap-3 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          <Field id="client-name" label="Name" required className="sm:col-span-2">
            <Input id="client-name" value={form.name} onChange={(event) => set("name", event.target.value)} />
          </Field>
          <Field id="client-legal-name" label="Legal name" className="sm:col-span-2">
            <Input id="client-legal-name" value={form.legal_name} onChange={(event) => set("legal_name", event.target.value)} />
          </Field>
          <Field id="client-pan" label="PAN">
            <Input id="client-pan" value={form.pan} maxLength={10} onChange={(event) => set("pan", event.target.value.toUpperCase())} />
          </Field>
          <Field id="client-gstin" label="First GSTIN">
            <Input id="client-gstin" value={form.gstin} maxLength={15} onChange={(event) => set("gstin", event.target.value.toUpperCase())} />
          </Field>
          <Field id="client-email" label="Client user email" hint="Optional — gets the client role." className="sm:col-span-2">
            <Input id="client-email" type="email" value={form.client_email} onChange={(event) => set("client_email", event.target.value)} />
          </Field>
        </form>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={create.isPending}>
            Cancel
          </Button>
          <Button type="submit" form="add-client" disabled={form.name.trim() === "" || create.isPending}>
            {create.isPending ? "Adding…" : "Add client"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
