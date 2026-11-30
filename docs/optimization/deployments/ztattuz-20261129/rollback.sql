-- ZTATTUZ: exact function-only rollback captured 2026-11-30T02:23:23.931551+00:00.
-- This is NOT a backup of customer data or the entire database.
BEGIN;
SET LOCAL lock_timeout='3s';
SET LOCAL statement_timeout='8s';
DO $guard$ BEGIN
 IF md5(pg_get_functiondef('private.marketing_cron_tick()'::regprocedure)) <> 'c46f35e876948c5469c408c33e365eb3' THEN
 RAISE EXCEPTION 'Function differs from the deployed candidate; inspect before rollback'; END IF;
END $guard$;
CREATE OR REPLACE FUNCTION private.marketing_cron_tick()
 RETURNS bigint
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
declare endpoint text;token text;request_id bigint;begin
 select project_url into endpoint from private.marketing_scheduler_config where singleton;
 if endpoint is null then return null;end if;
 select v.decrypted_secret into token from vault.decrypted_secrets v
 join private.marketing_platform p on p.scheduler_secret_id=v.id where p.singleton;
 if token is null then raise exception 'Scheduler no configurado.';end if;
 select net.http_post(url:=endpoint||'/functions/v1/marketing/jobs',
 headers:=jsonb_build_object('Content-Type','application/json','x-marketing-scheduler',token),
 body:='{}'::jsonb,timeout_milliseconds:=55000) into request_id;
 update private.marketing_scheduler_config set last_requested_at=clock_timestamp(),last_request_id=request_id where singleton;
 return request_id;
end$function$
;
DO $verify$ BEGIN
 IF md5(pg_get_functiondef('private.marketing_cron_tick()'::regprocedure)) <> '94a0b9b659ec24a92de06679be30792e' THEN RAISE EXCEPTION 'Exact function rollback verification failed'; END IF;
END $verify$;
COMMIT;
