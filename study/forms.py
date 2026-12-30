from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils.text import capfirst
from django.utils.translation import gettext_lazy as _

from .models import *

DATETIME = {'type': 'datetime-local'}


def clean_person_name(value):
    """A first or last name may hold letters only (Turkish letters too); single spaces between words are fine."""
    value = ' '.join(value.split())
    if value and not all(word.isalpha() for word in value.split(' ')):
        raise forms.ValidationError(_('Use letters only, without numbers or special characters.'))
    return value


class RegisterForm(UserCreationForm):
    email = forms.EmailField(label=_('Email'), required=True)

    class Meta(UserCreationForm.Meta):
        fields = ('username', 'email', 'first_name', 'last_name')

    def clean_first_name(self):
        return clean_person_name(self.cleaned_data.get('first_name', ''))

    def clean_last_name(self):
        return clean_person_name(self.cleaned_data.get('last_name', ''))

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_('Email already registered.'))
        return email


class ProfileForm(forms.ModelForm):
    courses = forms.ModelMultipleChoiceField(label=_('My courses'), queryset=Course.objects.all(), required=False,
                                             widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = Profile
        fields = ['department', 'year', 'preference', 'courses', 'discoverable', 'on_leaderboard']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, label_suffix='', **kwargs)


class SlotForm(forms.ModelForm):
    class Meta:
        model = Availability
        fields = ['day', 'hour']


class GroupForm(forms.ModelForm):
    class Meta:
        model = StudyGroup
        fields = ['name', 'course', 'description', 'capacity']
        widgets = {'description': forms.Textarea(attrs={'rows': 3})}

    def clean_capacity(self):
        capacity = self.cleaned_data['capacity']
        if self.instance.pk and capacity < self.instance.memberships.count():
            raise forms.ValidationError(_('Capacity cannot be lower than the current number of members.'))
        return capacity


class SessionForm(forms.ModelForm):
    class Meta:
        model = Session
        fields = ['title', 'start', 'end']
        widgets = {x: forms.DateTimeInput(attrs=DATETIME, format='%Y-%m-%dT%H:%M') for x in ['start', 'end']}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].required = True
        self.fields['end'].required = True

    def clean(self):
        data = super().clean()
        if data.get('start') and data.get('end') and data['end'] <= data['start']:
            self.add_error('end', _('End must be after start.'))
        return data


class PollForm(forms.Form):
    title = forms.CharField(label=_('Question'), max_length=150)
    deadline = forms.DateTimeField(label=_('Voting closes'), widget=forms.DateTimeInput(attrs=DATETIME))
    options = forms.CharField(label=_('Options'), widget=forms.Textarea(attrs={'rows': 3}),
                              help_text=_('One option per line (2–8 options).'))

    def clean_options(self):
        options = [s.strip() for s in self.cleaned_data['options'].splitlines() if s.strip()]
        if not 2 <= len(options) <= 8 or len(set(options)) != len(options) or any(len(s) > 150 for s in options):
            raise forms.ValidationError(_('Enter 2–8 different options, up to 150 characters each.'))
        return options


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['title', 'assignee', 'due']
        widgets = {'due': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}

    def __init__(self, *args, group, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assignee'].queryset = User.objects.filter(membership__group=group)
        self.fields['due'].required = True  # group tasks always have a due date


class ResourceForm(forms.ModelForm):
    class Meta:
        model = Resource
        fields = ['title', 'url', 'file']

    def clean(self):
        data = super().clean()
        file, url = data.get('file'), data.get('url')
        if bool(file) == bool(url):
            raise forms.ValidationError(_('Provide exactly one PDF or web link.'))
        if url and not url.lower().startswith(('http://', 'https://')):
            self.add_error('url', _('Only HTTP(S) links are allowed.'))
        if file:
            header = file.read(5)
            file.seek(0)
            if file.size > 5 * 1024 * 1024 or not file.name.lower().endswith('.pdf') or header != b'%PDF-':
                self.add_error('file', _('Choose a PDF of at most 5 MB.'))
        return data


class ExamForm(forms.ModelForm):
    class Meta:
        model = Exam
        fields = ['course', 'title', 'date']
        widgets = {'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}


class GoalForm(forms.ModelForm):
    class Meta:
        model = Goal
        fields = ['course', 'title', 'target_minutes', 'deadline']
        widgets = {'deadline': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}


class LogForm(forms.ModelForm):
    class Meta:
        model = StudyLog
        fields = ['course', 'goal', 'minutes']

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['goal'].queryset = Goal.objects.filter(user=user).select_related('course')
        self.fields['goal'].empty_label = _('No goal (optional)')
        self.fields['goal'].help_text = _('Pick a goal to add these minutes to its progress. It must be for the same course.')

    def clean(self):
        data = super().clean()
        if data.get('goal') and data.get('course') != data['goal'].course:
            self.add_error('goal', _('Goal and course must match.'))
        return data


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['rating', 'comment']
        widgets = {'comment': forms.Textarea(attrs={'rows': 2})}


class PartnerMeetingForm(forms.ModelForm):
    """A planned study meeting of two partners (stored as a planned Session)."""
    class Meta:
        model = Session
        fields = ['title', 'start', 'end', 'place']
        labels = {'title': _('what will you study?'), 'start': _('when'), 'end': _('until')}
        widgets = {x: forms.DateTimeInput(attrs=DATETIME, format='%Y-%m-%dT%H:%M') for x in ['start', 'end']}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].required = True
        self.fields['end'].required = True
        for field in self.fields.values():
            field.label = capfirst(field.label)

    def clean(self):
        data = super().clean()
        if data.get('start') and data.get('end') and data['end'] <= data['start']:
            self.add_error('end', _('End must be after start.'))
        return data


class PartnerTodoForm(forms.ModelForm):
    """A shared to-do of two partners (stored as a Task)."""
    class Meta:
        model = Task
        fields = ['title']
        labels = {'title': _('to-do')}


class FocusSessionForm(forms.ModelForm):
    class Meta:
        model = Session
        fields = ['kind', 'course', 'work_minutes', 'break_minutes']
        widgets = {'kind': forms.RadioSelect}

    def __init__(self, *args, courses=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['kind'].choices = Session.KINDS[1:]  # focus kinds only
        self.fields['kind'].initial = 'together'
        self.fields['course'].required = True
        if courses is not None:
            self.fields['course'].queryset = courses
            self.fields['course'].empty_label = None
