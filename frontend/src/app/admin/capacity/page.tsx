'use client';

import React, { useEffect, useState } from 'react';
import { Users } from 'lucide-react';
import { Alert, Avatar, Badge, EmptyState, Loading, Meter, PageHeader } from '@/components/ui';
import { MentorCapacityReportItem } from '@/types';
import { api } from '@/lib/api';

export default function AdminCapacityPage() {
  const [capacityData, setCapacityData] = useState<MentorCapacityReportItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getCapacityReport()
      .then(setCapacityData)
      .catch(err => setError(err.message || 'This report could not be loaded'))
      .finally(() => setLoading(false));
  }, []);

  const full = capacityData.filter(m => m.is_at_capacity).length;

  return (
    <>
      <PageHeader
        title="Mentor workload"
        description={loading || error ? 'How many students each mentor has, against the limit they chose.' : `${full} of ${capacityData.length} mentors are at the limit they chose.`}
      />

      {error && <div className="mb-6"><Alert tone="bad">{error}</Alert></div>}

      {loading ? <Loading rows={5} className="h-16" /> : capacityData.length === 0 ? (
        !error && <EmptyState icon={Users} title="No mentors yet">Mentors appear here after they register.</EmptyState>
      ) : (
        <ul className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
          {[...capacityData].sort((a, b) => b.utilization_percent - a.utilization_percent).map(m => (
            <li key={m.mentor_user_id} className="grid grid-cols-[auto_1fr_auto] items-center gap-x-4 gap-y-3 px-5 py-4 sm:grid-cols-[auto_12rem_1fr_7rem]">
              <Avatar name={m.full_name} />
              <div>
                <p className="font-bold text-ink-900">{m.full_name}</p>
                <p className="text-sm text-ink-600">{m.current_active_mentees} of {m.max_active_mentees} students</p>
              </div>
              <div className="order-last col-span-3 sm:order-none sm:col-span-1">
                <Meter value={m.utilization_percent} tone={m.is_at_capacity ? 'bad' : 'good'} label={`${m.full_name} workload`} />
              </div>
              <span className="justify-self-end"><Badge tone={m.is_at_capacity ? 'bad' : 'good'}>{m.is_at_capacity ? 'Full' : 'Has room'}</Badge></span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
