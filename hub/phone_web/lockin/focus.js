import { dayOf } from './times.js';

const MINUTE = 60_000;

export function startSession(goalId, focus, now = Date.now()) {
  const workEnds = now + focus.work * MINUTE;
  return {
    goalId,
    workEnds,
    restEnds: workEnds + focus.rest * MINUTE,
    saved: false,
  };
}

export function sessionState(session, now = Date.now()) {
  if (now < session.workEnds) return { phase: 'work', left: session.workEnds - now };
  if (now < session.restEnds) return { phase: 'rest', left: session.restEnds - now };
  return { phase: 'over', left: 0 };
}

export function finishedOn(session, now, s) {
  if (!session || session.saved || now < session.workEnds) return null;
  return dayOf(new Date(session.workEnds), s);
}
