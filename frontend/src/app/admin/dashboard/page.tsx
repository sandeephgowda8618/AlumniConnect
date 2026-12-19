'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Alert, Loading, PageHeader, Section, Stats, Badge } from '@/components/ui';
import { api } from '@/lib/api';
import { PlatformOverviewStats, SkillDemandSupplyItem } from '@/types';

export default function AdminDashboardPage() {
  const [stats, setStats] = useState<PlatformOverviewStats | null>(null);
  const [demandSupply, setDemandSupply] = useState<SkillDemandSupplyItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const [overview, ds] = await Promise.all([
          api.getPlatformOverview(),
          api.getDemandSupply()
        ]);
        setStats(overview);
        setDemandSupply(ds);
      } catch (err: any) {
        setError(err.message || 'The overview could not be loaded');
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const most = Math.max(1, ...demandSupply.flatMap(i => [i.student_demand_count, i.mentor_supply_count]));

  return (
    <>
      <PageHeader
        title="Overview" description="How the mentorship programme is doing."
        action={<Link href="/admin/funnel" className="btn-secondary">See the mentorship funnel</Link>}
      />

      {error && <div className="mb-6"><Alert tone="bad">{error}</Alert></div>}

      {loading ? <Loading /> : stats && (
        <div className="space-y-10">
          <Stats items={[
            { label: 'People', value: stats.total_students + stats.total_mentors, note: `${stats.total_students} students, ${stats.total_mentors} mentors` },
            { label: 'Active mentorships', value: stats.active_allocations, note: `from ${stats.total_requests} requests` },
            { label: 'Sessions completed', value: stats.completed_sessions },
            { label: 'Average rating', value: stats.average_platform_rating ? stats.average_platform_rating.toFixed(1) : '–', note: 'out of 5, all mentors' },
          ]} />

          <Section title="Skills students want and mentors offer" description="Where students outnumber mentors, look for new mentors with that skill.">
            <div className="rounded-xl border border-ink-200 bg-white px-5 py-2 shadow-card">
              <div className="flex gap-5 py-3 text-sm text-ink-600">
                <span className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm bg-marigold-400" /> Students</span>
                <span className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm bg-pine-700" /> Mentors</span>
              </div>
              <ul className="divide-y divide-ink-200">
                {demandSupply.map(item => {
                  const short = item.student_demand_count > item.mentor_supply_count;
                  return (
                    <li key={item.skill_id} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-2 py-3.5 sm:grid-cols-[13rem_1fr_8rem]">
                      <p className="font-semibold text-ink-900">{item.skill_name}</p>
                      <div className="order-last col-span-2 space-y-1 sm:order-none sm:col-span-1">
                        {([['students', item.student_demand_count, 'bg-marigold-400'], ['mentors', item.mentor_supply_count, 'bg-pine-700']] as const).map(([who, count, colour]) => (
                          <div key={who} className="flex items-center gap-2">
                            <div className={`h-3 rounded-sm ${colour}`} style={{ width: `${(count / most) * 88}%`, minWidth: count ? undefined : 2 }} />
                            <span className="text-[13px] font-semibold leading-none text-ink-700">{count}<span className="sr-only"> {who}</span></span>
                          </div>
                        ))}
                      </div>
                      <span className="justify-self-end"><Badge tone={short ? 'wait' : 'quiet'}>{short ? 'Needs mentors' : item.student_demand_count ? 'Covered' : 'No demand yet'}</Badge></span>
                    </li>
                  );
                })}
              </ul>
            </div>
          </Section>
        </div>
      )}
    </>
  );
}
