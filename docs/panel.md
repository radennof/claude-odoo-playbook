# Panel «Rentas y cobros» para el dueño

Tres partes: especificación (qué lleva), referencias del sector (por qué) y uso de la plantilla `herramientas/panel/panel.html` (EJEMPLO con datos inventados).

## 1. Especificación

Objetivo: en 5 segundos el dueño sabe si se cobró lo que se debía y a quién llamar. Sin explicación previa.

### Jerarquía (máx. 6 bloques, de arriba abajo)
| # | Bloque | Contenido | Opciones para elegir (selector) |
|---|---|---|---|
| 1 | **Respuesta**: «¿Cobramos lo que debíamos?» | Frase con cifra («Cobrado 94 % de lo facturado; faltan 18 400 €»), estado con icono+texto (bien / atención / mal), periodo | Cifra grande · Anillo de progreso · Barra de progreso |
| 2 | **Facturado vs cobrado** por mes | 12 meses, diferencia visible | Barras agrupadas · Líneas · Barras de diferencia (pendiente) · Tabla |
| 3 | **Deuda por antigüedad** | 0–30, 31–60, 61–90, 90+ | Barra apilada única · Barras por tramo · Tabla con barras en línea |
| 4 | **Quién debe** (top N) | N mayores impagados: nombre, importe, días | Tabla con barra · Barras horizontales · Lista |
| 5 | **Renta por m² y ocupación** | Renta media €/m², ocupación | Barras ordenadas · Puntos (dot plot) · Tabla |
| 6 | **Contratos que vencen** | Próximos 12 meses | Barras por mes · Línea temporal · Tabla |

Rent roll completo: enlace/ficha plegada, no bloque (es detalle).

### Reglas de copy
- Títulos = pregunta o conclusión de ≤6 palabras; cifras con unidad y separador de miles con espacio; «€» tras la cifra.
- Sin rótulos técnicos (fuentes, rutas, nombres de campos). La fecha de los datos, una vez, arriba.
- Etiquetado directo en el gráfico en vez de leyendas cuando se pueda.

### Alertas (sin modales)
Banda en el bloque 1 y marcas en filas: tasa de cobro < 95 %; deuda 90+ > 0; contrato que vence en < 90 días; inmueble con ocupación económica baja. Estado = icono + texto + color (nunca solo color).

### Estados vacíos
- Sin datos: «Aún no hay datos de cobros. Carga el fichero de datos.» (una línea, sin gráfico vacío).
- Sin deuda: «Sin deuda vencida» con icono de OK.
- Sin contratos próximos: «Ningún contrato vence en 12 meses».

### UI / color / accesibilidad (aplicables)
- Fondo claro, tipografía del sistema 15-16 px, cifras tabulares (`font-variant-numeric: tabular-nums`), una sola columna en móvil, rejilla de 2 columnas en escritorio.
- Contraste texto ≥ 4,5:1 y elementos gráficos/controles ≥ 3:1 (WCAG 2.2 AA, 1.4.3 y 1.4.11); el color nunca es el único canal (1.4.1): icono, texto, patrón o etiqueta; reflow a 320 px (1.4.10); controles ≥ 24×24 px (2.5.8; se usan 40 px); foco visible; `prefers-reduced-motion`.
- Daltonismo: series con diferencia de luminosidad además de matiz; paleta propuesta: azul oscuro `#1f4e79`, ocre `#b7791f`, terracota `#b23a2e`, verde `#2f7d4f`, gris `#6b7280` (par de significado: verde = cobrado, terracota = vencido). Tramos de antigüedad en una sola escala secuencial (claro→oscuro), no arcoíris. Sin tartas, sin 3D, eje en cero en barras.
- Sin gradientes decorativos, sin sombras pesadas, sin emojis; radios pequeños, bordes finos.
- Comprobación sugerida: contraste con script, `prefers-color-scheme` solo opcional (fondo claro por defecto), tabla alternativa accesible en cada gráfico (`<table>` o `aria-label` con los valores).

Fuentes: WCAG 2.2 https://www.w3.org/TR/WCAG22/ (1.4.1, 1.4.3, 1.4.10, 1.4.11 verificados 02/12/2026; 2.5.8 mínimo 24×24 px: conocimiento propio, sin confirmar en esta consulta). Elección de gráficos: propuesta de Claude, ver §2.

## 2. Referencias del sector (consultado el 02/12/2026)

Estado de la evidencia: la mayoría son blogs de proveedores (sesgo comercial). No se encontró documentación oficial de los paneles de Yardi, RealPage, MRI, Rent Manager ni Propertyware, ni de Chaser: de esos productos **no se afirma nada** (sin confirmar). Los umbrales son reglas empíricas, no normas.

### 1. Qué muestran los paneles del sector (hechos con fuente)

| Hallazgo | Fuente (consultada 02/12/2026) |
|---|---|
| Un panel para propietarios debe llevar como mínimo: NOI, vacancia, rent roll, morosidad de toda la cartera y variación frente a presupuesto; vista única, actualización continua, alertas de anomalías, exportación | AppFolio (blog, vendor): https://www.appfolio.com/blog/best-financial-dashboards-for-real-estate-owners-2026 |
| Lista de KPIs de gestión: ocupación/vacancia, tasa de cobro, rotación, días hasta alquilar, NOI, mantenimiento. Cobro = cobrado a tiempo ÷ facturado; alerta si hay inquilinos con 7+ días de retraso | Buildium (vendor): https://www.buildium.com/blog/property-management-kpis/ |
| Paneles de alquiler típicos: ocupación, rent roll (ingresos, vacíos, impagos), línea de vencimiento de contratos, morosidad, rentabilidad | InetSoft (vendor): https://www.inetsoft.com/info/rental-property-management-dashboards/ |
| La ocupación económica es más útil que la física cuando suben descuentos y morosidad; cobrado ÷ renta potencial bruta revela lo que la ocupación esconde. Desglosar morosidad por propiedad y tramo | Resumen de búsqueda sobre Bricks/Buildium/Phoenix Strategy: https://www.thebricks.com/resources/property-management-kpis-to-track-monthly , https://www.phoenixstrategy.group/blog/rental-dashboard-kpis-track (sin leer la página completa: sin confirmar el detalle) |
| Yardi Breeze: panel centralizado y alertas por correo/SMS (vencimientos, morosidad). Entrata: «un solo inicio de sesión, un panel centralizado» | G2 https://g2.com/products/yardi-breeze/features ; Capterra https://www.capterra.com/p/164741/Yardi-Breeze/reviews/3319895/ (reseñas, no documentación oficial) |
| Cuentas por cobrar: panel (vivo, para decidir a diario) distinto del informe (estático, para cierre). Conjunto pequeño de 3–8 KPIs. DSO no se lee solo: acompañarlo de CEI y deuda incobrable | NetSuite https://netsuite.com/portal/resource/articles/accounting/accounts-receivable-ar-dashboard.shtml ; Upflow https://upflow.io/blog/ar-metrics/ar-dashboard |
| Tramos habituales 0–30, 31–60, 61–90, 90+; el de 60–90 es señal de alarma; DSO < 45 días «sano» en muchos sectores (varía) | Upflow (anterior); HighRadius https://www.highradius.com/resources/Blog/guide-to-accounts-receivable-reporting-and-analytics/ |
| Cohortes de facturación: facturas por periodo con % pagado acumulado | Upflow (anterior) |
| AppFolio, según reseñas de usuarios: informes de rent roll y morosidad percibidos como débiles por algunos | G2 https://www.g2.com/products/appfolio (reseñas; baja fiabilidad) |

Patrón común (inferencia de Claude a partir de lo anterior): cifras grandes arriba, una vista de cartera con desglose por inmueble, tramos de antigüedad, línea temporal de vencimientos, lista de morosos y alertas. Los proveedores no publican qué gráfico exacto usan; la elección de gráficos de abajo es **propuesta de Claude** según buenas prácticas de visualización.

### 2. KPIs: definición, fórmula, gráfico, decisión

| KPI | Definición y fórmula | Gráfico recomendado (por qué) | Decisión del dueño |
|---|---|---|---|
| **Facturado vs cobrado** | Importe emitido en el periodo frente al efectivamente cobrado de esas facturas. Cobrado ÷ facturado | Barras agrupadas por mes (comparación de dos magnitudes en la misma escala) o barra de progreso del mes en curso | ¿Cobramos lo que debíamos? ¿Hace falta reclamar? |
| **Tasa de cobro (collection rate)** | Cobrado de lo vencido ÷ vencido en el periodo (>95-97 % «sano» según vendors, orientativo) | Cifra grande + mini serie de líneas (tendencia) | Detectar deterioro antes de que sea impago |
| **Morosidad (delinquency rate)** | Importe vencido impagado ÷ importe adeudado del periodo | Cifra + línea; desglose por tramo | Prioridad de gestión de cobro |
| **Antigüedad de deuda (aging 0-30-60-90+)** | Deuda abierta agrupada por días desde vencimiento: 0–30, 31–60, 61–90, 90+ | Barra apilada horizontal única o barras por tramo con color secuencial (orden natural, partes del total) | Qué reclamar primero; cuándo pasar a vía legal / provisionar |
| **Ocupación** | Física: unidades alquiladas ÷ unidades totales. Económica: renta cobrada ÷ renta potencial bruta | Cifra + barra; evitar tarta | ¿Hay vacíos que cuestan dinero? ¿Subir/bajar precio? |
| **Rent roll** | Tabla de cada unidad: inquilino, contrato, renta, superficie, estado, fecha fin | Tabla ordenable (es la fuente; no se resume en gráfico) | Visión de la cartera, auditoría de cifras |
| **Renta media por m²** | Σ renta mensual ÷ Σ m² alquilados (por inmueble) | Barras horizontales ordenadas por inmueble, o puntos (dot plot) con la media marcada | Qué inmueble rinde menos; revisar precios |
| **Vencimientos de contratos** | Contratos que acaban en 0–3, 4–6, 7–12 meses; renta en juego | Línea temporal / barras por mes (el eje es tiempo) | Renovar, renegociar o recomercializar con antelación |
| **Impagados top N** | N mayores deudores por importe vencido, con días de retraso | Tabla (nombre + importe + días + barra en línea) | A quién llamar hoy |
| **DSO** | Cuentas por cobrar ÷ ventas a crédito medias diarias (HighRadius) | Cifra + tendencia; solo secundario | ¿Cobramos más lento que antes? |
| **CEI (efectividad de cobro)** | (Cobrado ÷ (saldo inicial + facturado − saldo final vencido…)) × 100; las definiciones varían (HighRadius da una fórmula ambigua: verificar) | Cifra | Medir el esfuerzo de cobro; opcional |

Notas: DSO y CEI son medidas de empresas con venta a crédito; en rentas, «facturado vs cobrado» y tramos de antigüedad cubren lo esencial. Para un dueño se recomienda no más de 6 bloques (los vendors citan 3–8 KPIs).

### 3. Cosas por verificar
- Documentación oficial de paneles de Yardi/RealPage/MRI/Rent Manager/Propertyware/Chaser/Esker/Billtrust: no consultada (sin confirmar).
- Formulas de CEI y umbrales (95-97 %, 45 días DSO): reglas empíricas de vendors.

## 3. Uso de la plantilla

Un solo fichero: `herramientas/panel/panel.html`. Sin red ni librerías (gráficos en SVG escrito a mano). Fondo claro, responsive (capturas a 1280 y 390 px en `herramientas/panel/capturas/`).

### Cómo se usa
- Cada bloque tiene un selector arriba a la derecha (tipo de gráfico o tabla). La elección se guarda en el navegador (`localStorage`, clave `panel_opciones`); si no hay almacenamiento, funciona igual.
- Opciones por bloque: respuesta (cifra / anillo / barra), facturado vs cobrado (barras / líneas / lo que falta / tabla), antigüedad (barra apilada / barras / tabla), quién debe (tabla con barra / barras / lista), renta por m² (barras / puntos / tabla), vencimientos (barras / línea temporal / tabla).

### Conectar los datos reales (un solo sitio)
Solo se edita el bloque `<script id="datos" type="application/json">` de `herramientas/panel/panel.html`. Formato:

```json
{
  "moneda": "€",
  "actualizado": "AAAA-MM-DD",
  "periodo_actual": "AAAA-MM",
  "umbral_cobro": 0.95,
  "meses":        [{"mes":"AAAA-MM","facturado":0,"cobrado":0}],
  "antiguedad":   [{"tramo":"0-30","importe":0},{"tramo":"31-60","importe":0},{"tramo":"61-90","importe":0},{"tramo":"90+","importe":0}],
  "deudores":     [{"nombre":"","importe":0,"dias":0}],
  "inmuebles":    [{"nombre":"","renta_m2":0,"ocupacion":0.0}],
  "vencimientos": [{"mes":"AAAA-MM","contratos":0,"renta":0}]
}
```
- `meses`: 12 meses en orden; el último es el que responde «¿cobramos lo que debíamos?» (cobrado ÷ facturado).
- `antiguedad`: deuda vencida abierta por días de retraso (tramos 0-30, 31-60, 61-90, 90+, en ese orden y con esos textos).
- `deudores`: cualquier número; se ordena y se muestran todos (recortar a los N mayores al generar el JSON).
- `ocupacion`: 0 a 1. `renta_m2`: renta mensual ÷ m² alquilados. `vencimientos`: próximos 12 meses.
- Una lista vacía muestra su estado vacío (sin romper la página).
