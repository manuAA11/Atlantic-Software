import React,{useEffect,useState} from 'react';
import {call} from './api';
import {brand} from './brand.mjs';
type Exercise={id:string;name:string;instructions?:string;day?:string;sets?:string;reps?:string;weight_kg?:string;rest_seconds?:number|null;notes?:string};
type Routine={id:string;name:string;goal:string;notes?:string;exercises:Exercise[]};

// The member projection returns only active templates owned by this gym.
export const loadGymRoutines=(gym:string):Promise<Routine[]>=>gym?call<Routine[]>('gym.templates',{gym_id:gym}):Promise.resolve([]);

export function RoutineList({routines}:{routines:Routine[]}){
 if(!routines.length)return <section className="card"><p>El gimnasio todavía no ha publicado rutinas. Cuando estén disponibles, las encontrarás aquí.</p></section>;
 return <>{routines.map(routine=><details className="card" key={routine.id}>
  <summary><strong>{routine.name}</strong>{routine.goal&&<p>{routine.goal}</p>}<p>{routine.exercises.length} {routine.exercises.length===1?'ejercicio':'ejercicios'}</p></summary>
  {routine.notes&&<p>{routine.notes}</p>}
  {routine.exercises.map((exercise,i)=><div className="routine-exercise" key={exercise.id||i}>
   <strong>{exercise.name}</strong><p>{[exercise.day,exercise.sets?exercise.sets+' series':null,exercise.reps?exercise.reps+' repeticiones':null,exercise.weight_kg?exercise.weight_kg+' kg':null,exercise.rest_seconds?exercise.rest_seconds+' s de descanso':null].filter(Boolean).join(' · ')}</p>
   {exercise.instructions&&<p>{exercise.instructions}</p>}{exercise.notes&&exercise.notes!==exercise.instructions&&<p>{exercise.notes}</p>}
  </div>)}
 </details>)}</>;
}

export function Routines({gym}:{gym:string}){
 const [routines,setRoutines]=useState<Routine[]>([]),[error,setError]=useState(''),[busy,setBusy]=useState(true);
 useEffect(()=>{
  let current=true;setRoutines([]);setError('');setBusy(true);
  void loadGymRoutines(gym).then(value=>{if(current)setRoutines(value);}).catch(e=>{if(current)setError(e instanceof Error?e.message:'No se pudieron consultar las rutinas. Vuelve a intentarlo.');}).finally(()=>{if(current)setBusy(false);});
  return()=>{current=false;};
 },[gym]);
 return <><div className="heading"><h1>Rutinas del gimnasio</h1><p>Tu entrenamiento, preparado por {brand.name}.</p></div>
  {busy?<p role="status">Consultando las rutinas del gimnasio…</p>:error?<p role="alert" className="alert">{error}</p>:<RoutineList routines={routines}/>}
 </>;
}
