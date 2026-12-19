'use client';

import React, { useEffect, useState } from 'react';
import { format } from 'date-fns';
import { CalendarClock, Trash2 } from 'lucide-react';
import { Alert, EmptyState, Field, Loading, PageHeader, Section, StatusBadge } from '@/components/ui';
import { formatDay, formatTimeRange } from '@/lib/format';
import { api } from '@/lib/api';
import { AvailabilitySlot } from '@/types';

export default function MentorAvailabilityPage() {
  const [slots, setSlots] = useState<AvailabilitySlot[]>([]);
  const [loading, setLoading] = useState(true);
  const [startsAt, setStartsAt] = useState('');
  const [endsAt, setEndsAt] = useState('');
  const [publishing, setPublishing] = useState(false);
  const [withdrawingSlotId, setWithdrawingSlotId] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSlots = () => {
    setLoading(true);
    api.getMentorSlots()
      .then(setSlots)
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadSlots();
    // Set default initial slot time (tomorrow 10:00 - 10:45)
    const tmrw = new Date();
    tmrw.setDate(tmrw.getDate() + 1);
    tmrw.setHours(10, 0, 0, 0);
    const tmrwEnd = new Date(tmrw);
    tmrwEnd.setMinutes(tmrwEnd.getMinutes() + 45);

    // datetime-local inputs hold local time, so toISOString() (UTC) would be wrong here.
    setStartsAt(format(tmrw, "yyyy-MM-dd'T'HH:mm"));
    setEndsAt(format(tmrwEnd, "yyyy-MM-dd'T'HH:mm"));
  }, []);

  const handlePublish = async (e: React.FormEvent) => {
    e.preventDefault();
    setPublishing(true);
    setMessage(null);
    setError(null);

    try {
      await api.publishAvailabilitySlot({
        starts_at: new Date(startsAt).toISOString(),
        ends_at: new Date(endsAt).toISOString(),
      });
      setMessage("Availability slot published successfully!");
      loadSlots();
    } catch (err: any) {
      setError(err.message || 'Failed to publish slot');
    } finally {
      setPublishing(false);
    }
  };

  const handleWithdraw = async (slotId: number) => {
    setWithdrawingSlotId(slotId);
    setError(null);
    try {
      await api.withdrawAvailabilitySlot(slotId);
      setMessage('That time is no longer offered.');
      loadSlots();
    } catch (err: any) {
      setError(err.message || 'Failed to withdraw slot');
    } finally {
      setWithdrawingSlotId(null);
    }
  };

  const days = new Map<string, AvailabilitySlot[]>();
  for (const slot of [...slots].sort((a, b) => a.starts_at.localeCompare(b.starts_at))) {
    const day = formatDay(slot.starts_at);
    days.set(day, [...(days.get(day) ?? []), slot]);
  }

  return (
    <>
      <PageHeader title="Availability" description="Open times that your students can book. Everyone sees them in their own time zone." />

      <div className="mb-6 space-y-3 empty:hidden">
        {message && <Alert tone="good">{message}</Alert>}
        {error && <Alert tone="bad">{error}</Alert>}
      </div>

      <div className="grid items-start gap-10 lg:grid-cols-[20rem_1fr]">
        <form className="card space-y-5" onSubmit={handlePublish}>
          <h2 className="text-lg font-bold">Add an open time</h2>
          <Field label="Starts">
            <input type="datetime-local" required value={startsAt} onChange={e => setStartsAt(e.target.value)} className="input" />
          </Field>
          <Field label="Ends">
            <input type="datetime-local" required value={endsAt} onChange={e => setEndsAt(e.target.value)} className="input" />
          </Field>
          <button type="submit" disabled={publishing} className="btn-primary w-full">{publishing ? 'Publishing…' : 'Publish Slot'}</button>
        </form>

        <Section title="Your times">
          {loading ? <Loading className="h-16" /> : slots.length === 0 ? (
            <EmptyState icon={CalendarClock} title="No times yet">Add one to let your students book a session.</EmptyState>
          ) : (
            <div className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
              {[...days].map(([day, daySlots]) => (
                <div key={day} className="grid gap-x-6 gap-y-1 px-5 py-4 sm:grid-cols-[8rem_1fr]">
                  <h3 className="pt-1.5 font-bold">{day}</h3>
                  <ul>
                    {daySlots.map(slot => (
                      <li key={slot.availability_id} className="flex min-h-[40px] items-center gap-4">
                        <span className="flex-1 text-ink-800">{formatTimeRange(slot.starts_at, slot.ends_at)}</span>
                        <StatusBadge status={slot.slot_status} />
                        <span className="w-10">
                          {slot.slot_status === 'OPEN' && (
                            <button
                              type="button" onClick={() => handleWithdraw(slot.availability_id)} disabled={withdrawingSlotId === slot.availability_id}
                              className="rounded-lg p-2.5 text-ink-500 hover:bg-rose-50 hover:text-rose-700" aria-label="Withdraw open slot" title="Withdraw open slot"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          )}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
        </Section>
      </div>
    </>
  );
}
