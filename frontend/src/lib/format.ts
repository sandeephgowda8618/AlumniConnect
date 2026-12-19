/** Dates arrive in UTC and are always shown in the reader's own time zone. */
export const formatDate = (value: string) =>
  new Date(value).toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' });

export const formatDay = (value: string) =>
  new Date(value).toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short' });

export const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

export const formatTimeRange = (from: string, to: string) => `${formatTime(from)} – ${formatTime(to)}`;

export const formatDateTime = (value: string) => `${formatDay(value)}, ${formatTime(value)}`;

/** NEEDS_IMPROVEMENT becomes "Needs improvement". */
export const humanize = (code: string) => {
  const words = code.replaceAll('_', ' ').toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
};
