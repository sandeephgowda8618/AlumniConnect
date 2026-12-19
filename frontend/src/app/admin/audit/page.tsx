'use client';

import React, { useEffect, useState } from 'react';
import { ScrollText } from 'lucide-react';
import { Alert, EmptyState, Loading, PageHeader } from '@/components/ui';
import { formatDateTime, humanize } from '@/lib/format';
import { AuditLogItem } from '@/types';
import { api } from '@/lib/api';

/** "Pending → Accepted" when a status changed, otherwise nothing. */
function describeChange({ old_values: before, new_values: after }: AuditLogItem) {
  const key = Object.keys(after ?? {}).find(name => name.endsWith('status'));
  if (!key) return '';
  const to = humanize(String(after![key]));
  return before?.[key] ? `${humanize(String(before[key]))} → ${to}` : to;
}

export default function AdminAuditPage() {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getAuditLogs()
      .then(setLogs)
      .catch(err => setError(err.message || 'This report could not be loaded'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <>
      <PageHeader title="Audit log" description="Every important change: who made it, when, and what changed. Entries cannot be edited here." />

      {error && <div className="mb-6"><Alert tone="bad">{error}</Alert></div>}

      {loading ? <Loading rows={6} className="h-14" /> : logs.length === 0 ? (
        !error && <EmptyState icon={ScrollText} title="Nothing recorded yet">Changes to requests, bookings and sessions appear here.</EmptyState>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-ink-200 bg-white px-5 shadow-card">
          <table className="w-full min-w-[640px]">
            <thead>
              <tr className="table-head">
                {['When', 'Who', 'What happened', 'Change'].map(h => <th key={h} className="table-cell font-semibold">{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-200">
              {logs.map(log => (
                <tr key={log.audit_id}>
                  <td className="table-cell whitespace-nowrap text-ink-600">{formatDateTime(log.occurred_at)}</td>
                  <td className="table-cell font-semibold text-ink-900">{log.actor_name || (log.actor_user_id ? `User ${log.actor_user_id}` : 'System')}</td>
                  <td className="table-cell">
                    <span className="block text-ink-900">{humanize(log.action)}</span>
                    <span className="block text-sm text-ink-500">{humanize(log.entity_type)} {log.entity_id}</span>
                  </td>
                  <td className="table-cell text-sm text-ink-600">{describeChange(log)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
