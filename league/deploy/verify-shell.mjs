/** Wait for this release's fingerprinted shell while Cloudflare edges converge. */
export async function waitForReleaseShell(load,expectedScript,{attempts=8,delay=()=>new Promise(resolve=>setTimeout(resolve,3000))}={}){
 for(let attempt=0;attempt<attempts;attempt++){
  try{
   const response=await load();
   if(response.status===200&&response.text.includes('src="'+expectedScript+'"'))return response;
  }catch(error){if(attempt===attempts-1)throw error;}
  if(attempt<attempts-1)await delay();
 }
 throw Error('The public shell does not reference the reviewed release bundle yet.');
}
