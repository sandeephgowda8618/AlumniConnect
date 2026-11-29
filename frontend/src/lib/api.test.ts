import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from './api';

describe('frontend API authentication state', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal('fetch', vi.fn());
  });

  it('stores and clears the bearer token and user consistently', () => {
    api.setToken('test-token');
    api.setStoredUser({
      user_id: 7,
      email: 'student@example.test',
      display_name: 'Test Student',
      role: 'STUDENT',
      access_token: 'test-token',
    });

    expect(api.getToken()).toBe('test-token');
    expect(api.getStoredUser()).toMatchObject({ user_id: 7, role: 'STUDENT' });

    api.clearAuth();

    expect(api.getToken()).toBeNull();
    expect(localStorage.getItem('ac_user')).toBeNull();
  });

  it('rejects an expired JWT and removes the stale session', () => {
    const payload = btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) - 60 }));
    api.setToken(`header.${payload}.signature`);

    expect(api.isAuthenticated()).toBe(false);
    expect(api.getToken()).toBeNull();
  });

  it('sends login credentials and persists the returned session', async () => {
    const user = {
      user_id: 12,
      email: 'mentor@example.test',
      role: 'MENTOR',
      access_token: 'issued-token',
      display_name: 'Test Mentor',
    };
    vi.mocked(fetch).mockResolvedValueOnce(
      new Response(JSON.stringify(user), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    const result = await api.login('mentor@example.test', 'test-password');

    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining('/auth/login'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ email: 'mentor@example.test', password: 'test-password' }),
      }),
    );
    expect(result).toMatchObject(user);
    expect(api.getToken()).toBe('issued-token');
    expect(api.getStoredUser()).toMatchObject({ user_id: 12, role: 'MENTOR' });
  });
});
