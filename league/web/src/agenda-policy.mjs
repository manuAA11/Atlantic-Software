/**
 * Only server-published, upcoming activities belong in the member agenda.
 * @template {{starts_at:string,status?:string,kind?:string,is_public?:boolean,published?:boolean,visibility?:string}} T
 * @param {T[]} events
 * @param {number} now
 * @returns {T[]}
 */
export function upcomingActivities(events,now=Date.now()){
 return events.filter(event=>{
  const start=Date.parse(event.starts_at);
  if(!Number.isFinite(start)||start<now)return false;
  if(event.is_public===false||event.published===false)return false;
  if(event.visibility!=null&&String(event.visibility).toUpperCase()!=='PUBLIC')return false;
  const status=String(event.status||'').toUpperCase();
  return event.kind==='EVENT'?status==='PUBLISHED':(!event.kind||event.kind==='CLASS')&&status==='PROGRAMADA';
 }).sort((a,b)=>Date.parse(a.starts_at)-Date.parse(b.starts_at));
}
