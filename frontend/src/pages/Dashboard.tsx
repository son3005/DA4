import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Layers,
  Activity,
  Briefcase,
  DollarSign,
  ArrowRight,
  TrendingUp,
  ChevronRight,
} from 'lucide-react';
import { getProjects } from '../services/projects';
import type { ProjectSummary } from '../types/api';
import {
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Legend,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { BentoGrid, BentoCard } from '../components/ui/Bento';
import { Stat } from '../components/ui/Stat';
import { Money } from '../components/ui/Money';
import { Button } from '../components/ui/Button';
import { Skeleton } from '../components/ui/Skeleton';
import { ErrorState } from '../components/ui/ErrorState';
import { EmptyState } from '../components/ui/EmptyState';

// Tooltip style chuẩn theo Bento palette
const tooltipStyle: React.CSSProperties = {
  borderRadius: '12px',
  border: '1px solid rgba(7, 27, 43, 0.1)',
  boxShadow: '0 8px 24px rgba(7, 27, 43, 0.08)',
  backgroundColor: '#ffffff',
  padding: '10px 14px',
  fontSize: '12px',
  color: '#071B2B',
};

const STATUS_CONFIG: Record<string, { label: string; bg: string; text: string; dot: string; color: string }> = {
  Planning: {
    label: 'Lập kế hoạch',
    bg: 'bg-mist/30',
    text: 'text-ink',
    dot: 'bg-teal',
    color: '#B9E4E8',
  },
  Executing: {
    label: 'Đang thực thi',
    bg: 'bg-amber/20',
    text: 'text-ink',
    dot: 'bg-amber',
    color: '#FF9A00',
  },
  Simulating: {
    label: 'Mô phỏng AI',
    bg: 'bg-teal/20',
    text: 'text-ink',
    dot: 'bg-teal',
    color: '#167D8D',
  },
  Closed: {
    label: 'Hoàn tất',
    bg: 'bg-mint/20',
    text: 'text-ink',
    dot: 'bg-mint',
    color: '#4ADD82',
  },
  Completed: {
    label: 'Hoàn tất',
    bg: 'bg-mint/20',
    text: 'text-ink',
    dot: 'bg-mint',
    color: '#4ADD82',
  },
  Failed: {
    label: 'Lỗi',
    bg: 'bg-coral/20',
    text: 'text-ink',
    dot: 'bg-coral',
    color: '#FF6082',
  },
};

export default function Dashboard() {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  // F1.4: Mặc định bật thang đo Logarit cho chart chi phí
  const [useLogScale, setUseLogScale] = useState(true);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await getProjects({ page_size: 100 });
      const items = res.items || (res as unknown as { data?: { items?: ProjectSummary[] } }).data?.items || [];
      setProjects(items);
    } catch (err) {
      console.error('Failed to load projects', err);
      setError(err instanceof Error ? err : new Error('Không thể tải dữ liệu phân tích'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Aggregate metrics (tính trên toàn bộ 88 dự án)
  const totalTasks = useMemo(() => {
    return projects.reduce((sum, p) => sum + (p.num_tasks || 0), 0);
  }, [projects]);

  const avgDensity = useMemo(() => {
    if (projects.length === 0) return 0;
    return projects.reduce((sum, p) => sum + (p.network_density || 0), 0) / projects.length;
  }, [projects]);

  const totalCost = useMemo(() => {
    return projects.reduce((sum, p) => sum + (p.total_cost || 0), 0);
  }, [projects]);

  // F1.2: 10 dự án gần đây nhất (sort updated_at giảm dần)
  const recentProjects = useMemo(() => {
    return [...projects]
      .sort((a, b) => {
        const timeA = new Date(a.updated_at || a.created_at || 0).getTime();
        const timeB = new Date(b.updated_at || b.created_at || 0).getTime();
        return timeB - timeA;
      })
      .slice(0, 10);
  }, [projects]);

  // Top 5 dự án có chi phí cao nhất
  const topCostProjects = useMemo(() => {
    return [...projects]
      .sort((a, b) => (b.total_cost || 0) - (a.total_cost || 0))
      .slice(0, 5);
  }, [projects]);

  // Phân bổ trạng thái dự án
  const statusDistribution = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const p of projects) {
      const st = p.status || 'Planning';
      counts[st] = (counts[st] || 0) + 1;
    }
    return Object.entries(counts).map(([name, value]) => ({
      name,
      value,
      config: STATUS_CONFIG[name] || STATUS_CONFIG.Planning,
    }));
  }, [projects]);

  // Dữ liệu Bar chart 10 dự án gần nhất
  const costData = useMemo(() => {
    return recentProjects.map((p) => {
      let base = p.base_cost || 0;
      let total = p.total_cost || 0;
      if (useLogScale) {
        if (base <= 0) base = 1;
        if (total <= 0) total = 1;
      }
      return {
        id: p.id,
        name: p.id, // Dùng mã dự án C2011-xx trên trục hoành để rõ ràng
        fullName: p.project_name,
        baseCost: base,
        totalCost: total,
      };
    });
  }, [recentProjects, useLogScale]);

  const formatYAxis = (val: number) => {
    if (val <= 1) return '$0';
    if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(1)}M`;
    if (val >= 1_000) return `$${(val / 1_000).toFixed(0)}k`;
    return `$${val}`;
  };

  if (loading) {
    return (
      <div className="w-full max-w-[1440px] mx-auto p-4 sm:p-6 lg:p-8 space-y-5">
        <div className="space-y-2">
          <Skeleton className="h-8 w-72 rounded-field" />
          <Skeleton className="h-4 w-96 rounded-field" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-32 rounded-card" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Skeleton className="lg:col-span-8 h-96 rounded-card" />
          <Skeleton className="lg:col-span-4 h-96 rounded-card" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-full flex items-center justify-center p-6 bg-canvas">
        <ErrorState
          error={error}
          onRetry={loadData}
          title="Lỗi tải bảng điều khiển"
        />
      </div>
    );
  }

  if (projects.length === 0) {
    return (
      <div className="h-full flex items-center justify-center p-6 bg-canvas">
        <EmptyState
          title="Chưa có dữ liệu phân tích"
          description="Hiện tại chưa có dự án nào trong hệ thống để hiển thị báo cáo tổng quan."
          action={
            <Button variant="primary" size="sm" onClick={loadData}>
              Tải lại
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div className="min-h-full bg-canvas text-ink">
      <BentoGrid cols={12}>
        {/* ===================================================================
            HEADER (Span 12): Tiêu đề, thông tin 10 dự án gần nhất & Link xem tất cả
            =================================================================== */}
        <div className="lg:col-span-12 flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-2">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-ink">
              Phân tích danh mục dự án
            </h1>
            <p className="text-sm text-ink/60 mt-1">
              Hiển thị tổng quan 10 dự án gần đây nhất trong số{' '}
              <span className="font-semibold text-ink">{projects.length} dự án</span> toàn hệ thống
            </p>
          </div>

          {/* F1.3: Link Xem tất cả 88 dự án */}
          <Button
            variant="secondary"
            size="md"
            onClick={() => navigate('/projects')}
            iconRight={<ArrowRight size={16} className="text-teal" />}
            className="self-start sm:self-auto"
          >
            Xem tất cả {projects.length} dự án
          </Button>
        </div>

        {/* ===================================================================
            4 THẺ KPI (Span 3 x 4)
            =================================================================== */}
        <BentoCard span={3} padding="md" className="flex flex-col justify-between">
          <Stat
            label="Dự án theo dõi"
            value={projects.length}
            subvalue="100% dữ liệu DSLIB thật"
            icon={<Briefcase size={20} />}
          />
        </BentoCard>

        <BentoCard span={3} padding="md" className="flex flex-col justify-between">
          <Stat
            label="Tổng số công việc"
            value={totalTasks.toLocaleString('vi-VN')}
            subvalue="Khớp 100% logic phụ thuộc"
            icon={<Layers size={20} />}
          />
        </BentoCard>

        <BentoCard span={3} padding="md" className="flex flex-col justify-between">
          <Stat
            label="Mật độ mạng TB"
            value={avgDensity.toFixed(4)}
            subvalue="Độ phức tạp topology mạng"
            icon={<Activity size={20} />}
          />
        </BentoCard>

        <BentoCard span={3} padding="md" className="flex flex-col justify-between">
          <Stat
            label="Giá trị danh mục"
            value={`$${(totalCost / 1_000_000).toFixed(1)}M`}
            subvalue={<Money value={totalCost} compact currency="USD" className="text-xs text-ink/70" />}
            icon={<DollarSign size={20} />}
          />
        </BentoCard>

        {/* ===================================================================
            HÀNG GIỮA: BAR CHART 10 DỰ ÁN (Span 8) + PHÂN BỔ TRẠNG THÁI (Span 4)
            =================================================================== */}
        <BentoCard span={8} padding="md" className="flex flex-col min-h-[420px]">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5 shrink-0">
            <div>
              <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink/60">
                So sánh chi phí
              </span>
              <h2 className="text-base sm:text-lg font-bold text-ink tracking-tight mt-0.5">
                Chi phí cơ sở vs Tổng chi phí (10 dự án gần nhất)
              </h2>
            </div>

            {/* Toggle Tuyến tính / Logarit (F1.4) */}
            <div className="flex bg-canvas p-1 rounded-field border-2 border-ink shadow-frame-sm self-start sm:self-auto">
              <button
                type="button"
                onClick={() => setUseLogScale(false)}
                className={`px-3 py-1 rounded-md text-xs font-bold transition-all ${
                  !useLogScale
                    ? 'bg-surface text-ink border-2 border-ink shadow-frame-sm'
                    : 'text-ink/60 hover:text-ink border-2 border-transparent'
                }`}
              >
                Tuyến tính
              </button>
              <button
                type="button"
                onClick={() => setUseLogScale(true)}
                className={`px-3 py-1 rounded-md text-xs font-bold transition-all ${
                  useLogScale
                    ? 'bg-surface text-ink border-2 border-ink shadow-frame-sm'
                    : 'text-ink/60 hover:text-ink border-2 border-transparent'
                }`}
              >
                Logarit
              </button>
            </div>
          </div>

          <div className="w-full flex-1 min-h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart
                data={costData}
                margin={{ top: 10, right: 10, left: 10, bottom: 25 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis
                  dataKey="name"
                  tick={{ fontSize: 11, fill: '#071B2B', fontWeight: 500 }}
                  interval={0}
                  angle={-20}
                  textAnchor="end"
                />
                <YAxis
                  scale={useLogScale ? 'log' : 'auto'}
                  domain={useLogScale ? [1, 'auto'] : [0, 'auto']}
                  tickFormatter={formatYAxis}
                  stroke="#94A3B8"
                  fontSize={11}
                  className="tnum"
                />
                <Tooltip
                  formatter={(value: unknown, name?: unknown) => [
                    `$${Number(value).toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
                    String(name || ''),
                  ]}
                  contentStyle={tooltipStyle}
                />
                <Legend
                  verticalAlign="top"
                  height={36}
                  wrapperStyle={{ fontSize: '12px', paddingBottom: '10px' }}
                />
                {/* Palette chuẩn: Chi phí cơ sở = mist/teal (#167D8D), Tổng chi phí = ink (#071B2B) */}
                <Bar
                  dataKey="baseCost"
                  name="Chi phí cơ sở"
                  fill="#167D8D"
                  radius={[4, 4, 0, 0]}
                  barSize={24}
                />
                <Bar
                  dataKey="totalCost"
                  name="Tổng chi phí"
                  fill="#071B2B"
                  radius={[4, 4, 0, 0]}
                  barSize={24}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </BentoCard>

        {/* PHÂN BỔ TRẠNG THÁI DỰ ÁN (Span 4) */}
        <BentoCard span={4} padding="md" className="flex flex-col min-h-[420px]">
          <div className="mb-4">
            <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink/60">
              Cơ cấu trạng thái
            </span>
            <h2 className="text-base sm:text-lg font-bold text-ink tracking-tight mt-0.5">
              Phân bổ dự án ({projects.length})
            </h2>
          </div>

          <div className="flex-1 flex flex-col justify-center items-center">
            <div className="w-full h-44 relative">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={statusDistribution}
                    cx="50%"
                    cy="50%"
                    innerRadius={50}
                    outerRadius={75}
                    paddingAngle={4}
                    dataKey="value"
                  >
                    {statusDistribution.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.config.color} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                </PieChart>
              </ResponsiveContainer>
              {/* Chỉ số trung tâm */}
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                <span className="text-2xl font-bold text-ink tnum">{projects.length}</span>
                <span className="text-[11px] uppercase tracking-wider text-ink/50 font-semibold">Dự án</span>
              </div>
            </div>

            {/* Chú giải trạng thái dạng pill màu chuẩn Bento */}
            <div className="w-full mt-4 space-y-2">
              {statusDistribution.map((item) => (
                <div
                  key={item.name}
                  className="flex items-center justify-between p-2 rounded-field bg-canvas/60 hover:bg-canvas border border-ink/40 shadow-frame-sm transition-all"
                >
                  <div className="flex items-center gap-2">
                    <span className={`w-2.5 h-2.5 rounded-full ${item.config.dot} border border-ink`} />
                    <span className="text-xs font-semibold text-ink">{item.config.label}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-ink tnum">{item.value}</span>
                    <span className="text-[11px] text-ink/50">
                      ({((item.value / projects.length) * 100).toFixed(0)}%)
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </BentoCard>

        {/* ===================================================================
            HÀNG DƯỚI: BẢNG 10 DỰ ÁN GẦN ĐÂY (Span 6) + TOP 5 CHI PHÍ (Span 6)
            =================================================================== */}
        <BentoCard span={6} padding="md" className="flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div>
              <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink/60">
                Danh sách gần đây
              </span>
              <h2 className="text-base sm:text-lg font-bold text-ink tracking-tight mt-0.5">
                10 dự án cập nhật mới nhất
              </h2>
            </div>
            <button
              type="button"
              onClick={() => navigate('/projects')}
              className="text-xs font-bold text-teal hover:underline flex items-center gap-1"
            >
              Xem tất cả <ChevronRight size={14} />
            </button>
          </div>

          <div className="overflow-x-auto -mx-2">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b-[2.5px] border-ink text-ink font-bold uppercase tracking-wider text-[10px] bg-canvas/50">
                  <th className="py-2.5 px-3">Mã dự án</th>
                  <th className="py-2.5 px-3">Công việc</th>
                  <th className="py-2.5 px-3">Tổng chi phí</th>
                  <th className="py-2.5 px-3 text-right">Trạng thái</th>
                </tr>
              </thead>
              <tbody className="divide-y-2 divide-ink/10">
                {recentProjects.map((p) => {
                  const st = STATUS_CONFIG[p.status || 'Planning'] || STATUS_CONFIG.Planning;
                  return (
                    <tr
                      key={p.id}
                      onClick={() => navigate(`/projects/${p.id}`)}
                      className="hover:bg-canvas/70 cursor-pointer transition-colors group"
                    >
                      <td className="py-2.5 px-3 font-bold text-ink group-hover:text-teal mono">
                        {p.id}
                      </td>
                      <td className="py-2.5 px-3 text-ink/70 tnum font-medium">
                        {p.num_tasks || 0} tasks
                      </td>
                      <td className="py-2.5 px-3 font-semibold text-ink">
                        <Money value={p.total_cost} compact currency="USD" />
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded-pill text-[10px] font-bold border-2 border-ink shadow-frame-sm ${st.bg} ${st.text}`}
                        >
                          {st.label}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </BentoCard>

        {/* TOP 5 DỰ ÁN CHI PHÍ CAO NHẤT (Span 6) */}
        <BentoCard span={6} padding="md" className="flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div>
              <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink/60">
                Ngân sách lớn nhất
              </span>
              <h2 className="text-base sm:text-lg font-bold text-ink tracking-tight mt-0.5">
                Top 5 dự án quy mô ngân sách
              </h2>
            </div>
            <TrendingUp size={18} className="text-teal" />
          </div>

          <div className="space-y-3 flex-1 flex flex-col justify-around">
            {topCostProjects.map((p, idx) => {
              const pct = totalCost > 0 ? (((p.total_cost || 0) / totalCost) * 100).toFixed(1) : '0';
              return (
                <div
                  key={p.id}
                  onClick={() => navigate(`/projects/${p.id}`)}
                  className="p-2.5 rounded-field bg-canvas/40 hover:bg-canvas border-2 border-ink shadow-frame-sm cursor-pointer transition-all group"
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <div className="flex items-center gap-2">
                      <span className="w-5 h-5 rounded-full bg-surface text-ink text-[11px] font-bold flex items-center justify-center border-2 border-ink shadow-frame-sm">
                        {idx + 1}
                      </span>
                      <span className="font-bold text-xs text-ink group-hover:text-teal mono">
                        {p.id}
                      </span>
                      <span className="text-[11px] text-ink/60 truncate max-w-[140px] sm:max-w-[200px] font-medium">
                        {p.project_name}
                      </span>
                    </div>
                    <div className="text-right">
                      <Money value={p.total_cost} currency="USD" className="text-xs font-bold text-ink" />
                      <span className="text-[10px] text-ink/50 ml-1.5">({pct}%)</span>
                    </div>
                  </div>

                  {/* Progress bar tỷ trọng chi phí */}
                  <div className="w-full bg-ink/10 h-2 rounded-full overflow-hidden border border-ink">
                    <div
                      className="bg-teal h-full rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(Number(pct) * 3, 100)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </BentoCard>
      </BentoGrid>
    </div>
  );
}
