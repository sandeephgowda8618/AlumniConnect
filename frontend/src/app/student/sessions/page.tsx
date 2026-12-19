'use client';

import React, { useEffect, useState } from 'react';
import { CalendarDays, Clock, NotebookPen, Star } from 'lucide-react';
import { Alert, Avatar, EmptyState, Field, FormActions, Loading, Modal, PageHeader, Section, StatusBadge } from '@/components/ui';
import { formatDateTime, formatDay, formatTimeRange, humanize } from '@/lib/format';
import { api } from '@/lib/api';
import { MentorAllocation, AvailabilitySlot, Booking, MentorshipSession } from '@/types';

export default function StudentSessionsPage() {
  const [allocations, setAllocations] = useState<MentorAllocation[]>([]);
  const [sessions, setSessions] = useState<MentorshipSession[]>([]);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [openSlots, setOpenSlots] = useState<{ [mentorId: number]: AvailabilitySlot[] }>({});
  const [loading, setLoading] = useState(true);

  // Booking Modal State
  const [selectedSlot, setSelectedSlot] = useState<{ slot: AvailabilitySlot; alloc: MentorAllocation } | null>(null);
  const [bookingType, setBookingType] = useState<'MENTORSHIP' | 'MOCK_INTERVIEW'>('MENTORSHIP');
  const [bookingSubmitting, setBookingSubmitting] = useState(false);
  const [bookingError, setBookingError] = useState<string | null>(null);
  const [cancellingBookingId, setCancellingBookingId] = useState<number | null>(null);

  // Review Modal State
  const [reviewSession, setReviewSession] = useState<MentorshipSession | null>(null);
  const [rating, setRating] = useState<number>(5);
  const [reviewText, setReviewText] = useState('');
  const [reviewSubmitting, setReviewSubmitting] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [allocs, sess, bookingList] = await Promise.all([
        api.getStudentAllocations(),
        api.getStudentSessions(),
        api.getStudentBookings()
      ]);
      setAllocations(allocs);
      setSessions(sess);
      setBookings(bookingList);

      // Load open slots for each allocated mentor
      const slotsMap: { [mentorId: number]: AvailabilitySlot[] } = {};
      for (const a of allocs) {
        if (a.allocation_status === 'ACTIVE') {
          try {
            const slots = await api.getOpenSlotsForMentor(a.mentor_user_id);
            slotsMap[a.mentor_user_id] = slots;
          } catch (e) {
            console.error(e);
          }
        }
      }
      setOpenSlots(slotsMap);
    } catch (err: any) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleCancelBooking = async (bookingId: number) => {
    setCancellingBookingId(bookingId);
    setBookingError(null);
    try {
      await api.cancelBooking(bookingId, 'Cancelled by student');
      setSuccessMessage('Booking cancelled successfully.');
      await loadData();
    } catch (err: any) {
      setBookingError(err.message || 'Booking cancellation failed');
    } finally {
      setCancellingBookingId(null);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleBookSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSlot) return;

    setBookingSubmitting(true);
    setBookingError(null);
    try {
      await api.createBooking({
        availability_id: selectedSlot.slot.availability_id,
        allocation_id: selectedSlot.alloc.allocation_id,
        booking_type: bookingType
      });
      setSelectedSlot(null);
      setSuccessMessage("Session booked successfully!");
      await loadData();
    } catch (err: any) {
      setBookingError(err.message || 'Booking failed');
    } finally {
      setBookingSubmitting(false);
    }
  };

  const handleSubmitReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reviewSession) return;

    setReviewSubmitting(true);
    setReviewError(null);
    try {
      await api.submitMentorReview({
        session_id: reviewSession.session_id,
        rating,
        review_text: reviewText
      });
      setReviewSession(null);
      setSuccessMessage("Thank you. Your review helps other students choose a mentor.");
      await loadData();
    } catch (err: any) {
      setReviewError(err.message || 'Failed to submit review');
    } finally {
      setReviewSubmitting(false);
    }
  };

  const completed = sessions.filter(s => s.session_status === 'COMPLETED');
  const activeAllocations = allocations.filter(a => a.allocation_status === 'ACTIVE');

  return (
    <>
      <PageHeader title="Sessions" description="Book time with your mentors and look back at what you covered." />

      <div className="mb-8 space-y-3 empty:hidden">
        {successMessage && <Alert tone="good">{successMessage}</Alert>}
        {bookingError && !selectedSlot && <Alert tone="bad">{bookingError}</Alert>}
      </div>

      {loading ? <Loading className="h-36" /> : (
        <div className="space-y-12">
          <Section title="Open times">
            {activeAllocations.length === 0 ? (
              <EmptyState icon={Clock} title="No mentor yet">When a mentor accepts your request, their open times appear here.</EmptyState>
            ) : (
              <div className="space-y-4">
                {activeAllocations.map(alloc => {
                  const slots = openSlots[alloc.mentor_user_id] || [];
                  return (
                    <div key={alloc.allocation_id} className="card">
                      <div className="flex items-center gap-4">
                        <Avatar name={alloc.mentor_name} />
                        <div>
                          <h3 className="text-lg font-bold leading-snug">{alloc.mentor_name}</h3>
                          <p className="text-sm text-ink-600">{alloc.domain_name || 'General guidance'}</p>
                        </div>
                      </div>
                      {slots.length === 0 ? (
                        <p className="mt-4 text-ink-600">This mentor has no free times at the moment.</p>
                      ) : (
                        <ul className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                          {slots.map(slot => (
                            <li key={slot.availability_id} className="rounded-lg border border-ink-200 p-4">
                              <p className="font-bold text-ink-900">{formatDay(slot.starts_at)}</p>
                              <p className="text-ink-600">{formatTimeRange(slot.starts_at, slot.ends_at)}</p>
                              <button type="button" className="btn-secondary mt-3 w-full" onClick={() => { setBookingError(null); setSelectedSlot({ slot, alloc }); }}>
                                Reserve Slot
                              </button>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </Section>

          <Section title="Bookings">
            {bookings.length === 0 ? (
              <EmptyState icon={CalendarDays} title="Nothing booked">Reserve one of the open times above.</EmptyState>
            ) : (
              <ul className="divide-y divide-ink-200 rounded-xl border border-ink-200 bg-white shadow-card">
                {bookings.map(booking => (
                  <li key={booking.booking_id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                      <p className="font-bold text-ink-900">
                        {booking.booking_type === 'MOCK_INTERVIEW' ? 'Mock interview' : 'Mentorship'} with {booking.mentor_name || 'your mentor'}
                      </p>
                      <p className="text-sm text-ink-600">{booking.slot_starts_at ? formatDateTime(booking.slot_starts_at) : 'Time not available'}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <StatusBadge status={booking.session_status && booking.booking_status !== 'CANCELLED' ? booking.session_status : booking.booking_status} />
                      {booking.booking_status === 'CONFIRMED' && (booking.session_status ?? 'SCHEDULED') === 'SCHEDULED' && (
                        <button type="button" onClick={() => handleCancelBooking(booking.booking_id)} disabled={cancellingBookingId === booking.booking_id} className="btn-quiet-danger">
                          {cancellingBookingId === booking.booking_id ? 'Cancelling…' : 'Cancel booking'}
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Session notes">
            {completed.length === 0 ? (
              <EmptyState icon={NotebookPen} title="No notes yet">After a session, your mentor’s summary and next steps are kept here.</EmptyState>
            ) : (
              <div className="space-y-4">
                {completed.map(sess => (
                  <article key={sess.session_id} className="card">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h3 className="text-lg font-bold leading-snug">{sess.mentor_name || 'Mentor'}</h3>
                        {sess.slot_starts_at && <p className="text-sm text-ink-600">{formatDateTime(sess.slot_starts_at)}</p>}
                      </div>
                      {sess.has_review ? (
                        <span className="text-sm text-ink-500">Mentor rating submitted</span>
                      ) : (
                        <button type="button" className="btn-secondary" onClick={() => { setReviewSession(sess); setReviewError(null); }}>
                          <Star className="h-4 w-4 fill-marigold-400 text-marigold-400" aria-hidden /> Submit Mentor Rating
                        </button>
                      )}
                    </div>

                    <dl className="mt-5 grid gap-x-8 gap-y-5 md:grid-cols-2">
                      {([
                        ['What you covered', sess.discussion_summary],
                        ['What went well', sess.performance_observations],
                        ['What to work on', sess.improvement_areas],
                        ['Next steps', sess.next_steps],
                      ] as const).filter(([, text]) => text).map(([label, text]) => (
                        <div key={label}>
                          <dt className="text-sm font-semibold text-ink-600">{label}</dt>
                          <dd className="mt-0.5 text-ink-900 [overflow-wrap:anywhere]">{text}</dd>
                        </div>
                      ))}
                    </dl>

                    {sess.skill_assessments && sess.skill_assessments.length > 0 && (
                      <ul className="mt-5 flex flex-wrap gap-2 border-t border-ink-200 pt-4">
                        {sess.skill_assessments.map(sa => (
                          <li key={sa.skill_id} className="rounded-md bg-pine-50 px-3 py-1 text-sm text-pine-900">
                            <span className="font-bold">{sa.skill_name}</span> {humanize(sa.assessment_result).toLowerCase()}
                          </li>
                        ))}
                      </ul>
                    )}
                  </article>
                ))}
              </div>
            )}
          </Section>
        </div>
      )}

      {selectedSlot && (
        <Modal title="Confirm your booking" onClose={() => setSelectedSlot(null)}>
          <form className="space-y-5" onSubmit={handleBookSlot}>
            {bookingError && <Alert tone="bad">{bookingError}</Alert>}
            <div className="flex items-center gap-4 rounded-lg bg-ink-50 p-4">
              <Avatar name={selectedSlot.alloc.mentor_name} />
              <div>
                <p className="font-bold text-ink-900">{selectedSlot.alloc.mentor_name}</p>
                <p className="text-ink-600">{`${formatDay(selectedSlot.slot.starts_at)}, ${formatTimeRange(selectedSlot.slot.starts_at, selectedSlot.slot.ends_at)}`}</p>
              </div>
            </div>
            <Field label="Type of session">
              <select value={bookingType} onChange={e => setBookingType(e.target.value as 'MENTORSHIP' | 'MOCK_INTERVIEW')} className="input">
                <option value="MENTORSHIP">Mentorship and career advice</option>
                <option value="MOCK_INTERVIEW">Mock technical interview</option>
              </select>
            </Field>
            <FormActions>
              <button type="button" onClick={() => setSelectedSlot(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={bookingSubmitting} className="btn-primary">{bookingSubmitting ? 'Booking…' : 'Confirm Booking'}</button>
            </FormActions>
          </form>
        </Modal>
      )}

      {reviewSession && (
        <Modal title={`Rate your session with ${reviewSession.mentor_name || 'your mentor'}`} onClose={() => setReviewSession(null)}>
          <form className="space-y-5" onSubmit={handleSubmitReview}>
            {reviewError && <Alert tone="bad">{reviewError}</Alert>}
            <div role="group" aria-label="Rating" className="flex gap-1">
              {[1, 2, 3, 4, 5].map(star => (
                <button key={star} type="button" aria-label={`${star} out of 5`} aria-pressed={rating === star} onClick={() => setRating(star)} className="rounded-lg p-2 hover:bg-ink-100">
                  <Star className={`h-8 w-8 ${rating >= star ? 'fill-marigold-400 text-marigold-400' : 'text-ink-300'}`} aria-hidden />
                </button>
              ))}
            </div>
            <Field label="What helped you? (optional)">
              <textarea rows={4} value={reviewText} onChange={e => setReviewText(e.target.value)} className="input" />
            </Field>
            <FormActions>
              <button type="button" onClick={() => setReviewSession(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={reviewSubmitting} className="btn-primary">{reviewSubmitting ? 'Sending…' : 'Submit Review'}</button>
            </FormActions>
          </form>
        </Modal>
      )}
    </>
  );
}
