'use client';

import React, { useEffect, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';
import { RoleCode } from '@/types';

const HOME: Record<RoleCode, string> = {
  STUDENT: '/student/dashboard',
  MENTOR: '/mentor/dashboard',
  ADMINISTRATOR: '/admin/dashboard',
};

function subscribe(onChange: () => void) {
  window.addEventListener('auth-change', onChange);
  window.addEventListener('storage', onChange);
  return () => {
    window.removeEventListener('auth-change', onChange);
    window.removeEventListener('storage', onChange);
  };
}

/**
 * Keeps each portal's pages to their own role. This is for clarity only: the API checks
 * the role on every request, whatever the browser shows.
 */
export default function RoleGuard({ role, children }: { role: RoleCode; children: React.ReactNode }) {
  const router = useRouter();
  // undefined while rendering on the server, null when signed out
  const current = useSyncExternalStore<RoleCode | null | undefined>(
    subscribe,
    () => api.getStoredRole(),
    () => undefined,
  );

  useEffect(() => {
    if (current === null) router.replace('/login');
  }, [current, router]);

  if (!current) return null;
  if (current !== role) {
    return (
      <main className="flex-1 flex items-center justify-center p-8">
        <div className="card text-center max-w-md" role="alert">
          <h1 className="text-lg font-bold text-slate-900">This page is not available for your account</h1>
          <Link href={HOME[current]} className="btn-primary inline-block text-sm mt-4">
            Go to your dashboard
          </Link>
        </div>
      </main>
    );
  }
  return <>{children}</>;
}
