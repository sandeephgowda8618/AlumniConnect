import { randomBytes } from 'node:crypto';
import { ADMIN, PASSWORD, expect, openAs, signIn, test } from './support';

const PAGES = {
  student: ['dashboard', 'mentors', 'requests', 'sessions', 'profile'],
  mentor: ['dashboard', 'requests', 'availability', 'sessions', 'profile'],
  admin: ['dashboard', 'funnel', 'capacity', 'audit'],
};

test('a student registers, signs out and signs in again', { tag: ['@ID-001', '@ID-006'] }, async ({ page }) => {
  const id = randomBytes(5).toString('hex');
  await page.goto('/register');
  await page.getByPlaceholder('John Doe').fill(`Form Student ${id}`);
  await page.getByPlaceholder('john@alumniconnect.edu').fill(`form.${id}@example.edu`);
  await page.getByPlaceholder('••••••••').fill(PASSWORD);
  await page.locator('label:has-text("Student Roll No") + input').fill(`F-${id}`);
  await page.locator('button[type=submit]').click();
  await expect(page).toHaveURL(/\/student\/dashboard/);
  await expect(page.getByRole('heading', { name: `Welcome back, Form Student ${id}` })).toBeVisible();

  await page.getByTitle('Log out').click();
  await expect(page).toHaveURL(/\/login/);
  await signIn(page, `form.${id}@example.edu`);
  await expect(page).toHaveURL(/\/student\/dashboard/);
});

test('a mentor registers', { tag: '@ID-002' }, async ({ page }) => {
  const id = randomBytes(5).toString('hex');
  await page.goto('/register');
  await page.getByRole('button', { name: /mentor/i }).first().click();
  await page.getByPlaceholder('John Doe').fill(`Form Mentor ${id}`);
  await page.getByPlaceholder('john@alumniconnect.edu').fill(`mentor.${id}@example.edu`);
  await page.getByPlaceholder('••••••••').fill(PASSWORD);
  await page.locator('button[type=submit]').click();
  await expect(page).toHaveURL(/\/mentor\/dashboard/);
  await expect(page.getByRole('heading', { name: `Form Mentor ${id}` })).toBeVisible();
});

test('registration problems are explained in words', { tag: ['@ID-003', '@ID-005', '@UX-003'] }, async ({ page, setup }) => {
  const existing = await setup.student();
  await page.goto('/register');
  await page.getByPlaceholder('John Doe').fill('Copy');
  await page.getByPlaceholder('john@alumniconnect.edu').fill(existing.email);
  await page.getByPlaceholder('••••••••').fill('short');
  await page.locator('button[type=submit]').click();
  await expect(page.getByText(/password: .*at least/i)).toBeVisible();
  await page.getByPlaceholder('••••••••').fill(PASSWORD);
  await page.locator('button[type=submit]').click();
  await expect(page.getByText('An account with this email already exists')).toBeVisible();
  await expect(page).toHaveURL(/\/register/);
});

test('a wrong password shows why and stays on the form', { tag: '@UX-003' }, async ({ page, setup }) => {
  const student = await setup.student();
  await signIn(page, student.email, 'not-the-password');
  await expect(page.getByText(/(incorrect|invalid).*password/i)).toBeVisible();
  await expect(page).toHaveURL(/\/login/);
});

test('an expired session returns to the login page', { tag: '@ID-007' }, async ({ page, setup }) => {
  const student = await setup.student();
  await openAs(page, { ...student, token: student.token.slice(0, -4) + 'AAAA' }, '/student/dashboard');
  await expect(page).toHaveURL(/\/login/);
});

test('signed-out visitors are sent to the login page', { tag: '@ID-008' }, async ({ page }) => {
  for (const path of ['/student/dashboard', '/mentor/requests', '/admin/audit']) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/login/);
  }
});

test('each role is kept out of the other portals', { tag: ['@ID-008', '@ADM-004'] }, async ({ page, setup }) => {
  const attempts = [
    [await setup.student(), ['/mentor/requests', '/admin/audit']],
    [await setup.mentor(), ['/student/sessions', '/admin/dashboard']],
  ] as const;
  for (const [account, paths] of attempts) {
    for (const path of paths) {
      await openAs(page, account, path);
      await expect(page.getByText('not available for your account')).toBeVisible();
    }
  }
});

for (const [portal, names] of Object.entries(PAGES)) {
  test(`every ${portal} page opens from the menu without a failed request`, { tag: '@UX-003' }, async ({ page, setup }) => {
    const failures: string[] = [];
    page.on('response', (response) => {
      if (response.url().includes('/api/') && response.status() >= 400) failures.push(`${response.status()} ${response.url()}`);
    });
    if (portal === 'admin') await signIn(page, ADMIN.email);
    else await openAs(page, await (portal === 'student' ? setup.student() : setup.mentor()), `/${portal}/dashboard`);
    await expect(page).toHaveURL(new RegExp(`/${portal}/dashboard`));
    for (const name of names) {
      await page.locator(`aside a[href="/${portal}/${name}"]`).click();
      await expect(page).toHaveURL(new RegExp(`/${portal}/${name}`));
      await expect(page.locator('main h1')).toBeVisible();
      await expect(page.getByText(/^loading/i)).toHaveCount(0);
    }
    expect(failures).toEqual([]);
  });
}

test('pages fit a phone screen without sideways scrolling', { tag: '@UX-001' }, async ({ page, setup }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  const tooWide: string[] = [];
  const check = async (path: string) => {
    await page.goto(path);
    await page.waitForLoadState('networkidle');
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (extra > 1) tooWide.push(`${path} by ${extra}px`);
    const content = await page.locator('main').last().boundingBox();
    if (!content || content.width < 300) tooWide.push(`${path} leaves ${content?.width}px for content`);
  };
  for (const path of ['/', '/login', '/register']) await check(path);
  await openAs(page, await setup.student(), '/student/dashboard');
  for (const name of PAGES.student) await check(`/student/${name}`);
  expect(tooWide).toEqual([]);
});

test('signing in and opening a page works with the keyboard alone', { tag: '@UX-002' }, async ({ page, setup }) => {
  const student = await setup.student();
  await page.goto('/login');
  await page.getByPlaceholder('name@alumniconnect.edu').focus();
  await page.keyboard.type(student.email);
  await page.keyboard.press('Tab');
  await page.keyboard.type(PASSWORD);
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/student\/dashboard/);
  await page.locator('aside a[href="/student/mentors"]').focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/student\/mentors/);
});
