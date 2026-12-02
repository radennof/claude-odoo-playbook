"""EJEMPLOS con datos inventados: adaptar a los datos reales. FRAGMENTOS de referencia de la API JSON-2 de Odoo 19.
No es un cargar.py: no tiene flujo principal ni lee ningun Excel. Cada funcion muestra UNA llamada (modelo, metodo, campos).
SIN PROBAR contra un Odoo 19 real: probar con 1 fila y mirar el resultado antes de usar en lote. Fuentes: docs/odoo19_chuleta.md.
Nombres de columna ('nombre', 'nif', 'id_origen'...) inventados: el Excel real tendra otros.
"""
from odoo_client import *

# ---------- 0. Ids de la empresa (por empresa!) ----------
def company_ids():
    return {c["name"]: c["id"] for c in call("res.company", "search_read", domain=[], fields=["name"])}

def sale_journal(cid):
    return search_read("account.journal", [["company_id", "=", cid], ["type", "=", "sale"]], ["id", "code"], cid, limit=1)[0]["id"]

def bank_journal(cid):
    return search_read("account.journal", [["company_id", "=", cid], ["type", "=", "bank"]], ["id", "code"], cid, limit=1)[0]["id"]

def tax_id(cid, amount, description_like, use="sale"):
    # CSV l10n_es de la rama 19.0 (leido 02/12/2026): 'name' y 'description' son campos TRADUCIBLES
    # (en es: '21% S' / 'IVA 21% (Servicios)', '0% Exent Art.20' / 'IVA Exento Art.20', '19% Ret Arrend' /
    # 'Retenciones a cuenta 19% (Arrendamientos)'). Por eso la busqueda va SIEMPRE con lang=en_US en el contexto:
    # el filtro en ingles ('services', 'Art. 20', 'leases') vale sea cual sea el idioma del usuario.
    # El importe solo no basta: hay 2 impuestos de venta del 21 % (servicios y bienes).
    r = call("account.tax", "search_read",
             domain=[["company_id", "=", cid], ["type_tax_use", "=", use], ["amount", "=", amount],
                     ["description", "ilike", description_like]],
             fields=["id", "name", "description", "amount"], context=ctx(cid, lang="en_US"))
    assert len(r) == 1, f"{amount} {description_like}: {r}"   # si falla, imprimir r y elegir a mano
    return r[0]["id"]
# Uso: tax_id(cid, 21, "services") · tax_id(cid, 0, "Art. 20") · tax_id(cid, -19, "leases")

# ---------- 1. Contactos (res.partner), idempotente por ID externo ----------
def cargar_contacto(fila, cid=None):
    vals = {
        "name": fila["nombre"],
        "is_company": fila["tipo"] == "empresa",
        "vat": fila.get("nif") or False,        # si el NIF es invalido, Odoo puede rechazarlo (base_vat): ver chuleta
        "email": fila.get("email") or False,
        "phone": fila.get("telefono") or False,
        "street": fila.get("direccion") or False,
        "city": fila.get("ciudad") or False,
        "ref": fila["id_origen"],               # clave de negocio para volver a buscarlo
        "customer_rank": 1,
    }
    # company_id vacio = compartido entre todas las empresas; poner cid si el contacto es solo de una
    if cid:
        vals["company_id"] = cid
    return upsert("res.partner", f"__import__.partner_{fila['id_origen']}", vals)

# ---------- 2. Inmuebles: opcion B = producto servicio por inmueble (ver chuleta §3) ----------
def cargar_inmueble_producto(fila, cid):
    vals = {"name": fila["direccion"], "type": "service", "default_code": fila["id_inmueble"],
            "list_price": fila["renta_mensual"], "company_id": cid}
    return upsert("product.product", f"__import__.inm_{fila['id_inmueble']}", vals, cid)

# ---------- 3. Factura de renta ----------
def cargar_factura(fila, cid, partner_id, product_id, tax_ids):
    xmlid = f"__import__.fra_{fila['id_factura']}"
    if xmlid_to_id(xmlid, "account.move"):
        return None  # ya cargada
    vals = {
        "move_type": "out_invoice",
        "company_id": cid,
        "journal_id": sale_journal(cid),
        "partner_id": partner_id,
        "invoice_date": fila["fecha"],          # 'YYYY-MM-DD'
        "invoice_date_due": fila["vencimiento"],
        "ref": fila["num_origen"],              # numero del Excel; Odoo asigna su propio numero al publicar
        "invoice_line_ids": [[0, 0, {
            "product_id": product_id,
            "name": f"Renta {fila['periodo']} - {fila['direccion']}",
            "quantity": 1,
            "price_unit": fila["base"],
            "tax_ids": [[6, 0, tax_ids]],
        }]],
    }
    mid = create("account.move", [vals], cid)[0]
    set_xmlid(xmlid, "account.move", mid)
    call("account.move", "action_post", ids=[mid], context=ctx(cid))   # borrador -> publicada
    return mid

# ---------- 4. Pago de la factura (wizard oficial 'account.payment.register') ----------
def pagar(mid, cid, fecha, importe, bank_jrnl, memo):
    c = ctx(cid, active_model="account.move", active_ids=[mid])
    # el wizard lee active_model/active_ids del contexto (verificado en el codigo 19.0): ponerlo en AMBAS llamadas
    wid = call("account.payment.register", "create", vals_list=[{
        "payment_date": fecha, "amount": importe, "journal_id": bank_jrnl, "communication": memo}], context=c)[0]
    call("account.payment.register", "action_create_payments", ids=[wid],
         context={**c, "dont_redirect_to_payments": True})


# ---------- Informes de solo lectura ----------

def facturado_por_mes(cid):
    # formatted_read_group es la API publica que sustituye a read_group (doc ORM changelog #163300).
    # Firma exacta y formato de salida: SIN CONFIRMAR -> imprimir 1 resultado antes de usarlo.
    return call("account.move", "formatted_read_group",
                domain=[["company_id", "=", cid], ["move_type", "=", "out_invoice"], ["state", "=", "posted"]],
                groupby=["invoice_date:month"], aggregates=["amount_total:sum", "amount_residual:sum"],
                context=ctx(cid))

def antiguedad_saldos(cid, hoy):
    """Por si formatted_read_group da problemas: traer apuntes abiertos y agrupar en Python."""
    from datetime import date
    lines = search_read("account.move.line",
        [["company_id", "=", cid], ["parent_state", "=", "posted"], ["account_type", "=", "asset_receivable"],
         ["reconciled", "=", False], ["amount_residual", "!=", 0]],
        ["partner_id", "date_maturity", "amount_residual", "move_name"], cid)
    h = date.fromisoformat(hoy); out = {}
    for l in lines:
        d = (h - date.fromisoformat(l["date_maturity"] or hoy)).days
        b = "no vencido" if d <= 0 else "1-30" if d <= 30 else "31-60" if d <= 60 else "61-90" if d <= 90 else ">90"
        k = (l["partner_id"][1] if l["partner_id"] else "-", b)
        out[k] = out.get(k, 0) + l["amount_residual"]
    return out

def extracto_lineas(cid, desde, hasta):
    return search_read("account.bank.statement.line",
        [["company_id", "=", cid], ["date", ">=", desde], ["date", "<=", hasta]],
        ["date", "payment_ref", "amount", "partner_id", "is_reconciled"], cid)

def crear_linea_extracto(cid, journal_id, fecha, ref, importe, partner_id=False):
    # Verificado en el codigo 19.0: create() genera y publica solo el asiento; exige cuenta de suspenso en el diario.
    return create("account.bank.statement.line", [{
        "journal_id": journal_id, "date": fecha, "payment_ref": ref, "amount": importe,
        "partner_id": partner_id}], cid)[0]

# Cuadre recomendado (60 min): NO depender de la conciliacion de Odoo. Cargar las lineas del banco,
# casarlas con facturas en pandas/Python (importe + partner + referencia + fecha) y entregar tabla:
# cobrado_ok / cobrado_de_mas / cobrado_de_menos / sin_factura / factura_sin_cobro.
