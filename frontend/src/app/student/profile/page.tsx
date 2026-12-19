'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Plus, X } from 'lucide-react';
import { Alert, Field, Loading, PageHeader } from '@/components/ui';
import { humanize } from '@/lib/format';
import { api } from '@/lib/api';
import { StudentProfile, MentorshipDomain, Skill } from '@/types';

const PROFICIENCY_OPTIONS = [
  { value: 'BEGINNER', label: 'Beginner' },
  { value: 'INTERMEDIATE', label: 'Intermediate' },
  { value: 'ADVANCED', label: 'Advanced' },
  { value: 'EXPERT', label: 'Expert' },
];

export default function StudentProfilePage() {
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [domains, setDomains] = useState<MentorshipDomain[]>([]);
  const [allSkills, setAllSkills] = useState<Skill[]>([]);

  // Form states
  const [careerGoal, setCareerGoal] = useState('');
  const [bio, setBio] = useState('');
  const [gradYear, setGradYear] = useState('');

  // Skills & Domains state
  const [userSkills, setUserSkills] = useState<{
    skill_id: number;
    skill_name: string;
    proficiency_level: string;
    years_experience?: number;
  }[]>([]);

  const [userDomains, setUserDomains] = useState<{
    domain_id: number;
    domain_name: string;
    priority_order?: number;
  }[]>([]);

  // Picker states
  const [selectedSkillId, setSelectedSkillId] = useState<number | ''>('');
  const [selectedProficiency, setSelectedProficiency] = useState<string>('INTERMEDIATE');
  const [selectedDomainId, setSelectedDomainId] = useState<number | ''>('');

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.getStudentProfile(),
      api.getDomains().catch(() => []),
      api.getSkills().catch(() => [])
    ])
      .then(([p, doms, sks]) => {
        setProfile(p);
        setDomains(doms);
        setAllSkills(sks);

        setCareerGoal(p.career_goal || (doms.length > 0 ? doms[0].domain_name : 'Machine Learning & AI'));
        setBio(p.bio || '');
        setGradYear(p.expected_graduation_year ? String(p.expected_graduation_year) : '');

        setUserSkills(
          (p.skills || []).map(s => ({
            skill_id: s.skill_id,
            skill_name: s.skill_name,
            proficiency_level: s.proficiency_level || 'INTERMEDIATE'
          }))
        );

        setUserDomains(
          (p.domain_interests || []).map(d => ({
            domain_id: d.domain_id,
            domain_name: d.domain_name,
            priority_order: d.priority_order || 1
          }))
        );

        // Pre-select first unadded skill/domain
        const unaddedSkill = sks.find(s => !p.skills?.some(ps => ps.skill_id === s.skill_id));
        if (unaddedSkill) setSelectedSkillId(unaddedSkill.skill_id);

        const unaddedDomain = doms.find(d => !p.domain_interests?.some(pd => pd.domain_id === d.domain_id));
        if (unaddedDomain) setSelectedDomainId(unaddedDomain.domain_id);
      })
      .catch(err => {
        console.error("Profile load error:", err);
        setErrorMessage(err.message || "Failed to load profile details");
      })
      .finally(() => setLoading(false));
  }, []);

  const handleAddSkill = () => {
    if (!selectedSkillId) return;
    const skillObj = allSkills.find(s => s.skill_id === Number(selectedSkillId));
    if (!skillObj) return;

    if (userSkills.some(s => s.skill_id === skillObj.skill_id)) return;

    const updated = [
      ...userSkills,
      {
        skill_id: skillObj.skill_id,
        skill_name: skillObj.skill_name,
        proficiency_level: selectedProficiency,
        years_experience: 1.0
      }
    ];
    setUserSkills(updated);

    // Update picker to next available
    const nextSkill = allSkills.find(s => !updated.some(us => us.skill_id === s.skill_id));
    setSelectedSkillId(nextSkill ? nextSkill.skill_id : '');
  };

  const handleRemoveSkill = (skillId: number) => {
    setUserSkills(prev => prev.filter(s => s.skill_id !== skillId));
  };

  const handleAddDomain = () => {
    if (!selectedDomainId) return;
    const domainObj = domains.find(d => d.domain_id === Number(selectedDomainId));
    if (!domainObj) return;

    if (userDomains.some(d => d.domain_id === domainObj.domain_id)) return;

    const updated = [
      ...userDomains,
      {
        domain_id: domainObj.domain_id,
        domain_name: domainObj.domain_name,
        priority_order: userDomains.length + 1
      }
    ];
    setUserDomains(updated);

    // Update picker to next available
    const nextDomain = domains.find(d => !updated.some(ud => ud.domain_id === d.domain_id));
    setSelectedDomainId(nextDomain ? nextDomain.domain_id : '');
  };

  const handleRemoveDomain = (domainId: number) => {
    setUserDomains(prev => prev.filter(d => d.domain_id !== domainId));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveSuccess(false);
    setErrorMessage(null);

    try {
      // 1. Update core profile
      const updatedProfile = await api.updateStudentProfile({
        career_goal: careerGoal,
        bio: bio,
        expected_graduation_year: gradYear ? parseInt(gradYear) : undefined
      });

      // 2. Synchronize skills and domains in SQL & Neo4j graph, invalidating Redis cache
      const syncedProfile = await api.syncStudentSkillsAndDomains({
        skills: userSkills.map(s => ({
          skill_id: s.skill_id,
          proficiency_level: s.proficiency_level,
          years_experience: s.years_experience || 0
        })),
        domains: userDomains.map((d, idx) => ({
          domain_id: d.domain_id,
          priority_order: idx + 1
        }))
      });

      setProfile(syncedProfile || updatedProfile);
      setSaveSuccess(true);
    } catch (err: any) {
      console.error("Save profile error:", err);
      setErrorMessage(err.message || 'Failed to save profile changes');
    } finally {
      setSaving(false);
    }
  };

  const availableSkillsToAdd = allSkills.filter(
    s => !userSkills.some(us => us.skill_id === s.skill_id)
  );

  const availableDomainsToAdd = domains.filter(
    d => !userDomains.some(ud => ud.domain_id === d.domain_id)
  );

  const goals = domains.map(d => d.domain_name);
  if (careerGoal && !goals.includes(careerGoal)) goals.unshift(careerGoal);

  return (
    <div className="max-w-3xl">
      <PageHeader title="Profile and skills" description="Your skills, interests and goal decide which mentors are suggested to you." />

      <div className="mb-6 space-y-3 empty:hidden">
        {saveSuccess && (
          <Alert tone="good">Profile saved. <Link href="/student/mentors" className="font-bold underline underline-offset-4">See your updated matches</Link></Alert>
        )}
        {errorMessage && <Alert tone="bad">{errorMessage}</Alert>}
      </div>

      {loading ? <Loading className="h-56" /> : profile && (
        <form className="space-y-6" onSubmit={handleSave}>
          <section className="card space-y-5">
            <h2 className="text-lg font-bold">Skills</h2>
            {userSkills.length === 0 ? (
              <p className="text-ink-600">No skills added yet. Start with the ones you use most.</p>
            ) : (
              <ul className="flex flex-wrap gap-2">
                {userSkills.map(s => (
                  <li key={s.skill_id} className="inline-flex items-center gap-2 rounded-lg bg-pine-50 py-1.5 pl-3 pr-1.5 text-sm text-pine-900">
                    <span><strong className="font-bold">{s.skill_name}</strong> {humanize(s.proficiency_level).toLowerCase()}</span>
                    <button type="button" onClick={() => handleRemoveSkill(s.skill_id)} aria-label={`Remove ${s.skill_name}`} className="rounded p-1 text-pine-700 hover:bg-pine-100 hover:text-rose-700">
                      <X className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <div className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
              <Field label="Add a skill">
                <select value={selectedSkillId} onChange={e => setSelectedSkillId(e.target.value ? Number(e.target.value) : '')} className="input">
                  <option value="">Choose a skill</option>
                  {availableSkillsToAdd.map(s => <option key={s.skill_id} value={s.skill_id}>{s.skill_name}</option>)}
                </select>
              </Field>
              <Field label="How well you know it">
                <select value={selectedProficiency} onChange={e => setSelectedProficiency(e.target.value)} className="input">
                  {PROFICIENCY_OPTIONS.map(opt => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
                </select>
              </Field>
              <button type="button" onClick={handleAddSkill} disabled={!selectedSkillId} className="btn-secondary min-h-[42px]">
                <Plus className="h-4 w-4" aria-hidden /> Add skill
              </button>
            </div>
          </section>

          <section className="card space-y-5">
            <div>
              <h2 className="text-lg font-bold">Fields that interest you</h2>
              <p className="text-sm text-ink-600">Put the most important first. The order affects your matches.</p>
            </div>
            {userDomains.length > 0 && (
              <ol className="space-y-2">
                {userDomains.map((d, idx) => (
                  <li key={d.domain_id} className="flex items-center gap-3 rounded-lg border border-ink-200 py-1.5 pl-4 pr-2">
                    <span className="font-bold text-pine-700">{idx + 1}</span>
                    <span className="flex-1 font-medium text-ink-900">{d.domain_name}</span>
                    <button type="button" onClick={() => handleRemoveDomain(d.domain_id)} aria-label={`Remove ${d.domain_name}`} className="rounded p-2 text-ink-500 hover:bg-ink-100 hover:text-rose-700">
                      <X className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ol>
            )}
            <div className="grid items-end gap-3 sm:grid-cols-[1fr_auto]">
              <Field label="Add a field">
                <select value={selectedDomainId} onChange={e => setSelectedDomainId(e.target.value ? Number(e.target.value) : '')} className="input">
                  <option value="">Choose a field</option>
                  {availableDomainsToAdd.map(d => <option key={d.domain_id} value={d.domain_id}>{d.domain_name}</option>)}
                </select>
              </Field>
              <button type="button" onClick={handleAddDomain} disabled={!selectedDomainId} className="btn-secondary min-h-[42px]">
                <Plus className="h-4 w-4" aria-hidden /> Add field
              </button>
            </div>
          </section>

          <section className="card space-y-5">
            <h2 className="text-lg font-bold">About you</h2>
            <dl className="grid gap-4 rounded-lg bg-ink-50 p-4 sm:grid-cols-3">
              {([['Name', profile.display_name], ['Roll number', profile.student_number], ['Department', profile.department_name || '–']] as const).map(([label, value]) => (
                <div key={label}>
                  <dt className="text-sm text-ink-600">{label}</dt>
                  <dd className="font-semibold text-ink-900 [overflow-wrap:anywhere]">{value}</dd>
                </div>
              ))}
            </dl>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="Career goal">
                <select value={careerGoal} onChange={e => setCareerGoal(e.target.value)} className="input">
                  {goals.map(goal => <option key={goal} value={goal}>{goal}</option>)}
                </select>
              </Field>
              <Field label="Graduation year">
                <input type="number" value={gradYear} onChange={e => setGradYear(e.target.value)} className="input" />
              </Field>
            </div>
            <Field label="About me">
              <textarea rows={4} value={bio} onChange={e => setBio(e.target.value)} className="input" placeholder="Your interests, projects and what you want to learn next" />
            </Field>
          </section>

          <div className="flex justify-end">
            <button type="submit" disabled={saving} className="btn-primary px-6">{saving ? 'Saving…' : 'Save Profile Changes'}</button>
          </div>
        </form>
      )}
    </div>
  );
}
