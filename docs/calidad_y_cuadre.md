# Calidad de datos y cuadre de cobros (preparación; 02/12/2026)

Herramientas genéricas en `herramientas/auditoria/` (Python 3 + openpyxl; ejemplos con datos inventados). El cuadre y la validación frente a Odoo se describen aquí como método.
Principio (de la lógica de validación rápida de referencia): la misma magnitud calculada por dos caminos debe coincidir; un comando; si el validador no falla al estropear una cifra, no vale (mutación); tolerancias explícitas en céntimos.

## 1. Checklist de calidad (lo detecta `auditar_excel.py`)
| Cód. | Qué mirar | Cómo |
| - | - | - |
| D01 | Nombres duplicados | normalizado: sin tildes, espacios ni mayúsculas |
| D02 | NIF/CIF duplicado | quitando puntos, guiones y espacios |
| N01 | NIF/NIE/CIF inválido | dígito de control (`ids_es.py`: DNI letra mod 23; NIE X/Y/Z a 0/1/2; CIF suma de pares + impares x2) |
| B01 | IBAN inválido | mod 97 |
| F01/F02/F03 | Fecha imposible (31/02), formatos mezclados (texto ISO + fecha real + dd/mm/aaaa), fin anterior a inicio | `a_fecha()` |
| I01 | Importe como texto, coma/punto (`1.234,56`, `1,234.56`; `1.234` = ambiguo) | `a_importe()` |
| I02/I03 | Negativos (¿abono?), moneda distinta o vacía | |
| V01/V02 | total distinto de base+IVA-IRPF (tol. 0,01 EUR); IVA en vivienda; IVA distinto del 21 % en local; retención distinta del % del contrato | |
| R01-R05 | Inmueble sin propietario; contratos solapados; factura sin cliente; huecos o duplicados de numeración por serie; periodo distinto del mes de la fecha o factura fuera de la vigencia del contrato | |
| S01 | Espacios sobrantes, MAYÚSCULAS/minúsculas | |
| X01 | Referencia rota entre hojas (propietario, inmueble, inquilino, contrato, cliente) | |

A mirar a mano (no automatizado): celdas combinadas, filas de total dentro de los datos, hojas ocultas, fórmulas sin valor guardado (con `data_only=True` salen vacías), mismo inmueble con dos referencias, inquilino que también es propietario, fechas en 1900/1970 (celda vacía mal convertida), códigos postales sin cero inicial.

## 2. Preguntas tipo para la parte (a): qué pasa · dónde · pregunta
Una pregunta de sí/no o un dato; agrupadas por hoja.
| Hallazgo | Ejemplo |
| - | - |
| NIF inválido | 1 NIF no supera el dígito de control · Contactos fila 4 (B1234567A) · ¿Es una errata? ¿Cuál es el correcto? |
| NIF duplicado | Mismo NIF en 2 contactos · Contactos filas 2 y 8 · ¿Es la misma persona? (sí/no) |
| Factura sin cliente | 1 factura sin cliente · Facturas fila 7 (E1-2025-0011) · ¿A quién se emitió? |
| Hueco de numeración | Falta E1-2025-0021 · Facturas · ¿Se anuló o no existe? ¿Hay abono? |
| Contratos solapados | 2 contratos vigentes a la vez en INM-04 · Contratos filas 5 y 8 · ¿El segundo sustituye al primero? ¿Desde qué fecha? |
| Inmueble sin propietario | INM-02 sin propietario · Inmuebles fila 3 · ¿Qué empresa es la propietaria? |
| IVA en vivienda | 3 facturas de vivienda con IVA · ¿Son vivienda (exenta) o hay servicios añadidos? |
| Local sin retención | Local a empresa sin IRPF · ¿El inquilino practica retención? (sí/no) |
| Moneda | 1 factura en USD · ¿Es correcto o error de moneda? |
| Fecha imposible | «31/02/2024» · Contratos fila 7 · ¿Cuál es la fecha de inicio? |
| Periodo | Periodo 2025-07 con fecha de octubre · ¿Qué mes cubre la renta? |
| Importe con coma | «1.234,56» como texto · asumo 1234,56 EUR · ¿Correcto? |


## 3. Cuadre de cobros (método)
**Método.** Debido = facturas (o rentas) por contrato y mes; cobrado = extracto. Todo en céntimos enteros (nunca float). Emparejamiento por pasos, de más a menos fiable; cada línea del banco acaba con `asignado + resto = importe`:
1. Referencia de factura en el concepto (una sola, o varias = cobro agrupado).
2. IBAN + importe exacto + fecha en ventana (-10/+60 días sobre la factura), sin referencia.
3. IBAN + suma exacta de 2 a 4 facturas pendientes (agrupado sin referencia).
4. Importe de una factura posterior: adelanto o desfase.
5. Sin identificar: lista para preguntar.

Antes se apartan comisiones (concepto COMISION/MANTENIMIENTO, hasta 50 EUR), duplicados (misma fecha+importe+IBAN+concepto) y devoluciones (importe negativo o concepto DEVOL/RECHAZ: reabre la factura).
Tolerancias explícitas: `TOL` = 1 céntimo, `GRACIA` = 5 días de retraso sin aviso, `VENTANA`. Cambiarlas es una decisión que se anota.

| Tipo de diferencia | Cómo se ve | Acción |
| - | - | - |
| Impagada | cobrado 0 | reclamar; antigüedad 0-30 / 31-60 / 61-90 / >90 días |
| Cobro parcial | 0 < cobrado < total | reclamar el resto; ¿acuerdo de pago? |
| Parcial = justo el IVA | dif = IVA | pagó solo la base: reclamar el IVA |
| Parcial = IRPF | dif = retención | ¿retención aplicada dos veces? pedir certificado |
| Exceso = IRPF | cobrado - total = retención | pagó sin retener: aclarar con el inquilino |
| Cobro agrupado | 1 línea = varias facturas | asignar y anotar |
| Adelanto | importe de factura futura | imputar al mes que toca |
| Duplicado | línea repetida | devolver o compensar; avisar |
| Devolución | negativo con referencia | reabrir la factura; ¿recargo? |
| Comisión | pequeño, sin referencia | gasto bancario, no es renta |
| Desfase de fecha | cobrada en otro mes | cuadrar por mes de devengo; informar |
| Sin identificar | no empareja | preguntar de quién es |
| Exceso sobre referencia | pagó más, o la factura ya estaba cobrada | devolver o dejar a cuenta |

**Salida:** tabla empresa | inmueble | mes | debido | cobrado | dif | causa; impagados con antigüedad; banco no asignado por clase; veredicto del validador (código de salida 2 si falla).
**Validador (segundo camino, obligatorio):** recalcular desde los datos crudos: conservación línea a línea (asignado + resto = importe), total del banco, debido por empresa, cobrado = suma de asignaciones, resumen coherente, facturas ni duplicadas ni perdidas. Código de salida 0 coherente / 2 incoherente.
**Mutación:** tras el cuadre, sumar +1 € a un cobrado, quitar 1 céntimo a una línea, cambiar un total o una línea de banco: el validador debe fallar. Una diferencia de 1 céntimo debe quedar tolerada. Probar también un cobro agrupado.
Hipótesis a comprobar con el Excel real: el IBAN del extracto es el del pagador (si no, solo valen los pasos 1 y 4); la fecha de vencimiento es la de emisión (si el contrato tiene día de pago, usarlo); el extracto mezcla las distintas empresas (separar por el IBAN propio de cada una).

## 4. Validación rápida tras `cargar.py` (método)
Un comando, por empresa: nº de contactos, inmuebles y facturas y sumas (base, IVA, total, en céntimos) del Excel limpio frente a Odoo, y diferencias factura a factura. Credenciales: `ODOO_URL`, `ODOO_DB` y `ODOO_API_KEY` por variable de entorno o `getpass` sin eco; nunca en ficheros. Consultas genéricas (modelo → dominio):
- contactos: `res.partner` `[('company_id','in',[id,False])]` con `search_count`.
- facturas: `account.move` `[('move_type','=','out_invoice'),('company_id','=',id)]` con `search_read` de `name, amount_untaxed, amount_tax, amount_total, state` (sumar en céntimos).
- estados: agrupar por `state` (¿quedaron en borrador o publicadas?). Líneas: suma de `debit-credit` de `account.move.line` = 0.
- inmuebles: depende del modelo que elija la carga (pendiente: lo decide el agente de la carga).

Cómo se programa: esperado desde el Excel limpio (conteos y sumas en céntimos por empresa) frente a lo leído de Odoo con `herramientas/odoo/odoo_client.py` (JSON-2, solo lectura: `search_count`, `search_read`); comparar factura a factura por número; salida «TODO IGUAL» (código 0) o lista de diferencias (código 2); mutación de 1 céntimo para comprobar que falla. Nombres de campo sin confirmar en 19 hasta probarlos (`fields_get`). Con multiempresa, `context={'allowed_company_ids': [id]}`.

## 5. Contexto fiscal español del alquiler (consulta 02/12/2026)
| Tema | Qué dice | Fuente | Estado |
| - | - | - | - |
| IVA vivienda | Exentos «los edificios o partes de los mismos destinados exclusivamente a viviendas o a su posterior arrendamiento por entidades gestoras de programas públicos de apoyo a la vivienda o por sociedades acogidas al régimen especial…» y los garajes y anexos accesorios; excepciones (apartamentos amueblados con servicios de hostelería o hasta 30 noches, terrenos para aparcamiento, etc.) | LIVA art. 20.Uno.23, [BOE-A-1992-28740](https://www.boe.es/buscar/act.php?id=BOE-A-1992-28740) | confirmado (texto leído) |
| IVA local | El local de negocio no está en la exención de la letra b), luego queda sujeto; tipo general 21 % (art. 90.Uno: «El impuesto se exigirá al tipo del 21 por ciento») | misma ley | exención y 21 %: confirmado; garaje no accesorio y trasteros: sin confirmar |
| Retención IRPF | Arrendamiento de inmuebles urbanos: 19 % (art. 101.8 LIRPF y 100 RIRPF); modelo 115 trimestral (20 primeros días) y resumen 180 | [AEAT cuadro de tipos 2025](https://sede.agenciatributaria.gob.es/static_files/Sede/Programas_ayuda/Retenciones/2025/Cuadro_tipos_retenciones_IRPF2025.pdf), [AEAT modelo 115](https://sede.agenciatributaria.gob.es/Sede/procedimientos/GH02.shtml) | tipo y modelo: confirmado (2025). La base excluye el IVA: confirmado (RIRPF art. 100: «excluido el Impuesto sobre el Valor Añadido», [BOE-A-2007-6820](https://www.boe.es/buscar/act.php?id=BOE-A-2007-6820)). Quién debe retener (arrendatario empresario o profesional) y que valga igual en 2026: sin confirmar |
| Fianza | LAU art. 36: 1 mensualidad en vivienda, 2 en uso distinto; depósito en el organismo autonómico | [BOE-A-1994-26003](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | confirmado (art. 36.1) |
| Régimen del local | Uso distinto de vivienda: «se rigen por la voluntad de las partes» (art. 4.3) | misma LAU (consolidado a 13/11/2026) | confirmado |
| Actualización vivienda | Art. 18: no puede superar la variación del IRAV (índice del INE); contratos anteriores al 26/05/2023, IPC | misma LAU; prensa (idealista, OCU) | art. 18: confirmado; fecha 26/05/2023 y valores del IRAV (en torno al 2,5 % en 2026): sin confirmar en el INE |
| Tope extraordinario | La prensa cita un RDL 8/2026 (tope 2 % vivienda habitual) que no habría sido convalidado, y un RDL 29/2026 desde 08/10/2026 | prensa | **sin confirmar**; mirar el BOE antes de usarlo |
| Actualización local | Libre pacto; habitual: IPC si se pacta; sin pacto, no hay actualización | LAU art. 4.3 | sin confirmar (depende de la cláusula de cada contrato) |

Efecto en el validador: IVA > 0 en vivienda = error; local sin IVA = error; retención distinta de la del contrato = aviso («sin confirmar» quién retiene).

## 6. Trampas típicas y cómo comprobarlas
| Trampa | Comprobación |
| - | - |
| Las sumas cuadran porque dos errores se compensan | contar filas y números únicos, no solo sumas |
| Total = base+IVA pero la retención no se resta | recomputar el total por fila con tolerancia explícita |
| Huecos de numeración legítimos (abonos, otra serie) | agrupar por prefijo y año; preguntar, no asumir |
| Fecha 03/04: ¿marzo o abril? | comparar con el periodo de la factura y con las vecinas |
| Un mismo cobro explicado dos veces (referencia y suma) | conservación línea a línea: asignado + resto = importe |
| Inquilino con 2 IBAN o pagos de un tercero | primero referencia; el IBAN es pista, no prueba |
| Cobro agrupado que incluye una factura ya cobrada | sumar solo pendientes; el resto es exceso |
| Mes de devengo distinto del mes de cobro | cuadrar por periodo y listar desfases aparte |
| Misma regla de IVA para vivienda y local | regla por tipo de inmueble, no por empresa |
| Dato «sucio» que solo falta en otra hoja | X01: comprobar la referencia antes de culpar al dato |
| Odoo recalcula IVA o redondeo distinto | comparar por factura, tolerancia 1 céntimo, mirar `amount_tax` |
| Cargar dos veces (reintento) | contar tras cada carga; referencia única como clave de idempotencia |
| Facturas cargadas en borrador | agrupar por `state` tras la carga |
| Empresa equivocada en multiempresa | totales por empresa, no globales |
| Total correcto con un error de signo | validar por línea, no solo el total |
| La tolerancia esconde errores reales | en céntimos, nunca en %; decirla en el informe |
| El validador nunca falla | mutación: cambiar una cifra y exigir el fallo |
