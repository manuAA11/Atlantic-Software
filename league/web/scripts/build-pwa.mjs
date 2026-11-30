import {readFile,writeFile,readdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {brand} from '../src/brand.mjs';
async function staticFiles(directory){
 const files=[];
 for(const entry of await readdir('dist'+directory,{withFileTypes:true})){
  const path=directory+'/'+entry.name;
  if(entry.isDirectory())files.push(...await staticFiles(path));
  else if(!['/_headers','/_redirects','/sw.js'].includes(path))files.push(path);
 }
 return files.sort();
}
const files=await staticFiles(''),source=await readFile('src/service-worker.js','utf8');
const hash=createHash('sha256').update(source).update(JSON.stringify(brand));
for(const path of files)hash.update(path).update(await readFile('dist'+path));
const version=hash.digest('hex').slice(0,16);
const worker=source.replace('__VERSION__',version).replace('__ASSETS__',JSON.stringify(['/',...files])).replace('__BRAND__',JSON.stringify({name:brand.name,icon:brand.icon192}));
await writeFile('dist/sw.js',worker);
console.log('Static-only service worker generated: '+version);
