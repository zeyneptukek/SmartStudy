from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _

DAYS = [(0, _('Monday')), (1, _('Tuesday')), (2, _('Wednesday')), (3, _('Thursday')),
        (4, _('Friday')), (5, _('Saturday')), (6, _('Sunday'))]
HOURS = [(h, f'{h:02}:00–{h + 1:02}:00') for h in range(8, 22)]
REQUEST_STATUS = [('pending', _('Pending')), ('accepted', _('Accepted')), ('declined', _('Declined'))]


class Course(models.Model):
    code = models.CharField(_('course code'), max_length=20, unique=True)
    name = models.CharField(_('course name'), max_length=120)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f'{self.code} — {self.name}'


class Profile(models.Model):
    PREFERENCES = [('group', _('Group study')), ('quiet', _('Quiet study')), ('practice', _('Problem solving'))]
    LANGUAGES = [('en', 'English'), ('tr', 'Türkçe')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    department = models.CharField(_('department'), max_length=100, blank=True)
    year = models.PositiveSmallIntegerField(_('year'), default=1, validators=[MinValueValidator(1), MaxValueValidator(8)])
    preference = models.CharField(_('study preference'), max_length=20, choices=PREFERENCES, default='group')
    discoverable = models.BooleanField(_('show me in partner suggestions'), default=False)
    on_leaderboard = models.BooleanField(_('show me on the leaderboard'), default=True)
    language = models.CharField(_('language'), max_length=5, choices=LANGUAGES, default='en')
    courses = models.ManyToManyField(Course, through='Enrollment', blank=True, verbose_name=_('courses'))

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(year__gte=1, year__lte=8), name='profile_valid_year'),
            models.CheckConstraint(condition=Q(preference__in=['group', 'quiet', 'practice']), name='profile_valid_preference'),
            models.CheckConstraint(condition=Q(language__in=['en', 'tr']), name='profile_valid_language'),
        ]

    def __str__(self):
        return self.user.username


class Enrollment(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['profile', 'course'], name='unique_enrollment')]


class Availability(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    day = models.PositiveSmallIntegerField(_('day'), choices=DAYS)
    hour = models.PositiveSmallIntegerField(_('hour'), choices=HOURS)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'day', 'hour'], name='unique_slot'),
            models.CheckConstraint(condition=Q(day__lte=6, hour__gte=8, hour__lte=21), name='valid_slot'),
        ]


class StudyRequest(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_requests')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_requests')
    status = models.CharField(max_length=12, choices=REQUEST_STATUS, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['sender', 'receiver'], name='unique_request'),
            models.CheckConstraint(condition=~Q(sender=F('receiver')), name='no_self_request'),
            models.CheckConstraint(condition=Q(status__in=['pending', 'accepted', 'declined']), name='request_valid_status'),
        ]


class StudyGroup(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, verbose_name=_('course'))
    creator = models.ForeignKey(User, on_delete=models.PROTECT)
    name = models.CharField(_('group name'), max_length=120)
    description = models.TextField(_('description'), blank=True)
    capacity = models.PositiveSmallIntegerField(_('capacity'), default=8, validators=[MinValueValidator(2), MaxValueValidator(30)])
    topic = models.CharField(_('study topic'), max_length=150, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(capacity__gte=2, capacity__lte=30), name='group_valid_capacity')]

    def __str__(self):
        return self.name


class Membership(models.Model):
    ROLES = [('leader', _('Leader')), ('member', _('Member'))]
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['group', 'user'], name='unique_member'),
                       models.CheckConstraint(condition=Q(role__in=['leader', 'member']), name='member_valid_role')]


# Exactly one owner: a study group OR a partnership (an accepted StudyRequest between two students).
ONE_OWNER = Q(group__isnull=False, partnership__isnull=True) | Q(group__isnull=True, partnership__isnull=False)


class TimerState(models.Model):
    """Columns of one Pomodoro timer, used by focus sessions (shared timer) and by attendances (own timers)."""
    PHASES = [('work', _('Study block')), ('break', _('Break'))]
    phase = models.CharField(max_length=5, choices=PHASES, default='work')
    running = models.BooleanField(default=False)
    phase_ends_at = models.DateTimeField(null=True, blank=True)
    remaining_seconds = models.PositiveIntegerField(default=0)

    class Meta:
        abstract = True


class Session(TimerState):
    """A study session of a group or of two partners.

    kind 'planned'  = a planned meeting with start and end (group session or partner meeting).
    kind 'together' = focus together, everybody follows ONE shared timer (group study / partner study).
    kind 'practice' / 'quiet' = focus together, everybody runs their OWN timer (problem solving / quiet study).
    A focus session starts when it is created; `end` stays empty while it is live.
    """
    KINDS = [('planned', _('Planned session')), ('together', _('Study together (one shared timer)')),
             ('practice', _('Problem solving (own timers)')), ('quiet', _('Quiet study (own timers)'))]
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, null=True, blank=True, related_name='sessions')
    partnership = models.ForeignKey(StudyRequest, on_delete=models.CASCADE, null=True, blank=True, related_name='sessions')
    kind = models.CharField(_('how will you study?'), max_length=10, choices=KINDS, default='planned')
    title = models.CharField(_('title'), max_length=120, blank=True)
    start = models.DateTimeField(_('start'))
    end = models.DateTimeField(_('end'), null=True, blank=True)
    place = models.CharField(_('where (place or online link)'), max_length=200, blank=True)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, null=True, blank=True, verbose_name=_('course'))
    work_minutes = models.PositiveSmallIntegerField(_('study minutes'), default=25, validators=[MinValueValidator(1), MaxValueValidator(90)])
    break_minutes = models.PositiveSmallIntegerField(_('break minutes'), default=5, validators=[MinValueValidator(1), MaxValueValidator(30)])
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        indexes = [models.Index(fields=['group', 'start']), models.Index(fields=['partnership', 'start'])]
        constraints = [
            models.CheckConstraint(condition=ONE_OWNER, name='session_one_owner'),
            models.CheckConstraint(condition=Q(end__isnull=True) | Q(end__gt=F('start')), name='session_end_after_start'),
            models.CheckConstraint(condition=~Q(kind='planned') | Q(end__isnull=False), name='planned_session_has_end'),
            models.CheckConstraint(condition=Q(kind='planned') | Q(course__isnull=False), name='focus_session_has_course'),
            models.CheckConstraint(condition=Q(work_minutes__gte=1, work_minutes__lte=90, break_minutes__gte=1, break_minutes__lte=30),
                                   name='session_valid_timer_lengths'),
            models.CheckConstraint(condition=Q(kind__in=['planned', 'together', 'practice', 'quiet']), name='session_valid_kind'),
            models.CheckConstraint(condition=Q(phase__in=['work', 'break']), name='session_valid_phase'),
        ]

    def __str__(self):
        return self.title or self.get_kind_display()

    @property
    def is_focus(self):
        return self.kind != 'planned'

    @property
    def synced(self):
        return self.kind == 'together'


class Attendance(TimerState):
    """Who took part in a session. For focus sessions it also holds the person's own timer and logged minutes."""
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    present = models.BooleanField(default=True)
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)
    minutes_logged = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['session', 'user'], name='unique_attendance'),
                       models.CheckConstraint(condition=Q(phase__in=['work', 'break']), name='attendance_valid_phase'),
                       models.CheckConstraint(condition=Q(left_at__isnull=True) | Q(joined_at__isnull=False, left_at__gte=F('joined_at')),
                                              name='attendance_left_after_joined')]


class Poll(models.Model):
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name='polls')
    creator = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=150)
    deadline = models.DateTimeField()


class PollOption(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name='options')
    text = models.CharField(max_length=150)


class Vote(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE)
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name='votes')
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['poll', 'user'], name='one_vote_per_poll')]


class Exam(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, verbose_name=_('course'))
    title = models.CharField(_('title'), max_length=120)
    date = models.DateField(_('date'))


class Goal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, verbose_name=_('course'))
    title = models.CharField(_('title'), max_length=120)
    target_minutes = models.PositiveIntegerField(_('target minutes'), validators=[MinValueValidator(1), MaxValueValidator(100000)])
    deadline = models.DateField(_('deadline'))

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(target_minutes__gt=0), name='positive_goal')]

    def __str__(self):
        return self.title


class Task(models.Model):
    """Group task board item, or a shared to-do of two partners."""
    STATUS = [('todo', _('To do')), ('doing', _('In progress')), ('done', _('Done'))]
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, null=True, blank=True, related_name='tasks')
    partnership = models.ForeignKey(StudyRequest, on_delete=models.CASCADE, null=True, blank=True, related_name='tasks')
    assignee = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name=_('assignee'))
    title = models.CharField(_('title'), max_length=150)
    due = models.DateField(_('due date'), null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default='todo')

    class Meta:
        constraints = [models.CheckConstraint(condition=ONE_OWNER, name='task_one_owner'),
                       models.CheckConstraint(condition=Q(status__in=['todo', 'doing', 'done']), name='task_valid_status')]


class Resource(models.Model):
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name='resources')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(_('title'), max_length=120)
    url = models.URLField(_('web link'), blank=True)
    file = models.FileField(_('PDF file'), upload_to='resources/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=(Q(url='') & ~Q(file='')) | (~Q(url='') & Q(file='')), name='resource_link_or_pdf')]


class StudyLog(models.Model):
    SOURCES = [('timer', 'Pomodoro'), ('manual', _('Manual')), ('together', _('Focus together'))]
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, verbose_name=_('course'))
    goal = models.ForeignKey(Goal, on_delete=models.SET_NULL, null=True, blank=True, verbose_name=_('goal'))
    minutes = models.PositiveSmallIntegerField(_('minutes'), validators=[MinValueValidator(1), MaxValueValidator(180)])
    source = models.CharField(max_length=12, choices=SOURCES, default='manual')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['user', 'created_at'])]
        constraints = [models.CheckConstraint(condition=Q(minutes__gte=1, minutes__lte=180), name='valid_minutes'),
                       models.CheckConstraint(condition=Q(source__in=['timer', 'manual', 'together']), name='studylog_valid_source')]


class Badge(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=150)

    def __str__(self):
        return self.name


class UserBadge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE)
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'badge'], name='unique_badge')]


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.CharField(max_length=250)
    link = models.CharField(max_length=200, blank=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['user', 'read'])]


class Feedback(models.Model):
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(_('rating (1–5)'), validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(_('comment'), blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['session', 'user'], name='unique_feedback'),
            models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name='valid_rating'),
        ]


class Message(models.Model):
    """Chat message in a study group OR in the private space of two partners."""
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, null=True, blank=True, related_name='messages')
    partnership = models.ForeignKey(StudyRequest, on_delete=models.CASCADE, null=True, blank=True, related_name='messages')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.CharField(_('message'), max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['group', 'created_at']), models.Index(fields=['partnership', 'created_at'])]
        constraints = [models.CheckConstraint(condition=ONE_OWNER, name='message_one_owner'),
                       models.CheckConstraint(condition=~Q(body=''), name='message_not_empty')]
