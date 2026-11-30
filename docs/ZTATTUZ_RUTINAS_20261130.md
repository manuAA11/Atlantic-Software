# ZTATTUZ — rutinas del gimnasio (30 de noviembre de 2026)

## Resultado
La pantalla muestra únicamente las rutinas activas que administración publica para el gimnasio desde el computador. El socio abre cada rutina para consultar ejercicios, series, repeticiones, descansos e indicaciones. No se ofrecen controles para crear, editar, asignar o borrar desde el móvil.

Se retiraron Mis planes asignados, el catálogo independiente de Ejercicios y su buscador. El acceso de Inicio también pasa a llamarse Rutinas del gimnasio.

## Limpieza solicitada
El usuario confirmó que los registros actuales no eran rutinas reales y pidió borrarlos.
Se revisaron las relaciones de la base y se eliminaron las dos rutinas de prueba identificadas de ZTATTUZ y sus tres ejercicios asociados. La transacción estuvo limitada al gimnasio, IDs y nombres revisados; comprobó que no hubiera ejercicios de otros gimnasios afectados. No había referencias externas a las rutinas. Se verificó que quedaron cero rutinas, cero ejercicios propios y cero rutinas publicadas de ZTATTUZ.

No se eliminó la biblioteca compartida de ejercicios del motor administrativo. Se dejó de cargar y mostrar en el móvil. No se modificaron esquema, RLS, autenticación, membresías, clientes ni control de acceso.

## Consultas
Antes, una carga de esta pantalla solicitaba gym.routines, gym.templates y gym.catalog. Ahora solicita únicamente gym.templates para el gym_id actual. Es una reducción de tres lecturas de contenido a una por carga; no equivale a eliminar las comprobaciones existentes de sesión y autorización.
La proyección existente filtra gym_id y active; no se agregan peticiones de detalle al desplegar una tarjeta, polling ni cachés de datos personales.

## Validación
- 66/66 pruebas web aprobadas, incluidas cuatro regresiones de la nueva pantalla y su carga única.
- TypeScript, Vite y generación de la PWA aprobados; sin dependencias nuevas. Se conserva la advertencia no bloqueante de tamaño del bundle, que se redujo ligeramente.
- Navegador con transporte local en memoria: rutina publicada desplegable, ejercicios/series/repeticiones/descansos/indicaciones, estado vacío, ausencia de buscador/catálogo/planes asignados, sin errores de consola ni desbordamiento a 320/1280 px.
- El bundle de producción no incluye los fixtures de aceptación.
- Los ejemplos locales no se insertaron en producción.

## Archivos
league/web/src/Routines.tsx, league/web/src/main.tsx, league/web/tests/routines.test.mjs, league/web/tests/render-component.mjs, league/web/tests/ui-api.ts, league/deploy/verify-cloudflare.mjs y league/deploy/authorize-cloudflare.mjs (entrega temporal cifrada de publicación).
El resto de la aplicación y el backend conservan su funcionamiento.

## Publicación
Publicación y comprobación del sitio público completadas; ver el resultado confirmado al final.

## Ajuste de verificación
La primera publicación terminó correctamente, pero el verificador recibió temporalmente la página HTML de la versión anterior en un edge de Cloudflare. El navegador confirmó la pantalla nueva en producción. Se corrigió el verificador para esperar el nombre exacto del bundle generado por el build, con reintentos acotados; se agregaron tres regresiones para no aceptar una versión vieja sólo porque conserva el mismo título.

## Publicación confirmada
- Sitio: https://atlantic-league.atlanticsoftware11.workers.dev/rutinas
- Commit verificado: `30da39e8e706a0668472d13aaad41ac563ed1e7e`.
- Versión Cloudflare: `b630a11e-3f8c-46dc-9bf2-907fd3e8fffe`.
- Publicación y verificación HTTPS: https://github.com/manuAA11/Atlantic-Software/actions/runs/46498289511
- Pruebas PWA: https://github.com/manuAA11/Atlantic-Software/actions/runs/46498289505
- Validación aislada: https://github.com/manuAA11/Atlantic-Software/actions/runs/46498289381
- Los tres workflows terminaron aprobados. El pipeline ejecutó 66 pruebas y build, publicó y verificó el bundle exacto. La sesión temporal del publicador terminó correctamente.
- En la aplicación real se confirmó Rutinas del gimnasio con el estado vacío, sin planes asignados ni catálogo/buscador, sin errores y conservando la sesión.
- Después de la limpieza se verificaron cero rutinas, cero ejercicios propios y cero plantillas activas de ZTATTUZ.
- Resumen estructurado: `evidence/ztattuz-routines-20261130/release.json`. No se publican capturas de sesiones reales como evidencia externa.
