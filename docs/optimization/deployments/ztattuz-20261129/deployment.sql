-- Applied to ZTATTUZ srmquhwpawgipncmvfjf.
-- Supabase migration 20261130022537: marketing_idle_gate.
-- Reapplying this script intentionally fails the original-definition drift guard.
-- Authorized ZTATTUZ function-only deployment; exact prior definition retained separately.
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '8s';
DO $preflight$ BEGIN
 IF md5(pg_get_functiondef('private.marketing_cron_tick()'::regprocedure)) <> '94a0b9b659ec24a92de06679be30792e' THEN RAISE EXCEPTION 'Scheduler drift; abort'; END IF;
 IF NOT EXISTS (SELECT 1 FROM pg_proc WHERE oid='private.marketing_cron_tick()'::regprocedure AND proowner='postgres'::regrole AND proacl::text='{postgres=X/postgres}' AND prosecdef AND proconfig=ARRAY['search_path=""']) THEN RAISE EXCEPTION 'Scheduler owner/ACL/config drift; abort'; END IF;
 IF EXISTS(SELECT 1 FROM public.marketing_settings WHERE whatsapp_enabled OR chatbot_enabled OR marketing_automation_enabled OR online_payments_enabled) OR EXISTS(SELECT 1 FROM public.marketing_automations WHERE enabled AND deleted_at IS NULL) OR EXISTS(SELECT 1 FROM public.marketing_messages WHERE status IN ('QUEUED','PROCESSING')) THEN RAISE EXCEPTION 'Active work detected; abort idle rollout'; END IF;
 IF NOT EXISTS(SELECT 1 FROM cron.job j WHERE jobname='gymsoft-freeze-completion' AND active AND schedule='* * * * *' AND database=current_database() AND username='postgres' AND btrim(command) IN ('select private.freeze_complete_due()','select private.freeze_complete_due();') AND EXISTS(SELECT 1 FROM cron.job_run_details d WHERE d.jobid=j.jobid AND d.status='succeeded' AND d.start_time>now()-interval '3 minutes')) THEN RAISE EXCEPTION 'Freeze scheduler is not verified healthy; abort'; END IF;
END $preflight$;

CREATE OR REPLACE FUNCTION private.marketing_cron_tick() RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $body$
DECLARE endpoint text; token text; request_id bigint;
BEGIN
 SELECT project_url INTO endpoint FROM private.marketing_scheduler_config WHERE singleton;
 IF endpoint IS NULL THEN RETURN NULL; END IF;

 -- Conservative: any enabled feature/rule or in-flight/queued message wakes
 -- the original worker, including future jobs and ambiguous stale claims.
 -- Do not change schedules, claims, retry policy, or membership calculations.
 IF NOT EXISTS (
   SELECT 1 FROM public.marketing_settings
   WHERE whatsapp_enabled OR chatbot_enabled OR marketing_automation_enabled OR online_payments_enabled
 ) AND NOT EXISTS (
   SELECT 1 FROM public.marketing_automations WHERE enabled AND deleted_at IS NULL
 ) AND NOT EXISTS (
   SELECT 1 FROM public.marketing_messages WHERE status IN ('QUEUED','PROCESSING')
 ) AND EXISTS (
   -- Skip the duplicate freeze pass only while the dedicated minute job
   -- is present and enabled with the known command in this database.
   SELECT 1 FROM cron.job
   WHERE jobname = 'gymsoft-freeze-completion' AND active
     AND schedule = '* * * * *'
     AND database = current_database() AND username = current_user
     AND btrim(command) IN ('select private.freeze_complete_due()', 'select private.freeze_complete_due();')
 ) THEN
   RETURN NULL;
 END IF;

 SELECT v.decrypted_secret INTO token FROM vault.decrypted_secrets v
 JOIN private.marketing_platform p ON p.scheduler_secret_id = v.id WHERE p.singleton;
 IF token IS NULL THEN RAISE EXCEPTION 'Scheduler no configurado.'; END IF;
 SELECT net.http_post(url := endpoint || '/functions/v1/marketing/jobs',
   headers := jsonb_build_object('Content-Type','application/json','x-marketing-scheduler',token),
   body := '{}'::jsonb, timeout_milliseconds := 55000) INTO request_id;
 UPDATE private.marketing_scheduler_config
 SET last_requested_at = clock_timestamp(), last_request_id = request_id WHERE singleton;
 RETURN request_id;
END
$body$;
-- CREATE OR REPLACE preserves existing owner, privileges and signature.
-- No new public RPC; no table/role/grant/schedule changes.
DO $verify$
DECLARE before_config jsonb; after_config jsonb; tick_result bigint;
BEGIN
 IF md5(pg_get_functiondef('private.marketing_cron_tick()'::regprocedure)) <> 'c46f35e876948c5469c408c33e365eb3' THEN RAISE EXCEPTION 'Candidate definition mismatch'; END IF;
 IF NOT EXISTS (SELECT 1 FROM pg_proc WHERE oid='private.marketing_cron_tick()'::regprocedure AND proowner='postgres'::regrole AND proacl::text='{postgres=X/postgres}' AND prosecdef AND proconfig=ARRAY['search_path=""']) THEN RAISE EXCEPTION 'ACL/owner/security/config changed'; END IF;
 SELECT to_jsonb(s) INTO before_config FROM private.marketing_scheduler_config s WHERE singleton;
 SELECT private.marketing_cron_tick() INTO tick_result;
 SELECT to_jsonb(s) INTO after_config FROM private.marketing_scheduler_config s WHERE singleton;
 IF tick_result IS NOT NULL OR before_config IS DISTINCT FROM after_config THEN RAISE EXCEPTION 'Idle tick did not skip without writes'; END IF;
END $verify$;

COMMIT;
