"""SmartStudy - gen_seed.py (Week 2)

This script WRITES the file database/02_seed.sql. It does not touch any database.
We ran it once to create the seed file; after that we only run 02_seed.sql in PostgreSQL.

What it does:
  1. keeps lists of realistic data (students, courses, groups, sessions, messages ...)
  2. picks values with Python's random module, with a fixed seed (2026),
     so it writes exactly the same file every time
  3. writes one INSERT per table, in foreign key order (lookup -> core -> junction tables)
  4. hashes the demo password with Django, so the seeded accounts can log in

Run from the project folder:   python database/gen_seed.py
"""
import os, random, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smartstudy.settings')
os.environ['USE_SQLITE'] = '1'
import django
django.setup()
from django.contrib.auth.hashers import make_password

R = random.Random(2026)
PASSWORD = 'SmartStudy2026!'
HASH = make_password(PASSWORD, salt='smartstudyweek2')


class Raw(str):
    """An SQL expression written as it is (e.g. now() - interval '2 days')."""


def lit(v):
    if v is None:
        return 'NULL'
    if isinstance(v, Raw):
        return v
    if isinstance(v, bool):
        return 'TRUE' if v else 'FALSE'
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def ago(days=0, hours=0, minutes=0):
    return Raw(f"date_trunc('hour', now()) - interval '{days} days {hours} hours {minutes} minutes'")


def ahead(days=0, hours=0, minutes=0):
    return Raw(f"date_trunc('hour', now()) + interval '{days} days {hours} hours {minutes} minutes'")


def at(offset, hour, minute=0):
    """A clock time on a day relative to today, in Istanbul time (e.g. 3 days from now at 14:00)."""
    sign = '+' if offset >= 0 else '-'
    return Raw(f"((CURRENT_DATE {sign} {abs(offset)}) + time '{hour:02d}:{minute:02d}') AT TIME ZONE 'Europe/Istanbul'")


def day(offset):  # a DATE relative to today
    return Raw(f"CURRENT_DATE {'+' if offset >= 0 else '-'} {abs(offset)}")


TABLES = []  # (table, columns, rows, comment)


def table(name, columns, rows, comment):
    TABLES.append((name, columns, rows, comment))


# ------------------------------------------------------------------ lookup tables (parents)
courses = [
    ('CENG101', 'Programming Fundamentals'), ('CENG102', 'Object Oriented Programming'),
    ('CENG201', 'Data Structures'), ('CENG203', 'Discrete Mathematics'),
    ('CENG205', 'Digital Logic Design'), ('CENG206', 'Computer Organization'),
    ('CENG211', 'Algorithms Design and Analysis'), ('CENG301', 'Database Systems and Applications'),
    ('CENG305', 'Operating Systems'), ('CENG311', 'Software Engineering'),
    ('CENG313', 'Computer Networks'), ('CENG315', 'Web Programming'),
    ('CENG321', 'Theory of Computation'), ('MATH201', 'Linear Algebra'),
    ('CENG401', 'Machine Learning'),
]
C = {code: i + 1 for i, (code, _) in enumerate(courses)}
table('study_course', ['id', 'code', 'name'], [(i + 1, c, n) for i, (c, n) in enumerate(courses)],
      'Courses (lookup table). CENG401 has no students yet (edge case).')

badges = [
    ('first', 'First Step', 'Record your first study log.'),
    ('focus', 'Focus Master', 'Complete 10 Pomodoro logs.'),
    ('team', 'Team Player', 'Attend 5 study sessions.'),
    ('goal', 'Goal Achiever', 'Complete 5 study goals.'),
    ('share', 'Knowledge Sharer', 'Share 5 resources.'),
    ('buddy', 'Study Buddy', 'Finish 5 focus blocks together with others.'),
]
B = {code: i + 1 for i, (code, *_ ) in enumerate(badges)}
table('study_badge', ['id', 'code', 'name', 'description'], [(i + 1, *b) for i, b in enumerate(badges)],
      'Badges (lookup table). The codes are the same as in study/services.py.')

# ------------------------------------------------------------------ users and profiles (core)
people = [  # username, first, last, department, year, preference
    ('zeynep.tukek', 'Zeynep Meliha', 'Tükek', 'Computer Engineering', 3, 'group'),
    ('ceyda.mavili', 'Ceyda', 'Mavili', 'Computer Engineering', 3, 'group'),
    ('ceren.yemen', 'Ceren', 'Yemen', 'Computer Engineering', 3, 'practice'),
    ('elif.kaya', 'Elif', 'Kaya', 'Computer Engineering', 3, 'quiet'),
    ('mehmet.yilmaz', 'Mehmet', 'Yılmaz', 'Computer Engineering', 2, 'group'),
    ('ayse.demir', 'Ayşe', 'Demir', 'Computer Engineering', 2, 'practice'),
    ('burak.celik', 'Burak', 'Çelik', 'Computer Engineering', 4, 'quiet'),
    ('selin.arslan', 'Selin', 'Arslan', 'Software Engineering', 3, 'group'),
    ('emre.dogan', 'Emre', 'Doğan', 'Computer Engineering', 1, 'group'),
    ('irem.sahin', 'İrem', 'Şahin', 'Computer Engineering', 3, 'quiet'),
    ('kerem.ozturk', 'Kerem', 'Öztürk', 'Electrical and Electronics Engineering', 2, 'practice'),
    ('deniz.aydin', 'Deniz', 'Aydın', 'Computer Engineering', 4, 'group'),
    ('berk.koc', 'Berk', 'Koç', 'Software Engineering', 2, 'quiet'),
    ('nisa.yildiz', 'Nisa', 'Yıldız', 'Computer Engineering', 1, 'group'),
    ('can.ozdemir', 'Can', 'Özdemir', 'Computer Engineering', 3, 'practice'),
    ('melis.kurt', 'Melis', 'Kurt', 'Industrial Engineering', 2, 'group'),
    ('ahmet.polat', 'Ahmet', 'Polat', 'Computer Engineering', 5, 'quiet'),
    ('zehra.aksoy', 'Zehra', 'Aksoy', 'Computer Engineering', 2, 'group'),
    ('onur.cetin', 'Onur', 'Çetin', 'Computer Engineering', 3, 'practice'),
    ('gizem.erdogan', 'Gizem', 'Erdoğan', 'Software Engineering', 4, 'group'),
]
U = {p[0]: i + 1 for i, p in enumerate(people)}
ADMIN = len(people) + 1
INACTIVE = U['ahmet.polat']        # edge case: closed account (is_active = FALSE)
HIDDEN = U['burak.celik']          # edge case: not discoverable in partner search
OFF_BOARD = U['irem.sahin']        # edge case: hidden from the leaderboard
NEW_USER = U['nisa.yildiz']        # edge case: new student, no courses or data yet
users = []
for i, (un, fn, ln, *_ ) in enumerate(people):
    joined = ago(R.randint(20, 120))
    last = None if i + 1 in (NEW_USER, INACTIVE) else ago(R.randint(0, 6), R.randint(0, 23))
    users.append((i + 1, HASH, last, False, un, fn, ln, f'{un}@student.example.edu', False, i + 1 != INACTIVE, joined))
users.append((ADMIN, HASH, ago(1), True, 'smartstudy.admin', 'Site', 'Admin', 'admin@smartstudy.example.edu', True, True, ago(150)))
table('auth_user', ['id', 'password', 'last_login', 'is_superuser', 'username', 'first_name', 'last_name', 'email',
                    'is_staff', 'is_active', 'date_joined'], users,
      f'21 accounts: 20 students and 1 admin. Every password is {PASSWORD} (stored as a Django PBKDF2 hash).')

profiles = []
for i, (un, fn, ln, dep, year, pref) in enumerate(people):
    uid = i + 1
    profiles.append((uid, uid, dep, year, pref, uid not in (HIDDEN, INACTIVE), uid != OFF_BOARD,
                     'tr' if uid in (4, 6, 10, 12, 16, 20) else 'en'))
table('study_profile', ['id', 'user_id', 'department', 'year', 'preference', 'discoverable', 'on_leaderboard', 'language'],
      profiles, 'One profile per student (profile id = user id). The admin has no profile.')

# ------------------------------------------------------------------ junction tables: enrollment, availability
third = ['CENG301', 'CENG305', 'CENG311', 'CENG313', 'CENG315', 'CENG211']
second = ['CENG201', 'CENG203', 'CENG205', 'CENG206', 'MATH201', 'CENG102']
first = ['CENG101', 'CENG102', 'CENG203', 'MATH201']
fourth = ['CENG321', 'CENG311', 'CENG313', 'CENG305']
enroll = {}
for i, (un, *_ , year, pref) in enumerate(people):
    uid = i + 1
    if uid == NEW_USER:
        continue
    pool = {1: first, 2: second, 3: third, 4: fourth, 5: fourth}[year]
    n = 2 if uid == INACTIVE else 3
    picked = (['CENG301', 'CENG315', 'CENG211'] if uid <= 3 else R.sample(pool, n))
    enroll[uid] = picked
rows, eid = [], 0
for uid, codes in enroll.items():
    for code in codes:
        eid += 1
        rows.append((eid, uid, C[code]))
table('study_enrollment', ['id', 'profile_id', 'course_id'], rows, 'M:N student <-> course (which courses a student takes).')

rows, aid = [], 0
for uid in range(1, len(people) + 1):
    if uid in (NEW_USER, INACTIVE):
        continue
    slots = set()
    while len(slots) < 3:
        slots.add((R.randint(0, 4), R.choice([9, 10, 13, 14, 15, 16, 19, 20])))
    if uid <= 3:
        slots |= {(1, 14), (3, 15)}            # the three of us share free hours
    if uid == U['elif.kaya']:
        slots |= {(5, 8), (6, 21)}             # edge case: first and last allowed hours, weekend
    for d, h in sorted(slots):
        aid += 1
        rows.append((aid, uid, d, h))
table('study_availability', ['id', 'user_id', 'day', 'hour'], rows,
      'Free hours (day 0 = Monday ... 6 = Sunday, hour 8-21). Used for partner matching.')

# ------------------------------------------------------------------ partnerships (study requests)
req = [  # sender, receiver, status
    ('zeynep.tukek', 'ceyda.mavili', 'accepted'), ('ceren.yemen', 'zeynep.tukek', 'accepted'),
    ('elif.kaya', 'irem.sahin', 'accepted'), ('mehmet.yilmaz', 'ayse.demir', 'accepted'),
    ('selin.arslan', 'deniz.aydin', 'accepted'), ('kerem.ozturk', 'berk.koc', 'accepted'),
    ('can.ozdemir', 'onur.cetin', 'accepted'), ('zehra.aksoy', 'melis.kurt', 'accepted'),
    ('gizem.erdogan', 'burak.celik', 'accepted'),
    ('emre.dogan', 'zeynep.tukek', 'pending'), ('nisa.yildiz', 'ceyda.mavili', 'pending'),
    ('berk.koc', 'can.ozdemir', 'pending'), ('ayse.demir', 'zehra.aksoy', 'pending'),
    ('onur.cetin', 'elif.kaya', 'pending'),
    ('deniz.aydin', 'mehmet.yilmaz', 'declined'), ('melis.kurt', 'selin.arslan', 'declined'),
    ('irem.sahin', 'kerem.ozturk', 'declined'), ('ceyda.mavili', 'gizem.erdogan', 'declined'),
]
rows = [(i + 1, U[s], U[r], st, ago(R.randint(3, 40))) for i, (s, r, st) in enumerate(req)]
table('study_studyrequest', ['id', 'sender_id', 'receiver_id', 'status', 'created_at'], rows,
      'Partner requests: 9 accepted (= partnerships), 5 pending, 4 declined.')
PARTNERS = {i + 1: (U[s], U[r]) for i, (s, r, st) in enumerate(req) if st == 'accepted'}

# ------------------------------------------------------------------ study groups and memberships (M:N)
groups = [  # name, course, creator, capacity, topic, description, extra members
    ('Database Revision', 'CENG301', 'zeynep.tukek', 8, 'SQL joins and normalization', 'We solve SQL questions and check each other\'s ER diagrams before the midterm.', ['ceyda.mavili', 'ceren.yemen', 'elif.kaya', 'selin.arslan', 'can.ozdemir']),
    ('Django Builders', 'CENG315', 'ceyda.mavili', 6, 'Django models and views', 'Weekly lab help for the web programming course.', ['zeynep.tukek', 'ceren.yemen', 'onur.cetin', 'gizem.erdogan']),
    ('Algorithm Practice', 'CENG211', 'ceren.yemen', 10, 'Dynamic programming', 'One problem a day, then we discuss the solutions.', ['zeynep.tukek', 'irem.sahin', 'can.ozdemir', 'elif.kaya']),
    ('OS Night Owls', 'CENG305', 'elif.kaya', 5, 'Process scheduling', 'Late evening study for Operating Systems.', ['irem.sahin', 'selin.arslan', 'onur.cetin']),
    ('Networks Lab Team', 'CENG313', 'selin.arslan', 4, 'TCP/IP and subnetting', 'Practice subnetting questions and Wireshark labs.', ['deniz.aydin', 'elif.kaya', 'can.ozdemir']),
    ('Data Structures Help', 'CENG201', 'mehmet.yilmaz', 12, 'Trees and heaps', 'Second-year students explain topics to each other.', ['ayse.demir', 'zehra.aksoy', 'kerem.ozturk']),
    ('Discrete Math Circle', 'CENG203', 'ayse.demir', 8, 'Proofs and induction', 'We write proofs together every Wednesday.', ['mehmet.yilmaz', 'emre.dogan', 'zehra.aksoy']),
    ('Logic Design Lab', 'CENG205', 'kerem.ozturk', 6, 'Karnaugh maps', 'Preparing for the logic design lab exam.', ['berk.koc', 'melis.kurt']),
    ('Linear Algebra Study', 'MATH201', 'zehra.aksoy', 15, 'Eigenvalues', 'Homework questions and exam practice.', ['melis.kurt', 'ayse.demir', 'berk.koc', 'mehmet.yilmaz']),
    ('Software Eng Project', 'CENG311', 'deniz.aydin', 5, 'UML and sprints', 'Our term project team for Software Engineering.', ['gizem.erdogan', 'burak.celik', 'selin.arslan', 'onur.cetin']),
    ('Theory Club', 'CENG321', 'gizem.erdogan', 3, 'Turing machines', 'Small group for automata questions.', ['burak.celik', 'deniz.aydin']),
    ('Computer Organization', 'CENG206', 'berk.koc', 8, 'MIPS assembly', 'MIPS practice before the quiz.', ['kerem.ozturk']),
    ('Freshman Coding', 'CENG101', 'emre.dogan', 20, 'C basics', 'First-year students practice loops and functions.', []),
    ('OOP Java Group', 'CENG102', 'melis.kurt', 6, 'Inheritance', 'Java exercises for OOP.', ['berk.koc', 'emre.dogan']),
    ('Web Final Prep', 'CENG315', 'onur.cetin', 30, 'Lab sheets 11-14', 'Revision for the web programming final.', ['can.ozdemir', 'ceyda.mavili', 'gizem.erdogan']),
]
G, MEMBERS = {}, {}
grows, mrows, mid = [], [], 0
for i, (name, course, creator, cap, topic, desc, extra) in enumerate(groups):
    gid = i + 1
    G[name] = gid
    grows.append((gid, C[course], U[creator], name, desc, cap, topic))
    members = [U[creator]] + [U[m] for m in extra]
    assert len(members) <= cap, name
    MEMBERS[gid] = members
    for k, uid in enumerate(members):
        mid += 1
        mrows.append((mid, gid, uid, 'leader' if k == 0 else 'member', ago(R.randint(10, 60) - k)))
table('study_studygroup', ['id', 'course_id', 'creator_id', 'name', 'description', 'capacity', 'topic'], grows,
      '15 study groups. Edge cases: Theory Club is full (3/3), Freshman Coding has only its leader, capacity 30 = maximum.')
table('study_membership', ['id', 'group_id', 'user_id', 'role', 'joined_at'], mrows,
      'M:N student <-> group. The creator of each group is its leader.')

# ------------------------------------------------------------------ sessions (planned, partner meetings, focus)
srows, sid = [], 0
PLANNED, FOCUS, PARTNER_MEET = [], [], []
places = ['Library, room B12', 'Engineering building, lab 3', 'Online (Google Meet)', 'Cafeteria, 2nd floor', 'Library, group room 4']
for gid in range(1, 13):
    name = groups[gid - 1][0]
    for when, title in [('past', 'Weekly study meeting'), ('future', 'Exam revision')]:
        sid += 1
        h = R.choice([10, 13, 14, 15, 16, 18])
        if when == 'past':
            d = R.randint(2, 20)
            start, end = at(-d, h), at(-d, h + 2)
        else:
            d = R.randint(1, 14)
            start, end = at(d, h), at(d, h + 2)
        srows.append((sid, gid, None, 'planned', f'{title} - {groups[gid - 1][4]}', start, end, R.choice(places), None, 25, 5, MEMBERS[gid][0], 'work', False, None, 0))
        PLANNED.append((sid, gid, when))
for pid, (a, b) in list(PARTNERS.items())[:6]:
    sid += 1
    d, h = R.randint(1, 9), R.choice([11, 14, 17])
    srows.append((sid, None, pid, 'planned', 'Partner study meeting', at(d, h), at(d, h + 1, 30), R.choice(places), None, 25, 5, a, 'work', False, None, 0))
    PARTNER_MEET.append(sid)
focus_plan = [  # (owner kind, id, kind, course, work, break, days ago)
    ('group', 1, 'together', 'CENG301', 25, 5, 1), ('group', 1, 'together', 'CENG301', 50, 10, 4),
    ('group', 2, 'practice', 'CENG315', 25, 5, 2), ('group', 3, 'quiet', 'CENG211', 45, 15, 3),
    ('group', 4, 'together', 'CENG305', 25, 5, 5), ('partner', 1, 'together', 'CENG301', 25, 5, 0),
    ('partner', 2, 'quiet', 'CENG211', 90, 30, 6), ('partner', 4, 'practice', 'CENG201', 1, 1, 8),
]
for owner, oid, kind, course, w, br, d in focus_plan:
    sid += 1
    creator = MEMBERS[oid][0] if owner == 'group' else PARTNERS[oid][0]
    srows.append((sid, oid if owner == 'group' else None, oid if owner == 'partner' else None, kind, '',
                  at(-d, 15), at(-d, 17), '', C[course], w, br, creator, 'work', False, None, w * 60))
    FOCUS.append((sid, owner, oid, course, w))
table('study_session', ['id', 'group_id', 'partnership_id', 'kind', 'title', 'start', '"end"', 'place', 'course_id',
                        'work_minutes', 'break_minutes', 'created_by_id', 'phase', 'running', 'phase_ends_at', 'remaining_seconds'], srows,
      'Planned group sessions (past and future), partner meetings, and finished focus sessions. Timer edge cases: 1/1 and 90/30 minutes.')

# ------------------------------------------------------------------ attendance (M:N session <-> student)
arows, atid = [], 0
for sid_, gid, when in PLANNED:
    if when != 'past':
        continue
    for uid in MEMBERS[gid]:
        atid += 1
        arows.append((atid, sid_, uid, R.random() > 0.2, None, None, 0, 'work', False, None, 0))
for sid_, owner, oid, course, w in FOCUS:
    people_ = MEMBERS[oid][:4] if owner == 'group' else list(PARTNERS[oid])
    for uid in people_:
        atid += 1
        arows.append((atid, sid_, uid, True, ago(0, 0), ago(0, 0), w * R.randint(1, 3), 'work', False, None, 0))
# joined/left times must stay in order: use the session's own times
fixed = []
focus_days = {s[0]: f[6] for s, f in zip(FOCUS, focus_plan)}
for r in arows:
    if r[1] in focus_days:
        d = focus_days[r[1]]
        r = r[:4] + (at(-d, 15), at(-d, 17)) + r[6:]
    fixed.append(r)
table('study_attendance', ['id', 'session_id', 'user_id', 'present', 'joined_at', 'left_at', 'minutes_logged',
                           'phase', 'running', 'phase_ends_at', 'remaining_seconds'], fixed,
      'M:N session <-> student. present = FALSE means the student did not come (edge case).')
ATT = [(r[1], r[2]) for r in fixed if r[3]]

# ------------------------------------------------------------------ polls, options, votes
poll_data = [
    (1, 'Which topic should we study on Thursday?', ['JOIN queries', 'Normalization', 'Indexes', 'Transactions'], 5),
    (1, 'Midterm study day', ['Saturday', 'Sunday'], -3),
    (2, 'Next lab to practice', ['Lab 11 forms', 'Lab 12 auth', 'Lab 13 REST', 'Lab 14 deploy'], 4),
    (3, 'Problem set for this week', ['Knapsack', 'Longest common subsequence', 'Edit distance'], 2),
    (4, 'Meeting time', ['21:00', '22:00'], 6),
    (5, 'Wireshark lab partner groups', ['Groups of 2', 'Groups of 3'], -1),
    (6, 'Which data structure first?', ['AVL trees', 'Heaps', 'Hash tables'], 3),
    (7, 'Proof style to practice', ['Induction', 'Contradiction', 'Pigeonhole'], 7),
    (9, 'Online or library?', ['Online', 'Library'], 2),
    (10, 'Sprint length', ['1 week', '2 weeks'], 5),
    (10, 'Diagram tool', ['draw.io', 'Lucidchart', 'StarUML'], -6),
    (11, 'Next chapter', ['Pushdown automata', 'Turing machines'], 1),
    (14, 'Java IDE', ['IntelliJ IDEA', 'Eclipse', 'VS Code'], 4),
    (15, 'Final revision plan', ['One long day', 'Three short days'], 8),
    (2, 'Template engine questions', ['Inheritance', 'Filters', 'Static files'], -10),
]
prows, orows, vrows, oid_, vid = [], [], [], 0, 0
for i, (gid, title, opts, days) in enumerate(poll_data):
    poid = i + 1
    deadline = ahead(days, 2) if days > 0 else ago(-days, 2)
    prows.append((poid, gid, MEMBERS[gid][-1 if i % 2 else 0], title, deadline))
    ids = []
    for t in opts:
        oid_ += 1
        orows.append((oid_, poid, t))
        ids.append(oid_)
    if days > 0:  # the vote trigger only allows votes in open polls, from group members
        voters = MEMBERS[gid][:R.randint(2, len(MEMBERS[gid]))] if len(MEMBERS[gid]) > 1 else MEMBERS[gid]
        for uid in voters:
            vid += 1
            vrows.append((vid, poid, R.choice(ids), uid))
table('study_poll', ['id', 'group_id', 'creator_id', 'title', 'deadline'], prows,
      '15 polls. Polls with a past deadline are closed (edge case) and have no votes.')
table('study_polloption', ['id', 'poll_id', 'text'], orows, 'Choices of each poll.')
table('study_vote', ['id', 'poll_id', 'option_id', 'user_id'], vrows,
      'M:N student <-> poll option. One vote per student per poll; the trigger ss_vote_guard checks membership and deadline.')

# ------------------------------------------------------------------ exams, goals
exam_titles = ['Midterm exam', 'Final exam', 'Quiz 2', 'Lab exam']
erows, eid = [], 0
for uid, codes in list(enroll.items())[:18]:
    code = codes[0]
    eid += 1
    offset = R.choice([-12, -5, 3, 7, 10, 14, 21, 30])
    erows.append((eid, uid, C[code], exam_titles[eid % 4], day(offset)))
erows.append((eid + 1, U['zeynep.tukek'], C['CENG301'], 'Database project presentation', day(0)))  # edge case: today
table('study_exam', ['id', 'user_id', 'course_id', 'title', 'date'], erows, 'Exams: past, today (edge case) and future dates.')

grows_, gid_ = [], 0
GOALS = {}
for uid, codes in list(enroll.items())[:18]:
    code = codes[0]
    gid_ += 1
    target = R.choice([60, 120, 180, 300, 600])
    offset = R.choice([-4, 5, 7, 14, 21])
    grows_.append((gid_, uid, C[code], f'Study {target} minutes of {dict(courses)[code]}', target, day(offset)))
    GOALS[(uid, C[code])] = (gid_, target)
table('study_goal', ['id', 'user_id', 'course_id', 'title', 'target_minutes', 'deadline'], grows_,
      'Study goals. Some deadlines are in the past (edge case); some will be 100% done by the logs below.')

# ------------------------------------------------------------------ tasks (group tasks and partner to-dos)
task_titles = ['Prepare ER diagram questions', 'Summarize lecture notes', 'Solve past exam questions', 'Write the lab report',
               'Find practice problems', 'Prepare slides for the group', 'Check the homework solutions', 'Share the formula sheet']
trows, tid = [], 0
for gid in range(1, 16):
    for k in range(2 if len(MEMBERS[gid]) > 2 else 1):
        tid += 1
        status = ['todo', 'doing', 'done'][(gid + k) % 3]
        due = R.choice([-3, 2, 5, 9, 12]) if status != 'done' else R.choice([-8, -2])
        trows.append((tid, gid, None, R.choice(MEMBERS[gid]), task_titles[(gid + k) % len(task_titles)], day(due), status))
partner_todos = ['Revise normalization notes', 'Solve 5 SQL questions', 'Read chapter 7', 'Practice recursion', 'Review last quiz']
for pid, (a, b) in PARTNERS.items():
    tid += 1
    trows.append((tid, None, pid, R.choice([a, b]), partner_todos[pid % len(partner_todos)], None, ['todo', 'done'][pid % 2]))
table('study_task', ['id', 'group_id', 'partnership_id', 'assignee_id', 'title', 'due', 'status'], trows,
      'Group tasks (with due dates, some overdue) and partner to-dos (no due date).')

# ------------------------------------------------------------------ resources
links = [
    (1, 'PostgreSQL JOIN tutorial', 'https://www.postgresql.org/docs/current/tutorial-join.html'),
    (1, 'Normalization summary (1NF-3NF-BCNF)', 'https://www.postgresql.org/docs/current/ddl-constraints.html'),
    (1, 'Constraints in PostgreSQL', 'https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-CHECK-CONSTRAINTS'),
    (2, 'Django models documentation', 'https://docs.djangoproject.com/en/5.2/topics/db/models/'),
    (2, 'Django forms documentation', 'https://docs.djangoproject.com/en/5.2/topics/forms/'),
    (2, 'Django QuerySet API', 'https://docs.djangoproject.com/en/5.2/ref/models/querysets/'),
    (3, 'Dynamic programming notes', 'https://en.wikipedia.org/wiki/Dynamic_programming'),
    (3, 'Big O cheat sheet', 'https://www.bigocheatsheet.com/'),
    (4, 'CPU scheduling notes', 'https://en.wikipedia.org/wiki/Scheduling_(computing)'),
    (5, 'Subnetting practice', 'https://www.subnettingpractice.com/'),
    (6, 'Heap data structure', 'https://en.wikipedia.org/wiki/Heap_(data_structure)'),
    (7, 'Mathematical induction examples', 'https://en.wikipedia.org/wiki/Mathematical_induction'),
    (9, 'Eigenvalues video lecture', 'https://ocw.mit.edu/courses/18-06-linear-algebra-spring-2010/'),
    (10, 'Scrum guide', 'https://scrumguides.org/scrum-guide.html'),
    (11, 'Turing machine simulator', 'https://turingmachinesimulator.com/'),
    (12, 'MIPS green sheet', 'https://inst.eecs.berkeley.edu/~cs61c/resources/MIPS_Green_Sheet.pdf'),
    (14, 'Java inheritance tutorial', 'https://docs.oracle.com/javase/tutorial/java/IandI/subclasses.html'),
    (15, 'Django deployment checklist', 'https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/'),
]
rrows = [(i + 1, gid, R.choice(MEMBERS[gid]), t, u, '', ago(R.randint(1, 25))) for i, (gid, t, u) in enumerate(links)]
table('study_resource', ['id', 'group_id', 'author_id', 'title', 'url', 'file', 'created_at'], rrows,
      'Shared links in groups (link or PDF, not both: CHECK resource_link_or_pdf).')

# ------------------------------------------------------------------ study logs
lrows, lid = [], 0
active = [uid for uid in enroll if uid != INACTIVE]
for k in range(50):
    uid = active[k % len(active)]
    cid = C[R.choice(enroll[uid])]
    minutes = [1, 180][k % 2] if k < 2 else R.choice([15, 25, 25, 30, 45, 50, 60, 90, 120])
    source = R.choice(['timer', 'timer', 'manual', 'together'])
    goal = GOALS.get((uid, cid), (None,))[0] if R.random() < 0.7 else None
    lid += 1
    lrows.append((lid, uid, cid, goal, minutes, source, ago(R.randint(0, 29), R.randint(0, 23))))
table('study_studylog', ['id', 'user_id', 'course_id', 'goal_id', 'minutes', 'source', 'created_at'], lrows,
      '50 study logs from the last 30 days. Edge cases: 1 minute and 180 minutes (the CHECK limits). goal_id is only used for the same student and course (trigger ss_log_guard).')

# ------------------------------------------------------------------ user badges
ubrows, ubid = [], 0
for uid in sorted(set(r[1] for r in lrows)):
    earned = ['first'] + R.sample(['focus', 'team', 'goal', 'share', 'buddy'], R.randint(0, 2))
    for code in earned:
        ubid += 1
        ubrows.append((ubid, uid, B[code], ago(R.randint(0, 20))))
table('study_userbadge', ['id', 'user_id', 'badge_id', 'earned_at'], ubrows, 'M:N student <-> badge.')

# ------------------------------------------------------------------ notifications
nrows, nid = [], 0
uname = {i + 1: p[0] for i, p in enumerate(people)}
gname = {i + 1: g[0] for i, g in enumerate(groups)}
for gid in range(1, 16):
    for uid in MEMBERS[gid][1:3]:
        nid += 1
        nrows.append((nid, MEMBERS[gid][0], f'{uname[uid]} joined {gname[gid]}.', f'/groups/{gid}/', nid % 3 != 0, ago(R.randint(5, 40))))
for i, (s, r, st) in enumerate(req):
    if st == 'pending':
        nid += 1
        nrows.append((nid, U[r], f'{s} sent you a study request.', '/requests/', False, ago(R.randint(1, 5))))
for r in ubrows[:10]:
    nid += 1
    nrows.append((nid, r[1], f'Badge earned: {badges[r[2] - 1][1]}', '/statistics/', True, ago(R.randint(0, 20))))
table('study_notification', ['id', 'user_id', 'message', 'link', 'read', 'created_at'], nrows,
      'Notifications, read and unread.')

# ------------------------------------------------------------------ feedback (ratings of past sessions)
frows, fid = [], 0
comments = ['Very useful, we solved many questions.', 'Good session but it started late.', 'Clear explanations.',
            'Too short, we need more time.', 'The room was noisy.', '', 'Great teamwork!', 'We should prepare questions before.']
for sid_, uid in ATT:
    if fid >= 34:
        break
    fid += 1
    frows.append((fid, sid_, uid, [1, 5][fid % 2] if fid < 3 else R.choice([3, 4, 4, 5, 5]), R.choice(comments)))
table('study_feedback', ['id', 'session_id', 'user_id', 'rating', 'comment'], frows,
      'Ratings (1-5) of past sessions by students who were there. Edge cases: rating 1 and 5.')

# ------------------------------------------------------------------ chat messages
group_lines = ['Hi everyone, did you finish the homework?', 'I uploaded the link for the lecture notes.',
               'Can we meet 30 minutes earlier tomorrow?', 'Question 4 was really hard, who solved it?',
               'I think the answer is BCNF, not 3NF.', 'See you in the library!', 'Thanks for the explanation.',
               'Who wants to start the Pomodoro session?', 'I will be 10 minutes late.', 'Good luck on the exam!']
partner_lines = ['Shall we study at 14:00?', 'I added a to-do for us.', 'Done with chapter 7.', 'Let\'s start the timer.',
                 'Can you check my SQL query?', 'Great work today!']
msgs, msid = [], 0
for gid in range(1, 11):
    for k in range(4):
        msid += 1
        msgs.append((msid, gid, None, MEMBERS[gid][k % len(MEMBERS[gid])], group_lines[(gid + k) % len(group_lines)], ago(R.randint(0, 14), R.randint(0, 23), k)))
for pid, (a, b) in PARTNERS.items():
    for k in range(2):
        msid += 1
        msgs.append((msid, None, pid, [a, b][k], partner_lines[(pid + k) % len(partner_lines)], ago(R.randint(0, 10), 0, k)))
table('study_message', ['id', 'group_id', 'partnership_id', 'author_id', 'body', 'created_at'], msgs,
      'Chat messages: group chats (only members, trigger ss_message_guard) and partner chats (only the two partners).')

# ------------------------------------------------------------------ write the file
DELETE_ORDER = ['study_message', 'study_feedback', 'study_notification', 'study_userbadge', 'study_studylog', 'study_resource',
                'study_task', 'study_goal', 'study_exam', 'study_vote', 'study_polloption', 'study_poll', 'study_attendance',
                'study_session', 'study_membership', 'study_studygroup', 'study_studyrequest', 'study_availability',
                'study_enrollment', 'study_profile', 'study_badge', 'study_course', 'auth_user']
out = []
out.append(f"""-- SmartStudy - 02_seed.sql (PostgreSQL)
-- Week 2 - Sprint 1. Realistic test data for all 23 tables (made-up students; no real accounts).
-- Run it right after 01_schema_updated.sql. It can be run again any time: it first empties the tables.
-- Order: lookup tables (course, badge) -> core tables (user, profile, group, session, ...) -> junction tables.
-- Every account password: {PASSWORD}   (for example: zeynep.tukek / {PASSWORD}, admin: smartstudy.admin)
-- Dates are written relative to now(), so past, today and future records stay correct on any day.
-- WARNING: it empties auth_user too. Use a test database (smartstudy_week2), never the live site database.
-- psql -U postgres -d smartstudy_week2 -v ON_ERROR_STOP=1 -f 02_seed.sql

SET client_min_messages = warning;
BEGIN;

-- 1. Empty all tables and restart the id counters (so the seed can be run again).
TRUNCATE {', '.join(DELETE_ORDER)} RESTART IDENTITY CASCADE;
""")
n = 1
summary = []
for name, cols, rows, comment in TABLES:
    n += 1
    out.append(f'\n-- {n}. {name}: {len(rows)} rows. {comment}')
    out.append(f'INSERT INTO {name} ({", ".join(cols)}) VALUES')
    out.append(',\n'.join('  (' + ', '.join(lit(v) for v in r) + ')' for r in rows) + ';')
    summary.append((name, len(rows)))
out.append(f'\n-- {n + 1}. Move every id counter after the last inserted id, so new rows from the website get new ids.')
names = ', '.join(f"'{name}'" for name, *_ in TABLES)
out.append(f"""DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY[{names}] LOOP
    EXECUTE format('SELECT setval(pg_get_serial_sequence(%L, ''id''), (SELECT MAX(id) FROM %I))', t, t);
  END LOOP;
END $$;""")
out.append('\nCOMMIT;\n')
out.append('-- Check: row count of every table')
out.append('SELECT * FROM (\n' + '\n  UNION ALL '.join(f"SELECT '{name}' AS table_name, COUNT(*) AS row_count FROM {name}" for name, *_ in TABLES) + '\n) counts ORDER BY table_name;\n')
(BASE / 'database' / '02_seed.sql').write_text('\n'.join(out), encoding='utf-8')
for s in summary:
    print(*s)
