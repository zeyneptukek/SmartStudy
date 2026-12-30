"""Focus together: shared (synchronised) and independent Pomodoro timers for groups and partners.

A timer is a small state machine stored in the database:
    work (paused) --start--> work (running) --time is up--> break (running) --time is up--> work (paused)
The server advances it whenever someone looks at the session, so nobody's browser has to stay open
for a finished block to be counted. Finished blocks become StudyLog rows (source 'together') and so
appear in statistics, badges and the leaderboard.

Storage: a focus session is a Session row whose kind is not 'planned' (start = when it began,
end = when it was closed, empty while live). Every participant is an Attendance row of that
session; in the independent modes the Attendance row also holds the person's own timer.

A compare-and-swap UPDATE (filter on the old state) makes sure a block is logged exactly once,
even when several people poll at the same moment.
"""
import math
from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Attendance, Membership, Session, StudyLog
from .services import award, partnership_of


def remaining(timer, now):
    if timer.running and timer.phase_ends_at:
        return max(0, math.ceil((timer.phase_ends_at - now).total_seconds()))
    return timer.remaining_seconds


def phase_length(session, timer):
    return (session.work_minutes if timer.phase == 'work' else session.break_minutes) * 60


def reset(session, timer):
    timer.phase, timer.running, timer.phase_ends_at = 'work', False, None
    timer.remaining_seconds = session.work_minutes * 60


def save_timer(timer):
    timer.save(update_fields=['phase', 'running', 'phase_ends_at', 'remaining_seconds'])


def credit(session, participant, minutes):
    """Write study minutes for one participant."""
    minutes = int(min(minutes, 180))
    if minutes < 1:
        return
    StudyLog.objects.create(user=participant.user, course=session.course, minutes=minutes, source='together')
    Attendance.objects.filter(pk=participant.pk).update(minutes_logged=F('minutes_logged') + minutes)
    award(participant.user)


def active_participants(session):
    return session.attendance_set.filter(left_at__isnull=True).select_related('user')


def advance(session, timer, now):
    """Move `timer` past every phase that has already ended, logging each finished study block once."""
    for _ in range(4):
        if not (timer.running and timer.phase_ends_at and now >= timer.phase_ends_at):
            return
        old_phase, old_end = timer.phase, timer.phase_ends_at
        if old_phase == 'work':
            new = {'phase': 'break', 'running': True, 'phase_ends_at': old_end + timedelta(minutes=session.break_minutes), 'remaining_seconds': 0}
        else:
            new = {'phase': 'work', 'running': False, 'phase_ends_at': None, 'remaining_seconds': session.work_minutes * 60}
        won = type(timer).objects.filter(pk=timer.pk, phase=old_phase, running=True, phase_ends_at=old_end).update(**new)
        timer.refresh_from_db()
        if won and old_phase == 'work':
            block_start = old_end - timedelta(minutes=session.work_minutes)
            people = active_participants(session) if isinstance(timer, Session) else [timer]
            for p in people:
                start = max(block_start, p.joined_at)
                credit(session, p, min(session.work_minutes, math.ceil((old_end - start).total_seconds() / 60)))


def worked_seconds(session, timer, now, since=None):
    """Seconds studied in the current, unfinished block (0 during a break)."""
    if timer.phase != 'work':
        return 0
    done = session.work_minutes * 60 - remaining(timer, now)
    if since is not None and timer.running and timer.phase_ends_at:
        block_start = timer.phase_ends_at - timedelta(minutes=session.work_minutes)
        done = min(done, max(0, (now - max(block_start, since)).total_seconds()))
    return max(0, done)


def can_access(user, session):
    if session.group_id:
        return Membership.objects.filter(group_id=session.group_id, user=user).exists()
    return partnership_of(user, session.partnership_id) is not None


def can_end(user, session):
    if session.partnership_id:
        return True
    return session.created_by_id == user.pk or Membership.objects.filter(group_id=session.group_id, user=user, role='leader').exists()


def refresh(session, now=None):
    """Advance the shared timer or every participant's own timer."""
    now = now or timezone.now()
    if session.end:
        return
    if session.synced:
        advance(session, session, now)
    else:
        for p in active_participants(session):
            advance(session, p, now)


def join(session, user):
    p, created = Attendance.objects.get_or_create(session=session, user=user, defaults={'joined_at': timezone.now()})
    if not created and p.left_at is None:
        return p
    p.left_at = None
    p.joined_at = timezone.now()
    reset(session, p)
    p.save()
    return p


def leave(session, participant, now):
    timer = session if session.synced else participant
    credit(session, participant, worked_seconds(session, timer, now, since=participant.joined_at) // 60)
    participant.left_at = now
    participant.save(update_fields=['left_at'])


@transaction.atomic
def act(session, user, action):
    """Run start / pause / skip / join / leave / end for `user`. Returns an error message or None."""
    now = timezone.now()
    session = Session.objects.select_for_update().get(pk=session.pk)
    if session.end:
        return 'ended'
    refresh(session, now)
    me = session.attendance_set.filter(user=user, left_at__isnull=True).first()
    if action == 'join':
        join(session, user)
        return None
    if me is None:
        return 'join first'
    timer = session if session.synced else me
    if action == 'start' and not timer.running:
        if timer.remaining_seconds <= 0:
            reset(session, timer)
        timer.running, timer.phase_ends_at = True, now + timedelta(seconds=timer.remaining_seconds)
        save_timer(timer)
    elif action == 'pause' and timer.running:
        timer.remaining_seconds, timer.running, timer.phase_ends_at = remaining(timer, now), False, None
        save_timer(timer)
    elif action == 'skip' and timer.phase == 'break':
        reset(session, timer)
        save_timer(timer)
    elif action == 'leave':
        leave(session, me, now)
    elif action == 'end':
        if not can_end(user, session):
            return 'forbidden'
        for p in active_participants(session):
            leave(session, p, now)
        session.end = now
        session.save(update_fields=['end'])
    return None


def timer_json(session, timer, now):
    return {'phase': timer.phase, 'running': timer.running, 'remaining': remaining(timer, now), 'total': phase_length(session, timer)}


def state(session, user):
    now = timezone.now()
    refresh(session, now)
    session.refresh_from_db()
    people = []
    me = None
    for p in session.attendance_set.select_related('user').order_by('joined_at'):
        if p.left_at and p.user_id != user.pk:
            continue
        entry = {'name': p.user.username, 'me': p.user_id == user.pk, 'active': p.left_at is None, 'minutes': p.minutes_logged}
        if not session.synced:
            entry['timer'] = timer_json(session, p, now)
        people.append(entry)
        if p.user_id == user.pk and p.left_at is None:
            me = p
    timer = session if session.synced else me
    return {'ended': bool(session.end), 'synced': session.synced, 'joined': me is not None,
            'can_end': can_end(user, session), 'timer': timer_json(session, timer, now) if timer else None,
            'people': people, 'my_minutes': me.minutes_logged if me else 0}


def active_session(group=None, partnership=None):
    qs = Session.objects.exclude(kind='planned').filter(end__isnull=True)
    qs = qs.filter(group=group) if group else qs.filter(partnership=partnership)
    s = qs.order_by('-start').first()
    # Forgotten sessions (nobody active for 12 hours) are closed automatically.
    if s and s.start < timezone.now() - timedelta(hours=12) and not s.running and not s.attendance_set.filter(running=True).exists():
        s.end = timezone.now()
        s.save(update_fields=['end'])
        return None
    return s
