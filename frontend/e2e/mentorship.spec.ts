import { expect, openAs, test } from './support';

test('request, accept, publish, book, complete, review and notify', {
  tag: ['@REQ-001', '@REQ-006', '@AVL-001', '@BKG-001', '@SES-002', '@REV-001', '@OUT-006', '@OUT-008'],
}, async ({ browser, setup }) => {
  const [student, mentor] = [await setup.student(), await setup.mentor()];
  // Only the ten best matches are listed. A shared skill ranks this mentor above other tests' mentors.
  const skill = { skill_id: 1, proficiency_level: 'EXPERT' };
  await setup.call('POST', '/students/skills', student, skill);
  await setup.call('POST', '/mentors/skills', mentor, skill);
  const studentPage = await (await browser.newContext()).newPage();
  const mentorPage = await (await browser.newContext()).newPage();

  await openAs(studentPage, student, '/student/mentors');
  const card = studentPage.locator('.card', { hasText: mentor.name });
  await card.getByRole('button', { name: 'Request Mentorship' }).click();
  await studentPage.getByPlaceholder('Describe what areas').fill('I would like help with ML interviews');
  await studentPage.getByRole('button', { name: 'Submit Request' }).click();
  await expect(studentPage.getByText(/request.*(sent|submitted)/i).first()).toBeVisible();

  await openAs(mentorPage, mentor, '/mentor/requests');
  await expect(mentorPage.getByText('I would like help with ML interviews')).toBeVisible();
  await mentorPage.getByRole('button', { name: 'Accept Mentee' }).click();
  await expect(mentorPage.getByText('Request accepted!')).toBeVisible();

  await mentorPage.goto('/mentor/availability');
  await mentorPage.getByRole('button', { name: 'Publish Slot' }).click();
  await expect(mentorPage.getByText('Availability slot published successfully!')).toBeVisible();

  await studentPage.goto('/student/sessions');
  await studentPage.getByRole('button', { name: 'Reserve Slot' }).click();
  await studentPage.getByRole('button', { name: 'Confirm Booking' }).click();
  await expect(studentPage.getByText('Session booked successfully!')).toBeVisible();
  await expect(studentPage.getByRole('button', { name: 'Reserve Slot' })).toHaveCount(0);

  await mentorPage.goto('/mentor/sessions');
  await mentorPage.getByRole('button', { name: 'Record Outcome' }).click();
  await mentorPage.locator('label:has-text("Discussion Summary") + textarea').fill('Covered system design');
  await mentorPage.getByRole('button', { name: 'Save Evaluation' }).click();
  await expect(mentorPage.getByText(/Outcome recorded for Session/)).toBeVisible();
  await expect(mentorPage.getByRole('button', { name: 'Record Outcome' })).toHaveCount(0);

  await studentPage.goto('/student/sessions');
  await expect(studentPage.getByText('Covered system design')).toBeVisible();
  await studentPage.getByRole('button', { name: 'Submit Mentor Rating' }).click();
  await studentPage.getByRole('button', { name: 'Submit Review' }).click();
  await expect(studentPage.getByText('Mentor rating submitted')).toBeVisible();

  // Written by the separate worker process, so allow for its polling interval.
  await expect(async () => {
    await studentPage.reload();
    await studentPage.getByTitle('Notifications').click();
    await expect(studentPage.locator('header')).toContainText(/accepted/i, { timeout: 1_000 });
  }).toPass({ timeout: 20_000 });
});

test('a declined request shows the reason to the student', { tag: '@REQ-008' }, async ({ browser, setup }) => {
  const [student, mentor] = [await setup.student(), await setup.mentor()];
  await setup.ask(student, mentor);
  const mentorPage = await (await browser.newContext()).newPage();
  await openAs(mentorPage, mentor, '/mentor/requests');
  await mentorPage.getByRole('button', { name: 'Decline' }).click();
  await mentorPage.locator('form textarea').fill('Fully committed this term');
  await mentorPage.getByRole('button', { name: 'Confirm Decline' }).click();
  await expect(mentorPage.getByText('No Pending Requests')).toBeVisible();

  const studentPage = await (await browser.newContext()).newPage();
  await openAs(studentPage, student, '/student/requests');
  await expect(studentPage.getByText('Fully committed this term')).toBeVisible();
});

test('a full mentor sees why a second student cannot be accepted', { tag: ['@CAP-003', '@UX-003'] }, async ({ page, setup }) => {
  const mentor = await setup.mentor(1);
  await setup.ask(await setup.student(), mentor);
  await setup.ask(await setup.student(), mentor);
  await openAs(page, mentor, '/mentor/requests');
  await page.getByRole('button', { name: 'Accept Mentee' }).first().click();
  await expect(page.getByText('Request accepted!')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Accept Mentee' })).toHaveCount(1);
  await page.getByRole('button', { name: 'Accept Mentee' }).click();
  await expect(page.getByText(/capacity/i)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Accept Mentee' })).toBeEnabled();
});

test('a slot taken by someone else is explained, not booked twice', { tag: ['@BKG-004', '@BKG-017', '@UX-003'] }, async ({ page, setup }) => {
  const mentor = await setup.mentor();
  const [slow, quick] = [await setup.student(), await setup.student()];
  await setup.allocate(slow, mentor);
  const allocation = await setup.allocate(quick, mentor);
  const slot = await setup.slot(mentor);
  await openAs(page, slow, '/student/sessions');
  await page.getByRole('button', { name: 'Reserve Slot' }).click();
  await setup.call('POST', '/bookings/', quick, {
    availability_id: slot.availability_id, allocation_id: allocation.allocation_id, idempotency_key: `quick-${slot.availability_id}`,
  });
  await page.getByRole('button', { name: 'Confirm Booking' }).click();
  await expect(page.getByText(/slot.*(available|open|booked)/i).last()).toBeVisible();
  await expect(page.getByText('Session booked successfully!')).toHaveCount(0);
  expect(await setup.call('GET', '/bookings/student', slow)).toEqual([]);
});

test('double-clicking Confirm makes one booking', { tag: ['@BKG-008', '@UX-003'] }, async ({ page, setup }) => {
  const [student, mentor] = [await setup.student(), await setup.mentor()];
  await setup.allocate(student, mentor);
  await setup.slot(mentor);
  await openAs(page, student, '/student/sessions');
  await page.getByRole('button', { name: 'Reserve Slot' }).click();
  await page.getByRole('button', { name: 'Confirm Booking' }).dblclick();
  await expect(page.getByText('Session booked successfully!')).toBeVisible();
  expect(await setup.call('GET', '/bookings/student', student)).toHaveLength(1);
});

test('cancelling a booking frees the slot', { tag: ['@BKG-013', '@BKG-014', '@BKG-016'] }, async ({ page, setup }) => {
  const [student, mentor] = [await setup.student(), await setup.mentor()];
  await setup.book(student, mentor);
  await openAs(page, student, '/student/sessions');
  await page.getByRole('button', { name: 'Cancel booking' }).click();
  await expect(page.getByText('Booking cancelled successfully.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Reserve Slot' })).toBeVisible();
});

test('mentor and student see the local time that was entered', { tag: '@BKG-018' }, async ({ browser, page, setup }) => {
  const [student, mentor] = [await setup.student(), await setup.mentor()];
  await setup.allocate(student, mentor);
  await openAs(page, mentor, '/mentor/availability');
  const inputs = page.locator('input[type="datetime-local"]');
  await expect(inputs.first()).toHaveValue(/T10:00$/); // the form promises tomorrow at 10:00
  await page.getByRole('button', { name: 'Publish Slot' }).click();
  await expect(page.getByText(/^10:00 – 10:45$/)).toBeVisible();

  const [slot] = await setup.call('GET', '/availability/mentor', mentor);
  expect(slot.starts_at).toMatch(/T04:30:00Z$/); // 10:00 in India

  const abroad = await (await browser.newContext({ timezoneId: 'Europe/Berlin', locale: 'en-GB' })).newPage();
  await openAs(abroad, student, '/student/sessions');
  const berlin = new Date(slot.starts_at).toLocaleTimeString('en-GB', { timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit' });
  await expect(abroad.getByText(new RegExp(`^${berlin} – `))).toBeVisible();
});

test('a server failure shows a reference and no internals', { tag: '@UX-003' }, async ({ page, setup }) => {
  const [student, mentor] = [await setup.student(), await setup.mentor()];
  await setup.allocate(student, mentor);
  await setup.slot(mentor);
  await page.route('**/api/v1/bookings', (route) => route.request().method() === 'POST'
    ? route.fulfill({ status: 500, json: { detail: 'Something went wrong. Reference: abc123', error_id: 'abc123' } })
    : route.continue());
  await openAs(page, student, '/student/sessions');
  await page.getByRole('button', { name: 'Reserve Slot' }).click();
  await page.getByRole('button', { name: 'Confirm Booking' }).click();
  await expect(page.getByText('Reference: abc123')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Confirm Booking' })).toBeEnabled();
});

test('mentor profile changes are saved', { tag: '@CAP-002' }, async ({ page, setup }) => {
  const mentor = await setup.mentor();
  await openAs(page, mentor, '/mentor/profile');
  await page.getByLabel('Currently Accepting New Mentorship Requests').uncheck();
  await page.getByRole('button', { name: 'Save Profile Changes' }).click();
  await expect(page.getByText('updated successfully')).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('Currently Accepting New Mentorship Requests')).not.toBeChecked();
});
