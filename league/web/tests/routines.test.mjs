import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {loadComponent} from './render-component.mjs';

const routine={id:'gym-template',name:'Rutina publicada',goal:'Fuerza',notes:'Calentar antes de empezar.',exercises:[{id:'exercise',name:'Sentadilla',day:'Lunes',sets:'3',reps:'12',rest_seconds:60,instructions:'Mantener la espalda neutra.',notes:'Controlar el descenso.'}]};
function fixture(read=async()=>[routine]){
 const calls=[];
 const components=loadComponent('../src/Routines.tsx',{'./api':{call:async(action,data)=>{calls.push({action,data});return read();}}});
 return {...components,calls};
}
test('routines fetches only this gym published templates once, without assigned plans or a separate catalog',async()=>{
 const f=fixture();assert.deepEqual(await f.loadGymRoutines('gym-A'),[routine]);
 assert.deepEqual(JSON.parse(JSON.stringify(f.calls)),[{action:'gym.templates',data:{gym_id:'gym-A'}}]);
});
test('an absent gym never requests content and backend errors remain visible to the caller',async()=>{
 const empty=fixture();assert.deepEqual(Array.from(await empty.loadGymRoutines('')),[]);assert.equal(empty.calls.length,0);
 const broken=fixture(async()=>{throw Error('network unavailable');});await assert.rejects(broken.loadGymRoutines('gym-A'),/network unavailable/);
});
test('published routine details show its exercises, series, repetitions and instructions as read-only content',()=>{
 const {RoutineList}=fixture();const html=renderToStaticMarkup(React.createElement(RoutineList,{routines:[routine]}));
 for(const text of ['Rutina publicada','Calentar antes de empezar.','Sentadilla','3 series','12 repeticiones','60 s de descanso','Mantener la espalda neutra.','Controlar el descenso.'])assert.ok(html.includes(text),text);
 assert.equal((html.match(/<details/g)||[]).length,1);assert.ok(html.includes('1 ejercicio'));
 assert.ok(!/<button|<input|<form|<select|Mis planes asignados|Buscar ejercicio/.test(html));
});
test('no published routines renders an honest empty state without sample content',()=>{
 const {RoutineList}=fixture();const html=renderToStaticMarkup(React.createElement(RoutineList,{routines:[]}));
 assert.ok(html.includes('El gimnasio todavía no ha publicado rutinas.'));assert.ok(!/<details|Rutina inicial|Rutina de prueba|Buscar ejercicio|Mis planes asignados/.test(html));
});
