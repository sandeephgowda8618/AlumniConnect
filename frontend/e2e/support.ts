import { randomBytes } from 'node:crypto';
import { APIRequestContext, Page, expect, test as base } from '@playwright/test';

export const PASSWORD = 'Password123!';
export const ADMIN = { email: 'admin@alumniconnect.edu', password: PASSWORD };
const DAY = 24 * 60 * 60 * 1000;

export type Account = {
  id: number;
  name: string;
  email: string;
  token: string;
  user: Record<string, unknown>;
};

/** Sets data up through the API, so a browser test only clicks through what it is about. */
export class Setup {
  constructor(private request: APIRequestContext) {}

  async call(method: string, path: string, account?: Account, data?: unknown, expectOk = true) {
    const response = await this.request.fetch(`/api/v1${path}`, {
      method,
      data,
      headers: account ? { Authorization: `Bearer ${account.token}` } : {},
    });
    if (expectOk) expect(response.ok(), `${method} ${path}: ${await response.text()}`).toBeTruthy();
    return response.status() === 204 ? undefined : response.json();
  }

  private async register(kind: 'student' | 'mentor', fields: object): Promise<Account> {
    const unique = randomBytes(5).toString('hex');
    const name = `${kind === 'student' ? 'Student' : 'Mentor'} ${unique}`;
    const email = `${kind}.${unique}@example.edu`;
    const user = await this.call('POST', `/auth/register/${kind}`, undefined, {
      email, password: PASSWORD, display_name: name, ...fields,
    });
    return { id: user.user_id, name, email, token: user.access_token, user };
  }

  student() {
    return this.register('student', {
      student_number: `E2E-${randomBytes(5).toString('hex')}`,
      department_id: 1, programme: 'B.Tech', batch_year: 2024, career_goal: 'Machine Learning & AI',
    });
  }

  /** A mentor with an expert skill and domain, so recommendations can find them. */
  async mentor(maxMentees = 3) {
    const mentor = await this.register('mentor', {
      job_title: 'Engineer', years_experience: 6, max_active_mentees: maxMentees,
      alumni_department_id: 1, current_company_id: 1,
    });
    await this.call('POST', '/mentors/domains', mentor, { domain_id: 1, expertise_level: 'EXPERT', years_experience: 6 });
    return mentor;
  }

  ask(student: Account, mentor: Account) {
    return this.call('POST', '/requests/', student, {
      mentor_user_id: mentor.id, domain_id: 1, request_message: `Please guide me, ${mentor.name}`,
    });
  }

  async allocate(student: Account, mentor: Account) {
    const request = await this.ask(student, mentor);
    return this.call('POST', `/requests/${request.request_id}/accept`, mentor, {});
  }

  slot(mentor: Account, startsAt = new Date(Date.now() + 10 * DAY)) {
    startsAt.setSeconds(0, 0);
    return this.call('POST', '/availability/', mentor, {
      starts_at: startsAt.toISOString(),
      ends_at: new Date(startsAt.getTime() + 45 * 60_000).toISOString(),
    });
  }

  async book(student: Account, mentor: Account) {
    const allocation = await this.allocate(student, mentor);
    const slot = await this.slot(mentor);
    return this.call('POST', '/bookings/', student, {
      availability_id: slot.availability_id, allocation_id: allocation.allocation_id,
      idempotency_key: randomBytes(8).toString('hex'),
    });
  }
}

export async function signIn(page: Page, email: string, password = PASSWORD) {
  await page.goto('/login');
  await page.getByPlaceholder('name@alumniconnect.edu').fill(email);
  await page.getByPlaceholder('••••••••').fill(password);
  await page.getByRole('button', { name: 'Sign In', exact: true }).click();
}

/** Opens a page already signed in, without repeating the login form in every test. */
export async function openAs(page: Page, account: Account, path: string) {
  // Any same-origin address without scripts will do. Not /login, which clears the session once loaded.
  await page.goto('/api/v1/catalogues/domains');
  await page.evaluate(([token, user]) => {
    localStorage.setItem('ac_token', token);
    localStorage.setItem('ac_user', user);
  }, [account.token, JSON.stringify(account.user)]);
  await page.goto(path);
}

export const test = base.extend<{ setup: Setup; pageErrors: string[] }>({
  setup: async ({ request }, provide) => provide(new Setup(request)),
  // Every test also fails on an uncaught exception in the page.
  pageErrors: [async ({ page }, provide) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await provide(errors);
    expect(errors).toEqual([]);
  }, { auto: true }],
});

export { expect };
