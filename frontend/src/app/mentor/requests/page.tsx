'use client';

import React, { useEffect, useState } from 'react';
import { Inbox } from 'lucide-react';
import { Alert, Avatar, EmptyState, Field, FormActions, Loading, Modal, PageHeader } from '@/components/ui';
import { formatDate } from '@/lib/format';
import { api } from '@/lib/api';
import { MentorshipRequest } from '@/types';

export default function MentorRequestsPage() {
  const [requests, setRequests] = useState<MentorshipRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Reject modal
  const [rejectingReq, setRejectingReq] = useState<MentorshipRequest | null>(null);
  const [rejectReason, setRejectReason] = useState('I cannot take on more students this term.');

  const loadInbox = () => {
    setLoading(true);
    api.getMentorInbox()
      .then(setRequests)
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadInbox();
  }, []);

  const handleAccept = async (requestId: number) => {
    setActionLoading(requestId);
    setMessage(null);
    setError(null);
    try {
      await api.acceptRequest(requestId);
      setMessage('Request accepted! The student can now book your open times.');
      loadInbox();
    } catch (err: any) {
      setError(err.message || 'Failed to accept request');
    } finally {
      setActionLoading(null);
    }
  };

  const handleReject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rejectingReq) return;

    setActionLoading(rejectingReq.request_id);
    setMessage(null);
    setError(null);
    try {
      await api.rejectRequest(rejectingReq.request_id, rejectReason);
      setMessage(`You declined the request from ${rejectingReq.student_name || 'the student'}.`);
      setRejectingReq(null);
      loadInbox();
    } catch (err: any) {
      setError(err.message || 'Failed to decline request');
    } finally {
      setActionLoading(null);
    }
  };

  return (
    <>
      <PageHeader title="Requests" description="Students who would like you as their mentor. They are notified when you answer." />

      <div className="mb-6 space-y-3 empty:hidden">
        {message && <Alert tone="good">{message}</Alert>}
        {error && <Alert tone="bad">{error}</Alert>}
      </div>

      {loading ? <Loading className="h-44" /> : requests.length === 0 ? (
        <EmptyState icon={Inbox} title="No Pending Requests">New requests from students will appear here.</EmptyState>
      ) : (
        <div className="space-y-4">
          {requests.map(req => (
            <article key={req.request_id} className="card">
              <div className="flex items-start gap-4">
                <Avatar name={req.student_name || 'Student'} />
                <div className="min-w-0 flex-1">
                  <h2 className="text-lg font-bold leading-snug">{req.student_name || `Student ${req.student_user_id}`}</h2>
                  <p className="text-sm text-ink-600">{req.student_programme || 'Student'}</p>
                  <p className="mt-3 text-ink-900 [overflow-wrap:anywhere]">{req.request_message}</p>
                  <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-3 text-sm">
                    {([['Wants help with', req.domain_name || 'General guidance'], ['Career goal', req.career_goal_snapshot], ['Sent', formatDate(req.submitted_at)]] as const)
                      .filter(([, value]) => value).map(([label, value]) => (
                        <div key={label}>
                          <dt className="text-ink-600">{label}</dt>
                          <dd className="font-semibold text-ink-900">{value}</dd>
                        </div>
                      ))}
                  </dl>
                  <div className="mt-5 flex flex-wrap gap-3">
                    <button type="button" onClick={() => handleAccept(req.request_id)} disabled={actionLoading === req.request_id} className="btn-primary">
                      {actionLoading === req.request_id ? 'Accepting…' : 'Accept Mentee'}
                    </button>
                    <button type="button" onClick={() => setRejectingReq(req)} disabled={actionLoading === req.request_id} className="btn-secondary">Decline</button>
                  </div>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {rejectingReq && (
        <Modal title={`Decline ${rejectingReq.student_name || 'this request'}?`} description="The student will see your reason, so a short, kind note helps." onClose={() => setRejectingReq(null)}>
          <form className="space-y-5" onSubmit={handleReject}>
            <Field label="Reason">
              <textarea rows={3} required maxLength={120} value={rejectReason} onChange={e => setRejectReason(e.target.value)} className="input" />
            </Field>
            <FormActions>
              <button type="button" onClick={() => setRejectingReq(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={actionLoading === rejectingReq.request_id} className="btn-danger">Confirm Decline</button>
            </FormActions>
          </form>
        </Modal>
      )}
    </>
  );
}
