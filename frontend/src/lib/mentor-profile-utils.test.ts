import { describe, expect, it } from 'vitest';
import { normalizeMenteeQuota } from './mentor-profile-utils';

describe('normalizeMenteeQuota', () => {
  it('uses the default for missing and non-finite API values', () => {
    expect(normalizeMenteeQuota(undefined)).toBe(3);
    expect(normalizeMenteeQuota(null)).toBe(3);
    expect(normalizeMenteeQuota(Number.NaN)).toBe(3);
    expect(normalizeMenteeQuota(Number.POSITIVE_INFINITY)).toBe(3);
  });

  it('converts valid values to whole numbers within the input limits', () => {
    expect(normalizeMenteeQuota('4')).toBe(4);
    expect(normalizeMenteeQuota(4.8)).toBe(4);
    expect(normalizeMenteeQuota(0)).toBe(1);
    expect(normalizeMenteeQuota(11)).toBe(10);
  });
});
