import type { ExceptionType, TicketStatus } from '../types/contracts';

export function formatUsd(amount: number, decimals = 2): string {
  return `$${amount.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

export function formatUsdPrecise(amount: number): string {
  if (amount === 0) return '$0.0000';
  if (amount < 0.01) return `$${amount.toFixed(6)}`;
  return `$${amount.toFixed(4)}`;
}

export function formatExceptionType(type: ExceptionType): string {
  const labels: Record<ExceptionType, string> = {
    PARTIAL_DELIVERY_OVERBILL: 'Partial delivery overbill',
    PRICE_VARIANCE: 'Unit price variance',
    MISSING_GRN: 'Missing GRN',
    DUPLICATE_INVOICE: 'Duplicate invoice',
    UNORDERED_ITEM: 'Unordered item',
  };
  return labels[type] ?? type;
}

export function formatStatusText(status: TicketStatus): string {
  const map: Record<TicketStatus, string> = {
    OPEN: 'Open',
    ON_HOLD: 'On hold',
    ESCALATED: 'Escalated',
    RESOLVED: 'Resolved',
    AUTO_APPROVED: 'Auto-approved',
  };
  return map[status] ?? status;
}

export function statusTextColor(status: TicketStatus): string {
  switch (status) {
    case 'ESCALATED':
      return 'text-red-700 font-semibold';
    case 'OPEN':
      return 'text-amber-700 font-medium';
    case 'ON_HOLD':
      return 'text-blue-700 font-medium';
    case 'RESOLVED':
    case 'AUTO_APPROVED':
      return 'text-emerald-700 font-medium';
    default:
      return 'text-slate-700';
  }
}

export function formatTimestamp(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatDuration(ms: number): string {
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)}s`;
  return `${Math.round(ms)}ms`;
}
