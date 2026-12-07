# Atlantic Gym 3.8.11 — textos e historial de accesos

Actualización opcional de prueba. Distribución solicitada a un único equipo
autorizado, con filtro privado de Core por identificador de dispositivo, gimnasio,
perfil, canal y arquitectura. No es una publicación general ni aceptación final.

## Cambios

- Encabezados y ayudas más breves en Administración y Recepción.
- Resultado y Motivo separados en las dos tablas de entradas recientes.
- Motivo capturado a partir de la respuesta autoritativa del servidor, después
  de los controles existentes, dentro de la misma transacción de registro.
- Registros antiguos: sólo se interpretan códigos e indicadores conocidos del
  propio evento. Sin evidencia suficiente: «Motivo no registrado».
- No se recalcula el pasado desde la membresía actual, ni se rellenan filas antiguas.
- No se cambia la autorización, consumo, congelación, reloj, huellero ni relé.

## Compatibilidad y despliegue

`ACTUALIZAR_MOTIVO_ACCESO.sql` requiere el enriquecimiento de notas ya instalado.
Se detiene ante una definición inesperada; preserva los wrappers comerciales.
La migración añade un campo nullable y amplía la consulta de Recepción.
El cliente funciona con servidores anteriores mostrando el motivo disponible.

Core admite opcionalmente `signature_metadata.target_device_ids`. Una lista
vacía o malformada no tiene destinatarios; la ausencia del campo conserva las
publicaciones existentes. No cambia licencias ni autorización de dispositivos.
La configuración privada del destino nunca se incluye en fuentes o paquetes.

La validación Windows completa y sus comprobantes siguen siendo obligatorios
antes de distribuir el instalador NO FINAL. La instalación física y la prueba
del lector/relé no se acreditan mediante las pruebas simuladas.
