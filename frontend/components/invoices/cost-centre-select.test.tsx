import { screen, within } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import { renderWithClient } from "@/lib/test-utils";
import { CostCentreSelect } from "./cost-centre-select";

const apiMock = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/lib/api")>()), api: apiMock }));

const centres = [
  { id: "c1", name: "Project Tata", code: "", kind: "project", is_active: true, created_at: "" },
  { id: "c2", name: "Old site", code: "", kind: "site", is_active: false, created_at: "" },
];

describe("CostCentreSelect", () => {
  test("lists active centres plus Untagged; archived ones are hidden", async () => {
    apiMock.mockResolvedValue({ results: centres });
    renderWithClient(<CostCentreSelect invoiceId="i1" value={null} name={null} canEdit />);

    const select = await screen.findByRole("combobox", { name: "Cost centre" });
    await within(select).findByRole("option", { name: "Project Tata" });
    expect(within(select).getAllByRole("option").map((option) => option.textContent)).toEqual(["Untagged", "Project Tata"]);
  });

  test("keeps an archived centre that this invoice already carries", async () => {
    apiMock.mockResolvedValue({ results: centres });
    renderWithClient(<CostCentreSelect invoiceId="i1" value="c2" name="Old site" canEdit />);

    const select = await screen.findByRole("combobox", { name: "Cost centre" });
    expect(await within(select).findByRole("option", { name: "Old site" })).toBeInTheDocument();
  });

  test("read-only roles see the name, not a control", () => {
    renderWithClient(<CostCentreSelect invoiceId="i1" value="c1" name="Project Tata" canEdit={false} />);
    expect(screen.getByText("Project Tata")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });
});
