import {useState} from 'react';
import type {FormEvent} from 'react';
import {Brand,BrandFooter} from './BrandIdentity';

export function Login({error='',configured,onSignIn}:{error?:string;configured:boolean;onSignIn:(username:string,password:string)=>Promise<unknown>}){
 const [username,setUsername]=useState(''),[password,setPassword]=useState(''),[visible,setVisible]=useState(false),[busy,setBusy]=useState(false),[problem,setProblem]=useState('');
 const submit=async(e:FormEvent)=>{
  e.preventDefault();if(busy||!configured)return;
  setBusy(true);setProblem('');
  try{await onSignIn(username,password);}
  catch(e){setProblem(e instanceof Error?e.message:'No se pudo iniciar sesión. Vuelve a intentarlo.');}
  finally{setBusy(false);}
 };
 return <main className="login">
  <div className="login-brand"><Brand/></div>
  <section className="card login-card"><h1>Bienvenido</h1>
   <form onSubmit={e=>void submit(e)}>
    <label htmlFor="username">Usuario</label><input id="username" name="username" required autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={80} value={username} disabled={busy} onChange={e=>setUsername(e.target.value)}/>
    <label htmlFor="password">Contraseña</label><div className="password-field"><input id="password" name="password" required type={visible?'text':'password'} autoComplete="current-password" value={password} disabled={busy} onChange={e=>setPassword(e.target.value)}/><button className="password-toggle" type="button" aria-label={visible?'Ocultar contraseña':'Mostrar contraseña'} aria-pressed={visible} onClick={()=>setVisible(value=>!value)}>{visible?'Ocultar':'Mostrar'}</button></div>
    <button className="primary" type="submit" disabled={busy||!configured}>{busy?'Ingresando…':'Iniciar sesión'}</button>
   </form>
   {!configured&&<p className="small">El acceso no está disponible en este momento. Inténtalo más tarde.</p>}
   {(problem||error)&&<p className="alert" role="alert">{problem||error}</p>}
  </section><BrandFooter/>
 </main>;
}
