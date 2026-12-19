'use client';

import React, { useEffect, useId, useRef } from 'react';
import { AlertCircle, CheckCircle2, LucideIcon, Star, X } from 'lucide-react';
import { humanize } from '@/lib/format';

export function PageHeader({ title, description, action }: {
  title: React.ReactNode; description?: React.ReactNode; action?: React.ReactNode;
}) {
  return (
    <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-[28px] font-bold leading-tight tracking-tight [overflow-wrap:anywhere]">{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-ink-600">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function Section({ title, description, action, children, className = '' }: {
  title: string; description?: string; action?: React.ReactNode; children: React.ReactNode; className?: string;
}) {
  return (
    <section className={className}>
      <div className="mb-4 flex items-end justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold">{title}</h2>
          {description && <p className="text-sm text-ink-600">{description}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

const TONES: Record<string, string> = {
  good: 'bg-pine-100 text-pine-800',
  wait: 'bg-marigold-100 text-marigold-800',
  bad: 'bg-rose-100 text-rose-800',
  info: 'bg-sky-100 text-sky-900',
  quiet: 'bg-ink-100 text-ink-700',
};

const STATUS_TONE: Record<string, keyof typeof TONES> = {
  ACCEPTED: 'good', ACTIVE: 'good', COMPLETED: 'good', CONFIRMED: 'good', OPEN: 'good',
  PENDING: 'wait', SCHEDULED: 'info', BOOKED: 'info',
  REJECTED: 'bad', NO_SHOW: 'bad',
};

export function Badge({ tone = 'quiet', children }: { tone?: string; children: React.ReactNode }) {
  return (
    <span className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-[13px] font-semibold ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const label = status === 'REJECTED' ? 'Declined' : humanize(status);
  return <Badge tone={STATUS_TONE[status] ?? 'quiet'}>{label}</Badge>;
}

export function Alert({ tone, children }: { tone: 'good' | 'bad'; children: React.ReactNode }) {
  const Icon = tone === 'good' ? CheckCircle2 : AlertCircle;
  return (
    <div
      role={tone === 'good' ? 'status' : 'alert'}
      className={`flex items-start gap-2.5 rounded-lg border px-4 py-3 text-sm font-medium ${
        tone === 'good' ? 'border-pine-200 bg-pine-50 text-pine-900' : 'border-rose-200 bg-rose-50 text-rose-900'
      }`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div className="min-w-0 [overflow-wrap:anywhere]">{children}</div>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children, action }: {
  icon: LucideIcon; title: string; children?: React.ReactNode; action?: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-dashed border-ink-300 bg-white/60 px-6 py-12 text-center">
      <Icon className="mx-auto h-7 w-7 text-ink-400" strokeWidth={1.6} aria-hidden />
      <h3 className="mt-3 font-bold">{title}</h3>
      {children && <p className="mx-auto mt-1 max-w-md text-sm text-ink-600">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Loading({ rows = 3, className = 'h-24' }: { rows?: number; className?: string }) {
  return (
    <div role="status" className="space-y-4">
      <span className="sr-only">Loading</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className={`animate-pulse rounded-xl bg-ink-200/60 ${className}`} />
      ))}
    </div>
  );
}

const AVATAR_COLOURS = ['bg-pine-800', 'bg-[#8a4b1f]', 'bg-[#3d4f8a]', 'bg-[#7a3550]', 'bg-[#2f6674]', 'bg-[#5b5a1e]'];

export function Avatar({ name, className = 'h-11 w-11 text-sm' }: { name: string; className?: string }) {
  const words = name.replace(/^(dr|mr|mrs|ms|prof)\.?\s+/i, '').replace(/\(.*\)/, '').trim().split(/\s+/);
  const initials = (words[0]?.[0] ?? '?') + (words.length > 1 ? words[words.length - 1][0] : '');
  const colour = AVATAR_COLOURS[[...name].reduce((sum, c) => sum + c.charCodeAt(0), 0) % AVATAR_COLOURS.length];
  return (
    <span aria-hidden className={`flex shrink-0 items-center justify-center rounded-full font-bold uppercase text-white ${colour} ${className}`}>
      {initials}
    </span>
  );
}

/** One strip of key figures, divided by rules so the numbers read together. */
export function Stats({ items }: { items: { label: string; value: React.ReactNode; note?: React.ReactNode }[] }) {
  return (
    <dl className={`grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-ink-200 bg-ink-200 shadow-card ${items.length === 3 ? 'sm:grid-cols-3' : 'lg:grid-cols-4'}`}>
      {items.map((item, i) => (
        <div key={item.label} className={`bg-white px-5 py-5 ${items.length === 3 && i === 2 ? 'col-span-2 sm:col-span-1' : ''}`}>
          <dt className="text-sm font-medium text-ink-600">{item.label}</dt>
          <dd className="mt-1 text-[32px] font-bold leading-none tracking-tight text-ink-900">{item.value}</dd>
          {item.note && <dd className="mt-2 text-[13px] text-ink-500">{item.note}</dd>}
        </div>
      ))}
    </dl>
  );
}

export function Meter({ value, tone = 'good', label }: { value: number; tone?: 'good' | 'bad'; label: string }) {
  const width = Math.max(0, Math.min(100, value));
  return (
    <div role="meter" aria-label={label} aria-valuenow={Math.round(width)} aria-valuemin={0} aria-valuemax={100}
      className="h-2 w-full overflow-hidden rounded-full bg-ink-100">
      <div className={`h-full rounded-full ${tone === 'bad' ? 'bg-rose-600' : 'bg-pine-600'}`} style={{ width: `${width}%` }} />
    </div>
  );
}

export function Rating({ value, count }: { value?: number | null; count?: number }) {
  if (!count || !value) return <span className="text-sm text-ink-500">No reviews yet</span>;
  return (
    <span className="inline-flex items-center gap-1 text-sm">
      <Star className="h-4 w-4 fill-marigold-400 text-marigold-400" aria-hidden />
      <span className="font-bold text-ink-900">{value.toFixed(1)}</span>
      <span className="text-ink-500">({count} {count === 1 ? 'review' : 'reviews'})</span>
    </span>
  );
}

/** Label directly above its control, joined by id for screen readers. */
export function Field({ label, hint, children }: {
  label: string; hint?: React.ReactNode; children: React.ReactElement<{ id?: string; 'aria-describedby'?: string }>;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="label">{label}</label>
      {React.cloneElement(children, { id, 'aria-describedby': hint ? `${id}-hint` : undefined })}
      {hint && <p id={`${id}-hint`} className="hint">{hint}</p>}
    </div>
  );
}

export function Modal({ title, description, onClose, children, wide = false }: {
  title: string; description?: React.ReactNode; onClose: () => void; children: React.ReactNode; wide?: boolean;
}) {
  const panel = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  const titleId = useId();
  useEffect(() => { close.current = onClose; });

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    const focusable = () => Array.from(
      panel.current?.querySelectorAll<HTMLElement>('input,select,textarea,button,a[href]') ?? [],
    ).filter((element) => !element.hasAttribute('disabled'));
    (panel.current?.querySelector<HTMLElement>('input,select,textarea') ?? panel.current)?.focus();

    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') close.current();
      if (event.key !== 'Tab') return;
      const items = focusable();
      const [first, last] = [items[0], items[items.length - 1]];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    };
    document.addEventListener('keydown', onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = overflow;
      opener?.focus();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-pine-950/50 sm:items-center sm:p-4">
      <div
        ref={panel} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}
        className={`max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white p-6 shadow-raised focus:outline-none sm:rounded-2xl ${wide ? 'max-w-2xl' : 'max-w-lg'}`}
      >
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="text-xl font-bold leading-snug">{title}</h2>
            {description && <p className="mt-1 text-sm text-ink-600">{description}</p>}
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="-mr-2 -mt-1 rounded-lg p-2 text-ink-500 hover:bg-ink-100">
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function FormActions({ children }: { children: React.ReactNode }) {
  return <div className="flex flex-wrap justify-end gap-3 pt-2">{children}</div>;
}
