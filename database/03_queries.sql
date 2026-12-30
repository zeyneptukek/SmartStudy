-- Read-only queries. Run after migration, seed_demo and 02_postgresql_features.sql.
-- 1. Project tables and total count (22 study_ tables + Django's auth_user = 23; Django adds its own internal tables).
SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'study\_%' ESCAPE '\' AND table_type='BASE TABLE' ORDER BY table_name;
SELECT COUNT(*) AS smartstudy_tables FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'study\_%' ESCAPE '\' AND table_type='BASE TABLE';
-- 2. Students and their courses (JOIN and many-to-many)
SELECT u.username,c.code,c.name FROM auth_user u JOIN study_profile p ON p.user_id=u.id JOIN study_enrollment e ON e.profile_id=p.id JOIN study_course c ON c.id=e.course_id ORDER BY u.username,c.code;
-- 3. Shared courses among opted-in users
SELECT a.username AS student_a,b.username AS student_b,COUNT(*) AS common_courses
FROM study_enrollment ea JOIN study_enrollment eb ON ea.course_id=eb.course_id AND ea.profile_id<eb.profile_id
JOIN study_profile pa ON pa.id=ea.profile_id JOIN study_profile pb ON pb.id=eb.profile_id
JOIN auth_user a ON a.id=pa.user_id JOIN auth_user b ON b.id=pb.user_id
WHERE pa.discoverable AND pb.discoverable AND a.is_active AND b.is_active
GROUP BY a.username,b.username ORDER BY common_courses DESC;
-- 4. Shared availability (self JOIN)
SELECT a.username AS student_a,b.username AS student_b,COUNT(*) AS shared_slots
FROM study_availability x JOIN study_availability y ON x.day=y.day AND x.hour=y.hour AND x.user_id<y.user_id
JOIN auth_user a ON a.id=x.user_id JOIN auth_user b ON b.id=y.user_id GROUP BY a.username,b.username;
-- 5. Votes, including zero-vote options
SELECT * FROM ss_poll_results ORDER BY poll_id,votes DESC;
-- 6. Study totals and ranking using a window function
SELECT *,DENSE_RANK() OVER(PARTITION BY user_id ORDER BY total_minutes DESC) AS course_rank FROM ss_course_study_totals;
-- 7. Goal progress via stored SQL function
SELECT g.title,u.username,g.target_minutes,ss_goal_percent(g.id) AS progress_percent FROM study_goal g JOIN auth_user u ON u.id=g.user_id;
-- 8. Group counts
SELECT g.name,COUNT(m.id) AS member_count,g.capacity FROM study_studygroup g LEFT JOIN study_membership m ON m.group_id=g.id GROUP BY g.id,g.name,g.capacity;
-- 9. Constraints and indexes
SELECT conname,pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid IN ('study_vote'::regclass,'study_membership'::regclass,'study_studylog'::regclass,'study_session'::regclass,'study_message'::regclass,'study_task'::regclass) ORDER BY conname;
SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' AND tablename LIKE 'study\_%' ESCAPE '\' ORDER BY tablename,indexname;
-- 10. Attendance and average feedback
SELECT s.title,COUNT(DISTINCT a.user_id) FILTER(WHERE a.present) AS attended FROM study_session s LEFT JOIN study_attendance a ON a.session_id=s.id WHERE s.kind='planned' AND s.group_id IS NOT NULL GROUP BY s.id,s.title;
SELECT s.title,AVG(f.rating) AS average_rating FROM study_session s LEFT JOIN study_feedback f ON f.session_id=s.id WHERE s.kind='planned' AND s.group_id IS NOT NULL GROUP BY s.id,s.title;
-- 11. Weekly leaderboard (view with DENSE_RANK window function)
SELECT * FROM ss_weekly_leaderboard ORDER BY rank, username;
-- 12. Unread notifications per student (GROUP BY + HAVING)
SELECT u.username, COUNT(*) AS unread FROM study_notification n JOIN auth_user u ON u.id=n.user_id WHERE NOT n.read GROUP BY u.username HAVING COUNT(*)>0 ORDER BY unread DESC;
-- 13. Each student's study partners (a partnership is ONE accepted request between exactly two people)
SELECT u.username AS student, CASE WHEN r.sender_id=u.id THEN rv.username ELSE sd.username END AS partner, r.created_at::date AS since
FROM study_studyrequest r JOIN auth_user sd ON sd.id=r.sender_id JOIN auth_user rv ON rv.id=r.receiver_id
JOIN auth_user u ON u.id IN (r.sender_id, r.receiver_id) WHERE r.status='accepted' ORDER BY student, partner;
-- 14. Partner space activity: messages, planned meetings and open to-dos per pair (correlated subqueries)
SELECT sd.username || ' & ' || rv.username AS pair,
 (SELECT COUNT(*) FROM study_message m WHERE m.partnership_id=r.id) AS messages,
 (SELECT COUNT(*) FROM study_session t WHERE t.partnership_id=r.id AND t.kind='planned' AND t.start>=now()) AS upcoming_meetings,
 (SELECT COUNT(*) FROM study_task d WHERE d.partnership_id=r.id AND d.status<>'done') AS open_todos
FROM study_studyrequest r JOIN auth_user sd ON sd.id=r.sender_id JOIN auth_user rv ON rv.id=r.receiver_id WHERE r.status='accepted';
-- 15. Group chat activity
SELECT g.name, COUNT(m.id) AS messages, MAX(m.created_at) AS last_message FROM study_studygroup g LEFT JOIN study_message m ON m.group_id=g.id GROUP BY g.id,g.name ORDER BY messages DESC;
-- 16. Study minutes per student split by how they studied (Pomodoro alone, manual, focus together)
SELECT u.username,
 SUM(l.minutes) FILTER (WHERE l.source='timer') AS pomodoro_alone,
 SUM(l.minutes) FILTER (WHERE l.source='manual') AS manual,
 SUM(l.minutes) FILTER (WHERE l.source='together') AS focus_together,
 SUM(l.minutes) AS total
FROM study_studylog l JOIN auth_user u ON u.id=l.user_id GROUP BY u.username ORDER BY total DESC;
-- 17. Focus-together sessions: where, which mode, how many people, minutes logged
-- (a focus session is a study_session row whose kind is not 'planned'; its participants are study_attendance rows)
SELECT f.id, COALESCE(g.name, 'partners') AS place, f.kind, COUNT(a.id) AS people, COALESCE(SUM(a.minutes_logged),0) AS minutes, f.start::date, f."end" IS NULL AS live
FROM study_session f LEFT JOIN study_studygroup g ON g.id=f.group_id LEFT JOIN study_attendance a ON a.session_id=f.id
WHERE f.kind<>'planned' GROUP BY f.id, g.name ORDER BY f.start DESC;
-- 18. What each session row is: group or partner, planned or focus (shows the one-owner design of study_session)
SELECT CASE WHEN group_id IS NOT NULL THEN 'group' ELSE 'partners' END AS owner, kind, COUNT(*) AS sessions
FROM study_session GROUP BY 1, 2 ORDER BY 1, 2;
