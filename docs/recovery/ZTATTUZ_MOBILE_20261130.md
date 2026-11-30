> **Estado actualizado:** esta copia es histórica. La actualización ya fue publicada y verificada; consulta [la entrega actual](../ZTATTUZ_MOVIL_20261130.md).

# ZTATTUZ móvil — punto de recuperación (30 de noviembre de 2026)

Estado: **incompleto; no publicado**. El entorno de ejecución se desconectó durante la validación.

`ZTATTUZ_MOBILE_20261130.json` conserva 16 archivos de código preparados sobre `c03953356aabc5df4e20210bafb0a33017daa500`. Son una copia de recuperación de los cambios de interfaz; aún no se han integrado a la aplicación del repositorio. No se modifica producción con este commit.

Preparado: identidad pública configurable ZTATTUZ, acceso Usuario/Contraseña con mostrar contraseña, agenda directa de actividades vigentes publicadas, eliminación de filtros, renovación existente al WhatsApp oficial, tema oscuro negro/blanco, firma discreta, metadatos/manifest y caché estática versionada por todos los recursos.

Los PNG oficiales se generaron y se inspeccionó el ícono de 512 px en el entorno local antes de la desconexión. **No están incluidos en esta copia de recuperación**: recuperarlos del directorio de trabajo o regenerarlos desde el recurso oficial antes de integrar.

Pruebas iniciales: 36 aprobadas de 45; 9 fallos requieren actualizar los adaptadores de renderizado y sincronizar fixtures locales. Se corrigieron los errores de tipado iniciales y el conflicto de nombres Brand/brand, pero no se pudo volver a completar el build. No se acredita validación del navegador, instalación física ni despliegue de esta actualización.

El JSON enumera el alcance, archivos, limitaciones y pasos pendientes. Mantener intactos la autenticación existente, backend, base de datos, RLS, escritorios, membresías y control de acceso. Publicar únicamente después de resolver los fallos y pasar las verificaciones.
