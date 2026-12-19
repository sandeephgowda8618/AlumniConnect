'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Compass, Send } from 'lucide-react';
import { Avatar, Badge, EmptyState, Loading, PageHeader, Section, Stats, StatusBadge } from '@/components/ui';
import { formatDate, formatDay, formatTimeRange } from '@/lib/format';
import { api } from '@/lib/api';
import {
  StudentProfile, RecommendedMentor, MentorshipRequest, MentorshipSession
} from '@/types';

export default function StudentDashboard() {
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [recommendations, setRecommendations] = useState<RecommendedMentor[]>([]);
  const [requests, setRequests] = useState<MentorshipRequest[]>([]);
  const [sessions, setSessions] = useState<MentorshipSession[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const [prof, recs, reqs, sess] = await Promise.all([
          api.getStudentProfile(),
          api.discoverRecommendations(),
          api.getStudentRequests(),
          api.getStudentSessions()
        ]);
        setProfile(prof);
        setRecommendations(recs.results.slice(0, 3));
        setRequests(reqs);
        setSessions(sess);
      } catch (err: any) {
        console.error("Dashboard load failed", err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const upcoming = sessions
    .filter(s => s.session_status === 'SCHEDULED' && s.slot_starts_at && new Date(s.slot_starts_at) > new Date())
    .sort((a, b) => a.slot_starts_at!.localeCompare(b.slot_starts_at!));
  const next = upcoming[0];
  const pending = requests.filter(r => r.request_status === 'PENDING').length;

  return (
    <>
      <PageHeader
        title={<>Welcome back, {profile?.display_name || 'Student'}</>}
        description={profile?.career_goal ? <>Working towards: <strong className="font-semibold text-ink-900">{profile.career_goal}</strong></> : undefined}
        action={<Link href="/student/mentors" className="btn-primary"><Compass className="h-4 w-4" aria-hidden /> Find mentors</Link>}
      />

      {loading ? <Loading /> : (
        <div className="space-y-10">
          {next && (
            <div className="flex flex-col gap-5 rounded-xl bg-pine-900 p-6 text-white sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-5">
                <div className="w-16 shrink-0 overflow-hidden rounded-lg bg-white text-center text-ink-900">
                  <p className="bg-marigold-400 py-0.5 text-[13px] font-bold">{new Date(next.slot_starts_at!).toLocaleDateString([], { month: 'short' })}</p>
                  <p className="py-1 text-2xl font-bold">{new Date(next.slot_starts_at!).getDate()}</p>
                </div>
                <div>
                  <p className="text-sm text-pine-200">Your next session</p>
                  <p className="text-xl font-bold">{next.mentor_name || 'Your mentor'}</p>
                  <p className="text-pine-100">
                    {formatDay(next.slot_starts_at!)}{next.slot_ends_at ? `, ${formatTimeRange(next.slot_starts_at!, next.slot_ends_at)}` : ''}
                  </p>
                </div>
              </div>
              <Link href="/student/sessions" className="btn bg-white text-pine-900 hover:bg-pine-100">View session</Link>
            </div>
          )}

          <Stats items={[
            { label: 'Requests sent', value: requests.length, note: pending ? `${pending} waiting for a reply` : 'None waiting' },
            { label: 'Sessions completed', value: sessions.filter(s => s.session_status === 'COMPLETED').length, note: `${upcoming.length} coming up` },
            {
              label: 'Best match', value: recommendations[0] ? `${Math.round(recommendations[0].overall_score)}%` : '–',
              note: recommendations[0]?.full_name ?? 'Add skills to see matches',
            },
          ]} />

          <div className="grid gap-10 lg:grid-cols-[3fr_2fr]">
            <Section title="Suggested mentors" action={<Link href="/student/mentors" className="link text-sm">See all</Link>}>
              {recommendations.length === 0 ? (
                <EmptyState icon={Compass} title="No suggestions yet" action={<Link href="/student/profile" className="btn-primary">Add your skills</Link>}>
                  Suggestions are based on the skills and interests in your profile.
                </EmptyState>
              ) : (
                <ul className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
                  {recommendations.map(mentor => (
                    <li key={mentor.mentor_user_id}>
                      <Link href={`/student/mentors?target=${mentor.mentor_user_id}`} className="group flex items-center gap-4 px-5 py-4 hover:bg-ink-50">
                        <Avatar name={mentor.full_name} />
                        <span className="min-w-0 flex-1">
                          <span className="block font-bold text-ink-900">{mentor.full_name}</span>
                          <span className="block text-sm text-ink-600">
                            {mentor.job_title}{mentor.company_name ? `, ${mentor.company_name}` : ''}
                          </span>
                          {mentor.matched_skills.length > 0 && (
                            <span className="block text-sm text-ink-500">Shares {mentor.matched_skills.slice(0, 3).join(', ')}</span>
                          )}
                        </span>
                        <Badge tone="good">{Math.round(mentor.overall_score)}% match</Badge>
                        <ArrowRight className="hidden h-4 w-4 text-ink-400 transition-transform group-hover:translate-x-1 sm:block" aria-hidden />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Section>

            <Section title="Recent requests" action={<Link href="/student/requests" className="link text-sm">See all</Link>}>
              {requests.length === 0 ? (
                <EmptyState icon={Send} title="No requests yet">Choose a mentor and tell them what you want to learn.</EmptyState>
              ) : (
                <ul className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
                  {requests.slice(0, 5).map(req => (
                    <li key={req.request_id} className="flex items-start justify-between gap-3 px-5 py-4">
                      <div className="min-w-0">
                        <p className="font-bold text-ink-900">{req.mentor_name || `Mentor ${req.mentor_user_id}`}</p>
                        <p className="text-sm text-ink-600">{req.domain_name || 'General guidance'}</p>
                        <p className="text-sm text-ink-500">{formatDate(req.submitted_at)}</p>
                      </div>
                      <StatusBadge status={req.request_status} />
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
