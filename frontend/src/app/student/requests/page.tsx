'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Send } from 'lucide-react';
import { Alert, Avatar, EmptyState, Loading, PageHeader, StatusBadge } from '@/components/ui';
import { formatDate } from '@/lib/format';
import { api } from '@/lib/api';
import { MentorshipRequest } from '@/types';

export default function StudentRequestsPage() {
  const [requests, setRequests] = useState<MentorshipRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancellingRequestId, setCancellingRequestId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadRequests = () => {
    setLoading(true);
    api.getStudentRequests()
      .then(setRequests)
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadRequests();
  }, []);

  const cancelRequest = async (requestId: number) => {
    setCancellingRequestId(requestId);
    setActionError(null);
    try {
      await api.cancelStudentRequest(requestId);
      loadRequests();
    } catch (err: any) {
      setActionError(err.message || 'Unable to cancel request');
    } finally {
      setCancellingRequestId(null);
    }
  };

  return (
    <>
      <PageHeader
        title="My requests"
        description="Follow each request and read what the mentor replied."
        action={<Link href="/student/mentors" className="btn-primary">New request</Link>}
      />

      {actionError && <div className="mb-6"><Alert tone="bad">{actionError}</Alert></div>}

      {loading ? <Loading className="h-40" /> : requests.length === 0 ? (
        <EmptyState icon={Send} title="No requests yet" action={<Link href="/student/mentors" className="btn-primary">Find mentors</Link>}>
          Choose a mentor who fits your goal and tell them what you want to learn.
        </EmptyState>
      ) : (
        <div className="space-y-4">
          {requests.map(req => (
            <article key={req.request_id} className="card">
              <div className="flex items-start gap-4">
                <Avatar name={req.mentor_name || 'Mentor'} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
                    <h2 className="text-lg font-bold">{req.mentor_name || `Mentor ${req.mentor_user_id}`}</h2>
                    <StatusBadge status={req.request_status} />
                  </div>
                  <p className="text-sm text-ink-600">{req.domain_name || 'General guidance'} · Sent {formatDate(req.submitted_at)}</p>
                  <p className="mt-3 text-ink-800 [overflow-wrap:anywhere]">{req.request_message}</p>

                  {req.decision_at && req.decision_reason && (
                    <div className="mt-4 rounded-lg bg-ink-50 px-4 py-3">
                      <p className="text-sm font-semibold text-ink-700">Reply on {formatDate(req.decision_at)}</p>
                      <p>{req.decision_reason}</p>
                    </div>
                  )}

                  {req.request_status === 'ACCEPTED' && (
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-ink-200 pt-4">
                      <p className="text-ink-700">You can now book a session with this mentor.</p>
                      <Link href="/student/sessions" className="btn-primary">Book a session</Link>
                    </div>
                  )}
                  {req.request_status === 'PENDING' && (
                    <div className="mt-4">
                      <button type="button" onClick={() => cancelRequest(req.request_id)} disabled={cancellingRequestId === req.request_id} className="btn-quiet-danger">
                        {cancellingRequestId === req.request_id ? 'Cancelling…' : 'Cancel request'}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </>
  );
}
