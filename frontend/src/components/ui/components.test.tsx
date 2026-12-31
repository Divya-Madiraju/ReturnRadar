import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DataTable } from "./DataTable";
import { DetailDrawer } from "./DetailDrawer";
import { PageErrorState } from "./FeedbackStates";
import { KpiCard } from "./KpiCard";
import { StatusBadge } from "./StatusBadge";

interface RowItem {
  id: string;
  sku: string;
  rate: number;
  status: string;
}

describe("Shared Data & Feedback Components", () => {
  it("renders KPI card and StatusBadge cleanly", () => {
    render(
      <div>
        <KpiCard label="Return Rate" value="14.8%" hint="Last 30 days" tone="blue" />
        <StatusBadge value="Inspection Pending" />
      </div>
    );
    expect(screen.getByText("Return Rate")).toBeInTheDocument();
    expect(screen.getByText("14.8%")).toBeInTheDocument();
    expect(screen.getByText("Inspection Pending")).toBeInTheDocument();
  });

  it("supports sorting, search filtering, and row click in DataTable", () => {
    const onSelect = vi.fn();
    const rows: RowItem[] = [
      { id: "1", sku: "SKU-A", rate: 8.5, status: "healthy" },
      { id: "2", sku: "SKU-B", rate: 24.1, status: "critical" },
    ];
    render(
      <DataTable
        rows={rows}
        keyExtractor={(r) => r.id}
        onRowClick={onSelect}
        searchFilter={(r, q) => r.sku.toLowerCase().includes(q)}
        columns={[
          { key: "sku", header: "SKU", sortValue: (r) => r.sku, render: (r) => r.sku },
          { key: "rate", header: "Rate", sortValue: (r) => r.rate, render: (r) => `${r.rate}%` },
        ]}
      />
    );

    fireEvent.click(screen.getByText("Rate"));
    fireEvent.change(screen.getByPlaceholderText("Filter records..."), {
      target: { value: "SKU-B" },
    });
    expect(screen.queryByText("SKU-A")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("SKU-B"));
    expect(onSelect).toHaveBeenCalledWith(rows[1]);
  });

  it("opens DetailDrawer and closes on Escape", () => {
    const onClose = vi.fn();
    render(
      <DetailDrawer open title="Return RMA-100" onClose={onClose}>
        <p>Drawer Details</p>
      </DetailDrawer>
    );
    expect(screen.getByText("Drawer Details")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("triggers retry callback on PageErrorState", () => {
    const onRetry = vi.fn();
    render(<PageErrorState message="Backend offline" onRetry={onRetry} />);
    fireEvent.click(screen.getByText("Retry"));
    expect(onRetry).toHaveBeenCalled();
  });
});
