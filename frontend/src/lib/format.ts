// ==============================================================================
// FORMATTING UTILITIES (lib/format.ts)
// Định dạng tiền tệ, thời gian, ngày tháng và phần trăm chuẩn tiếng Việt
// ==============================================================================

/**
 * Định dạng số tiền VNĐ hoặc USD chuẩn
 * @param value Số tiền
 * @param currency 'VND' | 'USD' (mặc định VND)
 */
export function formatVND(value: number | null | undefined, currency: 'VND' | 'USD' = 'VND'): string {
  if (value === null || value === undefined || isNaN(value)) {
    return currency === 'VND' ? '0 ₫' : '$0';
  }

  if (currency === 'VND') {
    return new Intl.NumberFormat('vi-VN', {
      style: 'currency',
      currency: 'VND',
      maximumFractionDigits: 0,
    }).format(value);
  }

  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(value);
}

/**
 * Định dạng rút gọn số tiền lớn (ví dụ: 1234567 -> "1,23 Tr ₫")
 * @param value Số tiền
 * @param currency 'VND' | 'USD' (mặc định VND)
 */
export function formatCompact(value: number | null | undefined, currency: 'VND' | 'USD' = 'VND'): string {
  if (value === null || value === undefined || isNaN(value)) {
    return currency === 'VND' ? '0 ₫' : '$0';
  }

  const abs = Math.abs(value);
  const sign = value < 0 ? '-' : '';

  if (currency === 'VND') {
    if (abs >= 1_000_000_000) {
      const num = (abs / 1_000_000_000).toFixed(2).replace('.', ',');
      return `${sign}${num} Tỷ ₫`;
    }
    if (abs >= 1_000_000) {
      const num = (abs / 1_000_000).toFixed(2).replace('.', ',');
      return `${sign}${num} Tr ₫`;
    }
    if (abs >= 1_000) {
      const num = (abs / 1_000).toFixed(1).replace('.', ',');
      return `${sign}${num} k ₫`;
    }
    return `${sign}${Math.round(abs).toLocaleString('vi-VN')} ₫`;
  }

  // Currency USD
  if (abs >= 1_000_000_000) {
    return `${sign}$${(abs / 1_000_000_000).toFixed(2)}B`;
  }
  if (abs >= 1_000_000) {
    return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  }
  if (abs >= 1_000) {
    return `${sign}$${(abs / 1_000).toFixed(1)}k`;
  }
  return `${sign}$${Math.round(abs).toLocaleString('en-US')}`;
}

/**
 * Định dạng số giờ thi công
 * Ví dụ: 1234.5 -> "1.234,5 h"
 */
export function formatHours(hours: number | null | undefined): string {
  if (hours === null || hours === undefined || isNaN(hours)) {
    return '0 h';
  }

  const formatted = new Intl.NumberFormat('vi-VN', {
    maximumFractionDigits: 1,
  }).format(hours);

  return `${formatted} h`;
}

export interface FormatDateTimeOptions {
  timeZone?: string;
  showTimeZone?: boolean;
}

/**
 * Định dạng ngày tháng theo chuẩn dd/MM/yyyy (mặc định múi giờ UTC)
 */
export function formatDate(dateInput: string | Date | null | undefined, timeZone = 'Asia/Ho_Chi_Minh'): string {
  if (!dateInput) return '—';

  const date = typeof dateInput === 'string' ? new Date(dateInput) : dateInput;
  if (isNaN(date.getTime())) return '—';

  return new Intl.DateTimeFormat('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone,
  }).format(date);
}

/**
 * Định dạng ngày giờ đầy đủ theo chuẩn dự án: dd/MM/yyyy HH:mm (GMT+7)
 * Mặc định dùng giờ dự án GMT+7 (dữ liệu baseline trong DB là giờ địa phương),
 * kèm nhãn múi giờ rõ ràng (GMT+7).
 *
 * Ví dụ: "2023-05-01 08:00:00" -> "08:00 01/05/2023 (GMT+7)"
 */
export function formatDateTime(
  dateInput: string | Date | null | undefined,
  options?: FormatDateTimeOptions
): string {
  if (!dateInput) return '—';

  const date = typeof dateInput === 'string' ? new Date(dateInput) : dateInput;
  if (isNaN(date.getTime())) return '—';

  const timeZone = options?.timeZone || 'Asia/Ho_Chi_Minh';
  const zoneLabel = options?.timeZone || 'GMT+7';
  const showTimeZone = options?.showTimeZone ?? true;

  const formatted = new Intl.DateTimeFormat('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone,
  }).format(date);

  if (!showTimeZone) {
    return formatted;
  }

  return `${formatted} (${zoneLabel})`;
}

/**
 * Định dạng tỷ lệ phần trăm
 * Ví dụ: 12.345 -> "12,3%"
 */
export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || isNaN(value)) {
    return '0%';
  }

  const formatted = new Intl.NumberFormat('vi-VN', {
    maximumFractionDigits: 1,
  }).format(value);

  return `${formatted}%`;
}
