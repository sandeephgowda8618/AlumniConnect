'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Briefcase, GraduationCap } from 'lucide-react';
import AuthFrame from '@/components/AuthFrame';
import { Alert, Field } from '@/components/ui';
import { api } from '@/lib/api';
import { MentorshipDomain } from '@/types';

const FALLBACK_GOALS = [
  'Machine Learning & AI', 'Cloud Computing & DevOps', 'Full-Stack Web Engineering',
  'Distributed Systems & Microservices', 'Data Engineering & Analytics',
];

export default function RegisterPage() {
  const router = useRouter();
  const [role, setRole] = useState<'STUDENT' | 'MENTOR'>('STUDENT');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [domains, setDomains] = useState<MentorshipDomain[]>([]);

  // Student specific
  const [studentNumber, setStudentNumber] = useState('2024CS099');
  const [programme, setProgramme] = useState('B.Tech Computer Science');
  const [graduationYear, setGraduationYear] = useState('2026');
  const [careerGoal, setCareerGoal] = useState('Machine Learning & AI');

  // Mentor specific
  const [jobTitle, setJobTitle] = useState('Principal Software Engineer');
  const [yearsExp, setYearsExp] = useState('8.5');
  const [maxMentees, setMaxMentees] = useState('3');

  useEffect(() => {
    api.getDomains()
      .then(doms => {
        if (doms && doms.length > 0) {
          setDomains(doms);
          setCareerGoal(doms[0].domain_name);
        }
      })
      .catch(err => {
        console.error("Failed to fetch domain catalogue:", err);
      });
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      if (role === 'STUDENT') {
        await api.registerStudent({
          email,
          password,
          display_name: displayName,
          student_number: studentNumber,
          department_id: 1,
          programme,
          batch_year: 2022,
          expected_graduation_year: parseInt(graduationYear),
          career_goal: careerGoal
        });
        router.push('/student/dashboard');
      } else {
        await api.registerMentor({
          email,
          password,
          display_name: displayName,
          job_title: jobTitle,
          years_experience: parseFloat(yearsExp),
          max_active_mentees: parseInt(maxMentees),
          alumni_department_id: 1,
          current_company_id: 1
        });
        router.push('/mentor/dashboard');
      }
    } catch (err: any) {
      setError(err.message || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  const goals = domains.length > 0 ? domains.map(d => d.domain_name) : FALLBACK_GOALS;

  return (
    <AuthFrame
      title="Create your account"
      footer={<>Already have an account? <Link href="/login" className="link">Sign in</Link></>}
    >
      <div className="grid grid-cols-2 gap-1 rounded-xl bg-ink-100 p-1" role="group" aria-label="Account type">
        {([['STUDENT', 'I am a student', GraduationCap], ['MENTOR', 'I am a mentor', Briefcase]] as const).map(([value, label, Icon]) => (
          <button
            key={value}
            type="button"
            aria-pressed={role === value}
            onClick={() => setRole(value)}
            className={`btn px-2 ${role === value ? 'bg-white text-pine-800 shadow-card' : 'text-ink-600 hover:text-ink-900'}`}
          >
            <Icon className="h-4 w-4" aria-hidden /> {label}
          </button>
        ))}
      </div>

      {error && <Alert tone="bad">{error}</Alert>}

      <form className="space-y-5" onSubmit={handleSubmit}>
        <Field label="Full name">
          <input type="text" required autoComplete="name" className="input" placeholder="John Doe"
            value={displayName} onChange={e => setDisplayName(e.target.value)} />
        </Field>
        <Field label="Email">
          <input type="email" required autoComplete="email" className="input" placeholder="john@alumniconnect.edu"
            value={email} onChange={e => setEmail(e.target.value)} />
        </Field>
        <Field label="Password" hint="At least 8 characters.">
          <input type="password" required autoComplete="new-password" className="input" placeholder="••••••••"
            value={password} onChange={e => setPassword(e.target.value)} />
        </Field>

        {role === 'STUDENT' ? (
          <>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="Student Roll No">
                <input type="text" required className="input" value={studentNumber} onChange={e => setStudentNumber(e.target.value)} />
              </Field>
              <Field label="Graduation year">
                <input type="number" required className="input" value={graduationYear} onChange={e => setGraduationYear(e.target.value)} />
              </Field>
            </div>
            <Field label="Field you want to work in" hint="This shapes your first mentor suggestions. You can change it later.">
              <select required className="input" value={careerGoal} onChange={e => setCareerGoal(e.target.value)}>
                {goals.map(goal => <option key={goal} value={goal}>{goal}</option>)}
              </select>
            </Field>
          </>
        ) : (
          <>
            <Field label="Job title">
              <input type="text" required className="input" value={jobTitle} onChange={e => setJobTitle(e.target.value)} />
            </Field>
            <div className="grid gap-5 sm:grid-cols-2">
              <Field label="Years of experience">
                <input type="number" step="0.5" required className="input" value={yearsExp} onChange={e => setYearsExp(e.target.value)} />
              </Field>
              <Field label="Students at one time">
                <input type="number" min="1" max="10" required className="input" value={maxMentees} onChange={e => setMaxMentees(e.target.value)} />
              </Field>
            </div>
          </>
        )}

        <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
          {loading ? 'Creating account…' : 'Create account'}
        </button>
      </form>
    </AuthFrame>
  );
}
