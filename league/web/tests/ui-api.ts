// In-memory fixtures for local browser acceptance. Never contacts a backend.
const gym='qa-gym',listeners=new Set<(event:string,session:unknown)=>void>();
let session:unknown=new URL(location.href).searchParams.get('qa')==='login'?null:{user:{id:'qa-member'}};
export const memberEndpoint='local-fixture',accessEndpoint='local-fixture',accessGym=gym;
export const supabase={auth:{
 async getSession(){return {data:{session},error:null};},
 onAuthStateChange(callback:(event:string,session:unknown)=>void){listeners.add(callback);return {data:{subscription:{unsubscribe(){listeners.delete(callback);}}}};},
 async signOut(){session=null;for(const callback of listeners)callback('SIGNED_OUT',null);return {error:null};},
}};
export async function signInMember(username:string,password:string){
 if(username!=='qa-member'||password!=='qa-password')throw Error('Revisa tu usuario y contraseña.');
 session={user:{id:'qa-member'}};for(const callback of listeners)callback('SIGNED_IN',session);
}
const future=new Date(Date.now()+7*86400000).toISOString();
const event={id:'published-event',kind:'EVENT',status:'PUBLISHED',name:'Actividad publicada QA',description:'Descripción de aceptación local.',starts_at:future,timezone:'America/Bogota',location:'Sala principal',trainer:null,capacity:0,reserved:0,mine:false};
const routine={id:'routine',name:'Rutina publicada QA',goal:'Validación local',notes:'Indicaciones generales QA',exercises:[{id:'exercise',name:'Ejercicio QA',sets:'3',reps:'10',instructions:'Mantén la postura indicada QA',rest_seconds:60}]};
export async function call<T>(action:string):Promise<T>{
 console.info('[QA read] '+action);
 const data:Record<string,unknown>={
  snapshot:{profile:{id:'qa-member',alias:'Socio QA'},links:[{gym_id:gym,name:'ZTATTUZ',status:'APPROVED'}]},
  'membership.details':{active:true,frozen:false,status:'ACTIVE',plan_name:'Plan QA',starts_at:null,ends_at:null,renewable:true},
  'gym.calendar':new URL(location.href).searchParams.get('qa')==='empty'?[]:[event,{...event,id:'draft',status:'DRAFT',name:'Borrador oculto QA'},{...event,id:'cancelled',status:'CANCELLED',name:'Cancelado oculto QA'},{...event,id:'past',starts_at:'2020-01-01T12:00:00Z',name:'Vencido oculto QA'},{...event,id:'private',visibility:'PRIVATE',name:'Privado oculto QA'},{...event,id:'class',kind:'CLASS',status:'PROGRAMADA',name:'Clase QA',capacity:10,reserved:3}],
  'renewals.list':[],
  'notifications.list':[{id:'notice',title:'Aviso QA',body:'Aviso local de aceptación.',target:'/agenda',created_at:'2026-11-30T12:00:00Z',read_at:'2026-11-30T12:00:00Z'}],
  'gym.templates':new URL(location.href).searchParams.get('qa')==='routines'? [routine]:[],
  'gym.profile':{name:'Socio QA',phone:null,email:null,document_hint:'0000',attendance:[]},
  'push.config':{publicKey:null},
 };
 if(!(action in data))throw Error('Unexpected operation in read-only QA: '+action);
 return structuredClone(data[action]) as T;
}
