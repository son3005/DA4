import React, { useState, useEffect } from 'react';
import { X, Clock, Plus } from 'lucide-react';

export const TimeInput = ({ value, onChange }: { value: string; onChange: (v: string) => void }) => {
  const parts = value ? value.split(':') : ['08', '00'];
  const [hour, setHour] = useState(parts[0] || '08');
  const [minute, setMinute] = useState(parts[1] || '00');

  useEffect(() => {
    const p = value ? value.split(':') : ['08', '00'];
    setHour(p[0]);
    setMinute(p[1]);
  }, [value]);

  const handleBlur = () => {
    let h = parseInt(hour || '0');
    let m = parseInt(minute || '0');
    if (isNaN(h)) h = 0;
    if (isNaN(m)) m = 0;
    if (h > 23) h = 23;
    if (m > 59) m = 59;
    const finalH = h.toString().padStart(2, '0');
    const finalM = m.toString().padStart(2, '0');
    setHour(finalH);
    setMinute(finalM);
    onChange(`${finalH}:${finalM}`);
  };

  return (
    <div className="flex items-center justify-center w-full min-w-0 border-2 border-ink rounded-field bg-surface shadow-frame-sm px-1.5 py-1 focus-within:ring-2 focus-within:ring-teal/30 focus-within:border-teal transition-all">
      <input
        type="text"
        value={hour}
        onChange={(e) => setHour(e.target.value.replace(/\D/g, '').slice(0, 2))}
        onBlur={handleBlur}
        className="w-7 text-center text-xs font-bold bg-transparent text-ink border-none !border-0 outline-none focus:outline-none focus:ring-0 !shadow-none p-0 tnum no-frame"
        maxLength={2}
      />
      <span className="text-ink font-bold px-0.5 select-none text-xs pb-0.5">:</span>
      <input
        type="text"
        value={minute}
        onChange={(e) => setMinute(e.target.value.replace(/\D/g, '').slice(0, 2))}
        onBlur={handleBlur}
        className="w-7 text-center text-xs font-bold bg-transparent text-ink border-none !border-0 outline-none focus:outline-none focus:ring-0 !shadow-none p-0 tnum no-frame"
        maxLength={2}
      />
    </div>
  );
};

export interface DayScheduleRowProps {
  day: string;
  intervals: string[];
  onAdd: (start: string, end: string) => void;
  onRemove: (idx: number) => void;
}

export const DayScheduleRow: React.FC<DayScheduleRowProps> = ({ day, intervals, onAdd, onRemove }) => {
  const [start, setStart] = useState('08:00');
  const [end, setEnd] = useState('12:00');

  return (
    <div className="flex flex-col p-4 bg-surface border-2 border-ink rounded-card shadow-frame-sm relative transition-all duration-150 hover:z-10 hover:shadow-frame hover:-translate-y-0.5">
      <div className="font-bold text-ink capitalize mb-3 pb-2 border-b-2 border-ink/20 flex items-center justify-between">
        {day}
        {Array.isArray(intervals) && intervals.length > 0 ? (
          <span className="text-xs bg-teal/10 text-teal px-2 py-0.5 rounded-pill font-bold border border-teal/40">
            {intervals.length} ca
          </span>
        ) : (
          <span className="text-xs bg-canvas text-ink/60 px-2 py-0.5 rounded-pill font-bold border border-ink/30">Nghỉ</span>
        )}
      </div>

      <div className="flex flex-col gap-3 flex-1">
        <div className="flex flex-col gap-2">
          {Array.isArray(intervals) &&
            intervals.map((interval: string, idx: number) => (
              <div
                key={idx}
                className="bg-teal/10 border-2 border-ink px-3 py-1.5 rounded-field text-xs font-bold text-teal flex items-center justify-between shadow-frame-sm"
              >
                <div className="flex items-center">
                  <Clock size={13} className="mr-1.5 text-teal" />
                  <span className="mono">{interval}</span>
                </div>
                <button
                  onClick={() => onRemove(idx)}
                  className="text-ink/50 hover:text-coral hover:bg-coral/10 p-1 rounded transition focus:outline-none cursor-pointer"
                  title="Xóa ca làm việc"
                >
                  <X size={13} strokeWidth={2.5} />
                </button>
              </div>
            ))}
          {(!Array.isArray(intervals) || intervals.length === 0) && (
            <div className="flex items-center justify-center py-4 bg-canvas/40 rounded-field border-2 border-dashed border-ink/20">
              <span className="text-xs text-ink/40 italic">Chưa thiết lập ca</span>
            </div>
          )}
        </div>

        <div className="mt-auto pt-3 border-t-2 border-ink/20">
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between gap-1 w-full">
              <TimeInput value={start} onChange={setStart} />
              <span className="text-ink font-bold text-xs">-</span>
              <TimeInput value={end} onChange={setEnd} />
            </div>
            <button
              onClick={() => onAdd(start, end)}
              className="w-full shrink-0 bg-teal hover:bg-teal/90 text-white px-3 py-1.5 rounded-field text-xs font-bold border-2 border-ink shadow-frame-sm transition-all flex items-center justify-center gap-1 cursor-pointer active:translate-x-[1px] active:translate-y-[1px] active:shadow-none"
            >
              <Plus size={13} /> Thêm ca
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DayScheduleRow;
