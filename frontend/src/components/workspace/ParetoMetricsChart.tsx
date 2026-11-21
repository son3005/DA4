import React from 'react';
import { ResponsiveContainer, ComposedChart, Bar, Line, XAxis, YAxis, CartesianGrid, Legend, Tooltip, ScatterChart, Scatter, ZAxis } from 'recharts';
import type { ParetoOption } from '../../types/api';

interface ParetoMetricsChartProps {
  paretoOptions: ParetoOption[];
  paretoChartType: 'scatter' | 'bar';
}

const legendWrapperStyle: React.CSSProperties = { fontSize: '11px' };

const ParetoMetricsChart: React.FC<ParetoMetricsChartProps> = ({ paretoOptions, paretoChartType }) => {
  const paretoBarData = paretoOptions.map((opt, idx: number) => ({
    name: `PA [${idx + 1}]`,
    cost: Math.round((opt.total_cost || (opt as unknown as { cost?: number }).cost || 0) / 1000), // Convert to k
    makespan: Math.round(opt.makespan_hours || (opt as unknown as { time?: number }).time || 0)
  }));

  const scatterData = paretoOptions.map((opt, idx: number) => ({
    name: `PA [${idx + 1}]`,
    x: Math.round(opt.makespan_hours || (opt as unknown as { time?: number }).time || 0),
    y: Math.round((opt.total_cost || (opt as unknown as { cost?: number }).cost || 0) / 1000),
    z: 100,
    option_name: opt.option_name || `Phuong an ${idx + 1}`,
    finish_datetime: opt.finish_datetime,
    base_project_cost: opt.base_project_cost,
    total_cost: opt.total_cost
  }));

  return (
    <ResponsiveContainer width="100%" height="100%">
      {paretoChartType === 'scatter' ? (
        <ScatterChart margin={{ top: 20, right: 30, bottom: 35, left: 25 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#071b2b" strokeOpacity={0.06} />
          <XAxis 
            type="number" 
            dataKey="x" 
            name="Makespan (h)" 
            unit="h" 
            domain={['dataMin - 50', 'dataMax + 50']} 
            stroke="#071b2b"
            strokeOpacity={0.4}
            fontSize={11} 
            label={{ value: 'Thời gian hoàn thành (giờ)', position: 'bottom', fill: '#071B2B', fontSize: 12 }} 
          />
          <YAxis 
            type="number" 
            dataKey="y" 
            name="Total Cost ($k)" 
            unit="k" 
            domain={['dataMin - 10', 'dataMax + 10']} 
            stroke="#071b2b"
            strokeOpacity={0.4}
            fontSize={11} 
            label={{ value: 'Tổng chi phí ($k)', angle: -90, position: 'left', fill: '#071B2B', fontSize: 12 }} 
          />
          <ZAxis type="number" dataKey="z" range={[60, 60]} />
          <Tooltip 
            cursor={{ strokeDasharray: '3 3' }} 
            content={({ active, payload }) => {
              if (active && payload && payload.length) {
                const d = payload[0].payload;
                return (
                  <div className="bg-ink text-white p-3 rounded-field shadow-card text-xs space-y-1 border border-ink/20">
                    <p className="font-bold text-amber">{d.option_name}</p>
                    <p>Thời gian: <span className="font-bold text-mist mono">{d.x}h</span> (Đến ngày: {d.finish_datetime || 'N/A'})</p>
                    <p>Chi phí gốc: <span className="text-white/70 mono">${Number(d.base_project_cost || 0).toLocaleString()}</span></p>
                    <p>Chi phí ròng: <span className="font-bold text-mint mono">${Number(d.total_cost || 0).toLocaleString()}</span></p>
                  </div>
                );
              }
              return null;
            }} 
          />
          <Scatter name="Pareto Front" data={scatterData} fill="#167D8D" line={{ stroke: '#167D8D', strokeWidth: 1.5, strokeDasharray: '3 3' }} />
        </ScatterChart>
      ) : (
        <ComposedChart data={paretoBarData} margin={{ top: 20, right: 30, bottom: 40, left: 10 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#071b2b" strokeOpacity={0.06} />
          <XAxis dataKey="name" stroke="#071b2b" strokeOpacity={0.4} fontSize={11} angle={-25} textAnchor="end" height={50} />
          <YAxis yAxisId="cost" orientation="left" tickFormatter={(v) => `$${v}k`} stroke="#167D8D" fontSize={11} domain={['dataMin - 10', 'dataMax + 10']} />
          <YAxis yAxisId="time" orientation="right" tickFormatter={(v) => `${v}h`} stroke="#4ADD82" fontSize={11} domain={['dataMin - 50', 'dataMax + 50']} />
          <Tooltip 
            content={({ active, payload, label }) => {
              if (active && payload && payload.length) {
                return (
                  <div className="bg-ink text-white p-2.5 rounded-field shadow-card text-xs border border-ink/20">
                    <p className="font-bold text-amber">{label}</p>
                    <p>Chi phí: ${payload[0].value}k</p>
                    <p>Thời gian: {payload[1].value}h</p>
                  </div>
                );
              }
              return null;
            }} 
          />
          <Legend verticalAlign="top" height={36} wrapperStyle={legendWrapperStyle} />
          <Bar yAxisId="cost" dataKey="cost" name="cost" fill="#B9E4E8" radius={[4, 4, 0, 0]} barSize={18} />
          <Line yAxisId="time" type="monotone" dataKey="makespan" name="makespan" stroke="#4ADD82" strokeWidth={3} dot={{ r: 3 }} />
        </ComposedChart>
      )}
    </ResponsiveContainer>
  );
};

export default ParetoMetricsChart;
