"""Turns database errors into short messages for the user (Week 2: graceful error handling).

Forms check most rules first. The database has the same rules (UNIQUE, FOREIGN KEY, CHECK, triggers)
as the last guard. If a rule still breaks in the database, PostgreSQL sends an error with the
constraint name; here we change that name into a sentence the user can read, instead of a crash page.
"""
from django.contrib import messages
from django.db import DataError, IntegrityError
from django.db.models import ProtectedError
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop

# Constraint name in schema.sql -> message for the user.
CONSTRAINT_MESSAGES = {
    'auth_user_username_key': gettext_noop('This username is already taken.'),
    'study_course_code_key': gettext_noop('This course code already exists.'),
    'unique_enrollment': gettext_noop('You are already enrolled in this course.'),
    'unique_slot': gettext_noop('You already added this free hour.'),
    'valid_slot': gettext_noop('Free hours must be between 08:00 and 21:00.'),
    'unique_request': gettext_noop('You already sent a request to this student.'),
    'no_self_request': gettext_noop('You cannot send a request to yourself.'),
    'group_valid_capacity': gettext_noop('Group capacity must be between 2 and 30.'),
    'unique_member': gettext_noop('This student is already in the group.'),
    'session_end_after_start': gettext_noop('The end time must be after the start time.'),
    'one_vote_per_poll': gettext_noop('You already voted in this poll.'),
    'positive_goal': gettext_noop('Target minutes must be more than 0.'),
    'valid_minutes': gettext_noop('Study minutes must be between 1 and 180.'),
    'unique_feedback': gettext_noop('You already rated this session.'),
    'valid_rating': gettext_noop('Rating must be between 1 and 5.'),
    'resource_link_or_pdf': gettext_noop('Add a link or a PDF file, only one of them.'),
    'profile_valid_year': gettext_noop('Year must be between 1 and 8.'),
}

# PostgreSQL error code (SQLSTATE) -> message, used when the constraint has no message above.
CODE_MESSAGES = {
    '23505': gettext_noop('This record already exists.'),
    '23503': gettext_noop('This record is linked to other records, so it cannot be saved or deleted.'),
    '23514': gettext_noop('This value breaks a rule of the database.'),
    '23502': gettext_noop('A required field is empty.'),
}


def friendly(error):
    """Return a readable message for a database error."""
    if isinstance(error, ProtectedError):
        return _('This record is used by other records, so it cannot be deleted.')
    if isinstance(error, DataError):
        return _('A value is too long or in the wrong format.')
    diag = getattr(error.__cause__, 'diag', None)
    name = getattr(diag, 'constraint_name', None)
    if name in CONSTRAINT_MESSAGES:
        return _(CONSTRAINT_MESSAGES[name])
    code = getattr(error.__cause__, 'sqlstate', None)
    if code == '23514' and name is None and getattr(diag, 'message_primary', None):
        return _(diag.message_primary)  # a trigger in schema.sql (ss_vote_guard, ss_log_guard, ss_message_guard)
    return _(CODE_MESSAGES.get(code, gettext_noop('The data could not be saved. Please check it and try again.')))


class DatabaseErrorMiddleware:
    """Last safety net: a database error never shows a crash page.

    Normal pages: show the message and open the same page again.
    Live (fetch) requests: answer with JSON {"error": message} and status 400.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not isinstance(exception, (IntegrityError, DataError)):
            return None
        message = friendly(exception)
        if request.headers.get('x-requested-with') == 'fetch':
            return JsonResponse({'error': message}, status=400)
        messages.error(request, message)
        return redirect(request.get_full_path())
