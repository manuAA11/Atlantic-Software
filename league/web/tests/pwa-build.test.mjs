import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,mkdir,readFile,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';

test('changing only the logo or worker invalidates the static cache and includes every install asset',async()=>{
 const dir=await mkdtemp(join(tmpdir(),'league-pwa-build-'));
 try{
  for(const path of ['scripts','src','dist/icons','dist/branding','dist/assets'])await mkdir(join(dir,path),{recursive:true});
  for(const path of ['scripts/build-pwa.mjs','src/service-worker.js','src/brand.mjs'])await writeFile(join(dir,path),await readFile(new URL('../'+path,import.meta.url)));
  const assets={'index.html':'<title>ZTATTUZ</title>','manifest.webmanifest':'{}','branding/ztattuz-wordmark.png':'logo-v1','icons/apple-touch-icon.png':'apple-icon','assets/app.js':'public-static-app'};
  for(const [path,content] of Object.entries(assets))await writeFile(join(dir,'dist',path),content);
  const build=()=>{execFileSync(process.execPath,['scripts/build-pwa.mjs'],{cwd:dir,stdio:'pipe'});return readFile(join(dir,'dist/sw.js'),'utf8');};
  const first=await build();
  assert.ok(!first.includes('__BRAND__'));assert.ok(!first.includes('__VERSION__'));assert.ok(first.includes('"name":"ZTATTUZ"'));
  for(const path of Object.keys(assets))assert.ok(first.includes('/'+path),path);
  await writeFile(join(dir,'dist/branding/ztattuz-wordmark.png'),'logo-v2');
  const second=await build();assert.notEqual(second,first);
  await writeFile(join(dir,'dist/branding/ztattuz-wordmark.png'),'logo-v1');assert.equal(await build(),first);
  await writeFile(join(dir,'src/service-worker.js'),(await readFile(join(dir,'src/service-worker.js'),'utf8'))+'\n// worker revision\n');
  const changed=await build();assert.notEqual(changed.match(/CACHE=PREFIX\+'([^']+)'/)[1],first.match(/CACHE=PREFIX\+'([^']+)'/)[1]);
 }finally{await rm(dir,{recursive:true,force:true});}
});
