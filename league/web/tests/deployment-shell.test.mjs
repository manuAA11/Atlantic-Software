import test from 'node:test';
import assert from 'node:assert/strict';
import {waitForReleaseShell} from '../../deploy/verify-shell.mjs';
const shell=script=>({status:200,text:'<title>ZTATTUZ</title><script src="'+script+'"></script>'});
test('deployment verification waits past a stale shell with the same application title',async()=>{
 let calls=0,waits=0;
 const result=await waitForReleaseShell(async()=>shell(++calls===1?'/assets/old.js':'/assets/reviewed.js'),'/assets/reviewed.js',{delay:async()=>{waits++;}});
 assert.equal(result.text,shell('/assets/reviewed.js').text);assert.equal(calls,2);assert.equal(waits,1);
});
test('temporary HTTP failures and deployment propagation can recover without weakening the version check',async()=>{
 let calls=0;
 const result=await waitForReleaseShell(async()=>{calls++;if(calls===1)throw Error('temporary network');return calls===2?{status:503,text:''}:shell('/assets/reviewed.js');},'/assets/reviewed.js',{delay:async()=>{}});
 assert.equal(calls,3);assert.equal(result.status,200);
});
test('a persistent old shell fails after bounded attempts instead of accepting the previous release',async()=>{
 let calls=0,waits=0;
 await assert.rejects(waitForReleaseShell(async()=>{calls++;return shell('/assets/old.js');},'/assets/reviewed.js',{attempts:3,delay:async()=>{waits++;}}),/reviewed release bundle/);
 assert.equal(calls,3);assert.equal(waits,2);
});
