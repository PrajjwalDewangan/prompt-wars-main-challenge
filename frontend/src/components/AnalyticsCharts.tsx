import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, AlertTriangle, PieChart } from "lucide-react";
import { CategoryBreakdownItem, MonthlyStat } from "../api/client";

interface AnalyticsChartsProps {
  stats: MonthlyStat[];
  breakdown: CategoryBreakdownItem[];
  selectedMonth: string | null;
  onSelectMonth: (month: string | null) => void;
}

export const AnalyticsCharts: React.FC<AnalyticsChartsProps> = ({
  stats,
  breakdown,
  selectedMonth,
  onSelectMonth,
}) => {
  if (!stats.length) return null;

  const spendData = breakdown
    .filter((b) => b.amount > 0 || b.hours > 0)
    .slice(0, 6)
    .map((b) => ({
      name: b.category,
      amount: b.amount,
      hours: b.hours,
      count: b.count,
    }));

  const gapCount = stats.filter((s) => s.is_gap).length;

  return (
    <section aria-label="Interactive year analytics" className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* 1. Dual-axis Energy vs Meeting Load */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 lg:col-span-2">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-sky-400" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-white">
                Meeting Load vs. Net Energy Signal
              </h3>
            </div>
            <span className="text-[11px] text-slate-400">
              Bars: meeting hrs · Line: energy minus drain cues
            </span>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={stats} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="month_label" stroke="#94a3b8" fontSize={11} />
                <YAxis yAxisId="left" stroke="#94a3b8" fontSize={11} />
                <YAxis yAxisId="right" orientation="right" stroke="#34d399" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "12px",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar
                  yAxisId="left"
                  dataKey="calendar_hours"
                  name="Meeting hrs"
                  radius={[5, 5, 0, 0]}
                  fill="#38bdf8"
                  fillOpacity={0.75}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="net_energy"
                  name="Net energy"
                  stroke="#34d399"
                  strokeWidth={2.5}
                  dot={{ r: 3.5 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 2. Spend & Activity Breakdown */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="mb-3 flex items-center gap-2">
            <PieChart className="h-4 w-4 text-amber-400" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-white">Spend by Category ($)</h3>
          </div>
          {spendData.some((d) => d.amount > 0) ? (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={spendData.filter((d) => d.amount > 0)}
                  layout="vertical"
                  margin={{ top: 4, right: 16, left: 10, bottom: 0 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                  <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                  <YAxis type="category" dataKey="name" stroke="#cbd5e1" fontSize={11} width={72} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                    formatter={(val: number) => [`$${val.toLocaleString()}`, "Spend"]}
                  />
                  <Bar dataKey="amount" fill="#f59e0b" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-60 items-center justify-center text-xs text-slate-400">
              No expense rows logged yet.
            </div>
          )}
        </div>
      </div>

      {/* 3. Clickable Monthly Data Coverage Bar */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-white">Monthly Data Coverage</h3>
            {gapCount > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[11px] font-semibold text-amber-300">
                <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                {gapCount} thin/gap {gapCount === 1 ? "month" : "months"}
              </span>
            )}
          </div>
          {selectedMonth && (
            <button
              type="button"
              onClick={() => onSelectMonth(null)}
              className="text-xs font-semibold text-sky-400 hover:text-sky-300"
            >
              Clear filter ({selectedMonth})
            </button>
          )}
        </div>

        <div className="grid grid-cols-6 gap-2 sm:grid-cols-12" role="group" aria-label="Filter insights by month">
          {stats.map((s) => {
            const isSelected = selectedMonth === s.month;
            const tone = s.total_items === 0
              ? "border-rose-500/40 bg-rose-950/35 text-rose-300"
              : s.is_gap
              ? "border-amber-500/40 bg-amber-950/35 text-amber-300"
              : "border-emerald-500/30 bg-emerald-950/25 text-emerald-200";
            return (
              <button
                key={s.month}
                type="button"
                onClick={() => onSelectMonth(isSelected ? null : s.month)}
                aria-pressed={isSelected}
                title={`${s.month}: ${s.total_items} items${s.gap_reason ? ` — ${s.gap_reason}` : ""}`}
                className={`rounded-xl border px-2 py-2 text-center transition hover:brightness-125 ${tone} ${
                  isSelected ? "ring-2 ring-sky-400" : ""
                }`}
              >
                <div className="text-[11px] font-bold">{s.month_label}</div>
                <div className="mt-0.5 text-[10px] opacity-80">
                  {s.total_items === 0 ? "GAP" : `${s.total_items} ev`}
                </div>
              </button>
            );
          })}
        </div>
        {/* Screen-reader accessible data summary for Recharts visualizations */}
        <table className="sr-only">
          <caption>Monthly meeting hours, net energy, expenses, and coverage status</caption>
          <thead>
            <tr>
              <th scope="col">Month</th>
              <th scope="col">Items</th>
              <th scope="col">Meeting Hours</th>
              <th scope="col">Net Energy</th>
              <th scope="col">Expenses</th>
              <th scope="col">Coverage</th>
            </tr>
          </thead>
          <tbody>
            {stats.map((s) => (
              <tr key={`sr-${s.month}`}>
                <td>{s.month}</td>
                <td>{s.total_items}</td>
                <td>{s.calendar_hours}</td>
                <td>{s.net_energy}</td>
                <td>${s.expense_total}</td>
                <td>{s.is_gap ? "Gap or thin" : "Covered"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-[11px] text-slate-400">
          Click any month to filter reflections below. Red/amber blocks mark zero or sparse evidence where YearLens refuses to over-claim.
        </p>
      </div>
    </section>
  );
};
