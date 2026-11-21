import React, { useState, useEffect } from 'react';
import { X, Calendar, Plus, Save, Clock } from 'lucide-react';
import { createTimeConstraint, updateTimeConstraint, getTimeConstraint } from '../services/constraints';
import type { TimeConstraint } from '../types/api';
import { useToast } from './ui/Toast';
import DayScheduleRow from './time/DayScheduleRow';

interface TimeManagerModalProps {
  isOpen: boolean;
  onClose: (refresh?: boolean) => void;
  projectId: number | string;
  initialTimeConstraint?: TimeConstraint | null;
  projectData?: unknown;
}

const DEFAULT_SCHEDULE = {
  monday: [],
  tuesday: [],
  wednesday: [],
  thursday: [],
  friday: [],
  saturday: [],
  sunday: []
};

const DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];

const normalizeWeeklySchedule = (rawSchedule: unknown): Record<string, string[]> => {
  const result: Record<string, string[]> = {
    monday: [],
    tuesday: [],
    wednesday: [],
    thursday: [],
    friday: [],
    saturday: [],
    sunday: []
  };

  if (!rawSchedule || typeof rawSchedule !== 'object') return result;
  const sched = rawSchedule as Record<string, unknown>;

  // Trường hợp 1: Có cấu trúc working_days hoặc working_hours / daily_shifts từ dataset
  if (Array.isArray(sched.working_days) || Array.isArray(sched.daily_shifts) || Array.isArray(sched.working_hours)) {
    const rawWorkingDays = Array.isArray(sched.working_days) ? sched.working_days : [];
    const workingSet = new Set<string>();
    rawWorkingDays.forEach((item: unknown) => {
      if (typeof item === 'string') {
        workingSet.add(item.trim().toLowerCase());
      } else if (item && typeof item === 'object') {
        const obj = item as { day?: string; work?: string | boolean };
        if (obj.day && (obj.work === 'Yes' || obj.work === 'true' || obj.work === true)) {
          workingSet.add(obj.day.trim().toLowerCase());
        }
      }
    });

    // Trích xuất ca làm việc (working_hours hoặc daily_shifts)
    let intervals: string[] = [];
    if (Array.isArray(sched.working_hours) && sched.working_hours.length > 0) {
      const workRanges: Array<[number, number]> = [];
      sched.working_hours.forEach((wh: unknown) => {
        const obj = wh as { range?: string; work?: string | boolean };
        if (obj && (obj.work === 'Yes' || obj.work === 'true' || obj.work === true) && obj.range) {
          const parts = obj.range.split('-').map((s) => s.trim());
          if (parts.length === 2) {
            const startH = Number(parts[0].split(':')[0]);
            const endH = Number(parts[1].split(':')[0]);
            if (!isNaN(startH) && !isNaN(endH)) {
              workRanges.push([startH, endH]);
            }
          }
        }
      });
      if (workRanges.length > 0) {
        workRanges.sort((a, b) => a[0] - b[0]);
        const merged: Array<[number, number]> = [];
        let curr = workRanges[0];
        for (let i = 1; i < workRanges.length; i++) {
          if (workRanges[i][0] === curr[1]) {
            curr = [curr[0], workRanges[i][1]];
          } else {
            merged.push(curr);
            curr = workRanges[i];
          }
        }
        merged.push(curr);
        intervals = merged.map(
          ([s, e]) => `${String(s).padStart(2, '0')}:00-${String(e).padStart(2, '0')}:00`
        );
      }
    } else if (Array.isArray(sched.daily_shifts) && sched.daily_shifts.length > 0) {
      intervals = (sched.daily_shifts as Array<Record<string, unknown>>)
        .map((shift) => {
          const start = String(
            shift.start_time ||
            (shift.start_h !== undefined ? `${String(Math.floor(Number(shift.start_h))).padStart(2, '0')}:00` : '08:00')
          );
          const end = String(
            shift.end_time ||
            (shift.end_h !== undefined ? `${String(Math.floor(Number(shift.end_h))).padStart(2, '0')}:00` : '17:00')
          );
          return `${start}-${end}`;
        })
        .filter(Boolean);
    } else {
      intervals = ['08:00-12:00', '13:00-17:00'];
    }

    DAYS.forEach((day) => {
      const isWork = workingSet.size > 0 ? workingSet.has(day) : (day !== 'saturday' && day !== 'sunday');
      if (isWork) {
        result[day] = [...intervals];
      }
    });

    return result;
  }

  // Trường hợp 2: Cấu trúc per-day
  DAYS.forEach((day) => {
    const titleKey = day.charAt(0).toUpperCase() + day.slice(1);
    const dayData = sched[day] !== undefined ? sched[day] : sched[titleKey];

    if (!dayData) return;

    if (Array.isArray(dayData)) {
      result[day] = dayData.map((item: unknown) => {
        if (typeof item === 'string') return item;
        const it = item as { start_time?: string; end_time?: string } | null;
        if (it && it.start_time && it.end_time) return `${it.start_time}-${it.end_time}`;
        return String(item);
      });
    } else if (typeof dayData === 'object' && dayData !== null) {
      const dayObj = dayData as Record<string, unknown>;
      const shifts = dayObj.shifts || [];
      if (Array.isArray(shifts) && shifts.length > 0) {
        result[day] = shifts.map((s: unknown) => {
          if (typeof s === 'string') return s;
          const shiftObj = s as { start_time?: string; start?: string; end_time?: string; end?: string } | null;
          const start = shiftObj?.start_time || shiftObj?.start || '08:00';
          const end = shiftObj?.end_time || shiftObj?.end || '12:00';
          return `${start}-${end}`;
        });
      } else if (dayObj.work === true || Number(dayObj.hours) > 0) {
        const hrs = Number(dayObj.hours) || 8;
        if (hrs === 8) {
          result[day] = ['08:00-12:00', '13:00-17:00'];
        } else {
          result[day] = [`08:00-${String(8 + Math.floor(hrs)).padStart(2, '0')}:00`];
        }
      }
    }
  });

  return result;
};

const TimeManagerModal: React.FC<TimeManagerModalProps> = ({
  isOpen,
  onClose,
  projectId,
  initialTimeConstraint,
}) => {
  const toast = useToast();
  const [weeklySchedule, setWeeklySchedule] = useState<Record<string, string[]>>(DEFAULT_SCHEDULE);
  const [holidays, setHolidays] = useState<string[]>([]);
  const [newHoliday, setNewHoliday] = useState('');
  const [saving, setSaving] = useState(false);
  const [currentTimeConstraintId, setCurrentTimeConstraintId] = useState<number | string | null>(
    initialTimeConstraint?.id ?? null
  );

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (!isOpen) return;

    if (initialTimeConstraint) {
      setWeeklySchedule(normalizeWeeklySchedule(initialTimeConstraint.weekly_schedule));
      setHolidays((initialTimeConstraint.holidays_list as string[]) || []);
      setCurrentTimeConstraintId(initialTimeConstraint.id ?? null);
    } else {
      setWeeklySchedule(DEFAULT_SCHEDULE);
      setHolidays([]);
      setCurrentTimeConstraintId(null);
    }

    if (projectId) {
      getTimeConstraint(projectId)
        .then((tc) => {
          if (tc) {
            setWeeklySchedule(normalizeWeeklySchedule(tc.weekly_schedule));
            setHolidays((tc.holidays_list as string[]) || []);
            setCurrentTimeConstraintId(tc.id ?? null);
          }
        })
        .catch((err) => {
          console.warn('Could not fetch fresh time constraint, fallback to initial:', err);
        });
    }
  }, [isOpen, projectId, initialTimeConstraint]);

  // Calculate total weekly working hours dynamically from shift intervals
  const totalWeeklyHours = React.useMemo(() => {
    let sum = 0;
    DAYS.forEach((day) => {
      const intervals = weeklySchedule[day] || [];
      intervals.forEach((inv: string) => {
        const parts = inv.split('-');
        if (parts.length === 2) {
          const [sH, sM] = parts[0].split(':').map(Number);
          const [eH, eM] = parts[1].split(':').map(Number);
          const startMin = (sH || 0) * 60 + (sM || 0);
          let endMin = (eH || 0) * 60 + (eM || 0);
          if (endMin < startMin) endMin += 24 * 60; // night shift overlap
          sum += (endMin - startMin) / 60;
        }
      });
    });
    return Number(sum.toFixed(1));
  }, [weeklySchedule]);

  if (!isOpen) return null;

  const handleSave = async () => {
    try {
      setSaving(true);
      const workingDays: string[] = [];
      const shiftMap = new Map<string, { start_time: string; end_time: string; hours: number }>();

      DAYS.forEach((day) => {
        const intervals = weeklySchedule[day] || [];
        if (intervals.length > 0) {
          const capitalized = day.charAt(0).toUpperCase() + day.slice(1);
          workingDays.push(capitalized);

          intervals.forEach((inv: string) => {
            const parts = inv.split('-');
            if (parts.length === 2 && !shiftMap.has(inv)) {
              const [sH, sM] = parts[0].split(':').map(Number);
              const [eH, eM] = parts[1].split(':').map(Number);
              let diffHours = eH - sH + (eM - sM) / 60;
              if (diffHours < 0) diffHours += 24;
              shiftMap.set(inv, {
                start_time: parts[0],
                end_time: parts[1],
                hours: Number(diffHours.toFixed(2)),
              });
            }
          });
        }
      });

      const dailyShifts = Array.from(shiftMap.values());
      const hoursPerDay =
        workingDays.length > 0 ? Number((totalWeeklyHours / workingDays.length).toFixed(2)) : 0;

      const payload = {
        weekly_schedule: {
          ...weeklySchedule,
          working_days: workingDays,
          daily_shifts: dailyShifts,
          hours_per_day: hoursPerDay,
          hours_per_week: totalWeeklyHours,
        },
        holidays_list: holidays,
      };

      if (currentTimeConstraintId || initialTimeConstraint?.id) {
        await updateTimeConstraint(projectId, payload);
      } else {
        await createTimeConstraint(projectId, payload);
      }

      toast.success('Đã lưu lịch làm việc thành công');
      onClose(true);
    } catch (err) {
      toast.error('Không thể lưu lịch làm việc: ' + (err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleAddHoliday = () => {
    if (newHoliday && !holidays.includes(newHoliday)) {
      setHolidays([...holidays, newHoliday]);
      setNewHoliday('');
    }
  };

  const removeHoliday = (h: string) => {
    setHolidays(holidays.filter((x) => x !== h));
  };

  const addSchedule = (day: string, start: string, end: string) => {
    if (!start || !end) return;

    const parseTime = (t: string) => {
      const [h, m] = t.split(':').map(Number);
      return h * 60 + (m || 0);
    };

    const startMins = parseTime(start);
    const endMins = parseTime(end);

    if (startMins >= endMins) {
      toast.error('Ca làm việc không hợp lệ: Thời gian kết thúc phải sau thời gian bắt đầu.');
      return;
    }

    const current = weeklySchedule[day] || [];

    // Check for overlaps
    for (const inv of current) {
      const [invS, invE] = inv.split('-');
      const invStartMins = parseTime(invS);
      const invEndMins = parseTime(invE);

      if (startMins < invEndMins && endMins > invStartMins) {
        toast.error(`Trùng lặp ca làm việc: Khung giờ này bị chồng lấn với ca đã có (${inv}).`);
        return;
      }
    }

    const interval = `${start}-${end}`;
    const newShifts = [...current, interval].sort((a, b) => {
      return parseTime(a.split('-')[0]) - parseTime(b.split('-')[0]);
    });

    setWeeklySchedule({ ...weeklySchedule, [day]: newShifts });
  };

  const removeSchedule = (day: string, index: number) => {
    const newArr = [...(weeklySchedule[day] || [])];
    newArr.splice(index, 1);
    setWeeklySchedule({ ...weeklySchedule, [day]: newArr });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/60 backdrop-blur-sm p-4 font-sans">
      <div className="bg-surface w-full max-w-6xl rounded-card shadow-frame-lg border-[4px] border-ink flex flex-col max-h-[95vh] h-full overflow-hidden">
        <div className="px-6 py-4 border-b-[3px] border-ink flex justify-between items-center bg-canvas/60 shrink-0">
          <div className="flex items-center">
            <div className="bg-teal/10 text-teal p-2.5 rounded-field mr-3 border-2 border-ink shadow-frame-sm">
              <Calendar size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="text-lg font-bold text-ink">Lịch làm việc dự án (Agenda)</h2>
                <span className="text-xs bg-teal/10 text-teal border border-teal/40 px-2.5 py-0.5 rounded-pill font-bold shadow-frame-sm mono">
                  {totalWeeklyHours}h / tuần
                </span>
              </div>
              <p className="text-xs text-ink/50 mt-0.5">
                Cấu hình khung giờ làm việc theo tuần, ngày nghỉ lễ và quy tắc tăng ca.
              </p>
            </div>
          </div>
          <button
            onClick={() => onClose()}
            className="p-1.5 text-ink hover:text-ink bg-surface border-2 border-ink shadow-frame-sm hover:bg-canvas rounded-field transition-all cursor-pointer"
            aria-label="Đóng cửa sổ"
          >
            <X size={20} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 bg-surface custom-scrollbar">
          <div className="grid grid-cols-1 md:grid-cols-5 gap-6">
            <div className="col-span-1 md:col-span-4">
              <h3 className="text-sm font-bold text-ink mb-4 flex items-center">
                <Clock size={16} className="mr-2 text-teal" /> Khung giờ làm việc các ngày trong tuần
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4 gap-4 bg-canvas/30 p-4 rounded-card border-[3px] border-ink shadow-frame">
                {DAYS.map((day) => (
                  <DayScheduleRow
                    key={day}
                    day={day}
                    intervals={weeklySchedule[day] || []}
                    onAdd={(start: string, end: string) => addSchedule(day, start, end)}
                    onRemove={(idx: number) => removeSchedule(day, idx)}
                  />
                ))}
              </div>
            </div>

            <div className="col-span-1 border-t md:border-t-0 md:border-l-[2.5px] border-ink pt-4 md:pt-0 md:pl-6">
              <h3 className="text-sm font-bold text-ink mb-3">Ngày nghỉ lễ</h3>
              <div className="flex flex-col gap-2 mb-4">
                <input
                  type="date"
                  value={newHoliday}
                  onChange={(e) => setNewHoliday(e.target.value)}
                  className="w-full bg-surface border-[2.5px] border-ink rounded-field px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-teal/20 focus:border-teal text-ink font-semibold shadow-frame-sm"
                />
                <button
                  onClick={handleAddHoliday}
                  className="w-full justify-center bg-teal/10 text-teal hover:bg-teal/20 px-3 py-2 rounded-field text-xs font-bold border-2 border-ink shadow-frame-sm flex items-center transition cursor-pointer"
                >
                  <Plus size={14} className="mr-1" /> Thêm ngày nghỉ
                </button>
              </div>

              {holidays.length > 0 ? (
                <div className="flex flex-col gap-2 max-h-60 overflow-y-auto">
                  {holidays.sort().map((h) => (
                    <div
                      key={h}
                      className="bg-canvas border-2 border-ink shadow-frame-sm px-3 py-1.5 rounded-field text-xs font-bold text-ink flex items-center justify-between mono"
                    >
                      {h}
                      <button
                        onClick={() => removeHoliday(h)}
                        className="ml-2 text-ink/40 hover:text-coral transition cursor-pointer"
                      >
                        <X size={14} strokeWidth={2.5} />
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-ink/40 italic">Chưa có ngày nghỉ lễ.</p>
              )}
            </div>
          </div>
        </div>

        <div className="px-6 py-4 border-t-[3px] border-ink flex justify-end gap-3 bg-canvas/40 shrink-0">
          <button
            onClick={() => onClose()}
            className="px-4 py-2 text-xs font-bold text-ink bg-surface border-2 border-ink shadow-frame-sm rounded-field hover:bg-canvas transition-colors cursor-pointer"
          >
            Hủy
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-4 py-2 text-xs font-bold text-white bg-teal hover:bg-teal/90 rounded-field border-2 border-ink shadow-frame-sm transition-colors flex items-center gap-1.5 disabled:opacity-50 cursor-pointer"
          >
            <Save size={15} />
            {saving ? 'Đang lưu...' : 'Lưu lịch làm việc'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default TimeManagerModal;
