"""Cliente minimo JSON-2 de Odoo 19 con la libreria estandar (SIN PROBAR contra Odoo 19 real).
Fuente del protocolo: odoo.com/documentation/19.0/developer/reference/external_api.html (consultada 02/12/2026).
La clave API NO va en ficheros: variable de entorno ODOO_API_KEY (o getpass).
Cada llamada = 1 transaccion SQL propia (doc oficial): no se puede encadenar varias en una.
"""
import json, os, urllib.request, urllib.error

URL = os.environ.get("ODOO_URL", "http://localhost:8069")
DB = os.environ.get("ODOO_DB", "")          # X-Odoo-Database (opcional si solo hay 1 base)
KEY = os.environ.get("ODOO_API_KEY", "")


class OdooError(Exception):
    pass


def call(model, method, ids=None, context=None, **params):
    """POST /json/2/<model>/<method>. Parametros del metodo por NOMBRE (no posicionales)."""
    body = dict(params)
    if ids:
        body["ids"] = list(ids)
    if context:
        body["context"] = context
    req = urllib.request.Request(
        f"{URL}/json/2/{model}/{method}",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"bearer {KEY}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "carga-odoo/1.0",
            **({"X-Odoo-Database": DB} if DB else {}),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        # El cuerpo del error trae el mensaje de Odoo (formato exacto: sin confirmar)
        raise OdooError(f"{model}.{method} -> HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:2000]}")


def ctx(company_id, **extra):
    """Contexto multiempresa: la 1a de allowed_company_ids es la empresa activa (ORM estandar)."""
    return {"allowed_company_ids": [company_id], **extra}


# --- atajos ---
def search_read(model, domain, fields, company_id=None, limit=None, **kw):
    return call(model, "search_read", domain=domain, fields=fields,
                **({"limit": limit} if limit else {}),
                **({"context": ctx(company_id)} if company_id else {}), **kw)


def create(model, vals_list, company_id=None):
    """create(vals_list) -> lista de ids. vals_list siempre es una LISTA de dicts."""
    return call(model, "create", vals_list=vals_list,
                **({"context": ctx(company_id)} if company_id else {}))


def write(model, ids, vals, company_id=None):
    return call(model, "write", ids=ids, vals=vals,
                **({"context": ctx(company_id)} if company_id else {}))


def load(model, fields, rows, company_id=None):
    """Importacion masiva estilo 'Importar' de la UI. Devuelve {'ids': [...]|False, 'messages': [...]}.
    Si hay errores, ids=False y NO se carga nada de ese lote (comprobar messages)."""
    res = call(model, "load", fields=fields, data=rows,
               **({"context": ctx(company_id)} if company_id else {}))
    if res.get("messages"):
        raise OdooError(f"load {model}: {res['messages'][:5]}")
    return res["ids"]


# --- idempotencia por ID externo ---
def xmlid_to_id(module_name, model):
    """Busca un ID externo ('modulo.nombre') en ir.model.data; devuelve res_id o None."""
    mod, name = module_name.split(".", 1)
    r = call("ir.model.data", "search_read",
             domain=[["module", "=", mod], ["name", "=", name], ["model", "=", model]],
             fields=["res_id"], limit=1)
    return r[0]["res_id"] if r else None


def set_xmlid(module_name, model, res_id):
    mod, name = module_name.split(".", 1)
    call("ir.model.data", "create",
         vals_list=[{"module": mod, "name": name, "model": model, "res_id": res_id}])


def upsert(model, xmlid, vals, company_id=None):
    """Crea o actualiza segun el ID externo (p. ej. '__import__.prop_0001'). Relanzable."""
    rid = xmlid_to_id(xmlid, model)
    if rid:
        write(model, [rid], vals, company_id)
        return rid
    rid = create(model, [vals], company_id)[0]
    set_xmlid(xmlid, model, rid)
    return rid
