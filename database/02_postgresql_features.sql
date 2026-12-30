-- Run AFTER python manage.py makemigrations study and migrate.
-- Connect to smartstudy_django, not the default postgres database.
BEGIN;
CREATE OR REPLACE VIEW ss_course_study_totals AS
SELECT l.user_id, c.code, c.name, SUM(l.minutes) AS total_minutes, COUNT(*) AS log_count
FROM study_studylog l JOIN study_course c ON c.id=l.course_id
GROUP BY l.user_id,c.code,c.name;
CREATE OR REPLACE VIEW ss_poll_results AS
SELECT p.id AS poll_id,p.title,o.id AS option_id,o.text,COUNT(v.id) AS votes
FROM study_poll p JOIN study_polloption o ON o.poll_id=p.id
LEFT JOIN study_vote v ON v.option_id=o.id AND v.poll_id=p.id
GROUP BY p.id,p.title,o.id,o.text;
CREATE OR REPLACE FUNCTION ss_goal_percent(goal_pk bigint) RETURNS numeric LANGUAGE sql STABLE AS $$
 SELECT LEAST(100,ROUND(COALESCE(SUM(l.minutes),0)::numeric*100/g.target_minutes,2))
 FROM study_goal g LEFT JOIN study_studylog l ON l.goal_id=g.id AND l.user_id=g.user_id AND l.course_id=g.course_id
 WHERE g.id=goal_pk GROUP BY g.id,g.target_minutes;
$$;
CREATE OR REPLACE FUNCTION ss_validate_vote() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM study_polloption o JOIN study_poll p ON p.id=o.poll_id JOIN study_membership m ON m.group_id=p.group_id WHERE o.id=NEW.option_id AND p.id=NEW.poll_id AND m.user_id=NEW.user_id AND p.deadline>now()) THEN
 RAISE EXCEPTION 'Invalid option, membership or closed poll' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END; $$;
DROP TRIGGER IF EXISTS ss_vote_guard ON study_vote;
CREATE TRIGGER ss_vote_guard BEFORE INSERT OR UPDATE ON study_vote FOR EACH ROW EXECUTE FUNCTION ss_validate_vote();
CREATE OR REPLACE FUNCTION ss_validate_log() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.goal_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM study_goal g WHERE g.id=NEW.goal_id AND g.user_id=NEW.user_id AND g.course_id=NEW.course_id) THEN
 RAISE EXCEPTION 'Goal must belong to the same user and course' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END; $$;
DROP TRIGGER IF EXISTS ss_log_guard ON study_studylog;
CREATE TRIGGER ss_log_guard BEFORE INSERT OR UPDATE ON study_studylog FOR EACH ROW EXECUTE FUNCTION ss_validate_log();
-- Leaderboard: study minutes in the last 7 days ranked with a window function.
-- Students who turned off "show me on the leaderboard" are excluded.
CREATE OR REPLACE VIEW ss_weekly_leaderboard AS
SELECT u.id AS user_id, u.username, SUM(l.minutes) AS minutes, COUNT(*) AS log_count,
       DENSE_RANK() OVER (ORDER BY SUM(l.minutes) DESC) AS rank
FROM study_studylog l JOIN auth_user u ON u.id=l.user_id JOIN study_profile p ON p.user_id=u.id
WHERE l.created_at >= now() - interval '7 days' AND p.on_leaderboard AND u.is_active
GROUP BY u.id,u.username;
-- Chat messages belong to a group OR to two partners (CHECK message_one_owner).
-- Group chat: only members may write. Partner chat: only the sender or receiver of an ACCEPTED request.
-- (The web app checks this too; the trigger protects the data itself.)
DROP FUNCTION IF EXISTS ss_validate_partner_message() CASCADE;
CREATE OR REPLACE FUNCTION ss_validate_message() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.group_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM study_membership m WHERE m.group_id=NEW.group_id AND m.user_id=NEW.author_id) THEN
  RAISE EXCEPTION 'Only group members can post messages' USING ERRCODE='23514'; END IF;
 IF NEW.partnership_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM study_studyrequest r WHERE r.id=NEW.partnership_id AND r.status='accepted'
                AND NEW.author_id IN (r.sender_id, r.receiver_id)) THEN
  RAISE EXCEPTION 'Only the two partners can write in a partner space' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END; $$;
DROP TRIGGER IF EXISTS ss_message_guard ON study_message;
CREATE TRIGGER ss_message_guard BEFORE INSERT ON study_message FOR EACH ROW EXECUTE FUNCTION ss_validate_message();
COMMIT;
