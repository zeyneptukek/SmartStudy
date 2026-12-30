# SmartStudy — Database Design (Django + PostgreSQL)

The application uses **23 tables**: Django's `auth_user` (accounts and password hashes) and **22 project tables** defined in `study/models.py`. Django also creates its own framework tables (`auth_group`, `auth_permission`, `django_session`, `django_migrations`, `django_admin_log`, ...); they are not part of the project design. Project models map to `study_<lowercase model name>`. Primary keys are auto-generated big integers.

| # | Table | Main foreign keys / business purpose |
|---|---|---|
| 1 | auth_user | Django account and password hash |
| 2 | study_profile | user (unique, 1:1); department, year, preference, discoverable, on_leaderboard, language |
| 3 | study_course | unique code; name |
| 4 | study_enrollment | profile, course; unique pair (M:N student–course) |
| 5 | study_availability | user; day, hour; unique slot; check valid day/hour |
| 6 | study_studyrequest | sender, receiver; unique directed pair; check no self request. An **accepted** request is a partnership of exactly two students |
| 7 | study_studygroup | course, creator; name, description, capacity, topic |
| 8 | study_membership | group, user; unique pair (M:N student–group); role, joined_at |
| 9 | study_session | group **or** partnership (check: exactly one); kind, title, start, end, place, course, created_by, timer columns |
| 10 | study_attendance | session, user; unique pair; present, joined_at, left_at, minutes_logged, timer columns |
| 11 | study_feedback | session, user; unique pair; rating 1–5 (check), comment |
| 12 | study_poll | group, creator (SET NULL); title, deadline |
| 13 | study_polloption | poll; text |
| 14 | study_vote | poll, option, user; unique poll/user; trigger: member, valid option, open poll |
| 15 | study_goal | user, course; title, target minutes (check > 0), deadline |
| 16 | study_studylog | user, course, optional goal; minutes (check 1–180), source, created_at; trigger: goal of same user/course |
| 17 | study_task | group **or** partnership (check: exactly one), assignee; title, due (group tasks), status (check) |
| 18 | study_resource | group, author; title, URL or private PDF path, created_at |
| 19 | study_exam | user, course; title, date |
| 20 | study_message | group **or** partnership (check: exactly one), author; body (check not empty), created_at; trigger: group member / one of the two partners |
| 21 | study_notification | user; message, link, read, created_at; index (user, read) |
| 22 | study_badge | unique code, name, description |
| 23 | study_userbadge | user, badge; unique pair (M:N student–badge) |

### One table for groups and partners

Sessions, tasks and chat messages exist both in study groups and in the private space of two partners. Instead of keeping a second copy of each table for partners, each of these three tables has two optional foreign keys, `group_id` and `partnership_id`, and the CHECK constraint `*_one_owner` requires **exactly one** of them:

```sql
CHECK ((group_id IS NOT NULL AND partnership_id IS NULL) OR (group_id IS NULL AND partnership_id IS NOT NULL))
```

| Feature | Stored in |
|---|---|
| Group session / partner meeting | `study_session`, kind `planned` |
| Focus together (shared timer or own timers) | `study_session`, kind `together` / `practice` / `quiet`; every participant is a `study_attendance` row |
| Group task board / partners' shared to-dos | `study_task` |
| Group chat / partner chat | `study_message` |
| Group invitation | `study_notification` with a link to the group (the invited student joins with the normal capacity check) |

`study_session` keeps the columns of a Pomodoro timer (`phase`, `running`, `phase_ends_at`, `remaining_seconds`, `work_minutes`, `break_minutes`) because a focus session is a study session too. They are unused for planned sessions; this is an intentional single-table design (fewer tables, one place for all sessions) and is protected by CHECK constraints: a planned session must have an end, a focus session must have a course, timer lengths must be in range, and the end must be after the start.

## ER diagram (Mermaid source)

```mermaid
erDiagram
 AUTH_USER ||--|| PROFILE : has
 PROFILE ||--o{ ENROLLMENT : selects
 COURSE ||--o{ ENROLLMENT : selected_in
 AUTH_USER ||--o{ AVAILABILITY : records
 AUTH_USER ||--o{ STUDY_REQUEST : sends
 AUTH_USER ||--o{ STUDY_REQUEST : receives
 COURSE ||--o{ STUDY_GROUP : contains
 AUTH_USER ||--o{ STUDY_GROUP : creates
 STUDY_GROUP ||--o{ MEMBERSHIP : contains
 AUTH_USER ||--o{ MEMBERSHIP : joins
 STUDY_GROUP |o--o{ SESSION : schedules
 STUDY_REQUEST |o--o{ SESSION : plans
 COURSE |o--o{ SESSION : focus_on
 SESSION ||--o{ ATTENDANCE : records
 AUTH_USER ||--o{ ATTENDANCE : attends
 SESSION ||--o{ FEEDBACK : receives
 AUTH_USER ||--o{ FEEDBACK : writes
 STUDY_GROUP ||--o{ POLL : holds
 POLL ||--o{ POLL_OPTION : contains
 POLL ||--o{ VOTE : receives
 POLL_OPTION ||--o{ VOTE : selected
 AUTH_USER ||--o{ VOTE : casts
 AUTH_USER ||--o{ GOAL : sets
 COURSE ||--o{ GOAL : concerns
 AUTH_USER ||--o{ STUDY_LOG : records
 COURSE ||--o{ STUDY_LOG : concerns
 GOAL |o--o{ STUDY_LOG : tracks
 STUDY_GROUP |o--o{ TASK : assigns
 STUDY_REQUEST |o--o{ TASK : shares
 AUTH_USER ||--o{ TASK : assigned
 STUDY_GROUP ||--o{ RESOURCE : shares
 AUTH_USER ||--o{ RESOURCE : authors
 AUTH_USER ||--o{ EXAM : plans
 COURSE ||--o{ EXAM : tests
 STUDY_GROUP |o--o{ MESSAGE : chat
 STUDY_REQUEST |o--o{ MESSAGE : chat
 AUTH_USER ||--o{ MESSAGE : writes
 AUTH_USER ||--o{ NOTIFICATION : receives
 AUTH_USER ||--o{ USER_BADGE : earns
 BADGE ||--o{ USER_BADGE : awarded
```

## Normalization and integrity

1NF: scalar fields and one enrollment/availability/vote per row instead of lists. 2NF: enrollment and membership attributes depend on the whole student/course or group/student relationship. 3NF: course names are stored in Course, badge definitions in Badge, group details in StudyGroup; references are stored rather than repeated descriptions. The former 1:1 `Room` table only held a topic, so the topic became a column of StudyGroup. Vote keeps both poll_id and option_id so a UNIQUE(poll, user) constraint can enforce one vote per poll; a trigger checks that the option belongs to the poll.

Django migrations create PK/FK, unique/check constraints and indexes. `database/02_postgresql_features.sql` adds the views `ss_course_study_totals`, `ss_poll_results`, `ss_weekly_leaderboard`, the function `ss_goal_percent`, and the triggers `ss_vote_guard`, `ss_log_guard`, `ss_message_guard`. `database/03_queries.sql` demonstrates joins, self-joins, aggregates, views, window functions and metadata. Application transactions protect group capacity, voting and request acceptance. The app uses the ORM for parameterized queries and Python for rule-based matching: 50% Jaccard course overlap + 30% Jaccard availability overlap + 20% equal study preference.

### Schema history

Migrations `0006_compact_schema`, `0007_move_data_to_compact_schema` and `0008_remove_merged_tables` reduced the project from 31 to 22 study tables without losing data: Room → StudyGroup.topic; PartnerMessage → Message; PartnerMeeting and FocusSession → Session; FocusParticipant → Attendance; PartnerTodo → Task; pending GroupInvites → notifications; Question/Answer (removed feature) → group chat messages.
