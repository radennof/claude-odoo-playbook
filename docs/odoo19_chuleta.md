# Chuleta Odoo 19 para la carga (contactos, inmuebles, facturas, pagos, cuadre)

Consultado el **02/12/2026**. Etiquetas: **[V]** verificado en doc oficial 19.0 o código de la rama 19.0 (URL en §9); **[S/C]** sin confirmar (conocimiento previo o inferencia; probar en 1 fila antes de lanzar el lote). Código en `herramientas/odoo/` (`odoo_client.py`, `ejemplos_api.py`; sin probar contra un Odoo 19 real).

## 0. Lo esencial (si solo lees esto)
1. API vigente: **JSON-2** `POST /json/2/<modelo>/<método>` con `Authorization: bearer <API key>`. XML-RPC (`/xmlrpc/2`) y JSON-RPC (`/jsonrpc`) están **deprecados**, retirada prevista en Odoo 22 (otoño 2028) [V].
2. Cada llamada JSON-2 = **1 transacción SQL propia** [V]: no hay «rollback de todo el lote». Diseñar la carga **idempotente** (ID externo) y por lotes.
3. Multiempresa: poner `company_id` en cada registro y `context={"allowed_company_ids":[id]}` por llamada; **diario, impuestos y cuentas son por empresa** [S/C salvo lo marcado].
4. Facturas: crear en borrador (`create` con `state='posted'` está prohibido [V]) y publicar con `action_post`.
5. Cuadre con banco: hacerlo en Python (importe+partner+referencia+fecha) y entregar tabla; la conciliación nativa por API es incierta (§5).

## 1. Arrancar, crear base, instalar módulos (CLI) [V: odoo.com/documentation/19.0/developer/reference/cli.html]
| Qué | Comando |
| - | - |
| Instalar al arrancar | `odoo-bin -d BASE -i account,l10n_es --stop-after-init` (`-i` exige `-d`) |
| Actualizar | `-u modulo` o `-u all` (exige `-d`) |
| Sin demo | `--without-demo` (en 19 es el valor por defecto) |
| Crear base | `odoo-bin db init BASE [--with-demo] [--force] [--country ES] [--language es_ES] [--username admin --password admin]` |
| Instalar tras crear | `odoo-bin module install m1 m2` (la base ya debe existir); `module upgrade` |
| Filtro de bases | `--db-filter REGEX` (`%h` host, `%d` subdominio) |
| Puerto / config | `--http-port 8069` (`-p`); `-c fichero.conf` o env `ODOO_RC` |
| Sin web | `--no-http` |
| Shell ORM | `odoo-bin shell -d BASE [--shell-file x.py]`; **hace rollback al salir salvo `env.cr.commit()`** |

## 2. API externa
**JSON-2 [V]** (odoo.com/documentation/19.0/developer/reference/external_api.html):
- URL `/json/2/<modelo>/<método>`, cabeceras: `Authorization: bearer KEY`, `Content-Type: application/json; charset=utf-8`, `X-Odoo-Database` (solo si hay varias bases y el dbfilter no usa el host), `User-Agent` recomendado.
- Cuerpo JSON: `ids` (vacío en métodos `@api.model`), `context` (opcional), y los parámetros del método **por nombre**.
- API key: Preferencias → Seguridad de la cuenta → Nueva clave API (descripción y duración obligatorias, máx. 3 meses; se ve una sola vez). Programática: `res.users.apikeys.generate`. **No guardarla en ficheros**: variable de entorno o `getpass`.
- Migración desde XML-RPC: `/web/version` sustituye a `version()`; ya no hace falta uid; argumentos por nombre.
- La doc **no** menciona `allowed_company_ids` [V: ausencia]; `context` es un dict libre → usar `{"allowed_company_ids":[id]}` (comportamiento estándar del ORM) [S/C en JSON-2].
- Errores: HTTP 4xx/5xx con un objeto JSON `name, message, arguments, context, debug` [V: doc JSON-2]; `odoo_client.py` imprime el cuerpo.
- Si la base solo tiene `admin/admin` y no se puede crear API key por UI: crearla por shell o `res.users.apikeys` (generate exige permiso Ajustes salvo `base.enable_programmatic_api_keys`) [V]. XML-RPC con `xmlrpc.client` (uid+password) sigue funcionando en 19 como plan B [V: deprecado, no retirado].

Ejemplos (cuerpo JSON de cada llamada; ver `odoo_client.py`):
```
res.partner/search_read   {"domain":[["ref","=","C001"]],"fields":["id","name","vat"],"limit":1}
res.partner/create        {"vals_list":[{"name":"Ana","is_company":false}], "context":{"allowed_company_ids":[2]}}   -> [id]
res.partner/write         {"ids":[7],"vals":{"phone":"600"}}
res.partner/load          {"fields":["id","name","vat"],"data":[["__import__.p1","Ana","ESB123"]]}
```
- `create(vals_list)` toma **lista** de dicts en 17+ [S/C en 19, es lo coherente con la firma estándar].
- `load(fields, data)` [V: `@api.model def load(self, fields, data)`, data = matriz de **cadenas**, devuelve `{'ids': [...]|False, 'messages': [...], 'nextrow'}`]. Si hay un error, `ids=False` y no se carga ese lote. Columna `id` = ID externo (hace alta o actualiza); many2one por `campo/id` (ID externo) o `campo` (nombre) [S/C: es el comportamiento de «Importar»; la doc ORM 19 no lo describe]. Para cargas complejas (facturas con líneas) `load` admite filas hijas con columna `invoice_line_ids/...`; es frágil → preferir `create` con comandos.
- Comandos x2many en JSON: `[0,0,{vals}]` crear, `[4,id]` enlazar, `[6,0,[ids]]` sustituir [S/C: forma tupla clásica, `Command` solo se documenta como clase].

**Idempotencia (no duplicar al relanzar):**
1. ID externo en `ir.model.data` (`module='__import__'`, `name='fra_123'`, `model`, `res_id`): `upsert()` en `odoo_client.py`. 2. Clave de negocio: `res.partner.ref`/`vat`, `product.default_code`, `account.move.ref`+`partner_id`. 3. Pasar siempre un lote entero por la misma función que primero busca. Registrar en un CSV de log id_origen→id_odoo.

## 3. Inmuebles: 3 opciones (comparación) [conclusión = propuesta de Claude]
Hecho [V]: el repositorio `odoo/odoo` 19.0 **no** trae módulo de inmuebles/alquiler (los que salen son de apps.odoo.com, de terceros: Pronexo, Leapai, Property Leasing de pago, «Real Estate Operations» solo Enterprise). El «estate» del tutorial es un ejemplo de desarrollador, no un módulo de producción. `sale_subscription`: Enterprise [S/C].
| Opción | Cómo | Pros | Contras |
| - | - | - | - |
| **A. Contacto/cuenta analítica por inmueble** | 1 `account.analytic.account` por inmueble (plan «Inmuebles»), puesta en las líneas de factura (`analytic_distribution`) | Informe de rentas por inmueble con analítica estándar (`account.analytic.line`); sin código | Analítica por empresa/plan; la dirección y datos del inmueble no tienen dónde vivir; `analytic_distribution` es JSON `{"<id>":100}` [S/C] |
| **B. `product.product` tipo servicio por inmueble** | `default_code`=id inmueble, `list_price`=renta, `name`=dirección | La más rápida: la línea de factura lleva `product_id`; se agrupa y filtra por producto en Facturación → Análisis; sin dependencias | Es un «producto», no un inmueble; atributos extra (m², referencia catastral) van en la descripción |
| **C. Modelo propio o campos Properties** | `fields.Properties` (definición en un padre) o módulo mínimo custom con `x_inmueble` | Datos de inmueble reales; informes por campo | Requiere crear modelo/campos (Studio no está en Community) y código; más tiempo; Properties por API: sin confirmar |
**Recomendación (propuesta de Claude):** B como primera versión (+ A si se necesita reparto «por inmueble»). En README: C como evolución real. Dato del inmueble ↔ contacto propietario/inquilino: campo `ref`/`comment` del partner o línea de factura.

## 4. Facturas de cliente (`account.move`, `move_type='out_invoice'`)
Campos [V, código 19.0]: `move_type` (req.), `partner_id`, `journal_id` (req.; **debe ser diario `sale`**, si no: «Cannot create a sale document in a non sale journal»), `invoice_date`, `date` (req.; para facturas viene de `invoice_date or date`), `invoice_date_due` (calculada del plazo de pago; asignable), `invoice_payment_term_id`, `invoice_line_ids`, `currency_id` (del diario/compañía), `ref`, `payment_reference`, `fiscal_position_id`, `company_id` (**del diario**), `state` (draft/posted/cancel), `payment_state` (not_paid, in_payment, paid, partial, reversed, blocked, invoicing_legacy).
- `create` con `state='posted'` → UserError «crea borrador y publícalo» [V]. Publicar: `POST account.move/action_post {"ids":[..]}` (la firma no se vio en el código; es el método de botón estándar [S/C]).
- **Numeración** [V sequence_mixin]: se asigna al publicar. Se puede fijar `name` a mano si coincide con el formato del diario (p. ej. `INV/2025/00001`) **y su año/mes coincide con la fecha**; si no: «date isn't aligned with the existing sequence number». Consecuencia: si el Excel trae numeración histórica, o bien se conserva en `ref` (recomendado) o se carga **en orden cronológico** y por diario. El reinicio (anual, mensual, nunca) se deduce del último número.
- Líneas: `{"product_id":..,"name":..,"quantity":1,"price_unit":..,"tax_ids":[[6,0,[id]]]}`. Si no se manda `tax_ids`, Odoo pone los impuestos por defecto del producto/compañía (¡cuidado!: para alquiler de vivienda debe ser exento).
- **Impuestos l10n_es (CSV 19.0, `account.tax-es_common_mainland.csv`, leído el 02/12/2026) [V]**. Ojo: `name` y `description` son **traducibles** (`account_tax.py` 19.0; columnas `name@es` y `description@es` del CSV): con el usuario en español, un filtro en inglés no encuentra nada.

  | Plantilla | `name` (en_US) | `name` (es) | `description` (en_US) | `description` (es) | `amount` |
  | - | - | - | - | - | - |
  | `s_iva21s` | `21% S` | `21% S` | VAT 21% (services) | IVA 21% (Servicios) | 21 |
  | `s_iva21b` | `21% G` | `21% B` | VAT 21% (goods) | IVA 21% (Bienes) | 21 |
  | `s_iva0_nsd` | `0% EXEMPT Art.20` | `0% Exent Art.20` | VAT Exempt (Art. 20) | IVA Exento Art.20 | 0 |
  | `s_irpf19a` | `19% WH lease` | `19% Ret Arrend` | 19% Withholding (leases) | Retenciones a cuenta 19% (Arrendamientos) | −19 |

  También hay retenciones de arrendamiento del 19,5 % (`s_irpf195a`), 20 % (`s_irpf20a`) y 21 % (`s_irpf21a`); **no hay 15 % de arrendamientos**. El exento del art. 20 es el que corresponde al alquiler de vivienda; **la elección fiscal la decide el asesor fiscal**. **Cómo buscarlos (decisión del pack):** `company_id` + `type_tax_use` + `amount` + `description ilike` en inglés, **con `context={"lang":"en_US", "allowed_company_ids":[id]}`**, y exigir 1 resultado. Motivo: el importe solo no basta (hay 2 de venta al 21 %: servicios y bienes); con `lang=en_US` el ORM compara con el texto en inglés sea cual sea el idioma del usuario (así desde Odoo 16; en 19, comprobar con 1 búsqueda [S/C]); el ID externo (`ir.model.data`, nombre terminado en `account_tax_template_s_iva21s`) sería más estable, pero su prefijo por empresa no se ha comprobado en 19 [S/C]. Ver `tax_id()` en `ejemplos_api.py` (probado contra el servidor falso, no contra Odoo).
- Errores típicos: sin diario de ventas en esa empresa (no se instaló plan contable) · `tax_ids` de otra empresa («Incompatible companies») · partner de otra empresa si tiene `company_id` ≠ · fecha en periodo bloqueado (`fiscalyear_lock_date`, `sale_lock_date`, `tax_lock_date`, `hard_lock_date` en `res.company` [V]; error «You cannot add/modify entries prior to…») · `invoice_date` vacío (se usa hoy → fecha equivocada) · importes en céntimos mal redondeados · nombre/secuencia incoherente con la fecha · Verifactu/TicketBAI/SII son módulos `l10n_es_edi_*` **opcionales** (no se instalan solos) [V]: no deben interferir.

## 5. Pagos, extractos y conciliación
- **Pagar facturas**: wizard `account.payment.register` [V código 19.0]. Se crea con contexto `active_model='account.move'`, `active_ids=[...]`; campos `payment_date`, `amount`, `journal_id`, `communication` (memo), `payment_method_line_id`, `group_payment`; `action_create_payments()` crea, **publica y concilia** los pagos; con `dont_redirect_to_payments` en contexto devuelve `True`. Con JSON-2 (cada llamada transacción aparte) `create` del wizard y luego `action_create_payments` con `ids=[wid]` y **el mismo contexto**: ver `herramientas/odoo/ejemplos_api.py` [la mecánica transient→JSON-2 es S/C].
- **Cambios vs 16-18 [V]**: `account.payment.state` ahora `draft/in_process/paid/canceled/rejected` (antes draft/posted/cancel); el campo del texto es `memo` (en el asiento sigue `ref`) [V código; fecha del cambio S/C]. Tras `action_post` el pago queda `in_process`. **Factura en Community** [V: `account_move.py` 19.0, `_get_invoice_in_payment_state()` devuelve `'paid'`]: al conciliarle el pago (lo hace `action_create_payments`) pasa a `payment_state='paid'`. El estado intermedio `in_payment` solo existe con el módulo de contabilidad de Enterprise (`account_accountant`, ausente del repositorio 19.0). Comprobar con 1 factura qué edición hay en la máquina.
- **`account.bank.statement.line`** [V]: campos `journal_id`, `date`, `payment_ref`, `amount`, `partner_id`, `statement_id` (opcional), `is_reconciled`, `amount_residual`. `create` genera y **publica** su asiento (liquidez + contrapartida en cuenta de **suspenso** del diario; error si el diario no tiene cuenta de suspenso). `account.bank.statement` sigue existiendo: `name`, `date`, `balance_start`, `balance_end`, `balance_end_real` **calculados y almacenados**, `line_ids`, `is_complete`, `is_valid` [V]. No hace falta crear extracto: bastan líneas (`statement_id` vacío) [V: campo no obligatorio].
- **Importar extractos** (UI): la doc 19 lista CAMT.053, CSV, XLSX, OFX, QIF, CODA; qué formatos son Enterprise o Community: **sin confirmar** (no hay `account_bank_statement_import_*` en el repo comunitario visible, listado truncado). Por API: crear líneas con `create` o `load` (más fiable que depender del importador).
- **Conciliar por API** (línea de extracto ↔ factura): **sin confirmar**. El widget de conciliación y sus métodos viven probablemente en Enterprise (`account_accountant`), no en el código comunitario leído. Opción más segura: (1) cargar líneas de banco; (2) emparejar en Python; (3) crear pagos con `payment_date` = fecha bancaria y `communication` = referencia del banco; (4) informe de diferencias. Reglas de emparejado nativas (doc 19): sin partner por referencia de factura/pago; con partner por importe exacto → con descuento → importe en el texto. Se pueden replicar.

## 6. Informes
- `read_group` está **deprecado** (18.2) → `_read_group` (privado; `(domain, groupby, aggregates, having, offset, limit, order)`, agregados `'campo:agg'`, p. ej. `'amount_total:sum'`) y **`formatted_read_group`** para API pública [V changelog ORM; firma de `formatted_read_group` S/C].
- **Antigüedad de saldos** (Aged Receivable): el informe «bonito» es de Enterprise [S/C]. Alternativa: `account.move.line` con `account_type='asset_receivable'`, `reconciled=False`, `parent_state='posted'`, suma de `amount_residual` por tramos de `date_maturity` (código `antiguedad_saldos()`); o SQL de solo lectura: `SELECT partner_id, SUM(amount_residual) FROM account_move_line WHERE account_id IN (SELECT id FROM account_account WHERE account_type='asset_receivable') AND NOT reconciled AND parent_state='posted' AND company_id=:c GROUP BY 1` (nombres de columnas S/C: comprobar con `\d account_move_line`; rol de solo lectura en PostgreSQL, nunca escribir).
- **Facturado vs cobrado**: facturado = `amount_total` de `out_invoice` posted; pendiente = `amount_residual`; cobrado = total − residual (o suma de `account.payment` `payment_type='inbound'`). Por mes: `invoice_date:month`.

## 7. Localización española y multiempresa
- `l10n_es` instala plan PGCE 2008 e impuestos; paquetes: **`es_pymes`**, `es_full`, `es_assec`, `es_coop_pymes`, `es_coop_full` (+ `es_common*`) [V: ficheros `data/template`]. Cargar en cada empresa: `account.chart.template.try_loading(template_code, company, install_demo=False, force_create=True)` [V]; solo administrador (`is_system`), carga recursiva a empresas hijas; **si la empresa ya tiene apuntes puede borrarlos al recargar** [V: «unlinks existing moves»]. Por API JSON-2 el nombre sin guión bajo es público [V]; la llamada concreta es S/C.
- Cada empresa: sus diarios (ventas, banco), impuestos, cuentas, secuencias. Contactos y productos: `company_id` vacío = compartidos. Selector de empresa en la UI = `allowed_company_ids`. Bloqueos: ver §4.

## 8. Errores de carga masiva y checklist
Errores: campos obligatorios (`name`, y `journal_id`/`company_id` en move) · many2one por nombre ambiguo/duplicado (usar ID externo) · fechas ISO `YYYY-MM-DD` (no `dd/mm/yyyy`) · decimales con punto, sin separador de miles · UTF-8 (BOM del CSV de Excel: `utf-8-sig`) · NIF inválido (base_vat puede rechazar: limpiar o dejar `vat` vacío y anotar) · lotes de 100-500 filas y reintento por fila si falla el lote · cada llamada = su transacción [V] · `load()` devuelve `messages` (revisarlos siempre) · no cargar a ciegas en la base «buena»: probar con 5 filas · NaN de pandas → `False`/omitir (no `"nan"`).
Checklist posterior (guardar salida en README): 1) conteo partners/inmuebles/facturas por empresa = filas del Excel (menos descartes justificados); 2) suma `amount_untaxed` y `amount_total` por empresa y por mes = suma Excel (tolerancia 0,01); 3) facturas en `draft` = 0; 4) duplicados por `ref`/`vat`; 5) `amount_residual` total = pendiente según Excel; 6) pagos cargados: suma = cobrado Excel; 7) facturas sin impuesto o con impuesto distinto del esperado; 8) muestreo de 5 facturas abiertas en la UI.

## 9. Fuentes (consultadas 02/12/2026)
- Doc API JSON-2: https://www.odoo.com/documentation/19.0/developer/reference/external_api.html (leído vía fuente rst en github.com/odoo/documentation 19.0)
- Doc CLI: https://www.odoo.com/documentation/19.0/developer/reference/cli.html (fuente `content/developer/reference/cli.rst`)
- ORM changelog: github.com/odoo/documentation/blob/19.0/content/developer/reference/backend/orm/changelog.rst
- Código 19.0: `odoo/orm/models.py` (`load`, `_read_group`), `addons/account/models/{account_move,account_payment,account_bank_statement,account_bank_statement_line,sequence_mixin,chart_template,company}.py`, `addons/account/wizard/account_payment_register.py`, `addons/l10n_es/data/template/account.tax-es_common_mainland.csv`
- l10n_es: https://www.odoo.com/documentation/19.0/applications/finance/fiscal_localizations/spain.html · Conciliación: .../accounting/bank/reconciliation.html · Importar extractos: .../accounting/bank/transactions.html
- Apps de terceros de inmuebles: apps.odoo.com/apps/modules/19.0/ (búsqueda)
**Limitación de la consulta:** el lector web trunca ficheros grandes (`account_move.py` solo 200 k de 370 k leídos; `action_post/_post` no vistos). Nada de esto se ha ejecutado contra Odoo 19.
