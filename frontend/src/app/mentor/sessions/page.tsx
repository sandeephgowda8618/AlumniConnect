'use client';

import React, { useEffect, useState } from 'react';
import { CalendarDays } from 'lucide-react';
import { Alert, Avatar, EmptyState, Field, FormActions, Loading, Modal, PageHeader, StatusBadge } from '@/components/ui';
import { formatDateTime } from '@/lib/format';
import { api } from '@/lib/api';
import { MentorshipSession, Skill } from '@/types';

export default function MentorSessionsPage() {
  const [sessions, setSessions] = useState<MentorshipSession[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);

  // Outcome recording modal
  const [targetSession, setTargetSession] = useState<MentorshipSession | null>(null);
  const [newStatus, setNewStatus] = useState<'COMPLETED' | 'NO_SHOW' | 'CANCELLED'>('COMPLETED');
  const [discussion, setDiscussion] = useState('');
  const [observations, setObservations] = useState('');
  const [improvement, setImprovement] = useState('');
  const [nextSteps, setNextSteps] = useState('');
  const [selectedSkillId, setSelectedSkillId] = useState<number | ''>('');
  const [skillResult, setSkillResult] = useState<string>('PROFICIENT');
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Participant feedback modal
  const [feedbackSession, setFeedbackSession] = useState<MentorshipSession | null>(null);
  const [communicationRating, setCommunicationRating] = useState('');
  const [helpfulnessRating, setHelpfulnessRating] = useState('');
  const [preparationRating, setPreparationRating] = useState('');
  const [feedbackComments, setFeedbackComments] = useState('');
  const [feedbackSubmitting, setFeedbackSubmitting] = useState(false);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);

  const loadSessions = async () => {
    setLoading(true);
    try {
      const [sess, sk] = await Promise.all([
        api.getMentorSessions(),
        api.getSkills()
      ]);
      setSessions(sess);
      setSkills(sk);
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  const handleOpenOutcomeModal = (session: MentorshipSession) => {
    setTargetSession(session);
    setNewStatus('COMPLETED');
    setDiscussion(session.discussion_summary || '');
    setObservations(session.performance_observations || '');
    setImprovement(session.improvement_areas || '');
    setNextSteps(session.next_steps || '');
    setSelectedSkillId('');
    setError(null);
  };

  const handleRecordOutcome = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetSession) return;

    setSubmitting(true);
    setError(null);
    try {
      await api.recordSessionOutcome(targetSession.session_id, {
        new_status: newStatus,
        ...(newStatus === 'COMPLETED' ? {
          discussion_summary: discussion,
          performance_observations: observations || undefined,
          improvement_areas: improvement || undefined,
          next_steps: nextSteps || undefined,
          skill_assessments: selectedSkillId ? [{ skill_id: selectedSkillId, assessment_result: skillResult }] : [],
        } : {}),
      });
      setMessage(`Outcome recorded for Session with ${targetSession.student_name || 'the student'}.`);
      setTargetSession(null);
      loadSessions();
    } catch (err: any) {
      setError(err.message || 'Failed to record session outcome');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!feedbackSession) return;

    setFeedbackSubmitting(true);
    setFeedbackError(null);
    try {
      await api.submitSessionFeedback({
        session_id: feedbackSession.session_id,
        ...(communicationRating ? { communication_rating: Number(communicationRating) } : {}),
        ...(helpfulnessRating ? { helpfulness_rating: Number(helpfulnessRating) } : {}),
        ...(preparationRating ? { technical_preparation_rating: Number(preparationRating) } : {}),
        ...(feedbackComments.trim() ? { comments: feedbackComments.trim() } : {}),
      });
      setFeedbackSession(null);
      setFeedbackComments('');
      setCommunicationRating('');
      setHelpfulnessRating('');
      setPreparationRating('');
      setMessage('Thank you. Your feedback was sent.');
      await loadSessions();
    } catch (err: any) {
      setFeedbackError(err.message || 'Failed to submit session feedback');
    } finally {
      setFeedbackSubmitting(false);
    }
  };

  return (
    <>
      <PageHeader title="Sessions" description="After each session, record what you covered so the student can act on it." />

      {message && <div className="mb-6"><Alert tone="good">{message}</Alert></div>}

      {loading ? <Loading className="h-36" /> : sessions.length === 0 ? (
        <EmptyState icon={CalendarDays} title="No sessions yet">When a student books one of your open times, it appears here.</EmptyState>
      ) : (
        <div className="space-y-4">
          {sessions.map(sess => (
            <article key={sess.session_id} className="card">
              <div className="flex flex-wrap items-center gap-4">
                <Avatar name={sess.student_name || 'Student'} />
                <div className="min-w-0 flex-1">
                  <h2 className="text-lg font-bold leading-snug">{sess.student_name || 'Student'}</h2>
                  {sess.slot_starts_at && <p className="text-sm text-ink-600">{formatDateTime(sess.slot_starts_at)}</p>}
                </div>
                <StatusBadge status={sess.session_status} />
                {/* A recorded outcome is final, so only scheduled sessions offer the form. */}
                {sess.session_status === 'SCHEDULED' && (
                  <button type="button" onClick={() => handleOpenOutcomeModal(sess)} className="btn-primary">Record Outcome</button>
                )}
                {sess.session_status === 'COMPLETED' && !sess.has_feedback && (
                  <button type="button" className="btn-secondary" onClick={() => { setFeedbackSession(sess); setFeedbackError(null); }}>Give feedback</button>
                )}
              </div>

              {sess.discussion_summary && (
                <dl className="mt-5 grid gap-x-8 gap-y-5 border-t border-ink-200 pt-5 md:grid-cols-2">
                  {([
                    ['What you covered', sess.discussion_summary],
                    ['What went well', sess.performance_observations],
                    ['What to work on', sess.improvement_areas],
                    ['Next steps', sess.next_steps],
                  ] as const).filter(([, text]) => text).map(([label, text]) => (
                    <div key={label}>
                      <dt className="text-sm font-semibold text-ink-600">{label}</dt>
                      <dd className="mt-0.5 text-ink-900 [overflow-wrap:anywhere]">{text}</dd>
                    </div>
                  ))}
                </dl>
              )}
              {sess.has_feedback && <p className="mt-4 text-sm text-ink-500">Your feedback has been sent.</p>}
            </article>
          ))}
        </div>
      )}

      {targetSession && (
        <Modal wide title={`Session with ${targetSession.student_name || 'student'}`} description="This cannot be changed after saving." onClose={() => setTargetSession(null)}>
          <form className="space-y-5" onSubmit={handleRecordOutcome}>
            {error && <Alert tone="bad">{error}</Alert>}
            <Field label="What happened?">
              <select value={newStatus} onChange={e => setNewStatus(e.target.value as 'COMPLETED' | 'NO_SHOW' | 'CANCELLED')} className="input">
                <option value="COMPLETED">We met</option>
                <option value="NO_SHOW">The student did not come</option>
                <option value="CANCELLED">The session was called off</option>
              </select>
            </Field>

            {newStatus === 'COMPLETED' && (
              <>
                <Field label="Discussion Summary">
                  <textarea rows={3} required value={discussion} onChange={e => setDiscussion(e.target.value)} className="input" placeholder="The main topics and what you concluded" />
                </Field>
                <div className="grid gap-5 sm:grid-cols-2">
                  <Field label="What went well">
                    <textarea rows={3} value={observations} onChange={e => setObservations(e.target.value)} className="input" />
                  </Field>
                  <Field label="What to work on">
                    <textarea rows={3} value={improvement} onChange={e => setImprovement(e.target.value)} className="input" />
                  </Field>
                </div>
                <Field label="Next steps">
                  <textarea rows={2} value={nextSteps} onChange={e => setNextSteps(e.target.value)} className="input" placeholder="What the student should do before you next meet" />
                </Field>
                <div className="grid gap-5 sm:grid-cols-2">
                  <Field label="Skill you assessed">
                    <select value={selectedSkillId} onChange={e => setSelectedSkillId(e.target.value ? Number(e.target.value) : '')} className="input">
                      <option value="">None this time</option>
                      {skills.map(s => <option key={s.skill_id} value={s.skill_id}>{s.skill_name}</option>)}
                    </select>
                  </Field>
                  <Field label="Level shown">
                    <select value={skillResult} onChange={e => setSkillResult(e.target.value)} disabled={!selectedSkillId} className="input">
                      <option value="PROFICIENT">Proficient</option>
                      <option value="DEVELOPING">Developing</option>
                      <option value="NEEDS_IMPROVEMENT">Needs improvement</option>
                    </select>
                  </Field>
                </div>
              </>
            )}
            <FormActions>
              <button type="button" onClick={() => setTargetSession(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={submitting} className="btn-primary">{submitting ? 'Saving…' : 'Save Evaluation'}</button>
            </FormActions>
          </form>
        </Modal>
      )}

      {feedbackSession && (
        <Modal title={`Feedback on ${feedbackSession.student_name || 'the student'}`} description="Every answer is optional." onClose={() => setFeedbackSession(null)}>
          <form className="space-y-5" onSubmit={handleSubmitFeedback}>
            {feedbackError && <Alert tone="bad">{feedbackError}</Alert>}
            {([
              ['Communication', communicationRating, setCommunicationRating],
              ['Helpfulness', helpfulnessRating, setHelpfulnessRating],
              ['Technical preparation', preparationRating, setPreparationRating],
            ] as const).map(([label, value, setValue]) => (
              <Field key={label} label={label}>
                <select value={value} onChange={e => setValue(e.target.value)} className="input">
                  <option value="">Not rated</option>
                  {[1, 2, 3, 4, 5].map(score => <option key={score} value={score}>{score} out of 5</option>)}
                </select>
              </Field>
            ))}
            <Field label="Comments">
              <textarea rows={3} value={feedbackComments} onChange={e => setFeedbackComments(e.target.value)} className="input" />
            </Field>
            <FormActions>
              <button type="button" onClick={() => setFeedbackSession(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={feedbackSubmitting} className="btn-primary">{feedbackSubmitting ? 'Sending…' : 'Submit feedback'}</button>
            </FormActions>
          </form>
        </Modal>
      )}
    </>
  );
}
