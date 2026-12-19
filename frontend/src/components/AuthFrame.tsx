import React from 'react';
import MatchGraph from '@/components/MatchGraph';

/** Sign-in and registration: the form beside a reminder of what the platform does. */
export default function AuthFrame({ title, description, footer, children }: {
  title: string; description?: string; footer: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <main className="grid flex-1 bg-white lg:grid-cols-2">
      <div className="flex items-center justify-center px-4 py-12 sm:px-8">
        <div className="w-full max-w-md space-y-6">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
            {description && <p className="mt-1.5 text-ink-600">{description}</p>}
          </div>
          {children}
          <p className="text-ink-600">{footer}</p>
        </div>
      </div>
      <div className="hidden items-center justify-center bg-pine-900 p-12 lg:flex">
        <div className="max-w-lg">
          <MatchGraph />
          <p className="mt-8 text-2xl font-bold leading-snug text-white">
            Mentors are suggested because you share something real: a skill, a field or a department.
          </p>
        </div>
      </div>
    </main>
  );
}
