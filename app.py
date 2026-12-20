"""VR2 Rentas — servidor web (WSGI, sin dependencias externas).

Para probarlo en la computadora:  python app.py   y abrir http://localhost:8000
"""
import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, quote

import db
import views as V

MAX_CUERPO = 6 * 1024 * 1024
SESION_DIAS = 14
STATIC = os.path.join(db.BASE, "static")
TIPOS = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
         ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".png": "image/png", ".ico": "image/x-icon"}
CABECERAS = [
    ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
    ("Content-Security-Policy",
     "default-src 'self'; img-src 'self' data:; style-src 'self' https://fonts.googleapis.com; "
     "font-src https://fonts.gstatic.com; form-action 'self'; frame-ancestors 'none'"),
]
MENSAJES = {
    "guardado": "Guardado.", "enviado": "Documento listo: comparte el enlace con el cliente.",
    "anulado": "Documento anulado.", "aprobada": "Aplicación aprobada. Ya puedes crear la proforma.",
    "rechazada": "Aplicación rechazada.", "nueva": "Solicitud reabierta.", "borrado": "Vehículo borrado.",
    "contrato": "Contrato generado con los datos de la proforma. Revísalo y envíalo.",
}
_intentos = {}


class Fin(Exception):
    """Corta el manejo de la petición con una respuesta ya armada."""

    def __init__(self, resp):
        self.resp = resp


def ahora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def resp_html(cuerpo, estado="200 OK", extra=None):
    return estado, [("Content-Type", "text/html; charset=utf-8"), ("Cache-Control", "no-store")] + (extra or []), \
        cuerpo.encode("utf-8")


def redirigir(url, extra=None):
    return "303 See Other", [("Location", url)] + (extra or []), b""


def no_encontrado(aj):
    return resp_html(V.mensaje(aj, "No encontrado", "La página que buscas no existe o el enlace ya no es válido."),
                     "404 Not Found")


class Req:
    def __init__(self, env):
        self.env = env
        self.metodo = env["REQUEST_METHOD"]
        self.ruta = env.get("PATH_INFO", "/") or "/"
        self.query = {k: v[0] for k, v in parse_qs(env.get("QUERY_STRING", "")).items()}
        self.listas, self.form = {}, {}
        if self.metodo == "POST":
            try:
                n = int(env.get("CONTENT_LENGTH") or 0)
            except ValueError:
                n = 0
            if n > MAX_CUERPO:
                raise Fin(("413 Payload Too Large", [("Content-Type", "text/plain; charset=utf-8")],
                           "El envío es demasiado grande.".encode("utf-8")))
            crudo = env["wsgi.input"].read(n).decode("utf-8", "replace")
            self.listas = parse_qs(crudo, keep_blank_values=True)
            self.form = {k: v[0] for k, v in self.listas.items()}
        galleta = SimpleCookie()
        try:
            galleta.load(env.get("HTTP_COOKIE", ""))
        except Exception:
            pass
        self.cookies = {k: m.value for k, m in galleta.items()}
        self.https = env.get("HTTP_X_FORWARDED_PROTO", env.get("wsgi.url_scheme", "http")) == "https"
        self.ip = env.get("REMOTE_ADDR", "")
        if os.environ.get("VR2_PROXY") == "1" and env.get("HTTP_X_FORWARDED_FOR"):
            self.ip = env["HTTP_X_FORWARDED_FOR"].split(",")[0].strip()
        self.base = ("https" if self.https else "http") + "://" + env.get("HTTP_HOST", "localhost")

    def campo(self, nombre, maximo=300):
        return (self.form.get(nombre) or "").strip()[:maximo]


def numero(txt, defecto=0.0):
    try:
        v = float((txt or "").replace(",", "."))
        return v if 0 <= v < 10 ** 9 else defecto
    except ValueError:
        return defecto


# ------------------------------------------------------------ sesiones

def sesion(con, req):
    sid = req.cookies.get("vr2s", "")
    if not sid:
        return None
    s = con.execute("SELECT * FROM sesiones WHERE id=?", (sid,)).fetchone()
    if s is None or time.time() - s["creada"] > SESION_DIAS * 86400:
        return None
    return s


def exigir_admin(con, req):
    s = sesion(con, req)
    if s is None:
        raise Fin(redirigir("/admin/entrar"))
    if req.metodo == "POST" and not hmac.compare_digest(req.form.get("csrf", ""), s["csrf"]):
        raise Fin(("403 Forbidden", [("Content-Type", "text/plain; charset=utf-8")],
                   "Sesión vencida. Vuelve atrás y recarga la página.".encode("utf-8")))
    return s


def galleta_sesion(req, sid, vida):
    c = "vr2s={}; Path=/; HttpOnly; SameSite=Lax; Max-Age={}".format(sid, vida)
    return [("Set-Cookie", c + ("; Secure" if req.https else ""))]


def admin_entrar(con, req, aj):
    crear = not aj["clave"]
    if req.metodo == "GET":
        if sesion(con, req):
            return redirigir("/admin")
        return resp_html(V.entrar(aj, crear))
    hace = time.time()
    intentos = [t for t in _intentos.get(req.ip, []) if hace - t < 900]
    if len(intentos) >= 8:
        return resp_html(V.entrar(aj, crear, "Demasiados intentos. Espera 15 minutos."), "429 Too Many Requests")
    clave = req.form.get("clave", "")
    if crear:
        if len(clave) < 8 or clave != req.form.get("clave2", ""):
            return resp_html(V.entrar(aj, True, "La contraseña debe tener al menos 8 caracteres y coincidir en los dos campos."))
        db.guardar_ajuste(con, "clave", db.hash_clave(clave))
    elif not db.verificar_clave(clave, aj["clave"]):
        _intentos[req.ip] = intentos + [hace]
        return resp_html(V.entrar(aj, False, "Contraseña incorrecta."), "401 Unauthorized")
    sid = secrets.token_urlsafe(32)
    con.execute("DELETE FROM sesiones WHERE creada < ?", (hace - SESION_DIAS * 86400,))
    con.execute("INSERT INTO sesiones (id, csrf, creada) VALUES (?,?,?)", (sid, secrets.token_urlsafe(24), hace))
    return redirigir("/admin", galleta_sesion(req, sid, SESION_DIAS * 86400))


def admin_salir(con, req, aj):
    s = exigir_admin(con, req)
    con.execute("DELETE FROM sesiones WHERE id=?", (s["id"],))
    return redirigir("/admin/entrar", galleta_sesion(req, "", 0))


# ------------------------------------------------------------ imágenes y firma

def guardar_foto(data_url):
    """Guarda una foto enviada como data URL JPEG. Devuelve el nombre de archivo o ''."""
    pref = "data:image/jpeg;base64,"
    if not data_url.startswith(pref):
        return ""
    try:
        crudo = base64.b64decode(data_url[len(pref):], validate=True)
    except (binascii.Error, ValueError):
        return ""
    if not crudo.startswith(b"\xff\xd8\xff") or len(crudo) > 3 * 1024 * 1024:
        return ""
    nombre = secrets.token_hex(12) + ".jpg"
    with open(os.path.join(db.UPLOADS, nombre), "wb") as f:
        f.write(crudo)
    return nombre


def firma_valida(data_url):
    pref = "data:image/png;base64,"
    if not data_url.startswith(pref) or len(data_url) > 400000:
        return False
    try:
        return base64.b64decode(data_url[len(pref):], validate=True).startswith(b"\x89PNG\r\n\x1a\n")
    except (binascii.Error, ValueError):
        return False


# ------------------------------------------------------------ pública

def vehiculos_activos(con):
    return con.execute("SELECT * FROM vehiculos WHERE activo=1 ORDER BY id").fetchall()


def inicio(con, req, aj):
    return resp_html(V.inicio(aj, vehiculos_activos(con)))


def crear_solicitud(con, tipo, nombre, telefono, correo, datos):
    cur = con.execute(
        "INSERT INTO solicitudes (tipo, nombre, telefono, correo, datos, creada) VALUES (?,?,?,?,?,?)",
        (tipo, nombre, telefono, correo, json.dumps(datos, ensure_ascii=False), ahora()))
    return cur.lastrowid


def aplicacion(con, req, aj):
    if req.form.get("sitio"):
        return redirigir("/")
    f = {k: req.campo(k) for k in ("nombre", "telefono", "correo", "licencia", "uso", "vehiculo_id", "inicio", "semanas")}
    f["notas"] = req.campo("notas", 1500)
    if not (f["nombre"] and f["telefono"] and f["licencia"] and f["uso"]):
        return resp_html(V.inicio(aj, vehiculos_activos(con),
                                  "Faltan datos en la aplicación: nombre, teléfono, licencia y uso son obligatorios.", f))
    datos = {k: f[k] for k in ("licencia", "uso", "vehiculo_id", "inicio", "semanas", "notas")}
    sid = crear_solicitud(con, "carro", f["nombre"], f["telefono"], f["correo"], datos)
    return redirigir("/gracias?ref=S-{}&tipo=carro".format(sid))


def cotizacion(con, req, aj):
    if req.form.get("sitio"):
        return redirigir("/")
    tipo, nombre, telefono = req.campo("tipo"), req.campo("nombre"), req.campo("telefono")
    descripcion = req.campo("descripcion", 2000)
    if tipo not in ("basura", "maquina") or not (nombre and telefono and descripcion):
        return resp_html(V.inicio(aj, vehiculos_activos(con),
                                  "Faltan datos en la cotización: servicio, nombre, teléfono y descripción son obligatorios."))
    datos = {"direccion": req.campo("direccion"), "descripcion": descripcion}
    sid = crear_solicitud(con, tipo, nombre, telefono, req.campo("correo"), datos)
    return redirigir("/gracias?ref=S-{}&tipo={}".format(sid, tipo))


def gracias(con, req, aj):
    ref = req.query.get("ref", "")
    if not re.fullmatch(r"S-\d{1,9}", ref):
        return redirigir("/")
    return resp_html(V.gracias(aj, ref, req.query.get("tipo", "")))


def doc_por_token(con, token):
    return con.execute("SELECT * FROM documentos WHERE token=?", (token,)).fetchone()


def contrato_de(con, doc):
    return con.execute("SELECT * FROM documentos WHERE origen_id=? AND estado!='anulada' ORDER BY id DESC",
                       (doc["id"],)).fetchone()


def doc_cliente(con, req, aj, token):
    doc = doc_por_token(con, token)
    if doc is None or doc["estado"] == "borrador":
        return no_encontrado(aj)
    return resp_html(V.documento_cliente(doc, aj, contrato_de(con, doc)))


def doc_cambios(con, req, aj, token):
    doc = doc_por_token(con, token)
    if doc is None or doc["estado"] != "enviada":
        return no_encontrado(aj)
    texto = req.campo("cambios", 1500)
    if texto:
        con.execute("UPDATE documentos SET estado='cambios', cambios=? WHERE id=?", (texto, doc["id"]))
    return redirigir("/d/" + token)


def huella_doc(doc):
    base = {k: doc[k] for k in ("numero", "clase", "cliente", "detalle", "partidas", "total", "texto")}
    return hashlib.sha256(json.dumps(base, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def doc_firmar(con, req, aj, token):
    doc = doc_por_token(con, token)
    if doc is None or doc["estado"] != "enviada":
        return no_encontrado(aj)
    firmante, firma = req.campo("firmante", 120), req.form.get("firma", "")
    if not firmante or req.form.get("acepto") != "1" or not firma_valida(firma):
        return resp_html(V.documento_cliente(doc, aj, None, "Para firmar escribe tu nombre, dibuja tu firma y marca la casilla de aceptación."))
    con.execute(
        "UPDATE documentos SET estado='firmada', firma=?, firmante=?, firmada=?, firma_ip=?, firma_ua=?, huella=? WHERE id=?",
        (firma, firmante, ahora(), req.ip, req.env.get("HTTP_USER_AGENT", "")[:300], huella_doc(doc), doc["id"]))
    if doc["clase"] == "contrato" and doc["solicitud_id"]:
        con.execute("UPDATE solicitudes SET estado='cerrada' WHERE id=?", (doc["solicitud_id"],))
    return redirigir("/d/" + token)


def archivo(carpeta, nombre):
    if not re.fullmatch(r"[A-Za-z0-9_\-]+\.[a-z]{2,4}", nombre):
        return None
    ruta = os.path.join(carpeta, nombre)
    ext = os.path.splitext(nombre)[1]
    if ext not in TIPOS or not os.path.isfile(ruta):
        return None
    with open(ruta, "rb") as f:
        return "200 OK", [("Content-Type", TIPOS[ext]), ("Cache-Control", "public, max-age=3600")], f.read()


# ------------------------------------------------------------ panel

def msg(req):
    return MENSAJES.get(req.query.get("m", ""), "")


def admin_inicio(con, req, aj):
    s = exigir_admin(con, req)
    filtro = req.query.get("estado", "")
    if filtro in V.ESTADOS_SOL:
        filas = con.execute("SELECT * FROM solicitudes WHERE estado=? ORDER BY id DESC", (filtro,)).fetchall()
    else:
        filtro, filas = "", con.execute("SELECT * FROM solicitudes ORDER BY id DESC LIMIT 300").fetchall()
    return resp_html(V.lista_solicitudes(s, aj, filas, filtro, msg(req)))


def admin_documentos(con, req, aj):
    s = exigir_admin(con, req)
    docs = con.execute("SELECT * FROM documentos ORDER BY id DESC LIMIT 300").fetchall()
    return resp_html(V.lista_documentos(s, aj, docs, msg(req)))


def sol_por_id(con, sid):
    return con.execute("SELECT * FROM solicitudes WHERE id=?", (sid,)).fetchone()


def vehiculo_de(con, datos):
    try:
        return con.execute("SELECT * FROM vehiculos WHERE id=?", (int(datos.get("vehiculo_id") or 0),)).fetchone()
    except ValueError:
        return None


def admin_solicitud(con, req, aj, sid):
    s = exigir_admin(con, req)
    sol = sol_por_id(con, sid)
    if sol is None:
        return no_encontrado(aj)
    datos = json.loads(sol["datos"] or "{}")
    docs = con.execute("SELECT * FROM documentos WHERE solicitud_id=? ORDER BY id", (sid,)).fetchall()
    veh = vehiculo_de(con, datos) if sol["tipo"] == "carro" else None
    return resp_html(V.solicitud(s, aj, sol, datos, docs, veh, msg(req)))


def admin_sol_estado(con, req, aj, sid):
    exigir_admin(con, req)
    estado = req.form.get("estado", "")
    if sol_por_id(con, sid) is None or estado not in ("aprobada", "rechazada", "nueva"):
        return no_encontrado(aj)
    con.execute("UPDATE solicitudes SET estado=? WHERE id=?", (estado, sid))
    return redirigir("/admin/solicitud/{}?m={}".format(sid, estado))


def admin_sol_notas(con, req, aj, sid):
    exigir_admin(con, req)
    con.execute("UPDATE solicitudes SET notas=? WHERE id=?", (req.campo("notas", 3000), sid))
    return redirigir("/admin/solicitud/{}?m=guardado".format(sid))


def siguiente_numero(con, clase):
    n = con.execute("SELECT COUNT(*) FROM documentos WHERE clase=?", (clase,)).fetchone()[0] + 1
    return "{}-{:04d}".format("P" if clase == "proforma" else "C", n)


def llenar_plantilla(aj, plantilla, doc, datos, veh):
    hueco = "________"
    partidas = "\n".join("   - {}: {}".format(p.get("desc", ""), V.dinero(p.get("monto")))
                         for p in json.loads(doc["partidas"] or "[]")) or hueco
    valores = {
        "negocio": aj["negocio"], "cliente": doc["cliente"] or hueco, "telefono": doc["telefono"] or hueco,
        "detalle": doc["detalle"] or hueco, "partidas": partidas, "total": V.dinero(doc["total"]),
        "fecha": V.fecha_local(ahora(), hora=False),
        "licencia": datos.get("licencia") or hueco, "inicio": datos.get("inicio") or hueco,
        "semanas": datos.get("semanas") or hueco,
        "vehiculo": "{} {}".format(veh["nombre"], veh["anio"]).strip() if veh is not None else hueco,
        "semanal": V.dinero(veh["semanal"]) if veh is not None else hueco,
        "deposito": V.dinero(veh["deposito"]) if veh is not None else hueco,
        "millas": "{:,}".format(int(veh["millas"] or 0)) if veh is not None else hueco,
        "milla_extra": V.dinero(veh["milla_extra"]) if veh is not None else hueco,
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(valores.get(m.group(1), m.group(0))), plantilla)


def insertar_doc(con, d):
    d = dict(d, token=secrets.token_urlsafe(24), numero=siguiente_numero(con, d["clase"]), creada=ahora())
    cols = ("token", "solicitud_id", "origen_id", "clase", "numero", "servicio", "cliente", "telefono",
            "correo", "detalle", "partidas", "total", "texto", "creada")
    cur = con.execute("INSERT INTO documentos ({}) VALUES ({})".format(", ".join(cols), ",".join("?" * len(cols))),
                      [d.get(c) for c in cols])
    return cur.lastrowid


def texto_inicial(con, aj, d):
    """Condiciones (proforma) o texto del contrato a partir de la plantilla."""
    if d["clase"] == "proforma":
        return aj["cond_proforma"]
    datos, veh = {}, None
    if d.get("solicitud_id"):
        sol = sol_por_id(con, d["solicitud_id"])
        if sol is not None:
            datos = json.loads(sol["datos"] or "{}")
            veh = vehiculo_de(con, datos)
    plantilla = aj["tpl_carro"] if d["servicio"] == "carro" else aj["tpl_servicio"]
    return llenar_plantilla(aj, plantilla, d, datos, veh)


def admin_sol_documento(con, req, aj, sid):
    exigir_admin(con, req)
    sol = sol_por_id(con, sid)
    clase = req.form.get("clase", "")
    if sol is None or clase not in V.CLASES:
        return no_encontrado(aj)
    datos = json.loads(sol["datos"] or "{}")
    partidas, detalle = [], ""
    if sol["tipo"] == "carro":
        veh = vehiculo_de(con, datos)
        if veh is not None:
            nombre = "{} {}".format(veh["nombre"], veh["anio"]).strip()
            detalle = "Renta semanal de {}, {:,} millas incluidas por semana. Milla extra a {}.".format(
                nombre, int(veh["millas"] or 0), V.dinero(veh["milla_extra"]))
            partidas = [{"desc": "Primera semana de renta — " + nombre, "monto": veh["semanal"]},
                        {"desc": "Depósito", "monto": veh["deposito"]}]
    else:
        detalle = datos.get("descripcion", "")
        if datos.get("direccion"):
            detalle += "\nLugar: " + datos["direccion"]
        partidas = [{"desc": V.SERVICIOS[sol["tipo"]], "monto": 0}]
    d = {"solicitud_id": sid, "origen_id": None, "clase": clase, "servicio": sol["tipo"], "cliente": sol["nombre"],
         "telefono": sol["telefono"], "correo": sol["correo"], "detalle": detalle,
         "partidas": json.dumps(partidas, ensure_ascii=False), "total": sum(float(p["monto"] or 0) for p in partidas)}
    d["texto"] = texto_inicial(con, aj, d)
    did = insertar_doc(con, d)
    if sol["estado"] in ("nueva", "aprobada"):
        con.execute("UPDATE solicitudes SET estado='cotizada' WHERE id=?", (sid,))
    return redirigir("/admin/doc/{}".format(did))


def admin_doc_nuevo(con, req, aj):
    exigir_admin(con, req)
    servicio = req.form.get("servicio", "")
    if servicio not in V.SERVICIOS:
        servicio = "basura"
    d = {"solicitud_id": None, "origen_id": None, "clase": "proforma", "servicio": servicio, "cliente": "",
         "telefono": "", "correo": "", "detalle": "", "partidas": "[]", "total": 0, "texto": aj["cond_proforma"]}
    return redirigir("/admin/doc/{}".format(insertar_doc(con, d)))


def doc_por_id(con, did):
    return con.execute("SELECT * FROM documentos WHERE id=?", (did,)).fetchone()


def admin_doc(con, req, aj, did):
    s = exigir_admin(con, req)
    doc = doc_por_id(con, did)
    if doc is None:
        return no_encontrado(aj)
    return resp_html(V.documento_admin(s, aj, doc, req.base + "/d/" + doc["token"], contrato_de(con, doc), msg(req)))


def admin_doc_guardar(con, req, aj, did):
    exigir_admin(con, req)
    doc = doc_por_id(con, did)
    if doc is None or doc["estado"] not in ("borrador", "cambios", "enviada"):
        return no_encontrado(aj)
    partidas = []
    for desc, monto in zip(req.listas.get("p_desc", []), req.listas.get("p_monto", [])):
        desc = desc.strip()[:300]
        if desc or monto.strip():
            partidas.append({"desc": desc, "monto": numero(monto)})
    servicio = req.form.get("servicio", "")
    if servicio not in V.SERVICIOS:
        servicio = doc["servicio"]
    enviar = req.form.get("accion") == "enviar" and bool(req.campo("cliente"))
    estado = "enviada" if enviar else ("borrador" if doc["estado"] == "borrador" else doc["estado"])
    con.execute(
        "UPDATE documentos SET cliente=?, telefono=?, correo=?, servicio=?, detalle=?, partidas=?, total=?, texto=?,"
        " estado=?, enviada=COALESCE(?, enviada) WHERE id=?",
        (req.campo("cliente", 120), req.campo("telefono", 30), req.campo("correo", 120), servicio,
         req.campo("detalle", 3000), json.dumps(partidas, ensure_ascii=False), sum(p["monto"] for p in partidas),
         req.campo("texto", 20000), estado, ahora() if enviar else None, did))
    return redirigir("/admin/doc/{}?m={}".format(did, "enviado" if enviar else "guardado"))


def admin_doc_anular(con, req, aj, did):
    exigir_admin(con, req)
    con.execute("UPDATE documentos SET estado='anulada' WHERE id=? AND estado!='firmada'", (did,))
    return redirigir("/admin/doc/{}?m=anulado".format(did))


def admin_doc_contrato(con, req, aj, did):
    exigir_admin(con, req)
    doc = doc_por_id(con, did)
    if doc is None or doc["clase"] != "proforma" or doc["estado"] != "firmada":
        return no_encontrado(aj)
    existente = contrato_de(con, doc)
    if existente is not None:
        return redirigir("/admin/doc/{}".format(existente["id"]))
    d = {k: doc[k] for k in ("solicitud_id", "servicio", "cliente", "telefono", "correo", "detalle", "partidas", "total")}
    d.update(clase="contrato", origen_id=doc["id"])
    d["texto"] = texto_inicial(con, aj, d)
    return redirigir("/admin/doc/{}?m=contrato".format(insertar_doc(con, d)))


def admin_vehiculos(con, req, aj):
    s = exigir_admin(con, req)
    return resp_html(V.vehiculos_admin(s, aj, con.execute("SELECT * FROM vehiculos ORDER BY id").fetchall(), msg(req)))


def admin_veh_guardar(con, req, aj):
    exigir_admin(con, req)
    nombre = req.campo("nombre", 80)
    if not nombre:
        return redirigir("/admin/vehiculos")
    vals = [nombre, req.campo("anio", 8), numero(req.form.get("semanal")), numero(req.form.get("deposito")),
            int(numero(req.form.get("millas"))), numero(req.form.get("milla_extra")), req.campo("descripcion", 300),
            1 if req.form.get("activo") == "1" else 0]
    foto = guardar_foto(req.form.get("foto_data", ""))
    vid = req.form.get("id", "")
    if vid.isdigit():
        con.execute("UPDATE vehiculos SET nombre=?, anio=?, semanal=?, deposito=?, millas=?, milla_extra=?,"
                    " descripcion=?, activo=? WHERE id=?", vals + [int(vid)])
        if foto:
            con.execute("UPDATE vehiculos SET foto=? WHERE id=?", (foto, int(vid)))
    else:
        con.execute("INSERT INTO vehiculos (nombre, anio, semanal, deposito, millas, milla_extra, descripcion, activo, foto)"
                    " VALUES (?,?,?,?,?,?,?,?,?)", vals + [foto])
    return redirigir("/admin/vehiculos?m=guardado")


def admin_veh_borrar(con, req, aj, vid):
    exigir_admin(con, req)
    con.execute("DELETE FROM vehiculos WHERE id=?", (vid,))
    return redirigir("/admin/vehiculos?m=borrado")


def admin_ajustes(con, req, aj):
    s = exigir_admin(con, req)
    if req.metodo == "GET":
        return resp_html(V.ajustes_admin(s, aj, msg(req)))
    limites = {"negocio": 80, "telefono": 30, "correo": 120, "zona": 120, "movilidad_url": 200, "maquina_nombre": 80,
               "firmante": 120, "requisitos": 3000, "cond_proforma": 5000, "tpl_carro": 20000, "tpl_servicio": 20000}
    for clave, maximo in limites.items():
        if clave in req.form:
            valor = req.campo(clave, maximo)
            if clave == "movilidad_url" and not valor.startswith(("https://", "http://")):
                continue
            if clave in ("negocio", "telefono") and not valor:
                continue
            db.guardar_ajuste(con, clave, valor)
    for clave in ("foto_basura", "foto_maquina"):
        foto = guardar_foto(req.form.get(clave + "_data", ""))
        if foto:
            db.guardar_ajuste(con, clave, foto)
    if firma_valida(req.form.get("firma", "")):
        db.guardar_ajuste(con, "firma_negocio", req.form["firma"])
    error = ""
    nueva = req.form.get("clave_nueva", "")
    if nueva:
        if len(nueva) < 8 or not db.verificar_clave(req.form.get("clave_actual", ""), aj["clave"]):
            error = "La contraseña no se cambió: revisa la contraseña actual y que la nueva tenga al menos 8 caracteres."
        else:
            db.guardar_ajuste(con, "clave", db.hash_clave(nueva))
            con.execute("DELETE FROM sesiones WHERE id!=?", (s["id"],))
    if error:
        return resp_html(V.ajustes_admin(s, db.ajustes(con), "", error))
    return redirigir("/admin/ajustes?m=guardado")


# ------------------------------------------------------------ rutas

RUTAS = [
    ("GET", r"/", inicio),
    ("POST", r"/aplicacion", aplicacion),
    ("POST", r"/cotizacion", cotizacion),
    ("GET", r"/gracias", gracias),
    ("GET", r"/d/([A-Za-z0-9_\-]{20,60})", doc_cliente),
    ("POST", r"/d/([A-Za-z0-9_\-]{20,60})/cambios", doc_cambios),
    ("POST", r"/d/([A-Za-z0-9_\-]{20,60})/firmar", doc_firmar),
    ("GET", r"/admin/entrar", admin_entrar),
    ("POST", r"/admin/entrar", admin_entrar),
    ("POST", r"/admin/salir", admin_salir),
    ("GET", r"/admin/?", admin_inicio),
    ("GET", r"/admin/documentos", admin_documentos),
    ("GET", r"/admin/solicitud/(\d{1,9})", admin_solicitud),
    ("POST", r"/admin/solicitud/(\d{1,9})/estado", admin_sol_estado),
    ("POST", r"/admin/solicitud/(\d{1,9})/notas", admin_sol_notas),
    ("POST", r"/admin/solicitud/(\d{1,9})/documento", admin_sol_documento),
    ("POST", r"/admin/doc/nuevo", admin_doc_nuevo),
    ("GET", r"/admin/doc/(\d{1,9})", admin_doc),
    ("POST", r"/admin/doc/(\d{1,9})/guardar", admin_doc_guardar),
    ("POST", r"/admin/doc/(\d{1,9})/anular", admin_doc_anular),
    ("POST", r"/admin/doc/(\d{1,9})/contrato", admin_doc_contrato),
    ("GET", r"/admin/vehiculos", admin_vehiculos),
    ("POST", r"/admin/vehiculos/guardar", admin_veh_guardar),
    ("POST", r"/admin/vehiculos/(\d{1,9})/borrar", admin_veh_borrar),
    ("GET", r"/admin/ajustes", admin_ajustes),
    ("POST", r"/admin/ajustes", admin_ajustes),
]
RUTAS = [(m, re.compile(p), f) for m, p, f in RUTAS]


def despachar(env):
    ruta = env.get("PATH_INFO", "/") or "/"
    if env["REQUEST_METHOD"] == "GET":
        for prefijo, carpeta in (("/static/img/", os.path.join(STATIC, "img")), ("/static/", STATIC),
                                 ("/uploads/", db.UPLOADS)):
            if ruta.startswith(prefijo):
                r = archivo(carpeta, ruta[len(prefijo):])
                if r:
                    return r
                break
    con = db.connect()
    try:
        aj = db.ajustes(con)
        try:
            req = Req(env)
            for metodo, patron, funcion in RUTAS:
                m = patron.fullmatch(ruta)
                if m and metodo == req.metodo:
                    with con:
                        return funcion(con, req, aj, *m.groups())
            return no_encontrado(aj)
        except Fin as fin:
            return fin.resp
    finally:
        con.close()


def application(env, start_response):
    try:
        estado, cabeceras, cuerpo = despachar(env)
    except Exception:
        import traceback
        traceback.print_exc()
        estado, cabeceras = "500 Internal Server Error", [("Content-Type", "text/plain; charset=utf-8")]
        cuerpo = "Ocurrió un error. Intenta de nuevo.".encode("utf-8")
    start_response(estado, cabeceras + CABECERAS + [("Content-Length", str(len(cuerpo)))])
    return [cuerpo]


db.init()

if __name__ == "__main__":
    from socketserver import ThreadingMixIn
    from wsgiref.simple_server import WSGIServer, WSGIRequestHandler, make_server

    class Servidor(ThreadingMixIn, WSGIServer):
        daemon_threads = True

    class Silencioso(WSGIRequestHandler):
        def log_message(self, *a):
            pass

    puerto = int(os.environ.get("PORT", "8000"))
    print("VR2 Rentas funcionando en http://localhost:{}  (panel: /admin)  Ctrl+C para detener".format(puerto))
    make_server("127.0.0.1", puerto, application, server_class=Servidor, handler_class=Silencioso).serve_forever()
