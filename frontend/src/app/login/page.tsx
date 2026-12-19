'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import AuthFrame from '@/components/AuthFrame';
import { Alert, Field } from '@/components/ui';
import { api } from '@/lib/api';

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    // Navigating to the login page clears any lingering authentication session
    api.clearAuth();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const user = await api.login(email, password);
      if (user.role === 'STUDENT') router.push('/student/dashboard');
      else if (user.role === 'MENTOR') router.push('/mentor/dashboard');
      else router.push('/admin/dashboard');
    } catch (err: any) {
      setError(err.message || 'Login failed. Please verify your credentials.');
    } finally {
      setLoading(false);
    }
  };

  const setDemoCredentials = (demoEmail: string) => {
    setEmail(demoEmail);
    setPassword('Password123!');
  };

  return (
    <AuthFrame
      title="Sign in"
      footer={<>New here? <Link href="/register" className="link">Create an account</Link></>}
    >
      {error && <Alert tone="bad">{error}</Alert>}

      <form className="space-y-5" onSubmit={handleSubmit}>
        <Field label="Email">
          <input
            type="email" required autoComplete="email" className="input"
            value={email} onChange={e => setEmail(e.target.value)} placeholder="name@alumniconnect.edu"
          />
        </Field>
        <Field label="Password">
          <input
            type="password" required autoComplete="current-password" className="input"
            value={password} onChange={e => setPassword(e.target.value)} placeholder="••••••••"
          />
        </Field>
        <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
          {loading ? 'Signing in…' : 'Sign In'}
        </button>
      </form>

      <div className="border-t border-ink-200 pt-5">
        <p className="text-sm text-ink-600">Just looking? Fill in a demo account:</p>
        <div className="mt-3 grid grid-cols-3 gap-2">
          {[['Student', 'aarav.sharma'], ['Mentor', 'rohit.verma'], ['Admin', 'admin']].map(([label, name]) => (
            <button key={name} type="button" className="btn-secondary px-2" onClick={() => setDemoCredentials(`${name}@alumniconnect.edu`)}>
              {label}
            </button>
          ))}
        </div>
      </div>
    </AuthFrame>
  );
}
