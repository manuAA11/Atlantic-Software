import type {GymEvent,Membership} from './types';
import {EventCard} from './EventCard';
import {upcomingActivities} from './agenda-policy.mjs';
import {brand} from './brand.mjs';
type Action=(action:string,data?:Record<string,unknown>,extended?:boolean)=>Promise<void>;
export function Agenda({events,member,disabled,loading=false,unavailable=false,perform}:{events:GymEvent[];member:Membership|null;disabled:boolean;loading?:boolean;unavailable?:boolean;perform:Action}){
 const activities=upcomingActivities(events);
 return <><div className="heading"><h1>Eventos y clases</h1><p>Lo que viene en {brand.name}.</p></div>
  {activities.map(event=><EventCard key={event.id} event={event} membership={member} disabled={disabled} perform={perform}/>)}
  {!activities.length&&!loading&&!unavailable&&<section className="card agenda-empty"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.4"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 11h18m5 5h4"/></svg><p>Todavía no hay actividades programadas. Próximamente encontrarás aquí los eventos de {brand.name}</p></section>}
 </>;
}
