# Verificar la alerta roja en Brave

Esta prueba comprueba la cadena real **Brave → DNS de Windows → gateway GuardDNS → Apache → blocked.php**.

## Antes de empezar

- XAMPP Apache y MySQL deben estar activos.
- FastAPI y el gateway deben estar ejecutándose.
- La base `guarddns_demo` debe tener el esquema actualizado (`database/schema.sql` o `database/migrate_v2.sql`).
- El gateway debe tener las claves configuradas.
- Guarda la configuración DNS original de Windows antes de modificarla.

## Diferencia entre 5353 y 53

El puerto 5353 sirve para consultas manuales con `test_dns.py`. Brave utiliza el DNS configurado para Windows, que consulta por el puerto estándar 53. Por tanto, una respuesta correcta en `test_dns.py` no demuestra todavía que Brave esté usando GuardDNS.

## Prueba

1. Ejecuta PowerShell como administrador.
2. Detén el gateway si está escuchando en 5353.
3. Inicia el gateway con `GUARDNS_DNS_HOST=127.0.0.1` y `GUARDNS_DNS_PORT=53`.
4. En el adaptador IPv4 de Windows configura temporalmente el servidor DNS como `127.0.0.1`.
5. Desactiva temporalmente la opción **Usar DNS seguro** de Brave (DoH).
6. Ejecuta `ipconfig /flushdns`.
7. Abre con `http://` un dominio de laboratorio que esté realmente bloqueado por GuardDNS.
8. Comprueba que aparece la pantalla de bloqueo con el dominio y, si el registro pudo guardarse, puntaje, antigüedad RDAP y motivos.
9. Comprueba en phpMyAdmin que la decisión aparece en `analyses`.
10. Restaura el DNS original del adaptador, detén el gateway y restaura la opción DNS seguro de Brave.

## Interpretación

- **403 en `blocked.php`:** esperado. Es la respuesta HTTP de la pantalla de advertencia.
- **Error 500:** revisa `C:\xampp\apache\logs\error.log`, `mod_rewrite`, `AllowOverride All` y `pdo_mysql`.
- **Alerta sin puntaje:** la pantalla funciona, pero la bitácora aún no pudo recuperar la decisión; revisa MySQL, las columnas nuevas y `GUARDDNS_LOG_API_KEY`.
- **El navegador abre el sitio real:** comprueba que Windows apunta a `127.0.0.1`, que el gateway está en el puerto 53, que DoH está desactivado durante la prueba y que el dominio de laboratorio sí está clasificado como bloqueado.
- **Error de certificado en HTTPS:** comportamiento esperado de una redirección DNS sin interceptación TLS. No introduzcas datos ni intentes ignorar el certificado.

No mantengas DNS `127.0.0.1` configurado cuando el gateway esté detenido: el equipo podría quedarse sin resolución DNS.
