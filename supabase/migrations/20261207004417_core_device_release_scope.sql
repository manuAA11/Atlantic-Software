-- Optional release audience; existing untargeted releases retain their audience.
begin;
set local lock_timeout='8s';
set local statement_timeout='90s';
create or replace function private.core_release_matches_device(p_metadata jsonb,p_device_id text)
returns boolean language sql immutable security invoker set search_path='' as $$
 select case
  when p_metadata is null or not (p_metadata ? 'target_device_ids') then true
  when jsonb_typeof(p_metadata->'target_device_ids')='array' then
   p_device_id is not null and (p_metadata->'target_device_ids') @> jsonb_build_array(p_device_id)
  else false end
$$;
revoke all on function private.core_release_matches_device(jsonb,text) from public,anon,authenticated;
do $patch$
declare def text; marker text:='where v.published and (v.gym_id=p_gym_id or v.gym_id is null)';
begin
 select pg_get_functiondef('public.core_client_snapshot(text,uuid,uuid,text,jsonb,uuid)'::regprocedure) into def;
 if position('private.core_release_matches_device' in def)=0 then
  if (length(def)-length(replace(def,marker,'')))/length(marker)<>1 then
   raise exception 'Selector Core inesperado; no se amplió el destino de la actualización.';
  end if;
  def:=replace(def,marker,marker||' and private.core_release_matches_device(v.signature_metadata,p_device_id)');
  execute def;
 end if;
end $patch$;
notify pgrst,'reload schema';
commit;
