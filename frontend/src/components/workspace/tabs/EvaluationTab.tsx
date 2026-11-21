import React from 'react';
import { Activity, Sparkles, RefreshCw, Check } from 'lucide-react';
import { ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ComposedChart, Bar, Line, Legend, LabelList } from 'recharts';
import { Money } from '../../ui/Money';
import { formatDateTime } from '../../../lib/format';

const evalTooltipStyle: React.CSSProperties = {
  borderRadius: '12px',
  border: '1px solid rgba(7, 27, 43, 0.1)',
  backgroundColor: '#FFFFFF',
  boxShadow: '0 4px 12px rgba(7, 27, 43, 0.08)',
  fontSize: '12px',
  color: '#071B2B',
};
const evalLegendStyle: React.CSSProperties = { fontSize: '11px', color: '#071B2B' };

const STRATEGY_ITEMS = [
  { key: 'Normal', label: 'BT', title: 'Bình thường', className: 'bg-mist/40 text-ink' },
  { key: 'Overtime', label: 'OT', title: 'Tăng ca', className: 'bg-amber/20 text-ink' },
  { key: 'AddRes', label: 'NR', title: 'Thêm nguồn lực', className: 'bg-teal/15 text-teal' },
  { key: 'Hybrid Acceleration', label: 'HY', title: 'Hybrid', className: 'bg-coral/15 text-coral' },
];

const getTaskModeCounts = (opt: any): Record<string, number> => {
  const schedule = opt?.tasks_schedule || opt?.tasks || {};
  const counts: Record<string, number> = { Normal: 0, Overtime: 0, AddRes: 0, 'Hybrid Acceleration': 0, Khác: 0 };
  Object.values(schedule).forEach((task: any) => {
    const key = String(task?.crashing_strategy || 'Normal');
    if (key in counts) counts[key] += 1;
    else counts['Khác'] += 1;
  });
  return counts;
};

const TaskModeBadges = ({ opt, dark = false }: { opt: any; dark?: boolean }) => {
  const counts = getTaskModeCounts(opt);
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  return (
    <div className="flex flex-wrap items-center gap-1">
      <span className={`text-[10px] font-bold mr-0.5 ${dark ? 'text-white/60' : 'text-ink/50'}`}>{total} task</span>
      {STRATEGY_ITEMS.map((item) => (
        counts[item.key] > 0 ? (
          <span
            key={item.key}
            title={`${item.title}: ${counts[item.key]}`}
            className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${dark ? 'border-white/20 bg-white/10 text-white' : `border-ink/20 ${item.className}`}`}
          >
            {item.label} {counts[item.key]}
          </span>
        ) : null
      ))}
      {counts['Khác'] > 0 && (
        <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${dark ? 'border-white/20 bg-white/10 text-white' : 'border-ink/20 bg-canvas text-ink/60'}`}>
          KH {counts['Khác']}
        </span>
      )}
    </div>
  );
};

export const EvaluationTab = ({
  allParetoOptions,
  paretoChartType,
  setParetoChartType,
  paretoBarData,
  selectedGlpoOptionIndex,
  setSelectedGlpoOptionIndex,
  isGlpoLoading,
  isApplyingOption,
  handleRestoreBaseline,
  handleApplyParetoOption,
  handleRunAI
}: any) => {
  const _costs = (allParetoOptions || []).map((o: any) => Number(o.total_cost || 0));
  const _costMin = _costs.length ? Math.min(..._costs) : 0;
  const _costMax = _costs.length ? Math.max(..._costs) : 1;
  const _costPad = Math.max(1, (_costMax - _costMin) * 0.15);

  return (
    <div className="space-y-6 mb-8">
      {/* Pareto Frontier Scatter / Bar Chart */}
      <div className="bg-surface border-[3px] border-ink rounded-card p-6 shadow-frame">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 mb-4">
          <div>
            <h3 className="font-bold text-ink text-base flex items-center gap-2">
              <Sparkles className="text-amber" size={18} />
              Biểu đồ biên Pareto (Thời gian vs Chi phí ròng)
            </h3>
            <p className="text-xs text-ink/50">Mỗi điểm biểu diễn một phương án đánh đổi tối ưu. Nhấp vào điểm để xem chi tiết.</p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <div className="bg-canvas p-1 rounded-field flex gap-1 border-2 border-ink shadow-frame-sm">
              <button
                onClick={() => setParetoChartType('scatter')}
                className={`px-3 py-1 text-xs font-bold rounded-field transition ${paretoChartType === 'scatter' ? 'bg-teal text-white border-2 border-ink shadow-frame-sm' : 'text-ink/60 hover:text-ink'}`}
              >
                📈 Đồ thị Pareto
              </button>
              <button
                onClick={() => setParetoChartType('bar')}
                className={`px-3 py-1 text-xs font-bold rounded-field transition ${paretoChartType === 'bar' ? 'bg-teal text-white border-2 border-ink shadow-frame-sm' : 'text-ink/60 hover:text-ink'}`}
              >
                📊 So sánh cột
              </button>
            </div>
            <span className="text-xs font-bold text-teal bg-teal/10 px-3 py-1 rounded-pill border-2 border-ink shadow-frame-sm">
              {allParetoOptions.length} phương án
            </span>
          </div>
        </div>

        {allParetoOptions.length > 0 ? (
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              {paretoChartType === 'scatter' ? (
                <ScatterChart margin={{ top: 20, right: 30, bottom: 35, left: 25 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#071b2b" strokeOpacity={0.06} />
                  <XAxis
                    type="number"
                    dataKey="makespan_hours"
                    name="Makespan"
                    stroke="#071b2b"
                    strokeOpacity={0.4}
                    fontSize={11}
                    domain={['dataMin - 2', 'dataMax + 2']}
                    tickFormatter={(v) => `${v}h`}
                  />
                  <YAxis
                    type="number"
                    dataKey="total_cost"
                    name="Cost"
                    stroke="#071b2b"
                    strokeOpacity={0.4}
                    fontSize={11}
                    tickFormatter={(v) => (Math.abs(v) >= 1000 ? `$${(v / 1000).toFixed(1)}k` : `$${Math.round(v).toLocaleString()}`)}
                    domain={[Math.floor(_costMin - _costPad), Math.ceil(_costMax + _costPad)]}
                  />
                  <Tooltip
                    cursor={{ strokeDasharray: '3 3' }}
                    content={({ active, payload }) => {
                      if (active && payload && payload.length) {
                        const d = payload[0].payload;
                        return (
                          <div className="bg-ink text-white p-3 rounded-field shadow-card text-xs space-y-1 border border-ink/20">
                            <p className="font-bold text-amber">{d.option_name}</p>
                            <p>Thời lượng: <span className="font-bold text-mist mono">{d.makespan_hours}h</span></p>
                            <p>Chi phí cơ sở: <span className="text-white/70 mono">${Number(d.base_project_cost || d.cost || 0).toLocaleString()}</span></p>
                            <p>Chi phí ròng: <span className="font-bold text-mint mono">${Number(d.total_cost || d.cost || 0).toLocaleString()}</span></p>
                            <p>Rủi ro trễ hạn: <span className="font-bold text-coral mono">{d.risk_pct}%</span></p>
                            <div className="pt-1">
                              <span className="text-white/70">Cơ cấu:</span>
                              <TaskModeBadges opt={d} dark />
                            </div>
                          </div>
                        );
                      }
                      return null;
                    }}
                  />
                  <Scatter
                    name="Pareto Trade-off"
                    data={allParetoOptions.map((o: any, i: number) => ({ ...o, _option_no: i + 1 }))}
                    fill="#167D8D"
                    line={{ stroke: '#167D8D', strokeWidth: 2, strokeDasharray: '3 3' }}
                    onClick={(point: any) => {
                      if (!point) return;
                      const idx = allParetoOptions.findIndex((x: any) => x.option_name === point.option_name || x.makespan_hours === point.makespan_hours);
                      if (idx !== -1) setSelectedGlpoOptionIndex(idx);
                    }}
                  >
                    <LabelList dataKey="_option_no" position="top" fill="#0d4f5c" fontSize={10} fontWeight={700} />
                  </Scatter>
                </ScatterChart>
              ) : (
                <ComposedChart data={paretoBarData} margin={{ top: 20, right: 30, bottom: 40, left: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#071b2b" strokeOpacity={0.06} />
                  <XAxis dataKey="name" stroke="#071b2b" strokeOpacity={0.4} fontSize={11} angle={-25} textAnchor="end" height={50} />
                  <YAxis yAxisId="cost" orientation="left" tickFormatter={(v) => `$${v}k`} stroke="#167D8D" fontSize={11} domain={['dataMin - 10', 'dataMax + 10']} />
                  <YAxis yAxisId="time" orientation="right" tickFormatter={(v) => `${Math.round(v / 8)}d`} stroke="#4ADD82" fontSize={11} domain={['dataMin - 50', 'dataMax + 50']} />
                  <Tooltip 
                    cursor={{ strokeDasharray: '3 3' }}
                    contentStyle={evalTooltipStyle}
                    formatter={(value: any, name?: any) => {
                      if (name === 'cost') return [`$${(Number(value) * 1000).toLocaleString()}`, 'Chi phí ròng'];
                      if (name === 'makespan') return [`${Math.round(Number(value) / 8)} ngày (${value}h)`, 'Thời lượng'];
                      return [`${value}%`, 'Rủi ro'];
                    }}
                  />
                  <Legend verticalAlign="top" height={36} wrapperStyle={evalLegendStyle} />
                  <Bar yAxisId="cost" dataKey="cost" name="cost" fill="#B9E4E8" radius={[4, 4, 0, 0]} barSize={18} />
                  <Line yAxisId="time" type="monotone" dataKey="makespan" name="makespan" stroke="#4ADD82" strokeWidth={3} dot={{ r: 3 }} />
                </ComposedChart>
              )}
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="py-12 text-center text-ink/40">
            <Activity size={36} className="mx-auto mb-2 opacity-30" />
            <p className="text-sm font-semibold">Chưa có dữ liệu đồ thị Pareto.</p>
            <p className="text-xs mt-1">Chuyển sang tab "Cấu hình" và bấm "Chạy tối ưu hóa GLPO" để khởi tạo.</p>
          </div>
        )}
      </div>

      {/* Pareto Comparison Table */}
      <div className="bg-surface border-[3px] border-ink rounded-card overflow-hidden shadow-frame">
        <div className="p-4 bg-canvas/70 border-b-[2.5px] border-ink flex justify-between items-center flex-wrap gap-2">
          <h3 className="font-bold text-ink text-sm">Bảng phân tích chi tiết các phương án Pareto</h3>
          <div className="flex items-center gap-3">
            <button
              onClick={handleRestoreBaseline}
              disabled={isApplyingOption}
              className="bg-amber/15 hover:bg-amber/25 text-ink border-2 border-ink px-3 py-1.5 rounded-field text-xs font-bold transition flex items-center gap-1 shadow-frame-sm cursor-pointer"
              title="Khôi phục lịch trình và phân bổ gốc"
            >
              <RefreshCw size={13} /> Khôi phục Baseline Gốc
            </button>
            <span className="text-xs text-ink/50 font-medium">Bấm "Áp dụng phương án" để lưu vào cơ sở dữ liệu</span>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-ink bg-canvas/60 uppercase font-bold text-[11px] border-b-[2.5px] border-ink">
              <tr>
                <th className="px-4 py-3">STT</th>
                <th className="px-4 py-3">Tên phương án</th>
                <th className="px-4 py-3">Cơ cấu task</th>
                <th className="px-4 py-3 text-right">Thời lượng</th>
                <th className="px-4 py-3 text-right">Ngày hoàn thành</th>
                <th className="px-4 py-3 text-right">Chi phí cơ sở</th>
                <th className="px-4 py-3 text-right">Thưởng / Phạt</th>
                <th className="px-4 py-3 text-right">Chi phí ròng</th>
                <th className="px-4 py-3 text-right">Rủi ro trễ</th>
                <th className="px-4 py-3 text-center">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y-2 divide-ink/10">
              {allParetoOptions.length === 0 ? (
                <tr>
                  <td colSpan={10} className="text-center py-8 text-ink/40">
                    Chưa có phương án tối ưu nào được tạo.
                  </td>
                </tr>
              ) : (
                allParetoOptions.map((opt: any, idx: number) => {
                  const isSelected = selectedGlpoOptionIndex === idx;
                  const baseCost = opt.base_project_cost || opt.cost || 0;
                  const penCost = opt.penalty_cost || 0;
                  const bonusAmt = opt.bonus_amount || 0;
                  const netCost = opt.total_cost || opt.cost || 0;
                  const riskPct = opt.risk_pct !== undefined ? opt.risk_pct : (opt.risk ? opt.risk * 100 : 0);

                  let adjustStr = "$0";
                  let adjustClass = "text-ink/50";
                  if (penCost > 0) {
                    adjustStr = `+$${Number(penCost).toLocaleString()} (Phạt)`;
                    adjustClass = "text-coral font-bold";
                  } else if (bonusAmt > 0) {
                    adjustStr = `-$${Number(bonusAmt).toLocaleString()} (Thưởng)`;
                    adjustClass = "text-teal font-bold";
                  }

                  return (
                    <tr
                      key={idx}
                      className={`transition ${isSelected ? 'bg-teal/5 font-semibold border-l-4 border-l-teal' : 'hover:bg-canvas/30'}`}
                    >
                      <td className="px-4 py-3 font-semibold text-ink/50 mono">#{idx + 1}</td>
                      <td className="px-4 py-3 font-bold text-ink">{opt.option_name || `Phương án ${idx + 1}`}</td>
                      <td className="px-4 py-3"><TaskModeBadges opt={opt} /></td>
                      <td className="px-4 py-3 text-right font-bold text-teal mono">
                        {opt.makespan_hours || opt.makespan}h
                      </td>
                      <td className="px-4 py-3 text-right text-ink/70 mono">
                        {opt.finish_datetime ? formatDateTime(opt.finish_datetime) : 'N/A'}
                      </td>
                      <td className="px-4 py-3 text-right text-ink/70 tnum">
                        <Money value={baseCost} currency="USD" />
                      </td>
                      <td className={`px-4 py-3 text-right tnum ${adjustClass}`}>{adjustStr}</td>
                      <td className="px-4 py-3 text-right font-bold text-teal tnum">
                        <Money value={netCost} currency="USD" />
                      </td>
                      <td className="px-4 py-3 text-right font-bold text-coral tnum">{Number(riskPct).toFixed(1)}%</td>
                      <td className="px-4 py-3">
                        <div className="flex gap-2 justify-center w-max mx-auto">
                          <button
                            onClick={() => setSelectedGlpoOptionIndex(idx)}
                            className={`px-3 py-1.5 rounded-field text-xs font-bold transition-all border-2 border-ink shadow-frame-sm cursor-pointer ${isSelected ? 'bg-teal text-white' : 'bg-surface text-ink hover:bg-canvas'}`}
                          >
                            {isSelected ? 'Đang xem' : 'Xem thử'}
                          </button>
                          <button
                            onClick={() => handleApplyParetoOption(idx, opt)}
                            disabled={isApplyingOption}
                            className="px-3 py-1.5 rounded-field text-xs font-bold transition-all bg-teal hover:bg-teal/90 text-white flex items-center gap-1 border-2 border-ink shadow-frame-sm disabled:opacity-50 cursor-pointer"
                          >
                            <Check size={13} /> Áp dụng
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default EvaluationTab;
