import {writeFile} from 'node:fs/promises';
import {brand} from '../src/brand.mjs';
const escape=value=>String(value).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
export const manifest={id:'/',name:brand.name,short_name:brand.name,description:brand.description,lang:'es-CO',start_url:'/',scope:'/',display:'standalone',background_color:brand.background,theme_color:brand.theme,icons:[{src:brand.icon192,sizes:'192x192',type:'image/png',purpose:'any'},{src:brand.icon512,sizes:'512x512',type:'image/png',purpose:'any'},{src:'/icons/icon-maskable-512.png',sizes:'512x512',type:'image/png',purpose:'maskable'}]};
export const html=`<!doctype html>
<html lang="es"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"/><meta name="theme-color" content="${escape(brand.theme)}"/><meta name="color-scheme" content="dark light"/><meta name="apple-mobile-web-app-capable" content="yes"/><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"/><meta name="apple-mobile-web-app-title" content="${escape(brand.name)}"/><meta name="application-name" content="${escape(brand.name)}"/><meta name="description" content="${escape(brand.description)}"/><link rel="manifest" href="/manifest.webmanifest"/><link rel="icon" href="${escape(brand.favicon)}" sizes="32x32" type="image/png"/><link rel="apple-touch-icon" href="${escape(brand.appleIcon)}" sizes="180x180"/><title>${escape(brand.name)}</title><script>try{document.documentElement.dataset.theme=localStorage.getItem('atlantic-league-appearance')==='light'?'light':'dark'}catch{document.documentElement.dataset.theme='dark'}</script></head><body><div id="root"></div><script type="module" src="/src/main.tsx"></script></body></html>
`;
if(process.argv[1]?.endsWith('/build-brand.mjs')){
 await writeFile('index.html',html);
 await writeFile('public/manifest.webmanifest',JSON.stringify(manifest,null,2)+'\n');
 console.log('Public identity generated: '+brand.name);
}
