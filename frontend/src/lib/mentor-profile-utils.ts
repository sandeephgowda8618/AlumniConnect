const DEFAULT_MENTEE_QUOTA = 3;

export function normalizeMenteeQuota(value: unknown): number {
  if (value === null || value === undefined || value === '') return DEFAULT_MENTEE_QUOTA;
  const quota = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(quota)) return DEFAULT_MENTEE_QUOTA;
  return Math.min(10, Math.max(1, Math.trunc(quota)));
}
