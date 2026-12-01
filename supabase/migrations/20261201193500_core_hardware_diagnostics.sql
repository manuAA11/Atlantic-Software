-- Technical hardware events only. Original gym data and access RPCs are untouched.
begin;
create table if not exists private.core_diagnostics (
 gym_id uuid not null, device_id text not null, id uuid not null,
 occurred_at timestamptz not null, received_at timestamptz not null default now(),
 category text not null check(category in ('FINGERPRINT','RELAY','ACCESS')),
 event text not null check(event ~ '^[a-z_]{1,64}$'), fields jsonb not null default '{}',
 primary key(gym_id,device_id,id),
 foreign key(gym_id,device_id) references private.core_devices(gym_id,device_id) on delete cascade
);
alter table private.core_diagnostics enable row level security;
revoke all on private.core_diagnostics from public,anon,authenticated;
create index if not exists core_diagnostics_recent on private.core_diagnostics(gym_id,received_at desc);
create or replace function public.core_ingest_diagnostics(p_project_ref text,p_gym_id uuid,p_device_id text,p_events jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare item jsonb; clean jsonb; pair record; ids jsonb := '[]'; stamp timestamptz;
begin
 if not exists(select 1 from private.core_gyms g join private.core_devices d using(gym_id)
  where g.gym_id=p_gym_id and g.source_project_ref=p_project_ref
  and d.device_id=p_device_id and d.status='AUTHORIZED') then
  raise exception 'Dispositivo no autorizado.' using errcode='42501';
 end if;
 if jsonb_typeof(p_events) is distinct from 'array' or jsonb_array_length(p_events)>12 or octet_length(p_events::text)>7500 then
  raise exception 'Diagnóstico no válido.';
 end if;
 -- Per-device serialization and a bounded retention window; no unbounded log growth.
 perform 1 from private.core_devices where gym_id=p_gym_id and device_id=p_device_id for update;
 for item in select value from jsonb_array_elements(p_events) loop
  if item->>'category' not in ('FINGERPRINT','RELAY','ACCESS') or item->>'category' is null
   or coalesce(item->>'event','') !~ '^[a-z_]{1,64}$'
   or jsonb_typeof(item->'fields') is distinct from 'object' then raise exception 'Evento no válido.'; end if;
  stamp := (item->>'at')::timestamptz;
  if stamp is null or stamp < now()-interval '14 days' or stamp>now()+interval '5 minutes' then stamp:=now(); end if;
  clean:='{}';
  for pair in select key,value from jsonb_each(item->'fields') loop
   if (pair.key='port' and pair.value#>>'{}' ~ '^COM[1-9][0-9]{0,3}$')
    or (pair.key in ('stage','reason') and pair.value#>>'{}' ~ '^[a-z_]{1,40}$')
    or (pair.key='error_type' and pair.value#>>'{}' ~ '^[A-Za-z]{1,40}$')
    or (pair.key='code' and pair.value#>>'{}' ~ '^(0x[0-9A-Fa-f]{4,8}|[A-Z0-9]{4,12})$')
    or (pair.key='decision' and pair.value#>>'{}' in ('PERMITIDA','DENEGADA'))
    or (pair.key='command' and pair.value#>>'{}' in ('a00101a2','a00100a1'))
    or (pair.key='attempt_id' and pair.value#>>'{}' ~ '^[a-f0-9-]{36}$')
    or (pair.key in ('errno','winerror') and jsonb_typeof(pair.value)='number' and pair.value::text ~ '^[0-9]{1,5}$' and (pair.value::text)::int<=65535)
   then clean:=clean||jsonb_build_object(pair.key,pair.value); end if;
  end loop;
  insert into private.core_diagnostics(gym_id,device_id,id,occurred_at,category,event,fields)
   values(p_gym_id,p_device_id,(item->>'id')::uuid,stamp,item->>'category',item->>'event',clean)
   on conflict do nothing;
  ids:=ids||jsonb_build_array((item->>'id')::uuid);
 end loop;
 delete from private.core_diagnostics where gym_id=p_gym_id and received_at<now()-interval '14 days';
 delete from private.core_diagnostics where gym_id=p_gym_id and device_id=p_device_id and id in
  (select id from private.core_diagnostics where gym_id=p_gym_id and device_id=p_device_id order by received_at desc,id desc offset 2000);
 return jsonb_build_object('accepted',ids);
end $$;
revoke all on function public.core_ingest_diagnostics(text,uuid,text,jsonb) from public,anon,authenticated;
grant execute on function public.core_ingest_diagnostics(text,uuid,text,jsonb) to service_role;
create or replace function public.core_read_diagnostics(p_gym_id uuid,p_limit int default 100) returns jsonb
language plpgsql security definer set search_path='' as $$
begin
 perform private.require_owner();
 return coalesce((select jsonb_agg(to_jsonb(t) order by received_at desc) from
  (select d.*,v.device_name,v.architecture,v.app_version from private.core_diagnostics d
   join private.core_devices v using(gym_id,device_id) where d.gym_id=p_gym_id
   order by d.received_at desc limit least(200,greatest(1,p_limit))) t),'[]');
end $$;
revoke all on function public.core_read_diagnostics(uuid,int) from public,anon;
grant execute on function public.core_read_diagnostics(uuid,int) to authenticated;
commit;
