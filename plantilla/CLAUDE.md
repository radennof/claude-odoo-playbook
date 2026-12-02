# Instrucciones para Claude Code (implantación y carga de datos en Odoo 19)

## Forma de trabajar
- Respuestas cortas. Antes de una tarea grande: plan de pocas líneas con criterio de terminado y espera el visto bueno.
- Primero 5 filas y una empresa; luego todo.
- No inventes campos de Odoo: compruébalos con `fields_get`.
- Si algo falla 2 veces con el mismo enfoque, propón otro.

## Verificar
- Cada resultado con el comando ejecutado y su salida; sin salida, «sin verificar».
- Tras cada carga: recuentos y sumas del origen = Odoo, por empresa.
- La carga es idempotente: la segunda ejecución crea 0.

## Odoo
- API JSON-2 (`POST /json/2/<modelo>/<método>`, `Authorization: bearer <clave API>`). XML-RPC solo como plan B.
- Multiempresa: `company_id` en cada registro y `allowed_company_ids` en el contexto.

## Seguridad
- Nunca escribas contraseñas, claves API ni tokens en ficheros, comandos, commits ni en el chat. La clave va en `ODOO_API_KEY`.
