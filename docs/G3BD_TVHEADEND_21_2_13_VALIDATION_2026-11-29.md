# G3BD — Tvheadend 21.2.13

Fecha de consolidación: 2026-11-29

## Objetivo

Integración de grabaciones en dispositivos USB conectados directamente
al decodificador KodiELEC/CoreELEC, manteniendo la gestión DVR local
de Tvheadend y la integración de grabaciones mediante Kodi PVR/HTSP.

## Entorno de referencia

- KodiELEC / CoreELEC 21.2.5 Omega.
- Tvheadend 4.3, PKG_REV=13.
- Addon generado: service.tvheadend43 21.2.13.
- Amlogic-ng.arm: compilación y pruebas funcionales en MASTER.
- Amlogic-ne.aarch64: compilación y empaquetado verificados.
- Almacenamiento persistente del sistema: /storage.
- Montajes de USB: /var/media/<volumen>.
- USB de laboratorio: Kingston DataTraveler, FAT32.

## Parches consolidados

12. tvheadend43-12-g3bb-iptv-icon-refresh.patch
    Actualización de iconos IPTV.

13. tvheadend43-13-g3bd-usb-recording.patch
    Grabación USB, comprobaciones de seguridad y protección DVR.

14. tvheadend43-14-g3bd-usb-auto-selection.patch
    Selección automática del volumen USB adecuado.

15. tvheadend43-15-g3bd-usb-manual-delete.patch
    Borrado manual de grabaciones USB desde Kodi con validaciones.

16. tvheadend43-16-g3bd-usb-htsp-visibility.patch
    Visibilidad dinámica de grabaciones USB mediante HTSP.

Los parches se conservan individualmente para trazabilidad.

## Arquitectura de almacenamiento

La selección de almacenamiento USB verifica los montajes de
/proc/self/mountinfo y la topología física mediante /sys/dev/block.

Los destinos de grabación USB se seleccionan dentro de /var/media,
con verificaciones de escritura y espacio disponible.

Las operaciones sobre archivos de grabación utilizan mecanismos de
verificación de montaje y de identidad de volumen.

El archivo oculto .tvheadend-volume-id identifica lógicamente
el volumen para la asociación segura de grabaciones.

La versión 21.2.13 utiliza eventos HTSP para ocultar entradas
DVR de USB ausentes y volver a publicarlas al reconectar el
volumen correspondiente.

## Pruebas funcionales comunicadas por el MASTER

- Selección y grabación automática en USB: PASS.
- Grabaciones internas: PASS.
- Borrado manual de grabaciones USB desde Kodi: PASS.
- Desconexión de USB y ocultación en Kodi: PASS.
- Reconexión y recuperación sin reinicio: PASS.
- Reconexiones repetidas sin duplicados: PASS.
- Reinicio de Tvheadend y recuperación posterior: PASS.

Estas validaciones corresponden al MASTER Amlogic-ng,
no al hardware Amlogic-ne.

## Auditorías P152D135A / P152D135B

- Parches 12–16 identificados.
- Revisión 13 verificada.
- ZIP NG y NE generados.
- Arquitectura ELF validada: NG=ARM32, NE=AArch64.
- Integridad y versiones verificadas.
- Sin modificaciones automáticas al MASTER.
- Sin publicación automática.

La comprobación inicial HTSP_DVR_INITIAL_SYNC=FAIL
era un falso negativo de un patrón de búsqueda obsoleto.
La inspección posterior confirmó la estructura de la
sincronización inicial.

## Auditorías P152D135C / P152D135D

MASTER:
- Kernel AArch64.
- Tvheadend activo.
- /storage: ext4.
- USB Kingston: FAT32/vfat montado en /var/media.
- Espacio USB observado: 23.82 GiB libres.
- 17 archivos examinados, ninguno de 3 GiB o más.
- Sin errores detectados por el filtro aplicado
  al registro de Tvheadend en el intervalo examinado.

Código:
- Guardas de errores de escritura y finalización presentes.
- Contador de errores del muxer presente.
- Conservación de errores DVR tardíos presente.
- Comprobaciones de montaje y disponibilidad HTSP presentes.

La auditoría estática no sustituye las pruebas de ejecución.

## Auditoría agrupada G3BD-P152D136

Resultado:
P152D136_RESULT=STATIC_AND_PACKAGE_PASS_WITH_RUNTIME_GAPS

AUDIT_FAILURES=0

- Cinco parches: PASS.
- ZIP NG/NE y arquitectura ELF: PASS.
- Rutas DVR, muxer y HTSP: PASS_STATIC.
- Simulación aislada EFBIG en Linux: PASS.

La simulación EFBIG se ejecutó sobre un archivo temporal
de Ubuntu; no utilizó Tvheadend ni el Kingston del MASTER.

Informe de origen en el equipo Ubuntu:
~/g3bd-p152d136-20261129-193504/REPORT.md

## Integridad de paquetes

Amlogic-ng ARM32:
service.tvheadend43-21.2.13.zip
SHA256:
147d64e4d0c99ccf5f6cbb5bc5fa0baa4eb6b2c8469ef48dcaeddc82a8f39654

Amlogic-ne AArch64:
service.tvheadend43-21.2.13.zip
SHA256:
e384aaebaf403ee373b4a7dc85dc8b258f6d9b9735bc5dbd1511e9c8568983b4

## Limitaciones y pruebas pendientes

1. Validar EFBIG en el proceso real de grabación de Tvheadend.
2. Validar retirada de USB mientras existe escritura activa.
3. Validar comportamiento real del límite de archivo FAT32
   (4 GiB menos un byte).
4. Ejecutar pruebas funcionales en hardware Amlogic-ne.
5. Verificar recuperación ante fallos de energía si se
   requiere garantía de persistencia de escritura.

Los casos pendientes NO se consideran PASS.

## Estado de la revisión

21.2.13: revisión experimental consolidada.

Validación funcional habitual: MASTER Amlogic-ng.
Compilación y paquetes: Amlogic-ng y Amlogic-ne.

No declarar compatibilidad funcional completa de Amlogic-ne
ni resistencia a todos los fallos de almacenamiento.

## Distribución

Esta consolidación no publica ZIP, no hace push y
no instala automáticamente en clientes o MASTER.

La publicación se realizará mediante el procedimiento
habitual de mantenimiento de repositorios KodiELEC.
