'use client';

import React, { useEffect, useState } from 'react';
import { Alert, Field, Loading, PageHeader, Rating } from '@/components/ui';
import { api } from '@/lib/api';
import { MentorProfile } from '@/types';
import { normalizeMenteeQuota } from '@/lib/mentor-profile-utils';

export default function MentorProfilePage() {
  const [profile, setProfile] = useState<MentorProfile | null>(null);
  const [jobTitle, setJobTitle] = useState('');
  const [yearsExp, setYearsExp] = useState('');
  const [maxMentees, setMaxMentees] = useState(3);
  const [accepting, setAccepting] = useState(true);
  const [summary, setSummary] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getMentorProfile()
      .then(p => {
        setProfile(p);
        setJobTitle(p.job_title);
        setYearsExp(String(p.years_experience));
        setMaxMentees(normalizeMenteeQuota(p.max_active_mentees));
        setAccepting(p.accepting_requests);
        setSummary(p.professional_summary || '');
      })
      .catch(err => setError(err.message || 'Your profile could not be loaded'))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await api.updateMentorProfile({
        job_title: jobTitle,
        years_experience: parseFloat(yearsExp),
        max_active_mentees: maxMentees,
        accepting_requests: accepting,
        professional_summary: summary
      });
      setProfile(updated);
      setMessage("Profile updated successfully.");
    } catch (err: any) {
      setError(err.message || 'Your changes could not be saved');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl">
      <PageHeader title="Profile" description="This is what students see when you are suggested to them." />

      <div className="mb-6 space-y-3 empty:hidden">
        {message && <Alert tone="good">{message}</Alert>}
        {error && <Alert tone="bad">{error}</Alert>}
      </div>

      {loading ? <Loading className="h-56" /> : profile && (
        <form className="space-y-6" onSubmit={handleSave}>
          <section className="card space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-bold">{profile.display_name}</h2>
                <p className="text-ink-600">{[profile.company_name, profile.department_name && `Alumni of ${profile.department_name}`].filter(Boolean).join(' · ')}</p>
              </div>
              <Rating value={profile.average_rating} count={profile.review_count} />
            </div>
            <div className="grid gap-5 sm:grid-cols-[2fr_1fr]">
              <Field label="Job title">
                <input type="text" value={jobTitle} onChange={e => setJobTitle(e.target.value)} className="input" />
              </Field>
              <Field label="Years of experience">
                <input type="number" step="0.5" value={yearsExp} onChange={e => setYearsExp(e.target.value)} className="input" />
              </Field>
            </div>
            <Field label="About you">
              <textarea rows={4} value={summary} onChange={e => setSummary(e.target.value)} className="input" placeholder="Your background and what you most enjoy helping with" />
            </Field>
            {(profile.skills.length > 0 || profile.domain_expertises.length > 0) && (
              <div>
                <p className="label">Skills and fields</p>
                <div className="flex flex-wrap gap-1.5">
                  {profile.domain_expertises.map(d => <span key={d.domain_id} className="tag bg-pine-50 text-pine-900">{d.domain_name}</span>)}
                  {profile.skills.map(s => <span key={s.skill_id} className="tag">{s.skill_name}</span>)}
                </div>
              </div>
            )}
          </section>

          <section className="card space-y-5">
            <h2 className="text-lg font-bold">Taking on students</h2>
            <label className="flex cursor-pointer items-center gap-3">
              <input type="checkbox" checked={accepting} onChange={e => setAccepting(e.target.checked)} className="h-5 w-5 accent-pine-700" />
              <span className="font-medium text-ink-900">Currently Accepting New Mentorship Requests</span>
            </label>
            <div className="max-w-xs">
              <Field label="Students at one time" hint={`You have ${profile.active_mentees_count || 0} now.`}>
                <input
                  type="number" min="1" max="10" value={maxMentees} className="input"
                  onChange={e => {
                    const value = e.currentTarget.valueAsNumber;
                    if (Number.isFinite(value)) setMaxMentees(normalizeMenteeQuota(value));
                  }}
                />
              </Field>
            </div>
          </section>

          <div className="flex justify-end">
            <button type="submit" disabled={saving} className="btn-primary px-6">{saving ? 'Saving…' : 'Save Profile Changes'}</button>
          </div>
        </form>
      )}
    </div>
  );
}
