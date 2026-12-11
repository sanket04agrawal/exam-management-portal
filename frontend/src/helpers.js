// Small formatting helpers used by many components.

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

// '2026-11-16' -> '16 Nov 2026'
export function formatDate(value) {
  if (!value) return '-';
  const [y, m, d] = value.slice(0, 10).split('-');
  return `${Number(d)} ${MONTHS[Number(m) - 1]} ${y}`;
}

// '2026-11-16T14:05:00' -> '16 Nov 2026, 14:05'
export function formatDateTime(value) {
  if (!value) return '-';
  return `${formatDate(value)}, ${value.slice(11, 16)}`;
}

export function todayIso() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

// Bootstrap colour for every status used in the app
const STATUS_COLOURS = {
  Draft: 'secondary',
  'Slot Creation': 'info',
  'Booking Open': 'success',
  Closed: 'warning',
  Completed: 'dark',
  Available: 'success',
  Full: 'warning',
  Cancelled: 'danger',
  Booked: 'primary',
  Absent: 'danger',
  Submitted: 'info',
  Published: 'success',
  Active: 'success',
  Inactive: 'secondary',
};

export function statusColour(status) {
  return STATUS_COLOURS[status] || 'secondary';
}

export function marks(value) {
  return value === null || value === undefined ? '-' : Number(value).toString();
}

// The keys of a role's home page
export const HOME = { admin: '/admin', examiner: '/examiner', student: '/student' };

// Run fn only after the user stops typing for `ms` milliseconds (search boxes)
export function debounce(fn, ms = 300) {
  let timer = null;
  return function debounced(...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), ms);
  };
}

// Live PREVIEW of the weighted total while an examiner types marks.
// Display only: the backend recalculates and stores the official total.
export function previewTotal(rubrics, scores, maxMarks) {
  const totalWeight = rubrics.reduce((sum, r) => sum + r.weightage, 0);
  if (!totalWeight) return 0;
  const weighted = rubrics.reduce((sum, r) => sum + ((Number(scores[r.id]) || 0) / r.max_marks) * r.weightage, 0);
  return Math.round((weighted / totalWeight) * maxMarks * 100) / 100;
}

export const PAGE_SIZE = 20;
