import React from 'react';
import { ResponsiveContainer, ComposedChart, CartesianGrid, XAxis, YAxis, Tooltip, Legend, Bar, Area, Line, BarChart, ScatterChart, Scatter, ReferenceLine } from 'recharts';
import { BentoGrid, BentoCard } from '../../ui/Bento';
import { Money } from '../../ui/Money';

const legendWrapperStyle: React.CSSProperties = { fontSize: '11px', color: '#071B2B' };
const roundedTooltipStyle: React.CSSProperties = {
  borderRadius: '12px',
  border: '1px solid rgba(7, 27, 43, 0.1)',
  backgroundColor: '#FFFFFF',
  boxShadow: '0 4px 12px rgba(7, 27, 43, 0.08)',
  fontSize: '12px',
  color: '#071B2B',
};

interface AnalysisTabProps {
  combinedData: any[];
  bellCurveData: any[];
  mcJointData?: any[];
  optionCost?: number;
}

export const AnalysisTab: React.FC<AnalysisTabProps> = ({ combinedData, mcJointData = [], optionCost }) => {
  return (
    <BentoGrid>
      {/* Financial S-Curve (span 8) */}
      <BentoCard span={8} className="h-[460px] flex flex-col p-6">
        <div className="mb-4 shrink-0 flex justify-between items-center">
          <div>
            <h3 className="font-bold text-ink text-base">Đường cong tài chính S-Curve & Mật độ công việc</h3>
            <p className="text-xs text-ink/50">Chi phí tích lũy và số lượng đầu việc triển khai song song</p>
          </div>
          <div className="flex items-center gap-1.5 px-3 py-1 rounded-pill bg-teal/10 border border-teal/20 text-xs font-bold text-teal">
            <span className="text-ink/60 font-medium">TGC:</span>
            <Money value={optionCost || 0} currency="USD" />
          </div>
        </div>
        <div className="flex-1 min-h-0">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={combinedData} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
              <defs>
                <linearGradient id="colorCumulative" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#167D8D" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#167D8D" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#071b2b" strokeOpacity={0.06} />
              <XAxis
                dataKey="date"
                tickFormatter={(tick) => {
                  const s = String(tick ?? '');
                  const p = s.split('-');
                  return p.length >= 3 ? `${p[2]}/${p[1]}` : s;
                }}
                minTickGap={25}
                stroke="#071b2b"
                strokeOpacity={0.4}
                fontSize={11}
              />
              <YAxis yAxisId="cost" orientation="left" tickFormatter={(val) => `$${(val / 1000).toFixed(0)}k`} stroke="#167D8D" fontSize={11} />
              <YAxis yAxisId="density" orientation="right" tickFormatter={(val) => `${val}`} stroke="#4ADD82" fontSize={11} />
              <Tooltip
                contentStyle={roundedTooltipStyle}
                formatter={(value: any, name: any) => {
                  if (name === 'dailyCost') return [`$${Number(value).toLocaleString(undefined, { maximumFractionDigits: 0 })}`, 'Chi phí ngày'];
                  if (name === 'cumulativeCost') return [`$${Number(value).toLocaleString(undefined, { maximumFractionDigits: 0 })}`, 'Chi phí tích lũy'];
                  return [`${value} việc`, 'Công việc song song'];
                }}
                labelFormatter={(label) => `Ngày: ${label}`}
              />
              <Legend verticalAlign="top" height={36} wrapperStyle={legendWrapperStyle} />
              <Bar yAxisId="cost" dataKey="dailyCost" name="dailyCost" fill="#B9E4E8" barSize={14} radius={[3, 3, 0, 0]} />
              <Area yAxisId="cost" type="monotone" dataKey="cumulativeCost" name="cumulativeCost" stroke="#167D8D" strokeWidth={3} fillOpacity={1} fill="url(#colorCumulative)" />
              <Line yAxisId="density" type="monotone" dataKey="activeCount" name="activeCount" stroke="#4ADD82" strokeWidth={2.5} dot={{ r: 2.5, fill: '#4ADD82' }} activeDot={{ r: 5 }} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </BentoCard>

      {/* Monte Carlo Risk Analysis (span 4) */}
      <BentoCard span={4} className="h-[460px] flex flex-col p-6">
        <div className="mb-4 shrink-0">
          <h3 className="font-bold text-ink text-base">Phân tích rủi ro Monte Carlo</h3>
          <p className="text-xs text-ink/50">Phân phối xác suất thời gian hoàn thành (Giờ)</p>
        </div>
        <div className="flex-1 min-h-0">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 20, right: 20, left: -5, bottom: 10 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#071b2b" strokeOpacity={0.06} />
              <XAxis
                type="number"
                dataKey="hours"
                name="Thời gian"
                unit="h"
                domain={['dataMin - 10', 'dataMax + 10']}
                stroke="#071b2b"
                strokeOpacity={0.4}
                fontSize={11}
              />
              <YAxis
                type="number"
                dataKey="cost"
                name="Chi phí"
                tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
                stroke="#071b2b"
                strokeOpacity={0.4}
                fontSize={11}
              />
              <Tooltip
                contentStyle={roundedTooltipStyle}
                formatter={(value: any, name: any) => {
                  if (name === 'Chi phí') return [`$${Number(value).toLocaleString()}`, 'Chi phí'];
                  return [`${value}h`, 'Thời gian'];
                }}
              />
              <ReferenceLine x={Math.round(mcJointData.reduce((a: number, b: any) => a + b.hours, 0) / Math.max(1, mcJointData.length))} stroke="#167D8D" strokeDasharray="4 4" label={{ value: 'P50', fontSize: 10, fill: '#167D8D' }} />
              <Scatter name="Monte Carlo" data={mcJointData} fill="#FF9A00" fillOpacity={0.45} />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </BentoCard>

      {/* Task Distribution Chart (span 12) */}
      <BentoCard span={12} className="h-[320px] flex flex-col p-6">
        <div className="mb-4 shrink-0">
          <h3 className="font-bold text-ink text-base">Mật độ bố trí công việc theo ngày thi công</h3>
          <p className="text-xs text-ink/50">Số lượng đầu việc đồng thời theo tiến độ dự án</p>
        </div>
        <div className="flex-1 min-h-0">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={combinedData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#071b2b" strokeOpacity={0.06} />
              <XAxis
                dataKey="date"
                tickFormatter={(tick) => {
                  const s = String(tick ?? '');
                  const p = s.split('-');
                  return p.length >= 3 ? `${p[2]}/${p[1]}` : s;
                }}
                stroke="#071b2b"
                strokeOpacity={0.4}
                fontSize={11}
                minTickGap={20}
              />
              <YAxis stroke="#071b2b" strokeOpacity={0.4} fontSize={11} allowDecimals={false} />
              <Tooltip
                contentStyle={roundedTooltipStyle}
                formatter={(val: unknown) => [`${val} công việc`, 'Đang triển khai']}
                labelFormatter={(val) => {
                  const s = String(val ?? '');
                  const p = s.split('-');
                  return `Ngày: ${p[2] ?? ''}/${p[1] ?? ''}`;
                }}
                cursor={{ fill: 'transparent' }}
              />
              <Bar dataKey="activeCount" fill="#167D8D" radius={[4, 4, 0, 0]} maxBarSize={36} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </BentoCard>
    </BentoGrid>
  );
};

export default AnalysisTab;
