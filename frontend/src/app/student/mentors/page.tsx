'use client';

import React, { useEffect, useState, useRef } from 'react';
import Link from 'next/link';
import { ChevronDown, Compass, LogIn, SearchX } from 'lucide-react';
import { Alert, Avatar, EmptyState, Field, FormActions, Loading, Meter, Modal, PageHeader, Rating } from '@/components/ui';
import { api } from '@/lib/api';
import { RecommendedMentor, MentorshipDomain, StudentProfile } from '@/types';

// Label, weight in the final score, and field. The weights are those of the recommendation design.
const FACTORS = [
  ['Skills', 30, 'skill_score'],
  ['Career goal', 20, 'career_score'],
  ['Field', 20, 'domain_score'],
  ['Experience', 15, 'experience_score'],
  ['Reviews', 15, 'quality_score'],
] as const;

export default function StudentMentorsPage() {
  const [mentors, setMentors] = useState<RecommendedMentor[]>([]);
  const [domains, setDomains] = useState<MentorshipDomain[]>([]);
  const [studentProfile, setStudentProfile] = useState<StudentProfile | null>(null);
  const [selectedDomain, setSelectedDomain] = useState<number | ''>('');
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const isInitialMount = useRef(true);

  // Request Modal State
  const [targetMentor, setTargetMentor] = useState<RecommendedMentor | null>(null);
  const [requestMessage, setRequestMessage] = useState('');
  const [requestDomainId, setRequestDomainId] = useState<number>(1);
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fetchMentors = async (domainId?: number | '') => {
    setLoading(true);
    setAuthError(false);
    setLoadError(null);
    try {
      const activeDomain = domainId !== undefined ? domainId : selectedDomain;
      const filters = activeDomain ? { domain_ids: [Number(activeDomain)] } : {};
      const res = await api.discoverRecommendations(filters);
      setMentors(res.results || []);
      return res.results || [];
    } catch (err: any) {
      console.error("Discovery error:", err);
      if (err.message?.includes('401') || err.message?.includes('authenticated') || !api.getStoredUser()) {
        setAuthError(true);
      } else {
        setLoadError(err.message || 'Mentors could not be loaded. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleOpenRequestModal = (mentor: RecommendedMentor) => {
    setTargetMentor(mentor);
    // Start on a field this mentor works in, when one matched.
    const matched = domains.find(d => mentor.matched_domains.includes(d.domain_name));
    if (matched) setRequestDomainId(matched.domain_id);
    setRequestMessage('');
    setErrorMsg(null);
    setSuccessMsg(null);
  };

  useEffect(() => {
    // Load domains, student profile and initial mentors on mount
    Promise.all([
      api.getDomains().catch(() => []),
      api.getStudentProfile().catch(() => null),
      fetchMentors('')
    ]).then(([doms, prof, found]) => {
      setDomains(doms);
      if (prof) setStudentProfile(prof);
      if (doms.length > 0) setRequestDomainId(doms[0].domain_id);
      // The dashboard links here with ?target= to open one mentor's request form.
      const target = Number(new URLSearchParams(window.location.search).get('target'));
      const mentor = found?.find(m => m.mentor_user_id === target && m.accepting_requests);
      if (mentor) handleOpenRequestModal(mentor);
    });
  }, []);

  const handleDomainFilterChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const val = e.target.value === '' ? '' : Number(e.target.value);
    setSelectedDomain(val);
  };

  useEffect(() => {
    if (isInitialMount.current) {
      isInitialMount.current = false;
      return;
    }
    fetchMentors(selectedDomain);
  }, [selectedDomain]);

  const handleDemoStudentLogin = async () => {
    try {
      setLoading(true);
      await api.login('aarav.sharma@alumniconnect.edu', 'Password123!');
      const prof = await api.getStudentProfile().catch(() => null);
      if (prof) setStudentProfile(prof);
      setAuthError(false);
      await fetchMentors(selectedDomain);
    } catch (e: any) {
      console.error("Demo login error:", e);
    } finally {
      setLoading(false);
    }
  };

  const handleSendRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetMentor) return;

    setSubmitting(true);
    setErrorMsg(null);
    try {
      await api.submitMentorshipRequest({
        mentor_user_id: targetMentor.mentor_user_id,
        domain_id: requestDomainId,
        request_message: requestMessage,
        career_goal_snapshot: studentProfile?.career_goal
      });
      setSuccessMsg(`Your request was sent to ${targetMentor.full_name}.`);
      setTimeout(() => {
        setTargetMentor(null);
        setSuccessMsg(null);
      }, 2000);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to submit mentorship request');
    } finally {
      setSubmitting(false);
    }
  };

  const hasNoSkills = studentProfile !== null && !studentProfile.skills?.length;

  return (
    <>
      <PageHeader
        title="Find mentors"
        description="Ranked by how well each mentor fits your skills, interests and goal."
        action={
          <label className="block">
            <span className="sr-only">Field</span>
            <select value={selectedDomain} onChange={handleDomainFilterChange} className="input min-w-[16rem]">
              <option value="">All fields</option>
              {domains.map(d => <option key={d.domain_id} value={d.domain_id}>{d.domain_name}</option>)}
            </select>
          </label>
        }
      />

      {hasNoSkills && mentors.length > 0 && (
        <div className="mb-6 flex flex-col gap-4 rounded-xl border border-marigold-300 bg-marigold-50 p-5 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-marigold-800">
            <strong className="block font-bold">Add your skills for better matches</strong>
            These suggestions cannot take your skills into account yet.
          </p>
          <Link href="/student/profile" className="btn-primary">Add skills</Link>
        </div>
      )}

      {loading ? (
        <Loading rows={3} className="h-52" />
      ) : authError ? (
        <EmptyState
          icon={LogIn} title="Sign in as a student to see matches"
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <button type="button" onClick={handleDemoStudentLogin} className="btn-primary">Use the demo student</button>
              <Link href="/login" className="btn-secondary">Go to sign in</Link>
            </div>
          }
        >
          Matches are worked out from your own skills, interests and department.
        </EmptyState>
      ) : loadError ? (
        <Alert tone="bad">{loadError}</Alert>
      ) : mentors.length === 0 ? (
        hasNoSkills ? (
          <EmptyState icon={Compass} title="Tell us what you know first" action={<Link href="/student/profile" className="btn-primary">Add skills</Link>}>
            Mentors are matched on shared skills, interests and goals. Add a few to see who fits.
          </EmptyState>
        ) : (
          <EmptyState icon={SearchX} title="No mentors in this field yet">Try another field, or look at all of them.</EmptyState>
        )
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          {mentors.map(mentor => (
            <article key={mentor.mentor_user_id} className="card flex flex-col">
              <div className="flex items-start gap-4">
                <Avatar name={mentor.full_name} className="h-14 w-14 text-lg" />
                <div className="min-w-0 flex-1">
                  <h2 className="text-lg font-bold leading-snug">{mentor.full_name}</h2>
                  <p className="text-ink-700">{mentor.job_title}{mentor.company_name ? `, ${mentor.company_name}` : ''}</p>
                  <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-ink-500">
                    <span>{mentor.years_experience} years’ experience</span>
                    <Rating value={mentor.average_rating} count={mentor.review_count} />
                  </p>
                </div>
                <p className="shrink-0 text-right leading-none">
                  <span className="text-3xl font-bold tracking-tight text-pine-700">{Math.round(mentor.overall_score)}%</span>
                  <span className="mt-1 block text-[13px] text-ink-500">match</span>
                </p>
              </div>

              {(mentor.matched_skills.length > 0 || mentor.matched_domains.length > 0 || mentor.shared_alumni) && (
                <div className="mt-5">
                  <p className="text-sm font-semibold text-ink-700">What you share</p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {[...mentor.matched_skills, ...mentor.matched_domains].map(item => <span key={item} className="tag">{item}</span>)}
                    {mentor.shared_alumni && <span className="tag">Same department</span>}
                  </div>
                </div>
              )}

              <details className="group mt-4" open={mentor.rank_position <= 2}>
                <summary className="flex w-fit cursor-pointer list-none items-center gap-1 text-sm font-semibold text-pine-700 [&::-webkit-details-marker]:hidden">
                  How this score is made
                  <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" aria-hidden />
                </summary>
                <dl className="mt-3 space-y-2.5">
                  {FACTORS.map(([label, weight, key]) => (
                    <div key={key} className="grid grid-cols-[7.5rem_1fr_2.25rem] items-center gap-3 text-sm">
                      <dt className="text-ink-700">{label} <span className="text-ink-500">{weight}%</span></dt>
                      <dd><Meter value={mentor[key]} label={`${label} score`} /></dd>
                      <dd className="text-right font-semibold text-ink-900">{Math.round(mentor[key])}</dd>
                    </div>
                  ))}
                </dl>
                <p className="hint">The percentage beside each factor is how much it counts towards the match.</p>
              </details>

              <div className="mt-auto pt-5">
                <button type="button" onClick={() => handleOpenRequestModal(mentor)} disabled={!mentor.accepting_requests} className="btn-primary w-full">
                  {mentor.accepting_requests ? 'Request Mentorship' : 'Not taking requests now'}
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {targetMentor && (
        <Modal
          title={`Write to ${targetMentor.full_name}`}
          description={`${targetMentor.job_title}${targetMentor.company_name ? `, ${targetMentor.company_name}` : ''}`}
          onClose={() => setTargetMentor(null)}
        >
          <form className="space-y-5" onSubmit={handleSendRequest}>
            {errorMsg && <Alert tone="bad">{errorMsg}</Alert>}
            {successMsg && <Alert tone="good">{successMsg}</Alert>}
            <Field label="Field you want help with">
              <select value={requestDomainId} onChange={e => setRequestDomainId(Number(e.target.value))} className="input">
                {domains.map(d => <option key={d.domain_id} value={d.domain_id}>{d.domain_name}</option>)}
              </select>
            </Field>
            <Field label="Your message" hint="Say what you have tried so far and what you want to be able to do.">
              <textarea
                rows={5} required value={requestMessage} onChange={e => setRequestMessage(e.target.value)} className="input"
                placeholder="Describe what areas you are looking for advice on..."
              />
            </Field>
            <FormActions>
              <button type="button" onClick={() => setTargetMentor(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={submitting || successMsg !== null} className="btn-primary">{submitting ? 'Sending…' : 'Submit Request'}</button>
            </FormActions>
          </form>
        </Modal>
      )}
    </>
  );
}
