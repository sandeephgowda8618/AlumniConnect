// Load test for the targets in the testing plan: 50 users, p95 reads <= 2.5 s,
// recommendations <= 4 s, bookings <= 3 s.
//
//   k6 run -e BASE_URL=http://localhost:8000 performance/load.js
//
// It registers its own accounts and leaves them behind, so never run it on production.
import http from 'k6/http';
import { check, fail } from 'k6';
import { Counter } from 'k6/metrics';
import exec from 'k6/execution';

const API = `${__ENV.BASE_URL || 'http://localhost:8000'}/api/v1`;
const PAIRS = 10;
const SLOTS = 40; // per mentor
const RUN = Date.now().toString(36);
const doubleBooked = new Counter('double_booked_slots');

export const options = {
  setupTimeout: '60s',
  scenarios: {
    reading: { executor: 'constant-vus', exec: 'read', vus: 40, duration: '30s' },
    booking: { executor: 'shared-iterations', exec: 'book', vus: 10, iterations: PAIRS * SLOTS, maxDuration: '30s' },
  },
  thresholds: {
    'http_req_duration{kind:read}': ['p(95)<2500'],
    'http_req_duration{kind:recommend}': ['p(95)<4000'],
    'http_req_duration{kind:book}': ['p(95)<3000'],
    'http_req_failed{kind:read}': ['rate<0.01'],
    'http_req_failed{kind:recommend}': ['rate<0.01'],
    checks: ['rate>0.99'],
    double_booked_slots: ['count==0'],
  },
};

const params = (token, kind) => ({
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
  tags: { kind, name: kind },
});

function post(path, body, token, kind = 'setup') {
  return http.post(`${API}${path}`, JSON.stringify(body), params(token, kind));
}

function must(response) {
  if (response.status >= 300) fail(`${response.request.url}: ${response.status} ${response.body}`);
  return response.json();
}

export function setup() {
  const day = 24 * 3600 * 1000;
  const base = Math.floor(Date.now() / day + 5) * day;
  return Array.from({ length: PAIRS }, (_, i) => {
    const account = { password: 'Load-test-1', display_name: `Load ${RUN} ${i}` };
    const mentor = must(post('/auth/register/mentor', {
      ...account, email: `m${i}.${RUN}@example.edu`, job_title: 'Engineer', years_experience: 5,
      max_active_mentees: 5, alumni_department_id: 1,
    }));
    // Two students per mentor, so that they compete for the same slots.
    const students = [0, 1].map((n) => {
      const student = must(post('/auth/register/student', {
        ...account, email: `s${i}${n}.${RUN}@example.edu`, student_number: `${RUN}-${i}-${n}`,
        department_id: 1, programme: 'B.Tech', batch_year: 2024, career_goal: 'Machine Learning',
      }));
      const request = must(post('/requests/', {
        mentor_user_id: mentor.user_id, domain_id: 1, request_message: 'Load test',
      }, student.access_token));
      const allocation = must(post(`/requests/${request.request_id}/accept`, {}, mentor.access_token));
      return { token: student.access_token, allocation: allocation.allocation_id };
    });
    const slots = Array.from({ length: SLOTS }, (_, n) => must(post('/availability/', {
      starts_at: new Date(base + n * 3600 * 1000).toISOString(),
      ends_at: new Date(base + n * 3600 * 1000 + 1800 * 1000).toISOString(),
    }, mentor.access_token)).availability_id);
    return { mentor: mentor.user_id, students, slots };
  });
}

export function read(pairs) {
  const pair = pairs[__VU % PAIRS];
  const token = pair.students[__ITER % 2].token;
  const pages = ['/mentors/directory', `/mentors/${pair.mentor}`, '/students/profile', '/bookings/student', '/notifications/'];
  for (const page of pages) {
    check(http.get(`${API}${page}`, params(token, 'read')), { 'read succeeded': (r) => r.status === 200 });
  }
  if (__ITER % 4 === 0) {
    check(post('/recommendations/discover', {}, token, 'recommend'), { 'recommendation succeeded': (r) => r.status === 200 });
  }
}

export function book(pairs) {
  const turn = exec.scenario.iterationInTest;
  const pair = pairs[turn % PAIRS];
  const slot = pair.slots[Math.floor(turn / PAIRS)];
  const responses = http.batch(pair.students.map((student, n) => ({
    method: 'POST',
    url: `${API}/bookings/`,
    body: JSON.stringify({ availability_id: slot, allocation_id: student.allocation, idempotency_key: `${RUN}-${slot}-${n}` }),
    params: params(student.token, 'book'),
  })));
  const statuses = responses.map((response) => response.status);
  if (statuses.filter((status) => status === 201).length > 1) doubleBooked.add(1);
  check(statuses, { 'answered 201 or 409': (all) => all.every((status) => status === 201 || status === 409) });
}
