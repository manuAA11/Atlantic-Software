import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {readFile} from 'node:fs/promises';
import {brand} from '../src/brand.mjs';
import {manifest,html as metadata} from '../scripts/build-brand.mjs';
import {upcomingActivities} from '../src/agenda-policy.mjs';
import {loadComponent} from './render-component.mjs';
const {Login}=loadComponent('../src/Login.tsx'),{Agenda}=loadComponent('../src/Agenda.tsx'),{RenewMembership}=loadComponent('../src/RenewMembership.tsx');
const render=(component,props)=>renderToStaticMarkup(React.createElement(component,props));
const now=Date.parse('2026-11-30T17:00:00Z');
const event={id:'published',name:'Actividad publicada',kind:'EVENT',status:'PUBLISHED',starts_at:'2099-12-02T15:00:00Z',capacity:0,reserved:0,mine:false,description:'',trainer:null};
test('login uses ZTATTUZ, two credential fields and a hidden password with an accessible show control',()=>{
 const page=render(Login,{configured:true,onSignIn:()=>{throw Error('Rendering must never authenticate');}});
 assert.match(page,/alt="ZTATTUZ"/);assert.match(page,/Usuario/);assert.match(page,/Contraseña/);assert.match(page,/type="password"/);assert.match(page,/Mostrar contraseña/);assert.match(page,/Iniciar sesión/);
 assert.equal((page.match(/<input /g)||[]).length,2);assert.match(page,/autoComplete="username"/i);assert.match(page,/autoComplete="current-password"/i);
 assert.ok(!/cédula|Piloto|ATLANTIC LEAGUE|Atlantic Tech Software/i.test(page.replace(brand.footer,'')));assert.ok(page.includes(brand.footer));
});
test('agenda is chronological, immutable and excludes unpublished, private, cancelled, invalid and past activities',()=>{
 const hidden=[{status:'DRAFT'},{status:'CANCELLED'},{status:'PRIVATE'},{visibility:'PRIVATE'},{is_public:false},{published:false},{starts_at:'2020-01-01T00:00:00Z'},{starts_at:'invalid'},{kind:'UNKNOWN'},{kind:'CLASS',status:'CANCELADA'},{status:undefined}].map((extra,i)=>({...event,id:'hidden-'+i,...extra}));
 const earlier={...event,id:'earlier',starts_at:'2099-12-01T15:00:00Z'},klass={...event,id:'class',kind:'CLASS',status:'PROGRAMADA',starts_at:'2099-12-03T15:00:00Z'};
 const input=Object.freeze([Object.freeze(klass),Object.freeze(event),...hidden.map(Object.freeze),Object.freeze(earlier)]);
 assert.deepEqual(upcomingActivities(input,now).map(value=>value.id),['earlier','published','class']);
});
test('agenda shows activities directly and its exact empty message without filters, refresh or management controls',()=>{
 const props={events:[],member:null,disabled:false,perform:()=>{throw Error('Browsing must not write');}};
 const empty=render(Agenda,props);assert.ok(empty.includes('Todavía no hay actividades programadas. Próximamente encontrarás aquí los eventos de ZTATTUZ'));
 const page=render(Agenda,{...props,events:[event,{...event,id:'draft',name:'Oculto',status:'DRAFT'}]});
 assert.match(page,/Actividad publicada/);assert.ok(!/Oculto|<input|<select|<form|<button|Buscar actividad|Solo mis reservas|actividades pasadas|Actualizar|cupos disponibles/.test(page));
 assert.ok(!render(Agenda,{...props,loading:true}).includes('Todavía no hay'));
 assert.ok(!render(Agenda,{...props,unavailable:true}).includes('Todavía no hay'));
});
test('renewal uses one existing action and the official contact with a draft, never account identifiers',()=>{
 const page=render(RenewMembership,{member:{active:true,status:'ACTIVE',plan_name:'Mensual',renewal_whatsapp_url:'https://wa.me/15555550123',document:'PRIVATE_DOCUMENT'},gymName:brand.name});
 assert.equal((page.match(/<a /g)||[]).length,1);assert.match(page,/wa\.me\/573138585683\?text=/);assert.ok(page.includes('Renovar membresía'));assert.ok(!page.includes('PRIVATE_DOCUMENT'));
});
test('install metadata names ZTATTUZ and provides correctly sized official icons including Apple and maskable',async()=>{
 assert.equal(manifest.name,brand.name);assert.equal(manifest.short_name,brand.name);assert.equal(manifest.display,'standalone');assert.equal(manifest.id,'/');assert.equal(manifest.start_url,'/');
 assert.ok(metadata.includes('<title>ZTATTUZ</title>'));assert.ok(metadata.includes('name="apple-mobile-web-app-title" content="ZTATTUZ"'));assert.ok(metadata.includes('viewport-fit=cover'));assert.ok(metadata.includes(brand.appleIcon));
 for(const [path,size] of [[brand.icon192,192],[brand.icon512,512],[brand.appleIcon,180],[brand.favicon,32],['/icons/icon-maskable-512.png',512]]){
  const bytes=await readFile(new URL('../public'+path,import.meta.url));assert.equal(bytes.readUInt32BE(16),size);assert.equal(bytes.readUInt32BE(20),size);
 }
});
