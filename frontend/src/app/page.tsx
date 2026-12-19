'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, BarChart3, Briefcase, GraduationCap } from 'lucide-react';
import { Alert } from '@/components/ui';
import MatchGraph from '@/components/MatchGraph';
import { api } from '@/lib/api';

const STEPS = [
  ['Tell us what you are working towards', 'Add your skills, how well you know them, and the field you want to enter.'],
  ['See who fits, and why', 'Every suggested mentor comes with a score and the five reasons behind it.'],
  ['Meet one to one', 'Once a mentor accepts, pick one of their open times for advice or a mock interview.'],
  ['Keep what you learned', 'Your mentor records notes, next steps and skill feedback after each session.'],
];

const DEMO = [
  { email: 'aarav.sharma', home: '/student/dashboard', icon: GraduationCap, role: 'Student', text: 'Find mentors, book a session and read feedback as Aarav.' },
  { email: 'rohit.verma', home: '/mentor/dashboard', icon: Briefcase, role: 'Mentor', text: 'Answer requests, publish times and record sessions as Rohit.' },
  { email: 'admin', home: '/admin/dashboard', icon: BarChart3, role: 'Administrator', text: 'Follow demand, mentor workload and the audit log.' },
];

const STORES = [
  ['MySQL', 'The record of truth', 'Requests, bookings and sessions change inside transactions, so a mentor is never overbooked and a time is never sold twice.'],
  ['Neo4j', 'The connections', 'Skills, fields and departments form a graph. Walking it finds mentors who share ground with a student.'],
  ['Redis', 'The fast path', 'Frequent reads are cached and sign-in attempts are limited. If it goes offline, the application keeps working.'],
];

export default function HomePage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const openDemo = async (email: string, home: string) => {
    setBusy(email);
    setError(null);
    try {
      await api.login(`${email}@alumniconnect.edu`, 'Password123!');
      router.push(home);
    } catch (err: any) {
      setError(`Could not open the demo account: ${err.message}`);
      setBusy(null);
    }
  };

  return (
    <main className="flex-1 bg-white">
      <section className="overflow-hidden bg-pine-900 text-white">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 sm:px-8 lg:grid-cols-[1fr_1.1fr] lg:py-20">
          <div>
            <h1 className="text-[40px] font-bold leading-[1.05] tracking-tight text-white sm:text-[54px]">
              Learn from someone who sat where you sit
            </h1>
            <p className="mt-5 max-w-lg text-lg text-pine-100">
              AlumniConnect matches students with alumni who share their skills and goals, then helps them meet,
              practise and keep track of progress.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/register" className="btn bg-marigold-400 px-5 py-3 text-base text-ink-900 hover:bg-marigold-300">
                Create account <ArrowRight className="h-4 w-4" aria-hidden />
              </Link>
              <a href="#demo" className="btn border border-pine-300/50 px-5 py-3 text-base text-white hover:bg-pine-800">
                Try a demo account
              </a>
            </div>
          </div>
          <MatchGraph />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-8">
        <h2 className="text-3xl font-bold tracking-tight">From first request to lasting notes</h2>
        <ol className="mt-8 grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map(([title, text]) => (
            <li key={title} className="border-t-2 border-pine-700 pt-4">
              <h3 className="text-lg font-bold leading-snug">{title}</h3>
              <p className="mt-2 text-ink-600">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section id="demo" className="scroll-mt-16 border-y border-ink-200 bg-ink-50">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-8">
          <h2 className="text-3xl font-bold tracking-tight">Look around with a demo account</h2>
          <p className="mt-2 text-ink-600">The people and sessions in these accounts are fictional.</p>
          {error && <div className="mt-5"><Alert tone="bad">{error}</Alert></div>}
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {DEMO.map(({ email, home, icon: Icon, role, text }) => (
              <button
                key={email}
                type="button"
                disabled={busy !== null}
                onClick={() => openDemo(email, home)}
                className="group flex items-start gap-4 rounded-xl border border-ink-200 bg-white p-5 text-left shadow-card transition-colors hover:border-pine-600 disabled:opacity-60"
              >
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-pine-100 text-pine-800">
                  <Icon className="h-5 w-5" aria-hidden />
                </span>
                <span>
                  <span className="flex items-center gap-1.5 text-lg font-bold text-ink-900">
                    {busy === email ? 'Opening…' : role}
                    <ArrowRight className="h-4 w-4 text-pine-700 transition-transform group-hover:translate-x-1" aria-hidden />
                  </span>
                  <span className="mt-1 block text-ink-600">{text}</span>
                </span>
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-8">
        <h2 className="text-3xl font-bold tracking-tight">Three databases, one job each</h2>
        <dl className="mt-8 grid gap-8 md:grid-cols-3">
          {STORES.map(([name, job, text]) => (
            <div key={name}>
              <dt className="text-lg font-bold text-ink-900">{name}</dt>
              <dd className="font-semibold text-pine-700">{job}</dd>
              <dd className="mt-2 text-ink-600">{text}</dd>
            </div>
          ))}
        </dl>
      </section>

      <footer className="bg-pine-950 px-4 py-8 text-center text-sm text-pine-200">
        AlumniConnect, an alumni–student mentorship platform and database systems project
      </footer>
    </main>
  );
}
