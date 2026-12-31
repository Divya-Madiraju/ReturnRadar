import { Filter, RotateCcw } from "lucide-react";
import { useGlobalFilters } from "../../context/FilterContext";

export function GlobalFilterBar() {
  const { filters, options, activeFilterCount, setFilter, resetFilters } = useGlobalFilters();

  return (
    <section
      aria-label="Global Analytics Filters"
      className="bg-white border border-slate-200 rounded-lg px-4 py-3 mb-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
          <Filter className="w-3.5 h-3.5 text-blue-700" />
          <span>Global BI Filters</span>
          {activeFilterCount > 0 && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] bg-blue-50 text-blue-700 border border-blue-200">
              {activeFilterCount} active
            </span>
          )}
        </div>
        {activeFilterCount > 0 && (
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 px-2 py-1 rounded hover:bg-slate-100 transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Clear filters
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-9 gap-2">
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-from">
            Date From
          </label>
          <input
            id="flt-from"
            type="date"
            value={filters.date_from ?? ""}
            onChange={(e) => setFilter("date_from", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          />
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-to">
            Date To
          </label>
          <input
            id="flt-to"
            type="date"
            value={filters.date_to ?? ""}
            onChange={(e) => setFilter("date_to", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          />
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-cat">
            Category
          </label>
          <select
            id="flt-cat"
            value={filters.category_id ?? ""}
            onChange={(e) => setFilter("category_id", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Categories</option>
            {options?.categories.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-brand">
            Brand
          </label>
          <select
            id="flt-brand"
            value={filters.brand_id ?? ""}
            onChange={(e) => setFilter("brand_id", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Brands</option>
            {options?.brands.map((b) => (
              <option key={b.value} value={b.value}>
                {b.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-sup">
            Supplier
          </label>
          <select
            id="flt-sup"
            value={filters.supplier_id ?? ""}
            onChange={(e) => setFilter("supplier_id", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Suppliers</option>
            {options?.suppliers.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-prod">
            Product
          </label>
          <select
            id="flt-prod"
            value={filters.product_id ?? ""}
            onChange={(e) => setFilter("product_id", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Products</option>
            {options?.products.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-stat">
            Return Status
          </label>
          <select
            id="flt-stat"
            value={filters.status ?? ""}
            onChange={(e) => setFilter("status", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Statuses</option>
            {options?.statuses.map((st) => (
              <option key={st} value={st}>
                {st.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-rsn">
            Return Reason
          </label>
          <select
            id="flt-rsn"
            value={filters.reason_code ?? ""}
            onChange={(e) => setFilter("reason_code", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Reasons</option>
            {options?.reasons.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-0.5" htmlFor="flt-chn">
            Sales Channel
          </label>
          <select
            id="flt-chn"
            value={filters.sales_channel ?? ""}
            onChange={(e) => setFilter("sales_channel", e.target.value || undefined)}
            className="w-full h-8 px-2 text-xs border border-slate-200 rounded bg-white text-slate-800 focus:outline-none focus:ring-1 focus:ring-blue-600"
          >
            <option value="">All Channels</option>
            {options?.channels.map((ch) => (
              <option key={ch} value={ch}>
                {ch.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </div>
      </div>
    </section>
  );
}
