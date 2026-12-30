from datetime import timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from .models import *
from .services import matches, goal_progress, award
class SmartStudyTests(TestCase):
    def setUp(self):
        self.a=User.objects.create_user('alice',password='LocalDemo123!'); self.b=User.objects.create_user('bob',password='LocalDemo123!'); self.c=User.objects.create_user('outside',password='LocalDemo123!')
        self.course=Course.objects.create(code='DB',name='Database')
        for u in [self.a,self.b,self.c]:
            p=Profile.objects.create(user=u,discoverable=u!=self.c); Enrollment.objects.create(profile=p,course=self.course); Availability.objects.create(user=u,day=1,hour=14)
        self.group=StudyGroup.objects.create(creator=self.a,course=self.course,name='Study group'); Membership.objects.create(group=self.group,user=self.a,role='leader'); Membership.objects.create(group=self.group,user=self.b)
        self.poll=Poll.objects.create(group=self.group,title='Topic',deadline=timezone.now()+timedelta(days=1)); self.option=PollOption.objects.create(poll=self.poll,text='SQL')
    def test_match_and_discoverable(self):
        self.assertEqual([(x['person'].pk,x['score']) for x in matches(self.a)],[(self.b.pk,100)])
        Profile.objects.filter(user=self.b).update(discoverable=False); self.assertEqual(matches(self.a),[])
    def test_pages_render(self):
        self.client.force_login(self.a)
        for name in ['dashboard','profile','partners','requests','groups','planner','focus','statistics','notifications','leaderboard']:
            self.assertEqual(self.client.get(reverse(name)).status_code,200,name)
        self.assertEqual(self.client.get(reverse('room',args=[self.group.pk])).status_code,200)
    def test_duplicate_vote(self):
        self.client.force_login(self.b); url=reverse('room',args=[self.group.pk]); data={'action':'vote','poll':self.poll.pk,'option':self.option.pk}
        self.client.post(url,data); self.client.post(url,data); self.assertEqual(Vote.objects.count(),1)
        with self.assertRaises(IntegrityError),transaction.atomic(): Vote.objects.create(poll=self.poll,option=self.option,user=self.b)
    def test_outsider_denied(self):
        self.client.force_login(self.c); url=reverse('room',args=[self.group.pk]); self.assertEqual(self.client.get(url).status_code,302); self.assertEqual(self.client.post(url,{'action':'vote','poll':self.poll.pk,'option':self.option.pk}).status_code,302); self.assertEqual(Vote.objects.count(),0)
    def test_goal_and_badge(self):
        goal=Goal.objects.create(user=self.a,course=self.course,title='Study',target_minutes=60,deadline=timezone.localdate()); self.client.force_login(self.a)
        self.client.post(reverse('focus'),{'course':self.course.pk,'goal':goal.pk,'minutes':30,'source':'manual'}); self.assertEqual(goal_progress(goal),(30,50)); award(self.a); self.assertEqual(UserBadge.objects.filter(user=self.a,badge__code='first').count(),1)
    def test_request(self):
        self.client.force_login(self.a); self.client.post(reverse('partners'),{'action':'send','id':self.b.pk}); req=StudyRequest.objects.get(sender=self.a,receiver=self.b); self.client.force_login(self.b); self.client.post(reverse('requests'),{'action':'accepted','id':req.pk}); req.refresh_from_db(); self.assertEqual(req.status,'accepted'); self.assertTrue(Notification.objects.filter(user=self.a).exists())
    def test_wrong_poll_option(self):
        other=Poll.objects.create(group=self.group,title='Another',deadline=timezone.now()+timedelta(days=1)); option=PollOption.objects.create(poll=other,text='Other'); self.client.force_login(self.b); self.assertEqual(self.client.post(reverse('room',args=[self.group.pk]),{'action':'vote','poll':self.poll.pk,'option':option.pk}).status_code,404); self.assertEqual(Vote.objects.count(),0)
    def test_closed_poll(self):
        self.poll.deadline=timezone.now()-timedelta(minutes=1); self.poll.save(); self.client.force_login(self.b); self.client.post(reverse('room',args=[self.group.pk]),{'action':'vote','poll':self.poll.pk,'option':self.option.pk}); self.assertEqual(Vote.objects.count(),0)


class NewFeatureTests(TestCase):
    """CRUD, live notifications, leaderboard and language features."""
    def setUp(self):
        self.a=User.objects.create_user('alice',password='LocalDemo123!'); self.b=User.objects.create_user('bob',password='LocalDemo123!'); self.c=User.objects.create_user('carol',password='LocalDemo123!')
        self.course=Course.objects.create(code='DB',name='Database')
        for u in [self.a,self.b,self.c]: Profile.objects.create(user=u,discoverable=True)
        self.g=StudyGroup.objects.create(creator=self.a,course=self.course,name='G',capacity=5)
        Membership.objects.create(group=self.g,user=self.a,role='leader'); Membership.objects.create(group=self.g,user=self.b)
        self.url=reverse('room',args=[self.g.pk])
    def post(self,user,data,url=None):
        self.client.force_login(user); return self.client.post(url or self.url,data)

    def test_member_creates_poll_and_leader_is_notified(self):
        r=self.post(self.b,{'action':'poll','title':'When?','deadline':(timezone.localtime()+timedelta(days=1)).strftime('%Y-%m-%dT%H:%M'),'options':'Mon\nTue'})
        self.assertEqual(r.status_code,302); p=Poll.objects.get(title='When?'); self.assertEqual(p.creator,self.b)
        self.assertTrue(Notification.objects.filter(user=self.a,message__contains='When?').exists())
        self.post(self.b,{'action':'poll_delete','id':p.pk}); self.assertFalse(Poll.objects.exists())
    def test_only_creator_or_leader_deletes_poll(self):
        p=Poll.objects.create(group=self.g,creator=self.a,title='X',deadline=timezone.now()+timedelta(days=1))
        self.assertEqual(self.post(self.b,{'action':'poll_delete','id':p.pk}).status_code,403)
    def test_session_and_task_edit_delete(self):
        start=timezone.now()+timedelta(days=1); s=Session.objects.create(group=self.g,title='S',start=start,end=start+timedelta(hours=1))
        self.post(self.a,{'action':'session_edit','id':s.pk,'title':'S2','start':timezone.localtime(start).strftime('%Y-%m-%dT%H:%M'),'end':timezone.localtime(start+timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M')})
        s.refresh_from_db(); self.assertEqual(s.title,'S2')
        self.post(self.a,{'action':'session_delete','id':s.pk}); self.assertFalse(Session.objects.exists())
        t=Task.objects.create(group=self.g,assignee=self.b,title='T',due=timezone.localdate())
        self.assertEqual(self.post(self.b,{'action':'task_delete','id':t.pk}).status_code,403)
        self.post(self.a,{'action':'task_edit','id':t.pk,'title':'T2','assignee':self.a.pk,'due':'2030-01-01'}); t.refresh_from_db(); self.assertEqual((t.title,t.assignee),('T2',self.a))
        self.post(self.a,{'action':'task_delete','id':t.pk}); self.assertFalse(Task.objects.exists())
    def test_group_edit_capacity_and_delete(self):
        self.post(self.a,{'action':'group_edit','name':'New','course':self.course.pk,'description':'','capacity':1})
        self.g.refresh_from_db(); self.assertEqual(self.g.name,'G')
        self.post(self.a,{'action':'group_edit','name':'New','course':self.course.pk,'description':'','capacity':4})
        self.g.refresh_from_db(); self.assertEqual((self.g.name,self.g.capacity),('New',4))
        self.assertEqual(self.post(self.b,{'action':'group_delete'}).status_code,403)
        self.post(self.a,{'action':'group_delete'}); self.assertFalse(StudyGroup.objects.exists())
        self.assertTrue(Notification.objects.filter(user=self.b).exists())
    def test_leave_transfer_and_remove(self):
        self.post(self.a,{'action':'leave'}); self.assertTrue(Membership.objects.filter(group=self.g,user=self.a).exists())
        self.post(self.a,{'action':'make_leader','user':self.b.pk})
        self.assertEqual(Membership.objects.get(group=self.g,user=self.b).role,'leader'); self.assertEqual(Membership.objects.get(group=self.g,user=self.a).role,'member')
        self.post(self.a,{'action':'leave'}); self.assertFalse(Membership.objects.filter(group=self.g,user=self.a).exists())
        Membership.objects.create(group=self.g,user=self.c); self.post(self.b,{'action':'remove_member','user':self.c.pk})
        self.assertFalse(Membership.objects.filter(group=self.g,user=self.c).exists())
    def test_resource_permissions(self):
        r=Resource.objects.create(group=self.g,author=self.a,title='Docs',url='https://example.com')
        self.assertEqual(self.post(self.b,{'action':'resource_delete','id':r.pk}).status_code,403)
        self.post(self.a,{'action':'resource_delete','id':r.pk}); self.assertFalse(Resource.objects.exists())
    def test_invite_is_a_notification_and_non_members_are_sent_to_join(self):
        StudyRequest.objects.create(sender=self.a,receiver=self.c,status='accepted')
        self.post(self.a,{'action':'invite','recipient':self.c.pk})
        n=Notification.objects.get(user=self.c); self.assertEqual(n.link,f'/groups/{self.g.pk}/')
        self.client.force_login(self.c); r=self.client.get(n.link)
        self.assertEqual(r.status_code,302); self.assertIn('/groups/?q=',r['Location'])
    def test_notification_feed_and_read(self):
        n1=Notification.objects.create(user=self.a,message='one'); self.client.force_login(self.a)
        feed=self.client.get(reverse('notifications_feed')).json(); self.assertEqual((feed['unread'],feed['last']),(1,n1.pk))
        n2=Notification.objects.create(user=self.a,message='two')
        feed=self.client.get(reverse('notifications_feed'),{'after':n1.pk}).json(); self.assertEqual([i['message'] for i in feed['items']],['two'])
        r=self.client.post(reverse('notifications'),{'action':'read_all'},HTTP_X_REQUESTED_WITH='fetch'); self.assertEqual(r.json()['unread'],0)
        self.client.post(reverse('notifications'),{'action':'delete','id':n2.pk}); self.assertEqual(Notification.objects.count(),1)
    def test_leaderboard(self):
        StudyLog.objects.create(user=self.a,course=self.course,minutes=30); StudyLog.objects.create(user=self.b,course=self.course,minutes=60); StudyLog.objects.create(user=self.c,course=self.course,minutes=60)
        from .services import leaderboard
        self.assertEqual([(u.username,u.rank,u.total) for u in leaderboard('week')],[('bob',1,60),('carol',1,60),('alice',2,30)])
        Profile.objects.filter(user=self.c).update(on_leaderboard=False)
        self.assertEqual([u.username for u in leaderboard('week')],['bob','alice'])
        self.client.force_login(self.a); self.assertContains(self.client.get(reverse('leaderboard'),{'scope':'groups'}),'bob')
    def test_language_and_translated_notifications(self):
        self.client.force_login(self.b); self.client.post(reverse('set_language'),{'language':'tr','next':'/'})
        self.assertEqual(Profile.objects.get(user=self.b).language,'tr')
        self.assertContains(self.client.get(reverse('dashboard')),'Merhaba')
        Task.objects.all().delete(); self.post(self.a,{'action':'task','title':'Read','assignee':self.b.pk,'due':'2030-01-01'})
        self.assertTrue(Notification.objects.filter(user=self.b,message__startswith='Sana görev atandı').exists())
    def test_planner_edit_cancel_request_and_delete_log(self):
        e=Exam.objects.create(user=self.a,course=self.course,title='Mid',date=timezone.localdate())
        self.post(self.a,{'action':'exam_edit','id':e.pk,'course':self.course.pk,'title':'Final','date':'2030-06-01'},reverse('planner')); e.refresh_from_db(); self.assertEqual(e.title,'Final')
        self.assertEqual(self.post(self.b,{'action':'exam_edit','id':e.pk,'course':self.course.pk,'title':'X','date':'2030-06-01'},reverse('planner')).status_code,404)
        r=StudyRequest.objects.create(sender=self.a,receiver=self.c); self.post(self.a,{'action':'cancel','id':r.pk},reverse('requests')); self.assertFalse(StudyRequest.objects.exists())
        log=StudyLog.objects.create(user=self.a,course=self.course,minutes=10); self.post(self.b,{'action':'delete_log','id':log.pk},reverse('statistics')); self.assertTrue(StudyLog.objects.exists())
        self.post(self.a,{'action':'delete_log','id':log.pk},reverse('statistics')); self.assertFalse(StudyLog.objects.exists())


class PartnerSpaceTests(TestCase):
    """Partnerships are always between exactly two people."""
    def setUp(self):
        self.a, self.b, self.c = [User.objects.create_user(n, password='LocalDemo123!') for n in ('ali', 'berk', 'cem')]
        self.course = Course.objects.create(code='DB', name='Database')
        for u in (self.a, self.b, self.c):
            p = Profile.objects.create(user=u, discoverable=True); Enrollment.objects.create(profile=p, course=self.course)
        self.ab = StudyRequest.objects.create(sender=self.a, receiver=self.b, status='accepted')

    def test_three_people_stay_two_pairs(self):
        r = StudyRequest.objects.create(sender=self.c, receiver=self.a)
        self.client.force_login(self.a); self.client.post(reverse('requests'), {'action': 'accepted', 'id': r.pk})
        r.refresh_from_db(); self.assertEqual(r.status, 'accepted')
        # B and C did not become partners, and each pair has its own space
        self.assertFalse(StudyRequest.objects.filter(Q(sender=self.b, receiver=self.c) | Q(sender=self.c, receiver=self.b)).exists())
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(reverse('partner_space', args=[self.ab.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('partner_space', args=[r.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('partner_chat', args=[r.pk])).status_code, 404)

    def test_partner_chat_is_private(self):
        self.client.force_login(self.a)
        data = self.client.post(reverse('partner_chat', args=[self.ab.pk]), {'body': 'merhaba'}).json()
        self.assertEqual(data['messages'][0]['body'], 'merhaba')
        self.assertTrue(Notification.objects.filter(user=self.b, link__contains=f'/partners/{self.ab.pk}/').exists())
        self.client.post(reverse('partner_chat', args=[self.ab.pk]), {'body': 'ikinci'})
        self.assertEqual(Notification.objects.filter(user=self.b).count(), 1)  # no spam: one unread chat notification
        self.client.force_login(self.c)
        self.assertEqual(self.client.get(reverse('partner_chat', args=[self.ab.pk])).status_code, 404)
        self.client.force_login(self.b)
        m = Message.objects.filter(partnership=self.ab).first()
        self.assertEqual(self.client.post(reverse('partner_chat', args=[self.ab.pk]), {'action': 'delete', 'id': m.pk}).status_code, 403)

    def test_meetings_todos_and_removal(self):
        self.client.force_login(self.b)
        self.client.post(reverse('partner_space', args=[self.ab.pk]), {'action': 'meeting', 'title': 'JOIN', 'start': '2030-01-01T14:00', 'end': '2030-01-01T15:00', 'place': 'Library'})
        self.client.post(reverse('partner_space', args=[self.ab.pk]), {'action': 'todo', 'title': '10 questions'})
        t = Task.objects.get(partnership=self.ab); self.client.post(reverse('partner_space', args=[self.ab.pk]), {'action': 'todo_toggle', 'id': t.pk})
        t.refresh_from_db(); self.assertEqual(t.status, 'done')
        self.assertEqual(Session.objects.filter(partnership=self.ab, kind='planned').count(), 1)
        self.client.force_login(self.a)
        self.assertContains(self.client.get(reverse('planner') + '?month=2030-01'), 'JOIN')
        self.client.post(reverse('requests'), {'action': 'remove_partner', 'id': self.ab.pk})
        self.assertFalse(Session.objects.exists()); self.assertFalse(Task.objects.exists())

    def test_no_duplicate_partnership(self):
        self.client.force_login(self.b)
        self.client.post(reverse('partners'), {'action': 'send', 'id': self.a.pk})
        self.assertEqual(StudyRequest.objects.count(), 1)

    def test_group_chat_members_only(self):
        g = StudyGroup.objects.create(creator=self.a, course=self.course, name='G')
        Membership.objects.create(group=g, user=self.a, role='leader'); Membership.objects.create(group=g, user=self.b)
        self.client.force_login(self.b); self.client.post(reverse('group_chat', args=[g.pk]), {'body': 'selam'})
        self.assertEqual(Message.objects.count(), 1)
        self.client.force_login(self.c); self.assertEqual(self.client.get(reverse('group_chat', args=[g.pk])).status_code, 404)
        self.client.force_login(self.a)  # leader can moderate
        self.client.post(reverse('group_chat', args=[g.pk]), {'action': 'delete', 'id': Message.objects.get().pk})
        self.assertFalse(Message.objects.exists())


class NotificationActionTests(TestCase):
    def test_mark_one_read_leaves_others_unread(self):
        u = User.objects.create_user('nur', password='LocalDemo123!')
        n1, n2, n3 = [Notification.objects.create(user=u, message=f'm{i}') for i in range(3)]
        self.client.force_login(u)
        self.client.post(reverse('notifications'), {'action': 'read', 'id': n2.pk}, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(list(Notification.objects.filter(read=True).values_list('pk', flat=True)), [n2.pk])
        self.client.post(reverse('notifications'), {'id': n1.pk})  # missing action: nothing changes
        self.assertEqual(Notification.objects.filter(read=True).count(), 1)
        self.client.post(reverse('notifications'), {'action': 'delete', 'id': n3.pk}, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(Notification.objects.count(), 2)


class DuplicateRequestTests(TestCase):
    def test_reverse_request_cleaned_on_accept(self):
        a = User.objects.create_user('aa', password='x1234567!A'); b = User.objects.create_user('bb', password='x1234567!A')
        StudyRequest.objects.create(sender=a, receiver=b); r2 = StudyRequest.objects.create(sender=b, receiver=a)
        self.client.force_login(a); self.client.post(reverse('requests'), {'action': 'accepted', 'id': r2.pk})
        self.assertEqual(StudyRequest.objects.count(), 1); self.assertEqual(StudyRequest.objects.get().status, 'accepted')

    def test_redundant_request_when_already_partners(self):
        a = User.objects.create_user('aa', password='x1234567!A'); b = User.objects.create_user('bb', password='x1234567!A')
        StudyRequest.objects.create(sender=a, receiver=b, status='accepted'); r2 = StudyRequest.objects.create(sender=b, receiver=a)
        self.client.force_login(a); self.client.post(reverse('requests'), {'action': 'accepted', 'id': r2.pk})
        self.assertEqual(StudyRequest.objects.count(), 1)


class AnswerFromNotificationsTests(TestCase):
    def test_accept_from_notifications_page(self):
        a = User.objects.create_user('aa', password='x1234567!A'); b = User.objects.create_user('bb', password='x1234567!A'); c = User.objects.create_user('cc', password='x1234567!A')
        r1 = StudyRequest.objects.create(sender=b, receiver=a); r2 = StudyRequest.objects.create(sender=c, receiver=a)
        self.client.force_login(a)
        page = self.client.get(reverse('notifications')); self.assertContains(page, 'value="accepted"', count=2)
        resp = self.client.post(reverse('requests'), {'action': 'accepted', 'id': r1.pk, 'next': '/notifications/'})
        self.assertRedirects(resp, '/notifications/')
        r1.refresh_from_db(); r2.refresh_from_db(); self.assertEqual((r1.status, r2.status), ('accepted', 'pending'))
        resp = self.client.post(reverse('requests'), {'action': 'declined', 'id': r2.pk, 'next': 'https://evil.example'})
        self.assertRedirects(resp, '/requests/')


class FocusTogetherTests(TestCase):
    """Shared timer for group/partner study, own timers for problem solving and quiet study."""
    def setUp(self):
        self.a, self.b, self.c = [User.objects.create_user(n, password='x1234567!A') for n in ('ayla', 'baris', 'can')]
        self.course = Course.objects.create(code='DB', name='Database')
        self.g = StudyGroup.objects.create(creator=self.a, course=self.course, name='G')
        Membership.objects.create(group=self.g, user=self.a, role='leader'); Membership.objects.create(group=self.g, user=self.b)

    def start(self, user, kind, **target):
        self.client.force_login(user)
        data = {'kind': kind, 'course': self.course.pk, 'work_minutes': 25, 'break_minutes': 5, **target}
        self.client.post(reverse('focus_start'), data)
        return Session.objects.exclude(kind='planned').latest('id')

    def act(self, user, s, action):
        self.client.force_login(user)
        return self.client.post(reverse('focus_live', args=[s.pk]), {'action': action}, HTTP_X_REQUESTED_WITH='fetch').json()

    def expire(self, model, **filters):
        model.objects.filter(**filters).update(phase_ends_at=timezone.now() - timedelta(seconds=1))

    def test_shared_timer_logs_everyone_once(self):
        s = self.start(self.a, 'together', group=self.g.pk)
        self.act(self.b, s, 'join')
        state = self.act(self.b, s, 'start')                   # B starts: the timer runs for A too
        self.assertTrue(state['timer']['running'])
        self.client.force_login(self.a); self.assertTrue(self.client.get(reverse('focus_state', args=[s.pk])).json()['timer']['running'])
        Attendance.objects.filter(session=s).update(joined_at=timezone.now() - timedelta(minutes=30))  # both were there the whole block
        self.expire(Session, pk=s.pk)
        for u in (self.a, self.b, self.a):                      # several people polling at once
            self.client.force_login(u); st = self.client.get(reverse('focus_state', args=[s.pk])).json()
        self.assertEqual(st['timer']['phase'], 'break')
        self.assertEqual(sorted(StudyLog.objects.values_list('user__username', 'minutes', 'source')), [('ayla', 25, 'together'), ('baris', 25, 'together')])
        self.assertTrue(Notification.objects.filter(user=self.b, link=f'/focus/live/{s.pk}/').exists())

    def test_own_timers_are_independent(self):
        s = self.start(self.a, 'quiet', group=self.g.pk)
        self.act(self.b, s, 'join')
        self.act(self.a, s, 'start')
        self.client.force_login(self.b)
        state_b = self.client.get(reverse('focus_state', args=[s.pk])).json()
        self.assertFalse(state_b['timer']['running'])
        Attendance.objects.filter(session=s).update(joined_at=timezone.now() - timedelta(minutes=30))
        self.expire(Attendance, session=s, user=self.a)
        self.client.get(reverse('focus_state', args=[s.pk]))
        self.assertEqual(list(StudyLog.objects.values_list('user__username', flat=True)), ['ayla'])

    def test_leaving_early_counts_studied_minutes(self):
        s = self.start(self.a, 'practice', group=self.g.pk)
        self.act(self.a, s, 'start')
        p = Attendance.objects.get(session=s, user=self.a)
        Attendance.objects.filter(pk=p.pk).update(phase_ends_at=timezone.now() + timedelta(minutes=15), joined_at=timezone.now() - timedelta(minutes=30))
        self.act(self.a, s, 'leave')
        self.assertEqual(StudyLog.objects.get().minutes, 10)

    def test_partner_session_and_access(self):
        pair = StudyRequest.objects.create(sender=self.a, receiver=self.b, status='accepted')
        Profile.objects.create(user=self.a).courses.add(self.course)
        s = self.start(self.a, 'together', partnership=pair.pk)
        self.assertEqual(s.partnership, pair)
        self.client.force_login(self.c)
        self.assertEqual(self.client.get(reverse('focus_live', args=[s.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('focus_state', args=[s.pk])).status_code, 404)
        self.assertEqual(self.act(self.b, s, 'join')['joined'], True)
        self.act(self.b, s, 'end')                               # either partner may end it
        s.refresh_from_db(); self.assertIsNotNone(s.end)

    def test_only_leader_or_starter_ends_group_session(self):
        s = self.start(self.a, 'together', group=self.g.pk)
        self.act(self.b, s, 'join')
        self.client.force_login(self.b)
        r = self.client.post(reverse('focus_live', args=[s.pk]), {'action': 'end'}, HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(r.status_code, 403)
        self.act(self.a, s, 'end'); s.refresh_from_db(); self.assertIsNotNone(s.end)

    def test_second_start_joins_existing_session(self):
        s = self.start(self.a, 'together', group=self.g.pk)
        s2 = self.start(self.b, 'quiet', group=self.g.pk)
        self.assertEqual(s.pk, s2.pk); self.assertEqual(Session.objects.exclude(kind='planned').count(), 1)
        self.assertTrue(Attendance.objects.filter(session=s, user=self.b).exists())


class LivePageTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user('alice', password='LocalDemo123!'); self.b = User.objects.create_user('bob', password='LocalDemo123!')
        self.c = User.objects.create_user('carol', password='LocalDemo123!')
        course = Course.objects.create(code='DB', name='Database')
        self.g = StudyGroup.objects.create(creator=self.a, course=course, name='G')
        Membership.objects.create(group=self.g, user=self.a, role='leader'); Membership.objects.create(group=self.g, user=self.b)
        self.ab = StudyRequest.objects.create(sender=self.a, receiver=self.b, status='accepted')

    def version(self, user, name, pk):
        self.client.force_login(user)
        return self.client.get(reverse(name, args=[pk]))

    def test_group_version_changes_when_someone_else_creates_a_poll(self):
        before = self.version(self.a, 'group_version', self.g.pk).json()['version']
        self.client.force_login(self.b)
        self.client.post(reverse('room', args=[self.g.pk]), {'action': 'poll', 'title': 'When?', 'deadline': '2030-01-01T10:00', 'options': 'Mon\nTue'})
        self.assertEqual(Poll.objects.count(), 1)
        self.assertNotEqual(before, self.version(self.a, 'group_version', self.g.pk).json()['version'])
        self.assertEqual(self.version(self.c, 'group_version', self.g.pk).status_code, 404)  # outsiders learn nothing

    def test_chat_does_not_change_the_page_version(self):
        before = self.version(self.a, 'group_version', self.g.pk).json()['version']
        Message.objects.create(group=self.g, author=self.b, body='hi')
        self.assertEqual(before, self.version(self.a, 'group_version', self.g.pk).json()['version'])

    def test_partner_version(self):
        before = self.version(self.a, 'partner_version', self.ab.pk).json()['version']
        Task.objects.create(partnership=self.ab, assignee=self.b, title='Read chapter 3')
        self.assertNotEqual(before, self.version(self.a, 'partner_version', self.ab.pk).json()['version'])
        self.assertEqual(self.version(self.c, 'partner_version', self.ab.pk).status_code, 404)


class FirstNotificationTests(TestCase):
    def test_first_notification_of_a_new_user_is_returned(self):
        u = User.objects.create_user('newbie', password='LocalDemo123!'); self.client.force_login(u)
        first = self.client.get(reverse('notifications_feed')).json()
        self.assertEqual((first['last'], first['items']), (0, []))
        n = Notification.objects.create(user=u, message='hello')
        later = self.client.get(reverse('notifications_feed') + '?after=0').json()
        self.assertEqual([i['id'] for i in later['items']], [n.pk])



class PersonNameTests(TestCase):
    def form(self, first, last):
        from .forms import RegisterForm
        return RegisterForm(data={'username': 'new_student', 'email': 'new@example.com', 'first_name': first,
                                  'last_name': last, 'password1': 'StudyTime2026!', 'password2': 'StudyTime2026!'})

    def test_letters_and_turkish_letters_are_accepted(self):
        f = self.form('Zeynep  Meliha', 'Tükek')
        self.assertTrue(f.is_valid(), f.errors)
        self.assertEqual(f.cleaned_data['first_name'], 'Zeynep Meliha')

    def test_numbers_and_special_characters_are_refused(self):
        f = self.form('Zeynep1', 'Tükek!')
        self.assertFalse(f.is_valid())
        self.assertIn('first_name', f.errors)
        self.assertIn('last_name', f.errors)


class DatabaseErrorTests(TestCase):
    """Week 2: a database rule that breaks gives a readable message, never a crash page."""

    def setUp(self):
        self.u = User.objects.create_user('leader1', password='LocalDemo123!')
        self.c = Course.objects.create(code='DBT1', name='Database Test')
        self.g = StudyGroup.objects.create(name='Group', course=self.c, creator=self.u)
        Membership.objects.create(group=self.g, user=self.u, role='leader')

    def test_unique_rule_gives_readable_message(self):
        from .db_errors import friendly
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            Membership.objects.create(group=self.g, user=self.u)
        if connection.vendor == 'postgresql':
            self.assertEqual(friendly(caught.exception), 'This student is already in the group.')
        else:
            self.assertTrue(friendly(caught.exception))

    def test_check_rule_gives_readable_message(self):
        from .db_errors import friendly
        with self.assertRaises(IntegrityError) as caught, transaction.atomic():
            StudyGroup.objects.create(name='Too small', course=self.c, creator=self.u, capacity=1)
        if connection.vendor == 'postgresql':
            self.assertEqual(friendly(caught.exception), 'Group capacity must be between 2 and 30.')

    def test_middleware_shows_message_instead_of_crash(self):
        from django.contrib.messages import get_messages
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.test import RequestFactory
        from .db_errors import DatabaseErrorMiddleware
        request = RequestFactory().post('/groups/1/')
        request.session = self.client.session
        request._messages = FallbackStorage(request)
        try:
            with transaction.atomic():
                Membership.objects.create(group=self.g, user=self.u)
        except IntegrityError as e:
            error = e
        response = DatabaseErrorMiddleware(lambda r: None).process_exception(request, error)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(list(get_messages(request))), 1)
        fetch = RequestFactory().post('/groups/1/chat/', HTTP_X_REQUESTED_WITH='fetch')
        self.assertEqual(DatabaseErrorMiddleware(lambda r: None).process_exception(fetch, error).status_code, 400)
