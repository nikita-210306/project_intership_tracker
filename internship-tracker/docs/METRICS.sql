-- SQLite. Events only reflect use of this MVP, not real-world job outcomes.
-- Exclude local demo user and test records when running a real pilot.

-- Activation: created first application within 24h after first recorded opening.
WITH first_open AS (
 SELECT user_id, MIN(created_at) AS opened FROM events
 WHERE name='tracker_opened' GROUP BY user_id
), eligible AS (
 SELECT * FROM first_open WHERE opened <= strftime('%Y-%m-%dT%H:%M:%SZ','now','-1 day')
)
SELECT COUNT(*) AS eligible_users,
 SUM(EXISTS(SELECT 1 FROM events e WHERE e.user_id=eligible.user_id
 AND e.name='application_created' AND julianday(e.created_at) BETWEEN julianday(opened) AND julianday(opened)+1)) AS activated_users
FROM eligible;

-- Week-1 retention: returned during days [7,14) after first creation.
-- Only fully observed cohorts (14 days elapsed) are included.
WITH activation AS (
 SELECT user_id, MIN(created_at) AS activated FROM events
 WHERE name='application_created' GROUP BY user_id
), eligible AS (
 SELECT * FROM activation WHERE julianday(activated)<=julianday('now')-14
)
SELECT COUNT(*) AS eligible_activated_users,
 SUM(EXISTS(SELECT 1 FROM events e WHERE e.user_id=eligible.user_id
 AND e.name='tracker_opened' AND julianday(e.created_at)>=julianday(activated)+7
 AND julianday(e.created_at)<julianday(activated)+14)) AS returned_users
FROM eligible;

-- Current status distribution, NOT a historical funnel.
SELECT status, COUNT(*) AS applications FROM applications GROUP BY status;

-- Ever reached a status, among existing applications.
-- Deleted applications are absent, so this has deletion bias.
SELECT status, COUNT(DISTINCT application_id) AS ever_reached
FROM status_history GROUP BY status;
