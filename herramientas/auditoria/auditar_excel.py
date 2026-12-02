"""Auditor de calidad de un Excel de empresas/contactos/inmuebles/contratos/facturas. SOLO LECTURA.
Uso: python auditar_excel.py libro.xlsx [--json]    Salida: 0 sin hallazgos / 1 avisos / 2 errores.
Cada hallazgo: codigo, severidad, hoja, fila, mensaje. Nombres de hoja/columna en minusculas (ver leer()).
Codigos: D01 nombre duplicado / D02 NIF duplicado / N01 NIF-CIF-NIE invalido / B01 IBAN invalido
F01 fecha imposible / F02 formatos de fecha mezclados / F03 fin<inicio
I01 importe como texto o con coma / I02 importe negativo / I03 moneda distinta
V01 total != base+IVA-IRPF / V02 IVA o IRPF incoherente con el tipo de inmueble
R01 inmueble sin propietario / R02 contratos solapados / R03 factura sin cliente
R04 hueco o duplicado de numeracion / R05 periodo no cuadra / S01 espacios o mayusculas / X01 referencia rota."""
import datetime as dt
import json
import re
import sys
import unicodedata
from collections import defaultdict

import openpyxl

from ids_es import iban_es_ok, tipo_y_validez

TOL = 0.01  # euros: tolerancia explicita en las cuentas de una factura
MONEDA = "EUR"
ERR, AVI = "ERROR", "AVISO"


def leer(ruta):
    wb = openpyxl.load_workbook(ruta, data_only=True)
    d = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        cols = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
        d[ws.title.strip().lower()] = [dict(zip(cols, r), _fila=i + 2) for i, r in enumerate(rows[1:])
                                       if any(v is not None for v in r)]
    return d


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


def a_fecha(v):
    """Devuelve (date o None, formato): fecha, iso, dmy, vacio, imposible, desconocido."""
    if v is None or v == "":
        return None, "vacio"
    if isinstance(v, dt.datetime):
        return v.date(), "fecha"
    if isinstance(v, dt.date):
        return v, "fecha"
    s = str(v).strip()
    for pat, fmt, o in ((r"(\d{4})-(\d{1,2})-(\d{1,2})$", "iso", (0, 1, 2)), (r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$", "dmy", (2, 1, 0))):
        m = re.match(pat, s)
        if m:
            g = [int(x) for x in m.groups()]
            try:
                return dt.date(g[o[0]], g[o[1]], g[o[2]]), fmt
            except ValueError:
                return None, "imposible"
    return None, "desconocido"


def a_importe(v):
    """Devuelve (float o None, estado): num, texto, ambiguo, vacio, invalido."""
    if v is None or v == "":
        return None, "vacio"
    if isinstance(v, (int, float)):
        return float(v), "num"
    s = re.sub(r"EUR|[\s€]", "", str(v), flags=re.I)
    if not re.fullmatch(r"-?[\d.,]+", s):
        return None, "invalido"
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
        return float(s), "texto"
    if "," in s:
        return float(s.replace(",", ".")), "texto"
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
        return float(s.replace(".", "")), "ambiguo"  # 1.234: 1234 o 1,234?
    return float(s), "texto"


def auditar(d):
    H = []

    def h(cod, sev, hoja, fila, msg):
        H.append(dict(codigo=cod, severidad=sev, hoja=hoja, fila=fila, mensaje=msg))

    emp, cont, inm = d.get("empresas", []), d.get("contactos", []), d.get("inmuebles", [])
    ctr, fac = d.get("contratos", []), d.get("facturas", [])
    # S01
    for hoja, filas in d.items():
        for r in filas:
            for k, v in r.items():
                if isinstance(v, str) and (v != v.strip() or "  " in v):
                    h("S01", AVI, hoja, r["_fila"], "espacios sobrantes en %s: %r" % (k, v))
            n = r.get("nombre")
            if hoja in ("contactos", "empresas") and isinstance(n, str) and len(n.strip()) > 3 and (n.strip().islower() or n.strip().isupper()):
                h("S01", AVI, hoja, r["_fila"], "mayusculas/minusculas irregulares: %r" % n)
    # D01, D02, N01, B01
    for hoja, filas in (("empresas", emp), ("contactos", cont)):
        nombres, nifs = defaultdict(list), defaultdict(list)
        for r in filas:
            if r.get("nombre"):
                nombres[norm(r["nombre"])].append(r["_fila"])
            if r.get("nif"):
                nifs[re.sub(r"[\W_]", "", str(r["nif"]).upper())].append(r["_fila"])
                tipo, ok = tipo_y_validez(r["nif"])
                if not ok:
                    h("N01", ERR, hoja, r["_fila"], "%s con digito de control o formato invalido: %s" % (tipo, r["nif"]))
            elif hoja == "contactos":
                h("N01", AVI, hoja, r["_fila"], "contacto sin NIF/CIF")
            if r.get("iban") and not iban_es_ok(r["iban"]):
                h("B01", ERR, hoja, r["_fila"], "IBAN invalido: %s" % r["iban"])
        for fs in nombres.values():
            if len(fs) > 1:
                h("D01", AVI, hoja, fs[1], "nombre duplicado (normalizado) en filas %s" % fs)
        for n, fs in nifs.items():
            if len(fs) > 1:
                h("D02", ERR, hoja, fs[1], "NIF duplicado %s en filas %s" % (n, fs))
    ids = {k: {r.get("id") for r in f} for k, f in (("empresas", emp), ("contactos", cont), ("inmuebles", inm), ("contratos", ctr))}
    # inmuebles
    for r in inm:
        p = r.get("propietario_id")
        if p in (None, ""):
            h("R01", ERR, "inmuebles", r["_fila"], "inmueble sin propietario: %s" % r.get("ref"))
        elif p not in ids["empresas"] and p not in ids["contactos"]:
            h("X01", ERR, "inmuebles", r["_fila"], "propietario_id %s no existe" % p)
    # contratos
    por_inm = defaultdict(list)
    for r in ctr:
        ini, f1 = a_fecha(r.get("inicio"))
        fin, f2 = a_fecha(r.get("fin"))
        for campo, fm in (("inicio", f1), ("fin", f2)):
            if fm in ("imposible", "desconocido"):
                h("F01", ERR, "contratos", r["_fila"], "fecha %s imposible o ilegible: %r" % (campo, r.get(campo)))
        if ini and fin and fin < ini:
            h("F03", ERR, "contratos", r["_fila"], "fin %s anterior a inicio %s" % (fin, ini))
        if r.get("inmueble_id") not in ids["inmuebles"]:
            h("X01", ERR, "contratos", r["_fila"], "inmueble_id %s no existe" % r.get("inmueble_id"))
        if r.get("inquilino_id") not in ids["contactos"]:
            h("X01", ERR, "contratos", r["_fila"], "inquilino_id %s no existe" % r.get("inquilino_id"))
        if ini:
            por_inm[r.get("inmueble_id")].append((ini, fin or dt.date(9999, 12, 31), r["_fila"]))
        for campo in ("renta", "fianza"):
            v, st = a_importe(r.get(campo))
            if st in ("texto", "ambiguo", "invalido"):
                h("I01", ERR, "contratos", r["_fila"], "%s con formato de texto (%s): %r" % (campo, st, r.get(campo)))
            elif v is not None and v < 0:
                h("I02", ERR, "contratos", r["_fila"], "%s negativa" % campo)
    for iid, per in por_inm.items():
        per.sort()
        for (a1, b1, f1_), (a2, b2, f2_) in zip(per, per[1:]):
            if a2 <= b1:
                h("R02", ERR, "contratos", f2_, "contrato solapa con el de la fila %s en inmueble %s (%s a %s vs inicio %s)" % (f1_, iid, a1, b1, a2))
    # formatos de fecha mezclados
    for hoja, filas, campos in (("contratos", ctr, ("inicio", "fin")), ("facturas", fac, ("fecha",))):
        for c in campos:
            fm = defaultdict(list)
            for r in filas:
                f = a_fecha(r.get(c))[1]
                if f not in ("vacio", "imposible", "desconocido"):
                    fm[f].append(r["_fila"])
            if len(fm) > 1:
                h("F02", AVI, hoja, min(min(v) for v in fm.values()), "formatos mezclados en %s: %s" % (c, {k: len(v) for k, v in fm.items()}))
    # facturas
    ctr_by_id = {c.get("id"): c for c in ctr}
    inm_by_id = {i.get("id"): i for i in inm}
    num = defaultdict(list)
    for r in fac:
        fe, ff = a_fecha(r.get("fecha"))
        if ff in ("imposible", "desconocido"):
            h("F01", ERR, "facturas", r["_fila"], "fecha ilegible: %r" % r.get("fecha"))
        if r.get("cliente_id") in (None, ""):
            h("R03", ERR, "facturas", r["_fila"], "factura %s sin cliente" % r.get("numero"))
        elif r["cliente_id"] not in ids["contactos"]:
            h("X01", ERR, "facturas", r["_fila"], "cliente_id %s no existe" % r["cliente_id"])
        if r.get("contrato_id") not in ids["contratos"]:
            h("X01", ERR, "facturas", r["_fila"], "contrato_id %s no existe" % r.get("contrato_id"))
        if r.get("moneda") and str(r["moneda"]).strip().upper() != MONEDA:
            h("I03", ERR, "facturas", r["_fila"], "moneda %s distinta de %s" % (r["moneda"], MONEDA))
        elif not r.get("moneda"):
            h("I03", AVI, "facturas", r["_fila"], "moneda vacia")
        vals = {}
        for c in ("base", "iva", "irpf", "total"):
            v, st = a_importe(r.get(c))
            vals[c] = v
            if st in ("texto", "ambiguo", "invalido"):
                h("I01", ERR, "facturas", r["_fila"], "%s con formato de texto (%s): %r" % (c, st, r.get(c)))
            elif v is not None and v < 0:
                h("I02", ERR, "facturas", r["_fila"], "%s negativo (es un abono?): %s" % (c, v))
        b, i_, ir, t = (vals[k] for k in ("base", "iva", "irpf", "total"))
        c = ctr_by_id.get(r.get("contrato_id"))
        if None not in (b, t):
            esperado = b + (i_ or 0) - (ir or 0)
            if abs(esperado - t) > TOL:
                h("V01", ERR, "facturas", r["_fila"], "total %.2f != base+IVA-IRPF %.2f" % (t, esperado))
            if c and b:
                tipo = (inm_by_id.get(c.get("inmueble_id")) or {}).get("tipo")
                if tipo == "vivienda" and (i_ or 0) > TOL:
                    h("V02", ERR, "facturas", r["_fila"], "IVA %.2f en alquiler de vivienda (exento, art. 20.Uno.23 LIVA)" % i_)
                if tipo == "local" and abs((i_ or 0) - round(b * 0.21, 2)) > TOL:
                    h("V02", ERR, "facturas", r["_fila"], "IVA %.2f distinto del 21%% de la base en local" % (i_ or 0))
                pct = c.get("irpf_pct") or 0
                if tipo == "local" and pct > 0 and abs((ir or 0) - round(b * pct / 100, 2)) > TOL:
                    h("V02", AVI, "facturas", r["_fila"], "retencion %.2f distinta del %s%% de la base (sin confirmar que el inquilino deba retener)" % (ir or 0, pct))
        if fe and r.get("periodo") and str(r["periodo"]) != fe.strftime("%Y-%m"):
            h("R05", AVI, "facturas", r["_fila"], "periodo %s no cuadra con la fecha %s" % (r["periodo"], fe))
        if fe and c:
            ini, _ = a_fecha(c.get("inicio"))
            fin, _ = a_fecha(c.get("fin"))
            if (ini and fe < ini) or (fin and fe > fin):
                h("R05", ERR, "facturas", r["_fila"], "factura fuera de la vigencia del contrato %s" % c.get("id"))
        m = re.fullmatch(r"(.*?)(\d+)", str(r.get("numero") or "").strip())
        if m:
            num[m.group(1)].append((int(m.group(2)), r["_fila"]))
        else:
            h("R04", ERR, "facturas", r["_fila"], "numeracion ilegible: %r" % r.get("numero"))
    for pref, lst in num.items():
        vistos = set()
        for n, fila in sorted(lst):
            if n in vistos:
                h("R04", ERR, "facturas", fila, "numero duplicado %s%d" % (pref, n))
            vistos.add(n)
        falt = [x for x in range(min(vistos), max(vistos) + 1) if x not in vistos]
        if falt:
            h("R04", ERR, "facturas", min(lst)[1], "huecos en la serie %s: faltan %s" % (pref, falt[:10]))
    return H


def informe(H):
    por = defaultdict(list)
    for x in H:
        por[x["codigo"]].append(x)
    L = ["# Informe de calidad: %d hallazgos (%d errores, %d avisos)" % (len(H), sum(x["severidad"] == ERR for x in H), sum(x["severidad"] == AVI for x in H))]
    for cod in sorted(por):
        xs = por[cod]
        L.append("- %s x%d - ej.: %s fila %s: %s" % (cod, len(xs), xs[0]["hoja"], xs[0]["fila"], xs[0]["mensaje"]))
    return "\n".join(L)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    H = auditar(leer(args[0]))
    print(json.dumps(H, ensure_ascii=False, indent=1, default=str) if "--json" in sys.argv else informe(H))
    sys.exit(2 if any(x["severidad"] == ERR for x in H) else 1 if H else 0)
