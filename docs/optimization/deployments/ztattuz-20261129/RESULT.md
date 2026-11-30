# ZTATTUZ: optimización SQL aplicada
Fecha local: 29 de noviembre de 2026 (America/New_York).
Aplicación registrada en Supabase: 2026-11-30 02:25:37 UTC.

## Resultado
Se aplicó `marketing_idle_gate`, migración `20261130022537`, al proyecto ZTATTUZ `srmquhwpawgipncmvfjf`, por instrucción explícita del usuario de enviar la actualización pendiente.

Comercial `bawrakwhzkxmhmgkczqu` ya tenía instalada esta versión desde la migración `20261126172556`; se inspeccionó sin modificarla. La documentación anterior de sólo propuesta estaba desactualizada respecto a Comercial.

Único objeto funcional modificado: `private.marketing_cron_tick()`. Se omite HTTP cuando todas las funciones/reglas de marketing están apagadas, no hay mensajes QUEUED/PROCESSING y el cron independiente de congelaciones está activo cada minuto en la misma base y bajo el mismo usuario. Cuando alguna condición cambia se conserva el camino original de ejecución.

## Evidencia de verificación
- Preflight remoto: cero features activas, cero reglas activas, cero mensajes QUEUED/PROCESSING.
- Definición anterior MD5: `94a0b9b659ec24a92de06679be30792e`; coincide con la base esperada por el despliegue ya realizado en Comercial.
- Definición instalada MD5: `c46f35e876948c5469c408c33e365eb3`; coincide con Comercial y con el candidato de la rama optimization/supabase-20261126.
- La transacción verifica drift, owner, ACL, security definer, search_path y salud del cron de congelaciones antes de reemplazar.
- Dentro de la misma transacción, la nueva función retornó NULL sin modificar marketing_scheduler_config; ante fallo, la transacción aborta.
- Owner postgres, ACL exclusivamente postgres y search_path vacío conservados.
- Cron automático posterior: marketing y congelaciones completados con éxito a las 02:26:00 UTC.
- Última solicitud HTTP de marketing permaneció en 02:25:00.080913 UTC a las 02:26:15 UTC, mientras el tick de las 02:26 se ejecutó correctamente: omisión real del HTTP vacío comprobada.
- Jobs, intervalos y usuarios preservados: marketing y congelaciones cada minuto, avisos cada cinco minutos y actualización de medianoche.
- Health Advisors posterior sin avisos. Security Advisors conserva exactamente los mismos hallazgos que antes, descontando la hora de observación.

## Alcance y recuperación
`deployment.sql` conserva el SQL exacto aplicado y las verificaciones. `rollback.sql` contiene la definición anterior capturada antes del cambio, con guardas para restaurarla exclusivamente desde el hash instalado esperado. El rollback específico quedó guardado en el repositorio antes de aplicar.

Se conservó una copia de la función, no un respaldo integral recuperable de la base. Tras la autorización explícita de continuar del usuario, se limitó el despliegue a este reemplazo reversible: no se migraron datos, ni se cambiaron tablas, RLS, cron, credenciales, Edge Functions, escritorio, huellas, relé, membresías o pagos. No se efectuó restauración de datos ni se afirma aceptación física del gimnasio.

Las pruebas previas del candidato están registradas en docs/optimization/RELEASE_STATUS.md; la verificación de esta entrega es además remota y transaccional. El error inicial al inspeccionar freeze_complete_due() fue una búsqueda de firma: la función real recibe uuid/bigint con valores predeterminados; se verificó su firma y permiso correcto, sin modificarla.

No se cuantificó ahorro facturado de Egress en GB ni porcentaje. La entrega completa la mejora C1; biometría incremental, índices y demás propuestas siguen fuera de este cambio.
