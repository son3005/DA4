import React from 'react';
import { Sliders, Zap, CheckCircle } from 'lucide-react';

export const SelectionTab = ({
  glpoTargetDate,
  setGlpoTargetDate,
  glpoTargetHour,
  setGlpoTargetHour,
  glpoPenaltyPerDay,
  setGlpoPenaltyPerDay,
  glpoBonusPerDay,
  setGlpoBonusPerDay,
  glpoAddresEfficiency,
  setGlpoAddresEfficiency,
  glpoMcIterations,
  setGlpoMcIterations,
  glpoParetoCount,
  setGlpoParetoCount,
  glpoParetoSort,
  setGlpoParetoSort,
  handleRunAI,
  isGlpoLoading,
  projectData
}: any) => {
  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold text-ink">Cấu hình tham số tối ưu hóa GLPO</h2>
        <p className="text-sm text-ink/60 mt-1.5">Thiết lập ràng buộc tài chính và mục tiêu tiến độ để AI tìm phương án Pareto tối ưu</p>
      </div>

      <div className="bg-surface border-[3px] border-ink rounded-card shadow-frame overflow-hidden">
        <div className="p-6 border-b-[2.5px] border-ink flex items-center justify-between bg-canvas/30">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-teal/10 text-teal rounded-field border-2 border-ink shadow-frame-sm">
              <Sliders size={20} />
            </div>
            <div>
              <h3 className="font-bold text-ink text-base">Thông số đầu vào mô hình</h3>
              <p className="text-xs text-ink/50">Mạng lưới đồ thị dị thể HGT 3-Node + CP-SAT</p>
            </div>
          </div>
          <span className="text-xs text-teal font-bold bg-teal/10 border-2 border-ink shadow-frame-sm px-3 py-1 rounded-pill">
            Hybrid Readout Engine
          </span>
        </div>

        <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-8">
          {/* Time Constraints */}
          <div className="space-y-4">
            <h4 className="font-bold text-sm text-ink border-b-2 border-ink/20 pb-2">1. Ràng buộc tiến độ (Hạn chót)</h4>
            <div>
              <label className="block text-xs font-semibold text-ink/70 mb-1.5">Hạn chót mục tiêu (Target Deadline)</label>
              <div className="flex gap-2">
                <input
                  type="date"
                  value={glpoTargetDate}
                  onChange={e => setGlpoTargetDate(e.target.value)}
                  className="w-3/5 border-[2.5px] border-ink rounded-field px-3 py-2 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition text-ink shadow-frame-sm"
                />
                <select
                  value={glpoTargetHour}
                  onChange={e => setGlpoTargetHour(e.target.value)}
                  className="w-2/5 border-[2.5px] border-ink rounded-field px-3 py-2 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition bg-surface text-ink cursor-pointer shadow-frame-sm"
                >
                  {Array.from({ length: 24 }, (_, i) => {
                    const h = i < 10 ? `0${i}` : `${i}`;
                    return <option key={h} value={`${h}:00`}>{h}:00</option>;
                  })}
                </select>
              </div>
            </div>
          </div>

          {/* Financial Constraints */}
          <div className="space-y-4">
            <h4 className="font-bold text-sm text-ink border-b border-ink/10 pb-2">2. Ràng buộc tài chính & Thưởng/Phạt</h4>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-ink/70 mb-1.5">Phạt trễ hạn ($/ngày)</label>
                <div className="relative">
                  <span className="absolute left-3 top-1/2 -translate-y-1/2 text-coral font-bold text-sm">$</span>
                  <input
                    type="number" step="50" min="0"
                    value={glpoPenaltyPerDay}
                    onChange={e => setGlpoPenaltyPerDay(Number(e.target.value))}
                    className="w-full border border-coral/30 rounded-field pl-7 pr-3 py-2 text-sm font-bold text-coral focus:outline-none focus:ring-2 focus:ring-coral/20 focus:border-coral transition bg-coral/5 tnum"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink/70 mb-1.5">Thưởng về sớm ($/ngày)</label>
                <div className="relative">
                  <span className="absolute left-3 top-1/2 -translate-y-1/2 text-teal font-bold text-sm">$</span>
                  <input
                    type="number" step="50" min="0"
                    value={glpoBonusPerDay}
                    onChange={e => setGlpoBonusPerDay(Number(e.target.value))}
                    className="w-full border border-teal/30 rounded-field pl-7 pr-3 py-2 text-sm font-bold text-teal focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition bg-teal/5 tnum"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Algorithm Configuration */}
          <div className="md:col-span-2 space-y-4">
            <h4 className="font-bold text-sm text-ink border-b border-ink/10 pb-2">3. Cấu hình thuật toán tối ưu</h4>
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
              <div>
                <label className="block text-xs font-semibold text-ink/70 mb-1.5">Số lần chạy Monte Carlo</label>
                <input
                  type="number" step="100" min="100"
                  value={glpoMcIterations}
                  onChange={e => setGlpoMcIterations(Math.max(1, Number(e.target.value)))}
                  className="w-full border border-ink/15 rounded-field px-3 py-2 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition text-ink tnum"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink/70 mb-1.5">Số phương án Pareto tối đa</label>
                <input
                  type="number" step="1" min="1" max="50"
                  value={glpoParetoCount}
                  onChange={e => setGlpoParetoCount(Math.max(1, Number(e.target.value)))}
                  className="w-full border border-ink/15 rounded-field px-3 py-2 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition text-ink tnum"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink/70 mb-1.5">Hiệu quả thêm nguồn lực</label>
                <input
                  type="number" step="0.05" min="0" max="1"
                  value={glpoAddresEfficiency}
                  onChange={e => setGlpoAddresEfficiency(Math.min(1, Math.max(0, Number(e.target.value))))}
                  className="w-full border border-ink/15 rounded-field px-3 py-2 text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal"
                />
                <p className="text-[10px] text-ink/45 mt-1">0.7 = 1 người thêm đóng góp 70%</p>
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink/70 mb-1.5">Mục tiêu ưu tiên sắp xếp</label>
                <select
                  value={glpoParetoSort}
                  onChange={e => setGlpoParetoSort(e.target.value)}
                  className="w-full border border-ink/15 rounded-field px-3 py-2 text-sm font-semibold bg-surface focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal transition text-ink cursor-pointer"
                >
                  <option value="makespan_hours">Tối thiểu thời gian (Makespan)</option>
                  <option value="total_cost">Tối thiểu tổng chi phí ròng</option>
                  <option value="risk_score">Tối thiểu điểm rủi ro</option>
                </select>
              </div>
            </div>
          </div>
        </div>

        <div className="p-6 bg-canvas/40 border-t-[2.5px] border-ink flex justify-center">
          <button
            onClick={handleRunAI}
            disabled={isGlpoLoading || projectData?.status === 'Simulating'}
            className="bg-teal hover:bg-teal/90 disabled:opacity-50 text-white px-8 py-3 rounded-field text-sm font-bold border-[2.5px] border-ink shadow-frame hover:shadow-frame-hover active:translate-x-[1.5px] active:translate-y-[1.5px] active:shadow-none transition-all flex items-center justify-center w-full max-w-sm gap-2 cursor-pointer"
          >
            {isGlpoLoading || projectData?.status === 'Simulating' ? (
              <div className="flex items-center gap-2.5">
                <div className="animate-spin rounded-pill h-4 w-4 border-2 border-white border-t-transparent"></div>
                ĐANG CHẠY MÔ PHỎNG...
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Zap size={18} />
                CHẠY TỐI ƯU HÓA GLPO
              </div>
            )}
          </button>
        </div>
      </div>
      
      <div className="bg-mist/30 border-[2.5px] border-ink rounded-card p-4 flex items-start gap-3 shadow-frame">
        <CheckCircle className="text-teal shrink-0 mt-0.5" size={18} />
        <div>
          <h4 className="font-bold text-ink text-sm">Hướng dẫn vận hành</h4>
          <p className="text-xs text-ink/70 mt-1 leading-relaxed">
            Sau khi điều chỉnh các thông số thưởng/phạt và bấm "Chạy tối ưu hóa GLPO", hệ thống sẽ tự động tổng hợp dữ liệu, 
            sử dụng mô hình HGT 3-Node để dự báo và tối ưu hóa đa mục tiêu bằng giải thuật CP-SAT.
          </p>
        </div>
      </div>
    </div>
  );
};

export default SelectionTab;
