'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { CalendarPlus, CalendarDays, Inbox } from 'lucide-react';
import { Avatar, EmptyState, Loading, PageHeader, Section, Stats, StatusBadge } from '@/components/ui';
import { formatDateTime } from '@/lib/format';
import { api } from '@/lib/api';
import { MentorProfile, MentorshipRequest, MentorshipSession } from '@/types';

export default function MentorDashboard() {
  const [profile, setProfile] = useState<MentorProfile | null>(null);
  const [inbox, setInbox] = useState<MentorshipRequest[]>([]);
  const [sessions, setSessions] = useState<MentorshipSession[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [prof, reqs, sess] = await Promise.all([
          api.getMentorProfile(),
          api.getMentorInbox(),
          api.getMentorSessions()
        ]);
        setProfile(prof);
        setInbox(reqs);
        setSessions(sess);
      } catch (err) {
        console.error("Mentor dashboard load error", err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const now = new Date();
  const upcoming = sessions
    .filter(s => s.session_status === 'SCHEDULED' && s.slot_starts_at && new Date(s.slot_starts_at) > now)
    .sort((a, b) => a.slot_starts_at!.localeCompare(b.slot_starts_at!));
  const toRecord = sessions.filter(s => s.session_status === 'SCHEDULED' && !upcoming.includes(s));
  const active = profile?.active_mentees_count ?? 0;
  const limit = profile?.max_active_mentees ?? 0;

  return (
    <>
      <PageHeader
        title={profile?.display_name || 'Mentor dashboard'}
        description={profile ? `${profile.job_title}${profile.company_name ? `, ${profile.company_name}` : ''}` : undefined}
        action={<Link href="/mentor/availability" className="btn-primary"><CalendarPlus className="h-4 w-4" aria-hidden /> Add open times</Link>}
      />

      {loading ? <Loading /> : (
        <div className="space-y-10">
          <Stats items={[
            { label: 'Waiting for your reply', value: inbox.length, note: inbox.length === 1 ? 'request' : 'requests' },
            { label: 'Students', value: <>{active}<span className="text-xl font-semibold text-ink-500"> of {limit}</span></>, note: active >= limit ? 'You are at your limit' : `Room for ${limit - active} more` },
            { label: 'Sessions completed', value: sessions.filter(s => s.session_status === 'COMPLETED').length, note: `${upcoming.length} coming up` },
            { label: 'Average rating', value: profile?.review_count && profile.average_rating ? profile.average_rating.toFixed(1) : '–', note: profile?.review_count ? `from ${profile.review_count} ${profile.review_count === 1 ? 'review' : 'reviews'}` : 'No reviews yet' },
          ]} />

          <div className="grid gap-10 lg:grid-cols-[3fr_2fr]">
            <Section title="New requests" action={<Link href="/mentor/requests" className="link text-sm">See all</Link>}>
              {inbox.length === 0 ? (
                <EmptyState icon={Inbox} title="You are all caught up">New requests from students will appear here.</EmptyState>
              ) : (
                <ul className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
                  {inbox.map(req => (
                    <li key={req.request_id} className="flex items-start gap-4 px-5 py-4">
                      <Avatar name={req.student_name || 'Student'} />
                      <div className="min-w-0 flex-1">
                        <p className="font-bold text-ink-900">{req.student_name || 'Student'}</p>
                        <p className="text-sm text-ink-600">{req.domain_name || 'General guidance'}</p>
                        <p className="mt-1 line-clamp-2 text-ink-800">{req.request_message}</p>
                      </div>
                      <Link href="/mentor/requests" className="btn-secondary shrink-0">Review</Link>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section title="Sessions" action={<Link href="/mentor/sessions" className="link text-sm">See all</Link>}>
              {sessions.length === 0 ? (
                <EmptyState icon={CalendarDays} title="No sessions yet">Add open times so your students can book you.</EmptyState>
              ) : (
                <ul className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
                  {[...toRecord, ...upcoming, ...sessions.filter(s => s.session_status !== 'SCHEDULED')].slice(0, 5).map(sess => (
                    <li key={sess.session_id} className="flex items-start justify-between gap-3 px-5 py-4">
                      <div>
                        <p className="font-bold text-ink-900">{sess.student_name || 'Student'}</p>
                        {sess.slot_starts_at && <p className="text-sm text-ink-600">{formatDateTime(sess.slot_starts_at)}</p>}
                      </div>
                      <StatusBadge status={sess.session_status} />
                    </li>
                  ))}
                </ul>
              )}
            </Section>
          </div>
        </div>
      )}
    </>
  );
}
