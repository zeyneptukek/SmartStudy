from django.db import migrations
from datetime import timedelta


def drop_pg_message_triggers(apps, schema_editor):
    """The old PostgreSQL chat triggers only know group messages; 02_postgresql_features.sql installs the new one."""
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute('DROP TRIGGER IF EXISTS ss_message_guard ON study_message')
        schema_editor.execute('DROP TRIGGER IF EXISTS ss_partner_message_guard ON study_partnermessage')


def keep_time(model, obj, **times):
    """auto_now_add would overwrite copied timestamps, so they are written back with an UPDATE."""
    model.objects.filter(pk=obj.pk).update(**times)


def move_data(apps, schema_editor):
    """Copy the rows of the tables that are removed into the tables that replace them."""
    get = lambda name: apps.get_model('study', name)
    StudyGroup, Session, Attendance, Message, Task = get('StudyGroup'), get('Session'), get('Attendance'), get('Message'), get('Task')
    Notification, Badge = get('Notification'), get('Badge')

    # Room (1:1 with a group) -> StudyGroup.topic
    for room in get('Room').objects.exclude(topic=''):
        StudyGroup.objects.filter(pk=room.group_id).update(topic=room.topic)

    # PartnerMessage -> Message (partnership set, group empty)
    for m in get('PartnerMessage').objects.order_by('id'):
        new = Message.objects.create(partnership_id=m.partnership_id, author_id=m.author_id, body=m.body)
        keep_time(Message, new, created_at=m.created_at)

    # PartnerMeeting -> planned Session of the partnership (old meetings had no end: one hour is assumed)
    for m in get('PartnerMeeting').objects.order_by('id'):
        Session.objects.create(partnership_id=m.partnership_id, kind='planned', title=m.title, start=m.start,
                               end=m.start + timedelta(hours=1), place=m.place, created_by_id=m.created_by_id)

    # PartnerTodo -> Task of the partnership
    for t in get('PartnerTodo').objects.order_by('id'):
        Task.objects.create(partnership_id=t.partnership_id, assignee_id=t.created_by_id, title=t.title[:150],
                            status='done' if t.done else 'todo')

    # FocusSession -> focus Session, FocusParticipant -> Attendance
    timer = ('phase', 'running', 'phase_ends_at', 'remaining_seconds')
    for f in get('FocusSession').objects.order_by('id'):
        new = Session.objects.create(group_id=f.group_id, partnership_id=f.partnership_id, kind=f.kind, course_id=f.course_id,
                                     start=f.created_at, end=f.ended_at if f.ended_at and f.ended_at > f.created_at else None,
                                     work_minutes=f.work_minutes, break_minutes=f.break_minutes, created_by_id=f.created_by_id,
                                     **{k: getattr(f, k) for k in timer})
        if f.ended_at and new.end is None:
            Session.objects.filter(pk=new.pk).update(end=f.created_at + timedelta(seconds=1))
        for p in get('FocusParticipant').objects.filter(session_id=f.pk):
            Attendance.objects.create(session=new, user_id=p.user_id, present=True, joined_at=p.joined_at, left_at=p.left_at,
                                      minutes_logged=p.minutes_logged, **{k: getattr(p, k) for k in timer})
        Notification.objects.filter(link=f'/focus/live/{f.pk}/').update(link=f'/focus/live/{new.pk}/')

    # Question & Answer -> messages in the group chat
    for q in get('Question').objects.order_by('created_at', 'id'):
        new = Message.objects.create(group_id=q.group_id, author_id=q.author_id, body=f'[?] {q.title}\n{q.body}'[:1000])
        keep_time(Message, new, created_at=q.created_at)
        for a in get('Answer').objects.filter(question_id=q.pk).order_by('created_at', 'id'):
            new = Message.objects.create(group_id=q.group_id, author_id=a.author_id, body=f'Re: {q.title}\n{a.body}'[:1000])
            keep_time(Message, new, created_at=a.created_at)

    # Pending group invitations -> a notification that links to the group
    for i in get('GroupInvite').objects.filter(status='pending'):
        Notification.objects.create(user_id=i.recipient_id, message=f'You are invited to join {StudyGroup.objects.get(pk=i.group_id).name}.',
                                    link=f'/groups/{i.group_id}/')
    Notification.objects.filter(link='/requests/', message__contains='invited').update(link='/groups/')

    # The "answer 5 questions" badge becomes "finish 5 focus blocks together"
    Badge.objects.filter(code='help').update(code='buddy', name='Study Buddy', description='Finish 5 focus blocks together with others.')


class Migration(migrations.Migration):
    """Own migration so that on PostgreSQL the copied rows are committed before the next schema changes."""

    dependencies = [
        ("study", "0006_compact_schema"),
    ]

    operations = [
        migrations.RunPython(drop_pg_message_triggers, migrations.RunPython.noop),
        migrations.RunPython(move_data, migrations.RunPython.noop),
    ]
