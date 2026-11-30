import {createRequire} from 'node:module';
import {readFileSync,existsSync} from 'node:fs';
import vm from 'node:vm';
import * as branding from '../src/brand.mjs';
import * as agenda from '../src/agenda-policy.mjs';
import * as whatsapp from '../src/renewal-whatsapp.mjs';
const require=createRequire(import.meta.url),ts=require('typescript');
export function loadComponent(path,overrides={}){
 const url=new URL(path,import.meta.url);
 const source=readFileSync(url,'utf8');
 const compiled=ts.transpileModule(source,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,esModuleInterop:true}}).outputText;
 const mod={exports:{}};
 vm.runInNewContext(compiled,{module:mod,exports:mod.exports,Date,Intl,URL,require:id=>{
  if(id in overrides)return overrides[id];
  if(id==='./brand.mjs')return branding;
  if(id==='./agenda-policy.mjs')return agenda;
  if(id==='./renewal-whatsapp.mjs')return whatsapp;
  if(id.startsWith('./')){
   for(const ext of ['.tsx','.ts']){const child=new URL(id+ext,url);if(existsSync(child))return loadComponent(child.href,overrides);}
  }
  return require(id);
 }});
 return mod.exports;
}
