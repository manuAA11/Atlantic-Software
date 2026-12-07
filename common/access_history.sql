-- Descriptive event evidence only. No authorization/consumption decisions change.
begin;
set local lock_timeout='8s';
set local statement_timeout='90s';
alter table public.checkins add column if not exists access_reason text;

create or replace function private.save_checkin_reason(p_gym_id uuid,p_checkin_id bigint,p_context jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare reason text;
begin
 -- Called only inside the existing server registration transaction, after guards.
 update public.checkins ch set access_reason=case
  when ch.result='PERMITIDA' and ch.notes='Autorización manual del administrador' then 'Autorización excepcional'
  when ch.result='PERMITIDA' and ch.already_consumed_today is true then 'Reentrada · sin descuento'
  when ch.result='PERMITIDA' and ch.ticket_consumed is true then 'Tiquetera · 1 entrada descontada'
  else nullif(btrim(p_context->>'access_detail'),'') end
 where ch.gym_id=p_gym_id and ch.id=p_checkin_id
 returning ch.access_reason into reason;
 return p_context||jsonb_build_object('access_reason',reason);
end$$;
revoke all on function private.save_checkin_reason(uuid,bigint,jsonb) from public,anon,authenticated;

-- Patch only the final descriptive return. Refuse unexpected installed contracts.
do $patch$
declare def text; f record; patched integer:=0; start_marker text:='return private.staff_access_context(p_gym_id,p_client_id,s||jsonb_build_object(';
 end_marker text:='''local_date'',ch.local_date));';
begin
 select pg_get_functiondef('private.daily_register_checkin(uuid,bigint,text,boolean)'::regprocedure) into def;
 if position('private.save_checkin_reason' in def)=0 then
  if (length(def)-length(replace(def,start_marker,'')))/length(start_marker)<>1
   or (length(def)-length(replace(def,end_marker,'')))/length(end_marker)<>1 then
   raise exception 'El registro requiere la actualización de notas compatible; no se cambió la autorización.';
  end if;
  def:=replace(def,start_marker,'return private.save_checkin_reason(p_gym_id,ch.id,private.staff_access_context(p_gym_id,p_client_id,s||jsonb_build_object(');
  def:=replace(def,end_marker,'''local_date'',ch.local_date)));');
  execute def;
 end if;
 -- Preserve the installed permissions, license wrappers, order and result fields.
 for f in select p.oid from pg_proc p join pg_namespace n on n.oid=p.pronamespace
  where n.nspname in ('public','private') and p.proname='reception_list_checkins' loop
  def:=pg_get_functiondef(f.oid);
  if position('recent.access_reason' in def)>0 then patched:=patched+1;continue;end if;
  if position('''result'', recent.result' in def)=0 or position('ch.result' in def)=0 then continue;end if;
  def:=replace(def,'''result'', recent.result','''result'', recent.result, ''access_reason'', recent.access_reason, ''notes'', recent.notes, ''ticket_consumed'', recent.ticket_consumed, ''already_consumed_today'', recent.already_consumed_today');
  def:=replace(def,'ch.result','ch.result, ch.access_reason, ch.notes, ch.ticket_consumed, ch.already_consumed_today');
  execute def;patched:=patched+1;
 end loop;
 if patched<>1 then raise exception 'Consulta de historial inesperada; no se cambiaron permisos.';end if;
end $patch$;
notify pgrst,'reload schema';
commit;
