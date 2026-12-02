"""Genera un Excel INVENTADO (2 empresas) con errores sembrados y un extracto bancario CSV/lista.
Uso: python generar_datos_demo.py <carpeta_salida>   -> demo.xlsx (sucio), demo_limpio.xlsx, banco.csv
Los errores sembrados se listan en SEMBRADOS (código esperado) para probar el auditor."""
import csv
import datetime as dt
import sys
from pathlib import Path

import openpyxl

from ids_es import hacer_cif, hacer_dni, hacer_iban_es

EMPRESAS = [(1, "Alfa Rentas SL", hacer_cif("B", 1234567)), (2, "Beta Inmuebles SA", hacer_cif("A", 2345678))]
SEMBRADOS = {"D01", "D02", "N01", "F01", "F02", "F03", "I01", "I02", "I03", "V01", "V02", "R01", "R02", "R03",
             "R04", "R05", "S01", "X01"}


def limpio():
    """Datos coherentes: 2 empresas, 6 contactos, 6 inmuebles, 6 contratos, facturas de 2025 (12 meses)."""
    emp = [dict(id=i, nombre=n, nif=c) for i, n, c in EMPRESAS]
    cont = [dict(id=i, nombre="Inquilino %d SL" % i if i % 2 else "Persona %d Lopez" % i,
                 nif=hacer_cif("B", 4000000 + i) if i % 2 else hacer_dni(10000000 + i),
                 iban=hacer_iban_es("2100041845%010d" % (200000 + i)), empresa_id=(i - 1) % len(EMPRESAS) + 1) for i in range(1, 7)]
    inm = [dict(id=i, ref="INM-%02d" % i, tipo="local" if i % 2 else "vivienda", propietario_id=(i - 1) % len(EMPRESAS) + 1,
                empresa_id=(i - 1) % len(EMPRESAS) + 1) for i in range(1, 7)]
    ctr = [dict(id=i, inmueble_id=i, inquilino_id=i, inicio=dt.date(2024, 1, 1), fin=None, renta=500.0 + 100 * i,
                iva_pct=21 if i % 2 else 0, irpf_pct=19 if i % 2 else 0, fianza=1000.0 * i) for i in range(1, 7)]
    fac = []
    for c in ctr:
        for m in range(1, 13):
            base = c["renta"]
            iva = round(base * c["iva_pct"] / 100, 2)
            irpf = round(base * c["irpf_pct"] / 100, 2)
            fac.append(dict(numero="", contrato_id=c["id"],
                            cliente_id=c["inquilino_id"], fecha=dt.date(2025, m, 1), periodo="2025-%02d" % m,
                            base=base, iva=iva, irpf=irpf, total=round(base + iva - irpf, 2), moneda="EUR",
                            empresa_id=(c["inmueble_id"] - 1) % len(EMPRESAS) + 1))
    # numeración única por empresa y año: reasignar secuencial por empresa
    cnt = {}
    for f in sorted(fac, key=lambda f: (f["empresa_id"], f["fecha"], f["contrato_id"])):
        cnt[f["empresa_id"]] = cnt.get(f["empresa_id"], 0) + 1
        f["numero"] = "E%d-2025-%04d" % (f["empresa_id"], cnt[f["empresa_id"]])
    return dict(Empresas=emp, Contactos=cont, Inmuebles=inm, Contratos=ctr, Facturas=fac)


def ensuciar(d):
    import copy
    d = copy.deepcopy(d)
    d["Contactos"].append(dict(d["Contactos"][0], id=7))                          # D02 NIF duplicado
    d["Contactos"].append(dict(id=8, nombre="  persona 2 LOPEZ ", nif=hacer_dni(20000000), iban=None, empresa_id=1))  # D01+S01
    d["Contactos"][2]["nif"] = "B1234567A"                                          # N01
    d["Inmuebles"][1]["propietario_id"] = None                                      # R01
    d["Inmuebles"][2]["propietario_id"] = 99                                        # X01
    d["Contratos"].append(dict(d["Contratos"][3], id=7))                            # R02 solape (mismo inmueble)
    d["Contratos"][4]["fin"] = dt.date(2023, 5, 1)                                  # F03
    d["Contratos"][5]["inicio"] = "31/02/2024"                                      # F01 imposible
    d["Contratos"][0]["inicio"] = "2024-01-01"                                      # F02 formato mezclado (texto ISO vs date)
    f = d["Facturas"]
    f[0]["base"] = "1.234,56"                                                       # I01 coma
    f[1]["base"] = -500.0                                                           # I02 negativo
    f[2]["moneda"] = "USD"                                                          # I03
    f[3]["total"] = f[3]["total"] + 10                                              # V01
    f[4]["irpf"] = 0.0                                                              # V02 local sin retención
    f[5]["cliente_id"] = None                                                       # R03
    del f[10]                                                                       # R04 hueco
    f[20]["periodo"] = "2025-07"                                                    # R05
    return d


def escribir(d, ruta):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for hoja, filas in d.items():
        ws = wb.create_sheet(hoja)
        cols = list(dict.fromkeys(k for r in filas for k in r))
        ws.append(cols)
        for r in filas:
            ws.append([r.get(c) for c in cols])
    wb.save(ruta)


def banco_demo(d):
    """Extracto con casos: pago exacto, parcial, agrupado, adelanto, duplicado, devolución, comisión, sin referencia, desfase."""
    cont = {c["id"]: c for c in d["Contactos"]}
    fac = d["Facturas"]
    por_cli = {}
    for f in fac:
        por_cli.setdefault(f["cliente_id"], []).append(f)
    L = []
    for cli, fs in por_cli.items():
        for f in sorted(fs, key=lambda f: f["fecha"])[:10]:   # nov y dic de 2025 quedan impagados
            L.append(dict(fecha=f["fecha"] + dt.timedelta(days=3), importe=f["total"], iban=cont[cli]["iban"],
                          concepto="TRANSF %s" % f["numero"]))
    L[0]["importe"] = round(L[0]["importe"] - 100, 2)              # cobro parcial
    L.append(dict(fecha=L[1]["fecha"], importe=L[1]["importe"], iban=L[1]["iban"], concepto=L[1]["concepto"]))  # duplicado
    L.append(dict(fecha=dt.date(2025, 6, 5), importe=-L[2]["importe"], iban=L[2]["iban"], concepto="DEVOLUCION RECIBO " + L[2]["concepto"][-13:]))
    L.append(dict(fecha=dt.date(2025, 6, 30), importe=-3.5, iban="", concepto="COMISION MANTENIMIENTO"))
    L[3]["concepto"] = "ALQUILER"                                  # sin referencia -> por IBAN+importe
    return L


def escribir_banco(L, ruta):
    with open(ruta, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["fecha", "importe", "iban", "concepto"], delimiter=";")
        w.writeheader()
        for r in L:
            w.writerow(dict(r, fecha=r["fecha"].isoformat(), importe=("%.2f" % r["importe"]).replace(".", ",")))


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    d = limpio()
    escribir(d, out / "demo_limpio.xlsx")
    escribir(ensuciar(d), out / "demo.xlsx")
    escribir_banco(banco_demo(d), out / "banco.csv")
    print("generado en", out)
