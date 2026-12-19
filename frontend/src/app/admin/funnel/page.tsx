'use client';

import React, { useEffect, useState } from 'react';
import { Alert, Loading, PageHeader } from '@/components/ui';
import { api } from '@/lib/api';
import { FunnelReport } from '@/types';

const STEP_COLOURS = ['#072720', '#0d4a3c', '#17705a', '#2c8a70', '#f0b13a'];
const STEP_LABELS: Record<string, string> = {
  'Submitted Requests': 'Requests sent',
  'Accepted Allocations': 'Accepted by a mentor',
  'Confirmed Bookings': 'Sessions booked',
  'Completed Sessions': 'Sessions completed',
  'Mentor Reviews Submitted': 'Reviews written',
};

export default function AdminFunnelPage() {
  const [funnel, setFunnel] = useState<FunnelReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getFunnelReport()
      .then(setFunnel)
      .catch(err => setError(err.message || 'This report could not be loaded'))
      .finally(() => setLoading(false));
  }, []);

  const steps = funnel?.steps ?? [];
  const total = steps[0]?.count ?? 0;

  return (
    <>
      <PageHeader title="Mentorship funnel" description="How many requests go on to become a mentorship, a booking, a completed session and a review." />

      {error && <div className="mb-6"><Alert tone="bad">{error}</Alert></div>}

      {loading ? <Loading rows={5} className="h-16" /> : funnel && (
        <ol className="card space-y-1 sm:p-8">
          {steps.map((step, idx) => {
            const share = total ? Math.min(100, (step.count / total) * 100) : 0;
            return (
              <li key={step.step_name}>
                {idx > 0 && (
                  <p className="py-2 text-sm text-ink-600 sm:pl-60">
                    <strong className="font-bold text-ink-900">{Math.round(step.conversion_rate_percent)}%</strong> of the step above
                  </p>
                )}
                <div className="grid items-center gap-x-6 gap-y-1.5 sm:grid-cols-[13.5rem_1fr]">
                  <p className="font-semibold text-ink-900">{STEP_LABELS[step.step_name] ?? step.step_name}</p>
                  <div className="flex items-center gap-3">
                    <div className="h-12 min-w-[4px] rounded-md" style={{ width: `${share * 0.88}%`, background: STEP_COLOURS[idx % STEP_COLOURS.length] }} />
                    <span className="text-2xl font-bold tracking-tight text-ink-900">{step.count}</span>
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
