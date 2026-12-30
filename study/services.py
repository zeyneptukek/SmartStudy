from datetime import timedelta

from django.contrib.auth.models import User
from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery, Sum, Value, Window
from django.db.models.functions import Coalesce, DenseRank
from django.utils import timezone, translation
from django.utils.translation import gettext, gettext_noop

from .models import *


def relation(user, other):
    """How two students are connected, looking at requests in BOTH directions.

    status: None | 'pending' (I sent) | 'incoming' (they sent) | 'accepted' | 'declined'
    """
    r = StudyRequest.objects.filter(Q(sender=user, receiver=other) | Q(sender=other, receiver=user)).order_by('-status').first()
    if r is None:
        return {'status': None, 'request_id': None}
    if r.status == 'pending' and r.receiver_id == user.pk:
        return {'status': 'incoming', 'request_id': r.pk}
    return {'status': r.status, 'request_id': r.pk}


def partnership_of(user, pk):
    """The accepted request with this id, only if `user` is one of its two partners (else None)."""
    return (StudyRequest.objects.filter(Q(sender=user) | Q(receiver=user), pk=pk, status='accepted')
            .select_related('sender', 'receiver').first())


def notify_once(recipient, message, link='', **params):
    """Like notify(), but keep at most ONE unread notification per page (chat, focus session).

    The older unread one is replaced by a new one, so every new message still pops up at once,
    while the list and the unread count do not fill up with "new message" lines."""
    Notification.objects.filter(user=recipient, link=link, read=False).delete()
    notify(recipient, message, link, **params)


def notify(recipient, message, link='', translate=(), **params):
    """Create a notification in the recipient's own language.

    `message` is an untranslated template marked with gettext_noop, e.g.
    notify(bob, gettext_noop('%(user)s joined %(group)s.'), '/groups/1/', user='alice', group='DB').
    """
    language = getattr(getattr(recipient, 'profile', None), 'language', None) or 'en'
    with translation.override(language):
        params = {k: gettext(v) if k in translate else v for k, v in params.items()}
        text = gettext(message) % params if params else gettext(message)
    Notification.objects.create(user=recipient, message=text[:250], link=link[:200])


def ratio(a, b):
    return len(a & b) / len(a | b) if a | b else 0


def matches(user):
    """Compatibility = 50% shared courses + 30% shared time slots + 20% same preference."""
    profile, _ = Profile.objects.get_or_create(user=user)
    courses = set(profile.courses.values_list('pk', flat=True))
    slots = set(Availability.objects.filter(user=user).values_list('day', 'hour'))
    results = []
    candidates = (Profile.objects.filter(discoverable=True, user__is_active=True)
                  .exclude(user_id=user.pk)
                  .select_related('user').prefetch_related('courses'))
    for p in candidates:
        other = {c.pk for c in p.courses.all()}
        common = courses & other
        if not common:
            continue
        available = set(Availability.objects.filter(user=p.user).values_list('day', 'hour'))
        score = round(100 * (.5 * ratio(courses, other) + .3 * ratio(slots, available) + .2 * (profile.preference == p.preference)))
        results.append({
            'person': p.user, 'profile': p, 'score': score, 'common': len(common),
            'common_courses': [c for c in p.courses.all() if c.pk in common],
            'slots': len(slots & available),
            **relation(user, p.user),
        })
    return sorted(results, key=lambda x: (-x['score'], x['person'].username))


def goal_progress(goal):
    minutes = StudyLog.objects.filter(goal=goal, user=goal.user, course=goal.course).aggregate(total=Sum('minutes'))['total'] or 0
    return minutes, min(100, round(minutes * 100 / goal.target_minutes))


PERIODS = {'week': 7, 'month': 30, 'all': None}


def leaderboard(period='week', among=None):
    """Rank students by study minutes with a DENSE_RANK() window function.

    Subqueries are used for each total so that joins do not multiply rows.
    `among` limits the ranking to a set of user ids (e.g. my group mates).
    """
    days = PERIODS.get(period, 7)
    logs = StudyLog.objects.filter(user=OuterRef('pk'))
    if days:
        logs = logs.filter(created_at__gte=timezone.now() - timedelta(days=days))
    minutes = logs.values('user').annotate(s=Sum('minutes')).values('s')
    log_count = logs.values('user').annotate(c=Count('id')).values('c')
    badges = UserBadge.objects.filter(user=OuterRef('pk')).values('user').annotate(c=Count('id')).values('c')
    users = User.objects.filter(is_active=True, profile__on_leaderboard=True)
    if among is not None:
        users = users.filter(pk__in=among)
    return (users
            .annotate(total=Coalesce(Subquery(minutes, output_field=IntegerField()), Value(0)),
                      logs=Coalesce(Subquery(log_count, output_field=IntegerField()), Value(0)),
                      badge_total=Coalesce(Subquery(badges, output_field=IntegerField()), Value(0)))
            .filter(total__gt=0)
            .annotate(rank=Window(expression=DenseRank(), order_by=F('total').desc()))
            .order_by('rank', 'username'))


def group_mates(user):
    """Ids of the user and everyone who shares at least one study group with them."""
    groups = Membership.objects.filter(user=user).values('group')
    return set(Membership.objects.filter(group__in=groups).values_list('user_id', flat=True)) | {user.pk}


BADGES = [
    ('first', gettext_noop('First Step'), gettext_noop('Record your first study log.')),
    ('focus', gettext_noop('Focus Master'), gettext_noop('Complete 10 Pomodoro logs.')),
    ('team', gettext_noop('Team Player'), gettext_noop('Attend 5 study sessions.')),
    ('goal', gettext_noop('Goal Achiever'), gettext_noop('Complete 5 study goals.')),
    ('share', gettext_noop('Knowledge Sharer'), gettext_noop('Share 5 resources.')),
    ('buddy', gettext_noop('Study Buddy'), gettext_noop('Finish 5 focus blocks together with others.')),
]


def award(user):
    criteria = [
        StudyLog.objects.filter(user=user).exists(),
        StudyLog.objects.filter(user=user, source='timer').count() >= 10,
        Attendance.objects.filter(user=user, present=True).count() >= 5,
        sum(goal_progress(g)[0] >= g.target_minutes for g in Goal.objects.filter(user=user)) >= 5,
        Resource.objects.filter(author=user).count() >= 5,
        StudyLog.objects.filter(user=user, source='together').count() >= 5,
    ]
    for (code, name, description), earned in zip(BADGES, criteria):
        if earned:
            badge, _ = Badge.objects.get_or_create(code=code, defaults={'name': name, 'description': description})
            _, created = UserBadge.objects.get_or_create(user=user, badge=badge)
            if created:
                notify(user, gettext_noop('Badge earned: %(badge)s'), '/statistics/', translate=('badge',), badge=name)
