from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from study.models import *
from study.services import BADGES, award

class Command(BaseCommand):
    help='Create fictional local demo data; never use these credentials in production.'
    @transaction.atomic
    def handle(self,*args,**kwargs):
        users={}
        for username in ['alex_demo','mina_demo','robin_demo','demo_admin']:
            u,new=User.objects.get_or_create(username=username,defaults={'email':username+'@example.test','is_staff':username=='demo_admin','is_superuser':username=='demo_admin'})
            if new: u.set_password('DemoStudy2026!'); u.save()
            elif u.email!=username+'@example.test': raise CommandError(f'Existing account {username} is not a demo account.')
            users[username]=u
        alex,mina,robin,admin=[users[n] for n in ['alex_demo','mina_demo','robin_demo','demo_admin']]
        courses=[]
        for code,name in [('CNG201','Data Structures'),('DB301','Database Design'),('WEB361','Web Programming'),('CNG212','Programming Languages')]:
            c,_=Course.objects.get_or_create(code=code,defaults={'name':name}); courses.append(c)
        ds,db,web,pl=courses
        for u in [alex,mina,robin]:
            p,_=Profile.objects.get_or_create(user=u,defaults={'department':'Computer Engineering','year':2,'preference':'group' if u!=robin else 'practice','discoverable':True})
            for c in ([db,web] if u!=robin else [ds,db]): Enrollment.objects.get_or_create(profile=p,course=c)
            for d,h in ([(0,14),(1,16),(3,15)] if u!=robin else [(0,14),(2,10)]): Availability.objects.get_or_create(user=u,day=d,hour=h)
        g,_=StudyGroup.objects.get_or_create(name='Database Revision',creator=alex,defaults={'course':db,'description':'Practice SQL, joins and normalization together.','capacity':8})
        Membership.objects.get_or_create(group=g,user=alex,defaults={'role':'leader'}); Membership.objects.get_or_create(group=g,user=mina)
        if not g.topic: g.topic='SQL joins and normalization'; g.save(update_fields=['topic'])
        now=timezone.now(); today=timezone.localdate()
        Session.objects.get_or_create(group=g,kind='planned',title='SQL revision',defaults={'start':now+timedelta(days=1),'end':now+timedelta(days=1,hours=1)})
        past,_=Session.objects.get_or_create(group=g,kind='planned',title='Introduction to SQL',defaults={'start':now-timedelta(days=2,hours=1),'end':now-timedelta(days=2)})
        Attendance.objects.get_or_create(session=past,user=alex,defaults={'present':True}); Attendance.objects.get_or_create(session=past,user=mina,defaults={'present':True})
        p,new=Poll.objects.get_or_create(group=g,title='What should we study next?',defaults={'deadline':now+timedelta(days=7)})
        if new:
            opts=[PollOption.objects.create(poll=p,text=t) for t in ['JOIN queries','Normalization','Indexes']]; Vote.objects.create(poll=p,option=opts[0],user=alex)
        goal,_=Goal.objects.get_or_create(user=alex,course=db,title='Practice SQL for 60 minutes',defaults={'target_minutes':60,'deadline':today+timedelta(days=7)})
        StudyLog.objects.get_or_create(user=alex,course=db,goal=goal,minutes=30,source='manual')
        Exam.objects.get_or_create(user=alex,course=db,title='Database midterm',defaults={'date':today+timedelta(days=10)})
        Task.objects.get_or_create(group=g,assignee=mina,title='Review JOIN examples',defaults={'due':today+timedelta(days=3)})
        Resource.objects.get_or_create(group=g,author=alex,title='PostgreSQL documentation',defaults={'url':'https://www.postgresql.org/docs/'})
        # Partner request, second group and a few days of study logs (for the leaderboard)
        StudyRequest.objects.get_or_create(sender=alex,receiver=mina,defaults={'status':'accepted'})
        pair=StudyRequest.objects.get(sender=alex,receiver=mina)
        if not pair.messages.exists():
            Message.objects.create(partnership=pair,author=alex,body='Hi Mina! Shall we prepare for the database midterm together?')
            Message.objects.create(partnership=pair,author=mina,body='Sure! Monday 14:00 works for me, we are both free then.')
            Session.objects.create(partnership=pair,kind='planned',created_by=mina,title='JOIN practice',start=now+timedelta(days=3),end=now+timedelta(days=3,hours=1),place='Library, 2nd floor')
            Task.objects.create(partnership=pair,assignee=alex,title='Solve 10 JOIN questions')
            Task.objects.create(partnership=pair,assignee=mina,title='Summarise normalization rules',status='done')
        if not g.messages.exists():
            Message.objects.create(group=g,author=alex,body='Welcome! Our next session is about SQL joins. Bring your questions.')
            Message.objects.create(group=g,author=mina,body='Thanks! I will prepare the JOIN examples task before then.')
        if p.creator_id is None: p.creator=alex; p.save(update_fields=['creator'])
        g2,_=StudyGroup.objects.get_or_create(name='Data Structures Lab',creator=robin,defaults={'course':ds,'description':'Trees, heaps and graph practice.','capacity':6})
        Membership.objects.get_or_create(group=g2,user=robin,defaults={'role':'leader'})
        if not StudyLog.objects.filter(user__in=[mina,robin]).exists():
            for days_ago,u,c,m in [(0,mina,db,50),(1,mina,web,40),(2,robin,ds,90),(3,alex,web,25),(4,mina,db,30),(1,robin,ds,45),(5,alex,db,35)]:
                log=StudyLog.objects.create(user=u,course=c,minutes=m,source='timer')
                StudyLog.objects.filter(pk=log.pk).update(created_at=now-timedelta(days=days_ago,hours=2))
        for code,name,description in BADGES: Badge.objects.get_or_create(code=code,defaults={'name':name,'description':description})
        for u in [alex,mina,robin]: award(u)
        self.stdout.write(self.style.SUCCESS('Local demo ready. New demo accounts use DemoStudy2026! Existing passwords are unchanged.'))
