# ZTATTUZ móvil — actualización de identidad y agenda
Fecha: 30 de noviembre de 2026

## Alcance
Aplicación pública ZTATTUZ sobre el proyecto compartido Atlantic League. Cambios limitados a la PWA y su verificación de despliegue. No hay migraciones, cambios de RLS, cuentas, credenciales del gimnasio, proyectos Supabase, servicios críticos ni actualizadores del escritorio.

## Cambios
- Identidad central en `league/web/src/brand.mjs`; logo oficial, acceso, encabezado, instalación, título, manifest, Apple Touch Icon, favicon, iconos 192/512 y maskable.
- Acceso con Usuario/Contraseña, contraseña oculta y control Mostrar/Ocultar. Se mantiene `signInMember` y su transporte/autenticación existentes.
- Tema negro/blanco oscuro por defecto; se conserva la preferencia de apariencia del dispositivo. Firma discreta solicitada al pie.
- Agenda cronológica directa; sin búsqueda, fecha, filtros, pasadas, solo reservas ni actualización redundante. Se excluyen estados no publicados, privados, cancelados, fechas inválidas y vencidos. Estado vacío de ZTATTUZ.
- Los eventos informativos no tienen botones de administración ni reserva. Las clases programadas conservan su reserva/cancelación y cupos cuando corresponde.
- La acción existente Renovar membresía abre el contacto oficial +57 313 858 5683 con borrador; no se envía el mensaje automáticamente ni se agrega otro botón.
- Inicio sin tarjetas vacías redundantes; fechas ausentes se muestran Por confirmar. Rutinas, avisos, perfil y saldos siguen usando las lecturas existentes.
- Safe areas, áreas táctiles y navegación inferior conservadas. Caché versionada por todos los recursos, incluidos logo/iconos y worker; actualización explícita y exclusión de API/autenticación/datos personales.
- Iconos/branding con revalidación HTTP; al instalar un caché nuevo se evita reutilizar versiones viejas del caché HTTP.

## Archivos principales
`league/web/src/{brand.mjs,BrandIdentity.tsx,Login.tsx,Agenda.tsx,agenda-policy.mjs,main.tsx,PwaEntry.tsx,EventCard.tsx,RenewMembership.tsx,Routines.tsx,api.ts,storage.ts,style.css,service-worker.js}`.
`league/web/{index.html,package.json,scripts/build-brand.mjs,scripts/build-pwa.mjs,public/manifest.webmanifest,public/_headers,public/icons/*,public/branding/*,branding/*}`.
Pruebas en `league/web/tests/`; comprobaciones y entrega temporal cifrada en `league/deploy/{verify-cloudflare.mjs,authorize-cloudflare.mjs}`.

## Validaciones ejecutadas
- 59/59 pruebas web aprobadas: acceso existente y aislamiento de cuentas, SQL/RLS local, entrega administrativa, reservas/eventos, renovación/WhatsApp, saldos, configuración/CORS, instalación, worker y deduplicación de lecturas.
- TypeScript, Vite y generación del worker aprobados. Sin nuevas dependencias.
- Nueva prueba confirma que cambiar sólo el logo o el worker cambia la versión del caché.
- Navegador real local: acceso, Mostrar/Ocultar, saludo y membresía sin fechas inventadas, enlace exacto de renovación, agenda, ocultación de borradores/privados/cancelados/vencidos, reserva habilitada sólo en clase, rutina expandible, avisos, perfil y tema claro/oscuro.
- 320, 390 y 1280 px: sin desbordamiento horizontal en las pantallas revisadas; navegación inferior y estado vacío correctos. Sin errores de consola durante la aceptación.
- La aceptación de pantallas autenticadas usó transporte en memoria aislado mediante configuración de Vite exclusiva de pruebas. No creó ni modificó registros reales. Los fixtures no se incluyen en el bundle de producción.
- APIs, endpoints, IDs, claves públicas y patrón de consultas conservados; no se agrega polling ni peticiones de branding.
- Autoprueba de la entrega cifrada de autorización de despliegue aprobada. La clave privada permanece fuera del repositorio.

## Problemas resueltos y límites
La ejecución se interrumpió y dejó una copia de recuperación en `docs/recovery/`. Se recuperaron los archivos y PNG originales. Se corrigieron los adaptadores de pruebas tras extraer componentes, un conflicto de nombres en volúmenes sin distinción de mayúsculas y la invalidación del caché por cambios sólo de iconos.
Vite conserva una advertencia no bloqueante por el tamaño del bundle principal (~525 kB antes de gzip), comparable al anterior (~522 kB). No se cambió la arquitectura ni se añadieron dependencias para esta actualización.

La instalación física desde iPhone/Android y un acceso real de socio con sus credenciales no se acreditan con las pruebas locales. El mecanismo de autenticación existente está cubierto por sus regresiones y no fue cambiado. La habilitación de nuevos socios conserva la configuración actual del servidor; no se amplió el acceso por este cambio visual.
Los nombres/iconos de accesos ya instalados pueden depender de cuándo el sistema operativo actualice el manifest.

## Build y despliegue
Build local aprobado. El despliegue se realiza con el workflow existente de Cloudflare después de sus pruebas, build y validación del paquete. El resultado observado se documenta a continuación.

## Resultado confirmado del despliegue
- Publicada: https://atlantic-league.atlanticsoftware11.workers.dev/
- Commit de aplicación: `2224ef82aaaa04b058129202fa9b57de8edb6ae8`.
- Versión de Cloudflare: `773eabe2-0221-4da5-800b-ff63976b5cd8`.
- Tres workflows aprobados: [League Cloudflare release](https://github.com/manuAA11/Atlantic-Software/actions/runs/46492700407), [League member PWA](https://github.com/manuAA11/Atlantic-Software/actions/runs/46492700538) y [Atlantic League isolated validation](https://github.com/manuAA11/Atlantic-Software/actions/runs/46492700703).
- El workflow repitió las 59 pruebas, build y comprobación del paquete; publicó la versión y verificó por HTTPS sus recursos, metadatos, rutas, CORS y exigencia de autenticación. La sesión temporal del publicador terminó correctamente.
- Verificación adicional en el sitio real con la sesión existente: identidad ZTATTUZ y Apple title, actualización explícita sin perder sesión, membresía, agenda vacía, rutinas, avisos y perfil cargados sin errores. No se escribieron datos de prueba ni se modificaron las solicitudes/avisos existentes.
- La prueba de recuperación de sesión real queda acreditada. La introducción de credenciales desde cero contra producción y la instalación física en iPhone/Android siguen pendientes; no se confunden con la aceptación local.
- Resumen estructurado: `evidence/ztattuz-mobile-20261130/release.json`.

El punto de recuperación anterior queda como historial de la interrupción; esta entrega lo reemplaza como estado actual.
