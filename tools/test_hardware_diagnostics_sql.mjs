import assert from 'node:assert/strict';
import fs from 'node:fs';
import {randomUUID} from 'node:crypto';
import {database} from '../GymSoft_Comercial_3.6.0/tests/migrations.mjs';
const db=await database();
const load=name=>fs.readFileSync(new URL('../supabase/migrations/'+name,import.meta.url),'utf8');
const gym=randomUUID(),owner=randomUUID(),other=randomUUID(),source='syntheticprojectref0',device='a'.repeat(64);
async function actor(id,role='authenticated'){
 await db.exec('reset role');await db.query("select set_config('request.jwt.claim.sub',$1,false)",[id]);await db.exec('set role '+role);
}
try {
 await db.exec(load('20261022233147_atlantic_core_platform.sql'));
 await db.exec(load('20261022235250_atlantic_core_product_variants.sql'));
 await db.exec(load('20261201193500_core_hardware_diagnostics.sql'));
 await db.exec(load('20261201193500_core_hardware_diagnostics.sql'));
 await db.query('insert into auth.users(id,email) values($1,$2),($3,$4)',[owner,'owner@example.invalid',other,'other@example.invalid']);
 await db.query('insert into private.software_owners(user_id) values($1)',[owner]);
 await actor(owner);
 const call=async(action,data)=>(await db.query('select core_owner($1,$2) result',[action,data])).rows[0].result;
 await call('register_source',{project_ref:source,publishable_key:'sb_publishable_synthetic',context_rpc:'reception_account_context'});
 await call('register_gym',{gym_id:gym,source_gym_id:gym,source_project_ref:source,name:'Test',price:200000,renewal_day:19,next_renewal_date:'2026-12-19'});
 await actor(owner,'service_role');
 await db.query('select core_client_snapshot($1,$2,$3,$4,$5)',[source,gym,owner,device,{device_name:'Test PC',architecture:'windows-x86',os:'Windows',app_version:'3.8.10',edition:'admin'}]);
 const event={id:randomUUID(),at:new Date().toISOString(),category:'RELAY',event:'relay_error',fields:{port:'COM5',winerror:5,stage:'serial_open',template:'FMR-sensitive',member_id:123,message:'sensitive',token:'secret'}};
 const ingest=async(events,project=source)=>(await db.query('select core_ingest_diagnostics($1,$2,$3,$4) result',[project,gym,device,events])).rows[0].result;
 assert.deepEqual((await ingest([event])).accepted,[event.id]);
 assert.deepEqual((await ingest([event])).accepted,[event.id]); // Lost ACK is idempotent.
 await assert.rejects(()=>ingest([event],'wrongsource'));
 await assert.rejects(()=>ingest(Array(13).fill(event)));
 await assert.rejects(()=>ingest([{...event,event:'secret token'}]));
 await actor(owner);
 const read=async()=>(await db.query('select core_read_diagnostics($1) result',[gym])).rows[0].result;
 const rows=await read();assert.equal(rows.length,1);
 assert.deepEqual(rows[0].fields,{port:'COM5',winerror:5,stage:'serial_open'});
 await assert.rejects(()=>ingest([event]));
 await assert.rejects(()=>db.query('select * from private.core_diagnostics'));
 await actor(other);await assert.rejects(read);
 await actor(other,'anon');await assert.rejects(read);
 console.log('HARDWARE DIAGNOSTICS SQL PASS: idempotency, private storage, owner-only reads, source isolation, size bounds and redaction.');
} finally {await db.close();}
