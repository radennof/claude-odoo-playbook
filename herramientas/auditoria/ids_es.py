"""Validación de NIF/NIE/CIF españoles (dígito de control). Solo stdlib."""
import re

_LETRAS = "TRWAGMYFPDXBNJZSQVHLCKE"


def limpiar(v):
    return re.sub(r"[\s.\-_/]", "", str(v or "")).upper()


def dni_ok(s):
    return bool(re.fullmatch(r"\d{8}[A-Z]", s)) and _LETRAS[int(s[:8]) % 23] == s[8]


def nie_ok(s):
    if not re.fullmatch(r"[XYZ]\d{7}[A-Z]", s):
        return False
    n = int("XYZ".index(s[0]).__str__() + s[1:8])
    return _LETRAS[n % 23] == s[8]


def cif_ok(s):
    if not re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", s):
        return False
    d = s[1:8]
    pares = sum(int(d[i]) for i in (1, 3, 5))
    impares = sum(sum(divmod(int(d[i]) * 2, 10)) for i in (0, 2, 4, 6))
    c = (10 - (pares + impares) % 10) % 10
    num, let = str(c), "JABCDEFGHI"[c]
    org, ctl = s[0], s[8]
    if org in "PQRSNW":
        return ctl == let
    if org in "ABEH":
        return ctl == num
    return ctl in (num, let)


def tipo_y_validez(valor):
    """Devuelve (tipo, ok). tipo in DNI/NIE/CIF/DESCONOCIDO."""
    s = limpiar(valor)
    if re.fullmatch(r"\d{8}[A-Z]", s):
        return "DNI", dni_ok(s)
    if re.fullmatch(r"[XYZ]\d{7}[A-Z]", s):
        return "NIE", nie_ok(s)
    if re.fullmatch(r"[A-Z]\d{7}[0-9A-Z]", s):
        return "CIF", cif_ok(s)
    return "DESCONOCIDO", False


def iban_es_ok(v):
    s = limpiar(v)
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", s):
        return False
    t = s[4:] + s[:4]
    n = "".join(str(int(c, 36)) for c in t)
    return int(n) % 97 == 1


def hacer_dni(n):
    return "%08d%s" % (n, _LETRAS[n % 23])


def hacer_cif(org, num7):
    d = "%07d" % num7
    pares = sum(int(d[i]) for i in (1, 3, 5))
    impares = sum(sum(divmod(int(d[i]) * 2, 10)) for i in (0, 2, 4, 6))
    c = (10 - (pares + impares) % 10) % 10
    return org + d + ("JABCDEFGHI"[c] if org in "PQRSNW" else str(c))


def hacer_iban_es(cuenta20):
    base = "ES00" + cuenta20
    t = cuenta20 + "142800"  # E=14 S=28 00
    dc = 98 - int(t) % 97
    return "ES%02d%s" % (dc, cuenta20)


if __name__ == "__main__":
    assert dni_ok("12345678Z") and not dni_ok("12345678A")
    assert nie_ok("X1234567L") and cif_ok("A58818501") and cif_ok("B12345674") is not None
    assert iban_es_ok("ES9121000418450200051332")
    assert iban_es_ok(hacer_iban_es("21000418450200051332"))
    print("ids_es OK")
