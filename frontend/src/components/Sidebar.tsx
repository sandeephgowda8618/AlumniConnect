'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  BarChart3, CalendarClock, CalendarDays, ClipboardCheck, Compass, Filter,
  Inbox, LayoutDashboard, LucideIcon, ScrollText, Send, UserRound, Users,
} from 'lucide-react';
import { RoleCode } from '@/types';

type Item = { label: string; short: string; href: string; icon: LucideIcon };

const LINKS: Record<RoleCode, Item[]> = {
  STUDENT: [
    { label: 'Dashboard', short: 'Home', href: '/student/dashboard', icon: LayoutDashboard },
    { label: 'Find mentors', short: 'Mentors', href: '/student/mentors', icon: Compass },
    { label: 'My requests', short: 'Requests', href: '/student/requests', icon: Send },
    { label: 'Sessions', short: 'Sessions', href: '/student/sessions', icon: CalendarDays },
    { label: 'Profile and skills', short: 'Profile', href: '/student/profile', icon: UserRound },
  ],
  MENTOR: [
    { label: 'Dashboard', short: 'Home', href: '/mentor/dashboard', icon: LayoutDashboard },
    { label: 'Requests', short: 'Requests', href: '/mentor/requests', icon: Inbox },
    { label: 'Availability', short: 'Slots', href: '/mentor/availability', icon: CalendarClock },
    { label: 'Sessions', short: 'Sessions', href: '/mentor/sessions', icon: ClipboardCheck },
    { label: 'Profile', short: 'Profile', href: '/mentor/profile', icon: UserRound },
  ],
  ADMINISTRATOR: [
    { label: 'Overview', short: 'Overview', href: '/admin/dashboard', icon: BarChart3 },
    { label: 'Mentorship funnel', short: 'Funnel', href: '/admin/funnel', icon: Filter },
    { label: 'Mentor workload', short: 'Workload', href: '/admin/capacity', icon: Users },
    { label: 'Audit log', short: 'Audit', href: '/admin/audit', icon: ScrollText },
  ],
};

/** A side column on wide screens and a bar along the bottom on phones. */
export default function Sidebar({ role }: { role: RoleCode }) {
  const pathname = usePathname();
  return (
    <aside className="fixed inset-x-0 bottom-0 z-30 border-t border-ink-200 bg-white md:sticky md:inset-auto md:top-16 md:h-[calc(100vh-4rem)] md:w-60 md:shrink-0 md:overflow-y-auto md:border-r md:border-t-0">
      <nav aria-label="Main" className="flex px-1 pb-[env(safe-area-inset-bottom)] md:flex-col md:gap-1 md:p-4">
        {LINKS[role].map(({ label, short, href, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              aria-label={label}
              aria-current={active ? 'page' : undefined}
              className={`flex min-w-0 flex-1 flex-col items-center gap-1 rounded-lg px-1 py-2 text-xs font-semibold transition-colors md:flex-none md:flex-row md:gap-3 md:px-3 md:py-2.5 md:text-[15px] ${
                active ? 'text-pine-800 md:bg-pine-100' : 'text-ink-600 hover:text-ink-900 md:hover:bg-ink-100'
              }`}
            >
              <Icon className="h-5 w-5 shrink-0" strokeWidth={active ? 2.3 : 1.9} aria-hidden />
              <span className="max-w-full truncate md:hidden">{short}</span>
              <span className="hidden md:inline">{label}</span>
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
