import calendar
import hashlib
from datetime import date, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import Avg, Case, Count, Prefetch, Q, Sum, When
from django.db.models.functions import TruncDate
from django.http import FileResponse, Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from urllib.parse import urlencode
from django.utils import timezone, translation
from django.utils.cache import add_never_cache_headers
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop
from django.views.decorators.http import require_POST

from .db_errors import friendly
from .forms import *
from .models import *
from .focus import active_session as active_focus_session
from .services import BADGES, PERIODS, award, goal_progress, group_mates, leaderboard, matches, notify, notify_once, partnership_of, relation


# ---------------------------------------------------------------- helpers
def error(request, form):
    messages.error(request, ' '.join(str(e) for errs in form.errors.values() for e in errs))


def save_form(request, form, **attrs):
    if not form.is_valid():
        error(request, form)
        return None
    obj = form.save(commit=False)
    for key, value in attrs.items():
        setattr(obj, key, value)
    try:
        with transaction.atomic():  # if the database refuses the row, nothing is half-saved
            obj.save()
    except IntegrityError as e:  # a UNIQUE / FOREIGN KEY / CHECK rule or a trigger refused it
        messages.error(request, friendly(e))
        return None
    return obj


def wants_json(request):
    return request.headers.get('x-requested-with') == 'fetch'


# ---------------------------------------------------------------- account
def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            user = form.save()
            Profile.objects.create(user=user, language=translation.get_language()[:2] if translation.get_language() else 'en')
        login(request, user)
        messages.success(request, _('Welcome! Add your courses and free hours to get partner suggestions.'))
        return redirect('profile')
    return render(request, 'study/register.html', {'form': form})


@require_POST
def set_language(request):
    """Switch between English and Turkish. Logged-in users keep their choice in their profile."""
    language = request.POST.get('language')
    nxt = request.POST.get('next', '/')
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        nxt = '/'
    response = redirect(nxt)
    if language in dict(settings.LANGUAGES):
        response.set_cookie(settings.LANGUAGE_COOKIE_NAME, language, max_age=365 * 24 * 3600, samesite='Lax')
        if request.user.is_authenticated:
            Profile.objects.filter(user=request.user).update(language=language)
    return response


# ---------------------------------------------------------------- dashboard
@login_required
def dashboard(request):
    u = request.user
    award(u)
    today = timezone.localdate()
    week_start = today - timedelta(days=6)
    week_logs = StudyLog.objects.filter(user=u, created_at__date__gte=week_start)
    per_day = {row['d']: row['m'] for row in week_logs.values(d=TruncDate('created_at')).annotate(m=Sum('minutes'))}
    days = [{'day': week_start + timedelta(days=i), 'minutes': per_day.get(week_start + timedelta(days=i), 0)} for i in range(7)]
    top = max([d['minutes'] for d in days] + [1])
    for d in days:
        d['percent'] = round(d['minutes'] * 100 / top)
    board = list(leaderboard('week'))
    me = next((row for row in board if row.pk == u.pk), None)
    exams = [{'exam': e, 'days': (e.date - today).days} for e in Exam.objects.filter(user=u, date__gte=today).select_related('course').order_by('date')[:4]]
    goals = []
    for g in Goal.objects.filter(user=u, deadline__gte=today).order_by('deadline')[:3]:
        minutes, percent = goal_progress(g)
        goals.append({'goal': g, 'minutes': minutes, 'percent': percent})
    return render(request, 'study/dashboard.html', {
        'minutes': sum(d['minutes'] for d in days), 'days': days,
        'groups': StudyGroup.objects.filter(memberships__user=u).select_related('course').annotate(member_count=Count('memberships', distinct=True)),
        'badge_count': UserBadge.objects.filter(user=u).count(),
        'sessions': Session.objects.filter(kind='planned', group__memberships__user=u, end__gte=timezone.now()).select_related('group').order_by('start')[:4],
        'exams': exams, 'goals': goals, 'leaders': board[:5], 'me': me,
        'tasks': Task.objects.filter(assignee=u, group__isnull=False).exclude(status='done').select_related('group').order_by('due')[:5],
        'partners': [{'id': r.pk, 'person': r.receiver if r.sender_id == u.pk else r.sender}
                     for r in StudyRequest.objects.filter(Q(sender=u) | Q(receiver=u), status='accepted').select_related('sender', 'receiver')],
        'meetings': Session.objects.filter(Q(partnership__sender=u) | Q(partnership__receiver=u), kind='planned', partnership__status='accepted',
                                           end__gte=timezone.now()).select_related('partnership__sender', 'partnership__receiver').order_by('start')[:3],
    })


# ---------------------------------------------------------------- profile & partners
@login_required
def profile(request):
    u = request.user
    p, created = Profile.objects.get_or_create(user=u)
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'profile':
            f = ProfileForm(request.POST, instance=p)
            if f.is_valid():
                with transaction.atomic():
                    f.save(commit=False).save()
                    p.courses.set(f.cleaned_data['courses'])
                messages.success(request, _('Profile saved.'))
            else:
                error(request, f)
        elif a == 'slot':
            f = SlotForm(request.POST)
            if f.is_valid():
                Availability.objects.get_or_create(user=u, day=f.cleaned_data['day'], hour=f.cleaned_data['hour'])
            else:
                error(request, f)
        elif a == 'remove':
            Availability.objects.filter(user=u, pk=request.POST.get('id')).delete()
        return redirect('profile')
    slots = Availability.objects.filter(user=u)
    taken = {(s.day, s.hour): s.pk for s in slots}
    grid = [{'hour': h, 'label': label, 'cells': [{'day': d, 'slot': taken.get((d, h))} for d, _x in DAYS]} for h, label in HOURS]
    return render(request, 'study/profile.html', {'form': ProfileForm(instance=p), 'grid': grid, 'days': DAYS, 'slot_count': len(taken)})


@login_required
def partners(request):
    u = request.user
    if request.method == 'POST':
        target = get_object_or_404(User, pk=request.POST.get('id'), is_active=True)
        if target == u:
            return HttpResponseForbidden()
        action = request.POST.get('action')
        if (action == 'send' and relation(u, target)['status'] is None
              and Profile.objects.filter(user=target, discoverable=True).exists()
              and any(m['person'] == target for m in matches(u))):
            obj, created = StudyRequest.objects.get_or_create(sender=u, receiver=target)
            if created:
                notify(target, gettext_noop('%(user)s sent you a study request.'), '/requests/', user=u.username)
                messages.success(request, _('Request sent.'))
        return redirect('partners')
    return render(request, 'study/partners.html', {'matches': matches(u)})


@login_required
def requests_page(request):
    u = request.user
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'cancel':
            StudyRequest.objects.filter(sender=u, pk=request.POST.get('id'), status='pending').delete()
            messages.info(request, _('Request cancelled.'))
        elif a == 'remove_partner':
            StudyRequest.objects.filter(Q(sender=u) | Q(receiver=u), pk=request.POST.get('id'), status='accepted').delete()
            messages.info(request, _('Partner removed.'))
        elif a in ['accepted', 'declined']:
            with transaction.atomic():
                r = get_object_or_404(StudyRequest.objects.select_for_update(), pk=request.POST.get('id'), receiver=u, status='pending')
                # Already partners through a request in the other direction? Then this one is redundant.
                if a == 'accepted' and StudyRequest.objects.filter(sender=u, receiver=r.sender_id, status='accepted').exists():
                    r.delete()
                    messages.info(request, _('You are already study partners.'))
                    return redirect('requests')
                r.status = a
                r.save(update_fields=['status'])
                if a == 'accepted':
                    StudyRequest.objects.filter(sender=u, receiver=r.sender_id).exclude(pk=r.pk).delete()
                    messages.success(request, _('You and %(user)s are now study partners.') % {'user': r.sender.username})
                text = gettext_noop('%(user)s accepted your study request.') if a == 'accepted' else gettext_noop('%(user)s declined your study request.')
                notify(r.sender, text, '/requests/', user=u.username)
        nxt = request.POST.get('next', '')
        if nxt.startswith('/') and not nxt.startswith('//'):
            return redirect(nxt)
        return redirect('requests')
    # Three clearly separated lists: waiting for my answer, my partners, requests I sent that are still open
    partners = [{'request': r, 'person': r.receiver if r.sender_id == u.pk else r.sender}
                for r in StudyRequest.objects.filter(Q(sender=u) | Q(receiver=u), status='accepted').select_related('sender', 'receiver').order_by('-created_at')]
    incoming = list(StudyRequest.objects.filter(receiver=u, status='pending').select_related('sender').order_by('-created_at'))
    return render(request, 'study/requests.html', {
        'incoming': incoming, 'waiting_count': len(incoming),
        'outgoing': StudyRequest.objects.filter(sender=u).exclude(status='accepted').select_related('receiver').order_by('-created_at'),
        'partners': partners,
    })


# ---------------------------------------------------------------- groups
@login_required
def groups(request):
    u = request.user
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'create':
            with transaction.atomic():
                g = save_form(request, GroupForm(request.POST), creator=u)
                if g:
                    Membership.objects.create(group=g, user=u, role='leader')
                    return redirect('room', pk=g.pk)
        elif a == 'join':
            with transaction.atomic():
                g = get_object_or_404(StudyGroup.objects.select_for_update(), pk=request.POST.get('id'))
                if g.memberships.filter(user=u).exists():
                    return redirect('room', pk=g.pk)
                if g.memberships.count() < g.capacity:
                    Membership.objects.create(group=g, user=u)
                    notify(g.creator, gettext_noop('%(user)s joined %(group)s.'), f'/groups/{g.pk}/', user=u.username, group=g.name)
                    return redirect('room', pk=g.pk)
                messages.error(request, _('Group is full.'))
        return redirect('groups')
    query = request.GET.get('q', '')[:100]
    found = (StudyGroup.objects.filter(Q(name__icontains=query) | Q(course__name__icontains=query) | Q(course__code__icontains=query))
             .annotate(member_count=Count('memberships')).select_related('course').order_by('course__code', 'name'))
    return render(request, 'study/groups.html', {'groups': found, 'mine': set(Membership.objects.filter(user=u).values_list('group_id', flat=True)),
                                                  'form': GroupForm(), 'q': query})


# Which tab of the room page to return to after each action
TAB = {'invite': 'members', 'remove_member': 'members', 'make_leader': 'members', 'group_edit': 'members',
       'topic': 'overview', 'poll': 'polls', 'poll_delete': 'polls', 'vote': 'polls',
       'session': 'sessions', 'session_edit': 'sessions', 'session_delete': 'sessions', 'attendance': 'sessions', 'feedback': 'sessions',
       'task': 'tasks', 'task_edit': 'tasks', 'task_delete': 'tasks', 'task_status': 'tasks',
       'resource': 'resources', 'resource_delete': 'resources'}


def notify_members(study_group, sender, message, link, **params):
    for m in study_group.memberships.exclude(user=sender).select_related('user__profile'):
        notify(m.user, message, link, **params)


@login_required
def room(request, pk):
    u = request.user
    g = get_object_or_404(StudyGroup.objects.select_related('course'), pk=pk)
    member = Membership.objects.filter(group=g, user=u).first()
    if member is None:
        # e.g. opened from an invitation: show the group in the list, where the user can join
        messages.info(request, _('Join %(group)s to open its study room.') % {'group': g.name})
        return redirect(f"{reverse('groups')}?{urlencode({'q': g.name})}")
    leader = member.role == 'leader'
    now = timezone.now()
    link = f'/groups/{g.pk}/'
    if request.method == 'POST':
        a = request.POST.get('action')
        data = request.POST
        with transaction.atomic():
            # ---- group & members
            if a == 'invite' and leader:
                target = get_object_or_404(User, pk=data.get('recipient'), is_active=True)
                if target == u or not StudyRequest.objects.filter(Q(sender=u, receiver=target) | Q(sender=target, receiver=u), status='accepted').exists():
                    return HttpResponseForbidden()
                if not g.memberships.filter(user=target).exists():
                    # An invitation is a notification with a link to the group; the partner joins with one click.
                    notify(target, gettext_noop('%(user)s invited you to join %(group)s.'), link, user=u.username, group=g.name)
                    messages.success(request, _('Invitation sent.'))
            elif a == 'topic' and leader:
                g.topic = data.get('topic', '')[:150]
                g.save(update_fields=['topic'])
            elif a == 'group_edit' and leader:
                if save_form(request, GroupForm(data, instance=g)):
                    messages.success(request, _('Group updated.'))
            elif a == 'group_delete' and leader:
                name = g.name
                notify_members(g, u, gettext_noop('The group %(group)s was deleted by its leader.'), '/groups/', group=name)
                g.delete()
                messages.info(request, _('Group deleted.'))
                return redirect('groups')
            elif a == 'leave':
                if leader:
                    messages.error(request, _('Make another member the leader before you leave, or delete the group.'))
                else:
                    member.delete()
                    notify(g.creator, gettext_noop('%(user)s left %(group)s.'), link, user=u.username, group=g.name)
                    messages.info(request, _('You left the group.'))
                    return redirect('groups')
            elif a == 'remove_member' and leader:
                m = get_object_or_404(Membership, group=g, user_id=data.get('user'))
                if m.user_id != u.pk:
                    m.delete()
                    notify(m.user, gettext_noop('You were removed from %(group)s.'), '/groups/', group=g.name)
            elif a == 'make_leader' and leader:
                m = get_object_or_404(Membership, group=g, user_id=data.get('user'))
                if m.user_id != u.pk:
                    Membership.objects.filter(pk=member.pk).update(role='member')
                    Membership.objects.filter(pk=m.pk).update(role='leader')
                    StudyGroup.objects.filter(pk=g.pk).update(creator=m.user)
                    notify(m.user, gettext_noop('You are now the leader of %(group)s.'), link, group=g.name)
            # ---- sessions
            elif a == 'session' and leader:
                s = save_form(request, SessionForm(data), group=g, kind='planned', created_by=u)
                if s:
                    notify_members(g, u, gettext_noop('New session in %(group)s: %(title)s'), link + '#sessions', group=g.name, title=s.title)
            elif a == 'session_edit' and leader:
                s = get_object_or_404(Session, pk=data.get('id'), group=g, kind='planned')
                if save_form(request, SessionForm(data, instance=s)):
                    notify_members(g, u, gettext_noop('Session updated: %(title)s'), link + '#sessions', title=s.title)
            elif a == 'session_delete' and leader:
                get_object_or_404(Session, pk=data.get('id'), group=g, kind='planned').delete()
            elif a == 'attendance' and leader:
                s = get_object_or_404(Session, pk=data.get('session'), group=g, kind='planned', end__lte=now)
                m = get_object_or_404(Membership, group=g, user_id=data.get('user'))
                Attendance.objects.update_or_create(session=s, user=m.user, defaults={'present': data.get('present') == 'yes'})
                award(m.user)
            elif a == 'feedback':
                s = get_object_or_404(Session, pk=data.get('session'), group=g, kind='planned', end__lte=now)
                if not Attendance.objects.filter(session=s, user=u, present=True).exists():
                    return HttpResponseForbidden('Attendance required.')
                f = FeedbackForm(data)
                if f.is_valid():
                    Feedback.objects.update_or_create(session=s, user=u, defaults=f.cleaned_data)
                else:
                    error(request, f)
            # ---- polls (every member may create a poll)
            elif a == 'poll':
                f = PollForm(data)
                if f.is_valid() and f.cleaned_data['deadline'] > now:
                    p = Poll.objects.create(group=g, creator=u, title=f.cleaned_data['title'], deadline=f.cleaned_data['deadline'])
                    PollOption.objects.bulk_create([PollOption(poll=p, text=t) for t in f.cleaned_data['options']])
                    notify_members(g, u, gettext_noop('New poll in %(group)s: %(title)s'), link + '#polls', group=g.name, title=p.title)
                elif f.errors:
                    error(request, f)
                else:
                    messages.error(request, _('Deadline must be in the future.'))
            elif a == 'poll_delete':
                p = get_object_or_404(Poll, pk=data.get('id'), group=g)
                if not (leader or p.creator_id == u.pk):
                    return HttpResponseForbidden()
                p.delete()
            elif a == 'vote':
                p = get_object_or_404(Poll.objects.select_for_update(), pk=data.get('poll'), group=g)
                o = get_object_or_404(PollOption, pk=data.get('option'), poll=p)
                if p.deadline > timezone.now():
                    vote, created = Vote.objects.get_or_create(poll=p, user=u, defaults={'option': o})
                    messages.info(request, _('Vote recorded.') if created else _('You already voted.'))
                else:
                    messages.error(request, _('Poll is closed.'))
            # ---- tasks
            elif a == 'task' and leader:
                t = save_form(request, TaskForm(data, group=g), group=g)
                if t:
                    notify(t.assignee, gettext_noop('Task assigned to you: %(title)s'), link + '#tasks', title=t.title)
            elif a == 'task_edit' and leader:
                t = get_object_or_404(Task, pk=data.get('id'), group=g)
                save_form(request, TaskForm(data, instance=t, group=g))
            elif a == 'task_delete' and leader:
                get_object_or_404(Task, pk=data.get('id'), group=g).delete()
            elif a == 'task_status':
                t = get_object_or_404(Task, pk=data.get('id'), group=g)
                if not leader and t.assignee_id != u.pk:
                    return HttpResponseForbidden()
                if data.get('status') in ['todo', 'doing', 'done']:
                    t.status = data['status']
                    t.save(update_fields=['status'])
            # ---- resources
            elif a == 'resource':
                if save_form(request, ResourceForm(data, request.FILES), group=g, author=u):
                    award(u)
            elif a == 'resource_delete':
                res = get_object_or_404(Resource, pk=data.get('id'), group=g)
                if not (leader or res.author_id == u.pk):
                    return HttpResponseForbidden()
                if res.file:
                    res.file.delete(save=False)
                res.delete()
            else:
                return HttpResponseForbidden()
        return redirect(f"{link}#{TAB.get(a, 'overview')}")

    # ------------------------------------------------------------ page data (few queries thanks to prefetching)
    my_votes = dict(Vote.objects.filter(poll__group=g, user=u).values_list('poll_id', 'option_id'))
    polls = []
    for p in g.polls.select_related('creator').prefetch_related(Prefetch('options', queryset=PollOption.objects.annotate(total=Count('votes')))).order_by('-deadline'):
        opts = list(p.options.all())
        total = sum(o.total for o in opts)
        polls.append({'poll': p, 'options': opts, 'total': total, 'open': p.deadline > now, 'voted': p.pk in my_votes,
                      'my_option': my_votes.get(p.pk), 'can_delete': leader or p.creator_id == u.pk})
    sessions = []
    session_qs = (g.sessions.filter(kind='planned').annotate(average=Avg('feedback__rating'))
                  .prefetch_related(Prefetch('attendance_set', queryset=Attendance.objects.select_related('user')),
                                    Prefetch('feedback_set', queryset=Feedback.objects.select_related('user')))
                  .order_by('-start'))
    for s in session_qs:
        attendance = list(s.attendance_set.all())
        feedback = list(s.feedback_set.all())
        sessions.append({'session': s, 'ended': s.end <= now, 'live': s.start <= now < s.end,
                         'present': any(x.user_id == u.pk and x.present for x in attendance),
                         'attendance': {x.user_id: x.present for x in attendance}, 'average': s.average,
                         'feedback': feedback if leader else [f for f in feedback if f.user_id == u.pk]})
    members = list(g.memberships.select_related('user').order_by('-role', 'joined_at'))
    tasks = list(g.tasks.select_related('assignee').order_by('due'))
    return render(request, 'study/room.html', {
        'group': g, 'leader': leader, 'members': members, 'polls': polls, 'sessions': sessions,
        'invite_candidates': User.objects.filter(Q(sent_requests__receiver=u, sent_requests__status='accepted') | Q(received_requests__sender=u, received_requests__status='accepted'))
                                         .exclude(pk=u.pk).exclude(membership__group=g).distinct(),
        'task_columns': [{'status': status, 'label': label, 'tasks': [t for t in tasks if t.status == status]} for status, label in Task.STATUS],
        'resources': g.resources.select_related('author').order_by('-created_at'),
        'open_polls': [p for p in polls if p['open']],
        'my_open_tasks': [t for t in tasks if t.assignee_id == u.pk and t.status != 'done'],
        'latest_resources': g.resources.select_related('author').order_by('-created_at')[:3],
        'latest_messages': g.messages.select_related('author').order_by('-created_at', '-id')[:3],
        # auto_id keeps HTML ids unique because several forms on this page share field names
        'group_form': GroupForm(instance=g, auto_id='group_%s'), 'session_form': SessionForm(auto_id='session_%s'),
        'poll_form': PollForm(auto_id='poll_%s'), 'task_form': TaskForm(group=g, auto_id='task_%s'),
        'resource_form': ResourceForm(auto_id='resource_%s'),
        'statuses': Task.STATUS,
        'next_session': g.sessions.filter(kind='planned', end__gt=now).order_by('start').first(),
        'focus_active': active_focus_session(group=g),
        'live_version': group_fingerprint(g),
        'focus_form': FocusSessionForm(courses=Course.objects.filter(pk=g.course_id), auto_id='focus_%s'),
    })


# ---------------------------------------------------------------- live pages (polled by live_page.js)
def fingerprint(*parts):
    """A short hash of everything shown on a page except the chat (the chat has its own live updates)."""
    return hashlib.sha1(repr(parts).encode()).hexdigest()[:16]


def group_fingerprint(g):
    return fingerprint(
        StudyGroup.objects.filter(pk=g.pk).values_list('name', 'description', 'capacity', 'topic', 'course_id', 'creator_id').first(),
        list(g.memberships.order_by('id').values_list('user_id', 'role')),
        list(g.polls.order_by('id').values_list('id', 'title', 'deadline')),
        list(Vote.objects.filter(poll__group=g).order_by('id').values_list('id', 'option_id')),
        list(g.sessions.order_by('id').values_list('id', 'kind', 'title', 'start', 'end')),
        list(Attendance.objects.filter(session__group=g, session__kind='planned').order_by('id').values_list('id', 'present')),
        list(Feedback.objects.filter(session__group=g).order_by('id').values_list('id', 'rating', 'comment')),
        list(g.tasks.order_by('id').values_list('id', 'title', 'status', 'due', 'assignee_id')),
        list(g.resources.order_by('id').values_list('id', 'title')),
    )


def partner_fingerprint(p):
    return fingerprint(
        list(p.sessions.order_by('id').values_list('id', 'kind', 'title', 'start', 'end', 'place')),
        list(p.tasks.order_by('id').values_list('id', 'title', 'status')),
    )


@login_required
def group_version(request, pk):
    g = get_object_or_404(StudyGroup, pk=pk)
    get_object_or_404(Membership, group=g, user=request.user)
    return JsonResponse({'version': group_fingerprint(g)})


@login_required
def partner_version(request, pk):
    p = partnership_of(request.user, pk)
    if p is None:
        raise Http404()
    return JsonResponse({'version': partner_fingerprint(p)})


# ---------------------------------------------------------------- chat (JSON API used by chat.js)
def chat_response(qs, user, can_moderate):
    latest = list(qs.select_related('author').order_by('-created_at', '-id')[:100])[::-1]
    response = JsonResponse({'messages': [{'id': m.id, 'author': m.author.username, 'body': m.body, 'mine': m.author_id == user.pk,
                                       'time': timezone.localtime(m.created_at).strftime('%d.%m %H:%M'),
                                       'can_delete': can_moderate or m.author_id == user.pk} for m in latest]})
    add_never_cache_headers(response)
    return response


def handle_chat(request, qs, create, can_moderate, on_new):
    """GET: last 100 messages. POST body=...: send. POST action=delete&id=...: delete own (or any, for moderators)."""
    if request.method == 'POST':
        if request.POST.get('action') == 'delete':
            m = get_object_or_404(qs, pk=request.POST.get('id'))
            if not (can_moderate or m.author_id == request.user.pk):
                return JsonResponse({'error': 'forbidden'}, status=403)
            m.delete()
        else:
            body = request.POST.get('body', '').strip()[:1000]
            if not body:
                return JsonResponse({'error': _('Write a message first.')}, status=400)
            create(body)
            on_new()
    return chat_response(qs, request.user, can_moderate)


@login_required
def group_chat(request, pk):
    g = get_object_or_404(StudyGroup, pk=pk)
    member = get_object_or_404(Membership, group=g, user=request.user)
    link = f'/groups/{g.pk}/#chat'

    def on_new():
        for m in g.memberships.exclude(user=request.user).select_related('user__profile'):
            notify_once(m.user, gettext_noop('New messages in %(group)s'), link, group=g.name)
    return handle_chat(request, g.messages.all(), lambda body: Message.objects.create(group=g, author=request.user, body=body),
                       member.role == 'leader', on_new)


@login_required
def partner_chat(request, pk):
    p = partnership_of(request.user, pk)
    if p is None:
        raise Http404()
    other = p.receiver if p.sender_id == request.user.pk else p.sender
    return handle_chat(request, p.messages.all(), lambda body: Message.objects.create(partnership=p, author=request.user, body=body),
                       False, lambda: notify_once(other, gettext_noop('New message from %(user)s'), f'/partners/{p.pk}/#chat', user=request.user.username))


# ---------------------------------------------------------------- partner workspace (exactly two people)
@login_required
def partner_space(request, pk):
    u = request.user
    p = partnership_of(u, pk)
    if p is None:
        raise Http404()
    other = p.receiver if p.sender_id == u.pk else p.sender
    link = f'/partners/{p.pk}/'
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'meeting':
            m = save_form(request, PartnerMeetingForm(request.POST), partnership=p, kind='planned', created_by=u)
            if m:
                notify(other, gettext_noop('%(user)s planned a study meeting: %(title)s'), link + '#meetings', user=u.username, title=m.title)
        elif a == 'meeting_delete':
            get_object_or_404(Session, pk=request.POST.get('id'), partnership=p, kind='planned').delete()
        elif a == 'todo':
            save_form(request, PartnerTodoForm(request.POST), partnership=p, assignee=u)
        elif a == 'todo_toggle':
            t = get_object_or_404(Task, pk=request.POST.get('id'), partnership=p)
            t.status = 'todo' if t.status == 'done' else 'done'
            t.save(update_fields=['status'])
        elif a == 'todo_delete':
            get_object_or_404(Task, pk=request.POST.get('id'), partnership=p).delete()
        tab = 'meetings' if a in ('meeting', 'meeting_delete') else 'todos'
        return redirect(f'{link}#{tab}')
    now = timezone.now()
    common_courses = Course.objects.filter(enrollment__profile__user=u).filter(enrollment__profile__user=other).distinct()
    common_slots = sorted(set(Availability.objects.filter(user=u).values_list('day', 'hour'))
                          & set(Availability.objects.filter(user=other).values_list('day', 'hour')))
    day_names, hour_names = dict(DAYS), dict(HOURS)
    return render(request, 'study/partner_space.html', {
        'p': p, 'other': other, 'common_courses': common_courses,
        'common_slots': [f'{day_names[d]} {hour_names[h]}' for d, h in common_slots],
        'upcoming': p.sessions.filter(kind='planned', end__gte=now).select_related('created_by').order_by('start'),
        'past': p.sessions.filter(kind='planned', end__lt=now).order_by('-start')[:5],
        'todos': p.tasks.select_related('assignee').order_by(Case(When(status='done', then=1), default=0), '-id'),
        'meeting_form': PartnerMeetingForm(auto_id='meeting_%s'), 'todo_form': PartnerTodoForm(auto_id='todo_%s'),
        'focus_active': active_focus_session(partnership=p),
        'live_version': partner_fingerprint(p),
        'focus_form': FocusSessionForm(courses=Course.objects.filter(enrollment__profile__user__in=[u, other]).distinct(), auto_id='focus_%s'),
    })


# ---------------------------------------------------------------- focus together
def focus_target(request, data):
    """The group or partnership a focus session is started for (only if the user belongs to it)."""
    if data.get('group'):
        g = get_object_or_404(StudyGroup, pk=data.get('group'))
        get_object_or_404(Membership, group=g, user=request.user)
        return g, None, Course.objects.filter(pk=g.course_id), f'/groups/{g.pk}/#focus'
    p = partnership_of(request.user, data.get('partnership'))
    if p is None:
        raise Http404()
    return None, p, Course.objects.filter(enrollment__profile__user__in=[p.sender_id, p.receiver_id]).distinct(), f'/partners/{p.pk}/#focus'


@login_required
@require_POST
def focus_start(request):
    from . import focus as F
    group, partnership, courses, back = focus_target(request, request.POST)
    existing = F.active_session(group=group, partnership=partnership)
    if existing:
        F.act(existing, request.user, 'join')
        return redirect('focus_live', pk=existing.pk)
    form = FocusSessionForm(request.POST, courses=courses)
    if not form.is_valid():
        error(request, form)
        return redirect(back)
    s = form.save(commit=False)
    s.group, s.partnership, s.created_by, s.start = group, partnership, request.user, timezone.now()
    F.reset(s, s)
    s.save()
    F.join(s, request.user)
    link = f'/focus/live/{s.pk}/'
    if group:
        for m in group.memberships.exclude(user=request.user).select_related('user__profile'):
            notify_once(m.user, gettext_noop('%(user)s started a focus session in %(group)s. Join in!'), link, user=request.user.username, group=group.name)
    else:
        other = partnership.receiver if partnership.sender_id == request.user.pk else partnership.sender
        notify_once(other, gettext_noop('%(user)s started a focus session with you. Join in!'), link, user=request.user.username)
    return redirect('focus_live', pk=s.pk)


@login_required
def focus_live(request, pk):
    from . import focus as F
    s = get_object_or_404(Session.objects.exclude(kind='planned').select_related('course', 'group', 'partnership__sender', 'partnership__receiver'), pk=pk)
    if not F.can_access(request.user, s):
        raise Http404()
    if request.method == 'POST':
        problem = F.act(s, request.user, request.POST.get('action', ''))
        if wants_json(request):
            return JsonResponse({'error': problem, **F.state(s, request.user)}, status=403 if problem == 'forbidden' else 200)
        return redirect('focus_live', pk=pk)
    if s.group_id:
        back, place = f'/groups/{s.group_id}/#focus', s.group.name
    else:
        other = s.partnership.receiver if s.partnership.sender_id == request.user.pk else s.partnership.sender
        back, place = f'/partners/{s.partnership_id}/#focus', other.username
    return render(request, 'study/focus_live.html', {'s': s, 'back': back, 'place': place})


@login_required
def focus_state(request, pk):
    from . import focus as F
    s = get_object_or_404(Session.objects.exclude(kind='planned'), pk=pk)
    if not F.can_access(request.user, s):
        raise Http404()
    return JsonResponse(F.state(s, request.user))


@login_required
def download(request, pk):
    r = get_object_or_404(Resource, pk=pk, group__memberships__user=request.user)
    if not r.file:
        raise Http404()
    return FileResponse(r.file.open('rb'), as_attachment=True, filename=r.file.name.split('/')[-1], content_type='application/octet-stream')


# ---------------------------------------------------------------- planner
@login_required
def planner(request):
    u = request.user
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'exam':
            save_form(request, ExamForm(request.POST), user=u)
        elif a == 'goal':
            save_form(request, GoalForm(request.POST), user=u)
        elif a == 'exam_edit':
            save_form(request, ExamForm(request.POST, instance=get_object_or_404(Exam, user=u, pk=request.POST.get('id'))))
        elif a == 'goal_edit':
            save_form(request, GoalForm(request.POST, instance=get_object_or_404(Goal, user=u, pk=request.POST.get('id'))))
        elif a == 'delete_exam':
            Exam.objects.filter(user=u, pk=request.POST.get('id')).delete()
        elif a == 'delete_goal':
            Goal.objects.filter(user=u, pk=request.POST.get('id')).delete()
        return redirect(request.POST.get('return') if request.POST.get('return', '').startswith('?month=') else 'planner')
    today = timezone.localdate()
    exams = [{'exam': e, 'days': (e.date - today).days} for e in Exam.objects.filter(user=u).select_related('course').order_by('date')]
    goals = []
    for g in Goal.objects.filter(user=u).select_related('course').order_by('deadline'):
        minutes, percent = goal_progress(g)
        goals.append({'goal': g, 'minutes': minutes, 'percent': percent})
    events = ([(e['exam'].date, e['exam'].title, 'exam') for e in exams]
              + [(x['goal'].deadline, x['goal'].title, 'goal') for x in goals]
              + [(timezone.localtime(s.start).date(), s.title, 'session') for s in Session.objects.filter(kind='planned', group__memberships__user=u)]
              + [(t.due, t.title, 'task') for t in Task.objects.filter(assignee=u, group__memberships__user=u, due__isnull=False)]
              + [(timezone.localtime(m.start).date(), m.title, 'meeting') for m in Session.objects.filter(
                  Q(partnership__sender=u) | Q(partnership__receiver=u), kind='planned', partnership__status='accepted')])
    try:
        month = date.fromisoformat(request.GET.get('month', today.strftime('%Y-%m')) + '-01')
        if not 1901 <= month.year <= 2099:
            month = today.replace(day=1)
    except ValueError:
        month = today.replace(day=1)
    previous = (month - timedelta(days=1)).strftime('%Y-%m')
    following = (month + timedelta(days=32)).replace(day=1).strftime('%Y-%m')
    weeks = [[{'date': d, 'today': d == today, 'in_month': d.month == month.month, 'events': [e for e in events if e[0] == d]} for d in week]
             for week in calendar.Calendar().monthdatescalendar(month.year, month.month)]
    upcoming = sorted(e for e in events if e[0] >= today)[:12]
    return render(request, 'study/planner.html', {'exams': exams, 'goals': goals, 'events': upcoming, 'exam_form': ExamForm(auto_id='exam_%s'),
                                                   'goal_form': GoalForm(auto_id='goal_%s'), 'month': month, 'weeks': weeks, 'previous': previous,
                                                   'following': following, 'courses': Course.objects.all()})


# ---------------------------------------------------------------- focus & statistics
@login_required
def focus(request):
    if request.method == 'POST':
        source = 'timer' if request.POST.get('source') == 'timer' else 'manual'
        log = save_form(request, LogForm(request.POST, user=request.user), user=request.user, source=source)
        if log:
            award(request.user)
            messages.success(request, _('Study time saved.'))
        return redirect('focus')
    today = timezone.localdate()
    return render(request, 'study/focus.html', {'form': LogForm(user=request.user),
                                                'today': StudyLog.objects.filter(user=request.user, created_at__date=today).aggregate(s=Sum('minutes'))['s'] or 0})


@login_required
def statistics(request):
    u = request.user
    if request.method == 'POST' and request.POST.get('action') == 'delete_log':
        StudyLog.objects.filter(user=u, pk=request.POST.get('id')).delete()
        messages.info(request, _('Study log deleted.'))
        return redirect('statistics')
    award(u)
    today = timezone.localdate()
    logs = StudyLog.objects.filter(user=u)
    days = []
    for i in range(13, -1, -1):
        day = today - timedelta(days=i)
        n = logs.filter(created_at__date=day).aggregate(s=Sum('minutes'))['s'] or 0
        days.append({'day': day, 'minutes': n})
    maximum = max([d['minutes'] for d in days] + [1])
    for d in days:
        d['percent'] = round(d['minutes'] * 100 / maximum)
    courses = list(logs.values('course__code', 'course__name').annotate(total=Sum('minutes')).order_by('-total'))
    top = max([c['total'] for c in courses] + [1])
    for c in courses:
        c['percent'] = round(c['total'] * 100 / top)
    earned = {b.badge.code: b for b in UserBadge.objects.filter(user=u).select_related('badge')}
    badges = [{'code': code, 'name': name, 'description': desc, 'earned': earned.get(code)} for code, name, desc in BADGES]
    return render(request, 'study/statistics.html', {
        'days': days, 'weekly': sum(d['minutes'] for d in days[-7:]),
        'monthly': logs.filter(created_at__date__gte=today - timedelta(days=29)).aggregate(s=Sum('minutes'))['s'] or 0,
        'courses': courses, 'badges': badges, 'tasks_done': Task.objects.filter(assignee=u, status='done').count(),
        'recent': logs.select_related('course', 'goal').order_by('-created_at')[:10],
    })


@login_required
def leaderboard_page(request):
    period = request.GET.get('period', 'week')
    period = period if period in PERIODS else 'week'
    scope = 'groups' if request.GET.get('scope') == 'groups' else 'all'
    rows = list(leaderboard(period, among=group_mates(request.user) if scope == 'groups' else None)[:50])
    me = next((row for row in rows if row.pk == request.user.pk), None)
    return render(request, 'study/leaderboard.html', {'rows': rows, 'podium': rows[:3], 'period': period, 'scope': scope, 'me': me,
                                                      'visible': Profile.objects.filter(user=request.user, on_leaderboard=True).exists()})


# ---------------------------------------------------------------- notifications
@login_required
def notifications(request):
    u = request.user
    if request.method == 'POST':
        a = request.POST.get('action')  # no default: an unknown request must never mark everything as read
        items = Notification.objects.filter(user=u)
        if a == 'read_all':
            items.update(read=True)
        elif a == 'read':
            items.filter(pk=request.POST.get('id')).update(read=True)
        elif a == 'delete':
            items.filter(pk=request.POST.get('id')).delete()
        elif a == 'clear':
            items.filter(read=True).delete()
        if wants_json(request):
            return JsonResponse({'unread': Notification.objects.filter(user=u, read=False).count()})
        return redirect('notifications')
    return render(request, 'study/notifications.html', {
        'incoming': StudyRequest.objects.filter(receiver=u, status='pending').select_related('sender').order_by('-created_at'),
        'items': Notification.objects.filter(user=u).order_by('-created_at')[:100],
        'reminders': Session.objects.filter(kind='planned', group__memberships__user=u, start__gte=timezone.now(), start__lte=timezone.now() + timedelta(days=2)).select_related('group').order_by('start'),
    })


@login_required
def notifications_feed(request):
    """Polled by app.js every 3 s: unread count plus notifications newer than ?after=<id>.

    The first call of a page has no `after` and only learns the newest id. Every later call sends
    `after` - also after=0 when the user had no notifications yet, so the very first one still pops up."""
    qs = Notification.objects.filter(user=request.user)
    new = []
    if 'after' in request.GET:
        try:
            after = int(request.GET['after'])
        except ValueError:
            after = None
        if after is not None:
            new = list(qs.filter(pk__gt=after, read=False).order_by('-id')[:5])
    response = JsonResponse({'unread': qs.filter(read=False).count(), 'last': qs.order_by('-id').values_list('id', flat=True).first() or 0,
                             'items': [{'id': n.id, 'message': n.message, 'link': n.link} for n in new]})
    add_never_cache_headers(response)
    return response
