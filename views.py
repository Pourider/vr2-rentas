"""HTML de VR2 Rentas: página pública, documentos para firmar y panel."""
import html
import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

try:
    from zoneinfo import ZoneInfo
    ZONA = ZoneInfo("America/Chicago")
except Exception:  # Windows sin tzdata
    ZONA = timezone(timedelta(hours=-6))

SERVICIOS = {"carro": "Renta de carro", "basura": "Retiro de basura", "maquina": "Renta de la máquina"}
ESTADOS_SOL = {"nueva": "Nueva", "aprobada": "Aprobada", "rechazada": "Rechazada",
               "cotizada": "Con documento", "cerrada": "Cerrada"}
ESTADOS_DOC = {"borrador": "Borrador", "enviada": "Enviada al cliente", "cambios": "Cambios pedidos",
               "firmada": "Firmada", "anulada": "Anulada"}
CLASES = {"proforma": "Proforma", "contrato": "Contrato"}
USOS = ["Uber", "Lyft", "Amazon Flex", "Entregas", "Uso personal", "Otro"]


def e(v):
    return html.escape("" if v is None else str(v), quote=True)


def dinero(v):
    try:
        v = float(v or 0)
    except (TypeError, ValueError):
        v = 0.0
    return "${:,.0f}".format(v) if v == int(v) else "${:,.2f}".format(v)


def num(v):
    try:
        v = float(v or 0)
    except (TypeError, ValueError):
        return "0"
    return str(int(v)) if v == int(v) else "{:.2f}".format(v)


def fecha_local(iso, hora=True):
    if not iso:
        return ""
    try:
        d = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(ZONA)
    except ValueError:
        return iso
    return d.strftime("%d/%m/%Y %I:%M %p") + " (hora central)" if hora else d.strftime("%d/%m/%Y")


def tel_digitos(tel):
    d = re.sub(r"\D", "", tel or "")
    return "1" + d if len(d) == 10 else d


def wa_link(tel, texto=""):
    return "https://wa.me/{}?text={}".format(tel_digitos(tel), quote(texto))


def sms_link(tel, texto=""):
    return "sms:+{}?&body={}".format(tel_digitos(tel), quote(texto))


def parrafos(texto):
    return "".join("<p>{}</p>".format(e(l)) for l in (texto or "").splitlines() if l.strip())


def opciones(pares, sel=""):
    return "".join(
        '<option value="{}"{}>{}</option>'.format(e(v), " selected" if str(v) == str(sel) else "", e(t))
        for v, t in pares)


def foto_url(nombre, respaldo):
    return "/uploads/" + nombre if nombre else "/static/img/" + respaldo


def pagina(titulo, cuerpo, clase=""):
    return """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Condensed:wght@600;700&display=swap">
<link rel="stylesheet" href="/static/style.css">
</head><body class="{c}">{b}<script src="/static/app.js"></script></body></html>""".format(
        t=e(titulo), c=clase, b=cuerpo)


# ---------------------------------------------------------------- pública

def inicio(aj, vehiculos, error="", previo=None):
    previo = previo or {}
    neg, tel = e(aj["negocio"]), aj["telefono"]
    wa = e(wa_link(tel, "Hola, vengo de la página de " + aj["negocio"] + "."))
    primero = vehiculos[0] if vehiculos else None
    desde = '<p class="precio">{} <small>/ semana</small></p>'.format(dinero(primero["semanal"])) if primero \
        else '<p class="precio">Consultar</p>'

    bloques = ""
    for v in vehiculos:
        nombre = e((v["nombre"] + " " + v["anio"]).strip())
        bloques += """
<div class="veh">
  <img class="veh-foto" src="{foto}" alt="{nombre}">
  <div>
    <h3>{nombre}</h3><p class="suave">{desc}</p>
    <table class="precios">
      <tr><td>Renta semanal</td><td>{sem} / semana</td></tr>
      <tr><td>Depósito (al inicio)</td><td>{dep}</td></tr>
      <tr><td>Millas incluidas</td><td>{mi:,} por semana</td></tr>
      <tr><td>Milla extra</td><td>{ext}</td></tr>
    </table>
  </div>
</div>""".format(foto=e(foto_url(v["foto"], "carro.svg")), nombre=nombre, desc=e(v["descripcion"]),
                 sem=dinero(v["semanal"]), dep=dinero(v["deposito"]), mi=int(v["millas"] or 0),
                 ext=dinero(v["milla_extra"]))
    if not vehiculos:
        bloques = '<p class="suave">Por ahora no hay vehículos disponibles. Escríbenos para avisarte.</p>'

    reqs = "".join("<li>{}</li>".format(e(l)) for l in aj["requisitos"].splitlines() if l.strip())
    veh_ops = opciones([(v["id"], "{} {} — {}/semana".format(v["nombre"], v["anio"], dinero(v["semanal"])))
                        for v in vehiculos], previo.get("vehiculo_id", ""))
    aviso = '<div class="aviso error" id="aviso">{}</div>'.format(e(error)) if error else ""

    def val(k):
        return e(previo.get(k, ""))

    cuerpo = """
<header class="nav"><div class="cont nav-in">
  <a class="marca" href="#inicio">{neg}</a>
  <nav><a href="#servicios">Servicios</a><a href="#carros">Renta de carros</a><a href="#basura">Basura</a>
  <a href="#maquina">La máquina</a><a href="#proceso">Cómo funciona</a></nav>
  <a class="btn" href="#cotizar">Pedir cotización</a>
</div></header>

<section class="hero cont" id="inicio">
  <span class="pastilla">{neg} — {zona}</span>
  <h1>Renta de carros, retiro de basura y renta de máquina</h1>
  <p class="lead">Tres servicios en un solo lugar. La renta de carros tiene vehículos, requisitos y precios claros.
  Para basura y la máquina, describes el trabajo y te preparamos la cotización.</p>
  <div class="fila"><a class="btn" href="#carros">Ver la renta de carros</a>
  <a class="btn borde" href="#cotizar">Describir mi trabajo</a></div>
</section>
{aviso}
<section class="cont" id="servicios">
  <p class="sobre">Página principal</p><h2>Nuestros servicios</h2>
  <p class="suave">Elige un servicio para ver el detalle. El carro se renta con aplicación; la basura y la máquina
  se cotizan según el trabajo.</p>
  <div class="tarjetas">
    <article class="tarjeta"><img src="{fcarro}" alt="Renta de carros"><div><h3>Renta de carros</h3>
      <p>Carro listo para trabajar en Uber, Lyft, Amazon Flex y plataformas similares, con renta semanal y millas incluidas.</p>
      {desde}<a class="btn oscuro" href="#carros">Ver vehículos, requisitos y precios</a></div></article>
    <article class="tarjeta"><img src="{fbasura}" alt="Retiro de basura"><div><h3>Retiro de basura</h3>
      <p>Recogemos muebles, escombros, limpieza de casas, garajes y terrenos. El precio depende del trabajo: se cotiza caso por caso.</p>
      <p class="precio">Cotización <small>sin compromiso</small></p><a class="btn oscuro" href="#basura">Cómo pedir la cotización</a></div></article>
    <article class="tarjeta"><img src="{fmaq}" alt="Renta de la máquina"><div><h3>Renta de la máquina</h3>
      <p>Mini skid steer {maq} para mover tierra, escombros, troncos y trabajos en espacios reducidos.</p>
      <p class="precio">Cotización <small>por trabajo o por día</small></p><a class="btn oscuro" href="#maquina">Ver la máquina</a></div></article>
  </div>
  <div class="banda"><div><h3>¿Necesitas transporte? Servicio de movilidad VR2</h3>
    <p class="suave">Viajes privados, al aeropuerto y traslados: chofer, reserva y tarifas en su propia página.</p></div>
    <a class="btn" href="{mov}" target="_blank" rel="noopener">Ir al servicio de movilidad →</a></div>
</section>

<section class="franja" id="proceso"><div class="cont">
  <p class="sobre">El proceso, paso a paso</p><h2>De la solicitud a la firma</h2>
  <ol class="pasos">
    <li><b>Envías tu solicitud</b>Para carros llenas la aplicación; para basura o la máquina describes el trabajo.</li>
    <li><b>Recibes la cotización</b>Revisamos tu solicitud y te pasamos el precio. En carros, los precios ya están publicados.</li>
    <li><b>Proforma</b>Te llega un enlace con la proforma: el detalle y el monto. Puedes pedir cambios o aceptarla.</li>
    <li><b>Firma de la proforma</b>Al aceptarla, la firmas desde tu teléfono o computadora. Sin papeles.</li>
    <li><b>Contrato</b>Con la proforma firmada se genera el contrato, con los mismos datos y monto.</li>
    <li><b>Firma del contrato</b>Firmas el contrato y queda cerrado: se agenda el trabajo o la entrega del vehículo.</li>
  </ol>
</div></section>

<section class="cont" id="carros">
  <p class="sobre">Servicio 1</p><h2>Renta de carros</h2>
  <p class="suave">Pensada para quien quiere trabajar manejando. Si quieres un vehículo, el primer paso es llenar la aplicación.</p>
  {bloques}
  <h3 class="sub">Requisitos</h3><ul class="checks">{reqs}</ul>
  <form class="caja" id="aplicar" method="post" action="/aplicacion">
    <h3>Aplicación para rentar un vehículo</h3>
    <p class="suave">Llena tus datos. Revisamos tu solicitud y, si es aprobada, te enviamos la proforma para firmar.</p>
    <input class="trampa" type="text" name="sitio" tabindex="-1" autocomplete="off">
    <div class="rejilla">
      <label>Nombre completo *<input name="nombre" required maxlength="120" value="{p_nombre}"></label>
      <label>Teléfono *<input name="telefono" type="tel" required maxlength="30" value="{p_telefono}"></label>
      <label>Correo electrónico<input name="correo" type="email" maxlength="120" value="{p_correo}"></label>
      <label>N.º de licencia de conducir *<input name="licencia" required maxlength="40" value="{p_licencia}"></label>
      <label>¿Para qué trabajo lo vas a usar? *<select name="uso" required><option value="">Selecciona…</option>{usos}</select></label>
      <label>Vehículo<select name="vehiculo_id">{veh_ops}</select></label>
      <label>Fecha en que lo necesitas<input name="inicio" type="date" value="{p_inicio}"></label>
      <label>¿Cuántas semanas?<input name="semanas" type="number" min="1" max="104" placeholder="Ej. 4" value="{p_semanas}"></label>
    </div>
    <label>Algo más que debamos saber<textarea name="notas" rows="3" maxlength="1500"
      placeholder="Dirección, experiencia manejando en plataformas, etc.">{p_notas}</textarea></label>
    <button class="btn" type="submit">Enviar aplicación</button>
  </form>
</section>

<section class="franja" id="basura"><div class="cont dos">
  <img src="{fbasura}" alt="Retiro de basura">
  <div><p class="sobre">Servicio 2</p><h2>Retiro de basura</h2>
    <p>Retiramos lo que ya no quieres y lo llevamos a disposición. Cada trabajo es distinto, por eso
    <b>no hay precio fijo: se cotiza según el trabajo</b>.</p>
    <ul class="checks"><li>Muebles y electrodomésticos viejos</li><li>Escombros de remodelación</li>
    <li>Limpieza de casas, garajes, sótanos y terrenos</li><li>Desechos de jardín y troncos</li></ul>
    <p class="nota"><b>Para cotizarte:</b> describe qué hay que retirar, en qué dirección o zona y, si puedes, manda fotos por WhatsApp.</p>
    <a class="btn" href="#cotizar" data-servicio="basura">Describir mi trabajo</a></div>
</div></section>

<section class="cont dos" id="maquina">
  <img src="{fmaq}" alt="Mini skid steer">
  <div><p class="sobre">Servicio 3</p><h2>Renta de la máquina — mini skid steer</h2>
    <p><b>{maq}</b>, mini skid steer de orugas: entra donde una máquina grande no puede y hace el trabajo pesado
    en patios, terrenos y obras chicas.</p>
    <ul class="checks"><li>Mover tierra, grava y escombros</li><li>Nivelar terrenos y patios</li>
    <li>Mover troncos y material pesado</li><li>Trabajos con accesorios, según la tarea</li></ul>
    <p class="nota"><b>Para cotizarte:</b> describe qué hay que mover o hacer, dónde y por cuántos días.</p>
    <a class="btn" href="#cotizar" data-servicio="maquina">Describir mi trabajo</a></div>
</section>

<section class="franja" id="cotizar"><div class="cont">
  <p class="sobre">Basura y máquina</p><h2>Pide tu cotización</h2>
  <p class="suave">Describe el trabajo. Con tu descripción preparamos la cotización y te enviamos la proforma.</p>
  <form class="caja" method="post" action="/cotizacion">
    <input class="trampa" type="text" name="sitio" tabindex="-1" autocomplete="off">
    <div class="rejilla">
      <label>Servicio *<select name="tipo" id="tipo-cot" required><option value="">Selecciona…</option>
        <option value="basura">Retiro de basura</option><option value="maquina">Renta de la máquina</option></select></label>
      <label>Tu nombre *<input name="nombre" required maxlength="120"></label>
      <label>Tu teléfono *<input name="telefono" type="tel" required maxlength="30"></label>
      <label>Correo electrónico<input name="correo" type="email" maxlength="120"></label>
    </div>
    <label>Dirección o zona del trabajo<input name="direccion" maxlength="200" placeholder="Ej. Overland Park, KS"></label>
    <label>Describe el trabajo *<textarea name="descripcion" rows="4" required maxlength="2000"
      placeholder="Ej. Necesito retirar los escombros de una remodelación de baño y un sofá viejo. Está en el garaje."></textarea></label>
    <button class="btn" type="submit">Enviar solicitud</button>
  </form>
</div></section>

<footer class="pie"><div class="cont pie-in">
  <div><h4>{neg}</h4><p>Renta de carros · Retiro de basura · Renta de máquina</p><p>{zona}</p></div>
  <div><h4>Contacto</h4><p>Teléfono / WhatsApp: <a href="{wa}">{tel}</a></p>{correo}</div>
  <div><h4>Servicio de movilidad</h4><p><a href="{mov}" target="_blank" rel="noopener">Viajes privados y traslados →</a></p></div>
</div></footer>
<a class="wa" href="{wa}" target="_blank" rel="noopener">WhatsApp</a>
""".format(
        neg=neg, zona=e(aj["zona"]), aviso=aviso, desde=desde, bloques=bloques, reqs=reqs, veh_ops=veh_ops,
        fcarro=e(foto_url(primero["foto"] if primero else "", "carro.svg")),
        fbasura=e(foto_url(aj["foto_basura"], "basura.svg")), fmaq=e(foto_url(aj["foto_maquina"], "maquina.svg")),
        maq=e(aj["maquina_nombre"]), mov=e(aj["movilidad_url"]), wa=wa, tel=e(tel),
        correo='<p>Correo: <a href="mailto:{0}">{0}</a></p>'.format(e(aj["correo"])) if aj["correo"] else "",
        usos=opciones([(u, u) for u in USOS], previo.get("uso", "")),
        p_nombre=val("nombre"), p_telefono=val("telefono"), p_correo=val("correo"), p_licencia=val("licencia"),
        p_inicio=val("inicio"), p_semanas=val("semanas"), p_notas=val("notas"))
    return pagina(aj["negocio"] + " — renta de carros, retiro de basura y renta de máquina", cuerpo, "publica")


def gracias(aj, ref, tipo):
    texto = "Hola, acabo de enviar la solicitud {} ({}) en la página.".format(ref, SERVICIOS.get(tipo, ""))
    siguiente = ("Revisamos tu aplicación. Si es aprobada, te enviamos por mensaje el enlace de la proforma para que la revises y la firmes."
                 if tipo == "carro" else
                 "Revisamos tu descripción, preparamos la cotización y te enviamos por mensaje el enlace de la proforma.")
    cuerpo = """<main class="cont angosto centro">
<span class="pastilla">Solicitud {ref}</span><h1>Recibimos tu solicitud</h1>
<p class="lead">{sig}</p>
<p class="suave">Si quieres avisarnos o mandar fotos, escríbenos por WhatsApp.</p>
<div class="fila centro"><a class="btn" href="{wa}" target="_blank" rel="noopener">Avisar por WhatsApp</a>
<a class="btn borde" href="/">Volver al inicio</a></div></main>""".format(
        ref=e(ref), sig=e(siguiente), wa=e(wa_link(aj["telefono"], texto)))
    return pagina("Solicitud recibida — " + aj["negocio"], cuerpo, "publica")


def mensaje(aj, titulo, texto):
    cuerpo = """<main class="cont angosto centro"><h1>{}</h1><p class="lead">{}</p>
<a class="btn borde" href="/">Ir al inicio</a></main>""".format(e(titulo), e(texto))
    return pagina(titulo + " — " + aj["negocio"], cuerpo, "publica")


# ---------------------------------------------------------------- documento

def hoja(doc, aj):
    """La 'hoja' del documento, igual para el cliente y para el panel."""
    partidas = json.loads(doc["partidas"] or "[]")
    filas = "".join("<tr><td>{}</td><td>{}</td></tr>".format(e(p.get("desc")), dinero(p.get("monto")))
                    for p in partidas)
    firma = ""
    if doc["estado"] == "firmada":
        negocio = ""
        if doc["clase"] == "contrato" and aj["firma_negocio"]:
            negocio = """<div class="firma-caja"><img src="{}" alt="Firma de {}"><p><b>{}</b><br>Por {}</p></div>""".format(
                e(aj["firma_negocio"]), e(aj["negocio"]), e(aj["firmante"] or aj["negocio"]), e(aj["negocio"]))
        firma = """<div class="firmas"><div class="firma-caja"><img src="{img}" alt="Firma del cliente">
<p><b>{nom}</b><br>Firmado electrónicamente el {fecha}</p></div>{negocio}</div>
<p class="huella">Registro de firma — IP: {ip} · Huella del documento (SHA-256): {huella}</p>""".format(
            img=e(doc["firma"]), nom=e(doc["firmante"]), fecha=e(fecha_local(doc["firmada"])),
            negocio=negocio, ip=e(doc["firma_ip"]), huella=e(doc["huella"]))
    return """<article class="hoja">
<header><div><h2>{clase} {num}</h2><p>{neg} · {zona} · Tel. {tel}</p></div>
<span class="estado e-{est}">{estado}</span></header>
<dl class="datos"><div><dt>Cliente</dt><dd>{cli}</dd></div><div><dt>Teléfono</dt><dd>{ctel}</dd></div>
<div><dt>Servicio</dt><dd>{serv}</dd></div><div><dt>Fecha</dt><dd>{fecha}</dd></div></dl>
{detalle}
<table class="partidas"><thead><tr><th>Concepto</th><th>Monto (USD)</th></tr></thead><tbody>{filas}</tbody>
<tfoot><tr><td>Total</td><td>{total}</td></tr></tfoot></table>
<div class="texto">{texto}</div>{firma}</article>""".format(
        clase=CLASES[doc["clase"]], num=e(doc["numero"]), neg=e(aj["negocio"]), zona=e(aj["zona"]),
        tel=e(aj["telefono"]), est=e(doc["estado"]), estado=ESTADOS_DOC.get(doc["estado"], ""),
        cli=e(doc["cliente"]), ctel=e(doc["telefono"]), serv=e(SERVICIOS.get(doc["servicio"], "")),
        fecha=e(fecha_local(doc["enviada"] or doc["creada"], hora=False)),
        detalle='<div class="detalle"><h4>Detalle</h4>{}</div>'.format(parrafos(doc["detalle"])) if doc["detalle"] else "",
        filas=filas, total=dinero(doc["total"]), texto=parrafos(doc["texto"]), firma=firma)


def documento_cliente(doc, aj, contrato=None, error=""):
    clase = CLASES[doc["clase"]].lower()
    acciones = ""
    if doc["estado"] == "enviada":
        acciones = """
{error}
<details class="caja"><summary>Pedir cambios</summary>
<form method="post" action="/d/{tok}/cambios">
<label>¿Qué hay que cambiar?<textarea name="cambios" rows="3" required maxlength="1500"></textarea></label>
<button class="btn borde" type="submit">Enviar cambios</button></form></details>
<form class="caja" method="post" action="/d/{tok}/firmar" data-firma-form>
<h3>Aceptar y firmar {art} {clase}</h3>
<label>Tu nombre completo *<input name="firmante" required maxlength="120" value="{cli}"></label>
<p class="etq">Firma con el dedo o con el mouse *</p>
<canvas class="pad" width="700" height="220"></canvas><input type="hidden" name="firma">
<button class="enlace" type="button" data-limpiar>Borrar firma</button>
<label class="check"><input type="checkbox" name="acepto" value="1" required>
He leído {art} {clase}, acepto su contenido y acepto firmar electrónicamente.</label>
<button class="btn" type="submit">Aceptar y firmar</button></form>""".format(
            error='<div class="aviso error">{}</div>'.format(e(error)) if error else "",
            tok=e(doc["token"]), clase=clase, art="la" if doc["clase"] == "proforma" else "el", cli=e(doc["cliente"]))
    elif doc["estado"] == "cambios":
        acciones = '<div class="aviso">Recibimos tu pedido de cambios. Te avisaremos cuando la versión corregida esté lista en este mismo enlace.</div>'
    elif doc["estado"] == "firmada":
        sig = ""
        if doc["clase"] == "proforma":
            if contrato is not None and contrato["estado"] in ("enviada", "firmada"):
                sig = ' <a href="/d/{}">Ver el contrato →</a>'.format(e(contrato["token"]))
            else:
                sig = " Te enviaremos el contrato para firmarlo."
        acciones = '<div class="aviso ok">Documento firmado.{}</div><button class="btn borde" type="button" data-imprimir>Imprimir o guardar en PDF</button>'.format(sig)
    elif doc["estado"] == "anulada":
        acciones = '<div class="aviso error">Este documento fue anulado.</div>'
    cuerpo = '<main class="cont angosto doc"><a class="marca" href="/">{}</a>{}{}</main>'.format(
        e(aj["negocio"]), hoja(doc, aj), acciones)
    return pagina("{} {} — {}".format(CLASES[doc["clase"]], doc["numero"], aj["negocio"]), cuerpo, "publica")


# ---------------------------------------------------------------- panel

def csrf(ses):
    return '<input type="hidden" name="csrf" value="{}">'.format(e(ses["csrf"]))


def panel(titulo, cuerpo, ses, aj, msg=""):
    barra = """<header class="pnav"><a class="marca" href="/admin">{} · Panel</a>
<nav><a href="/admin">Solicitudes</a><a href="/admin/documentos">Documentos</a><a href="/admin/vehiculos">Vehículos</a>
<a href="/admin/ajustes">Ajustes</a><a href="/" target="_blank">Ver página</a></nav>
<form method="post" action="/admin/salir">{}<button class="enlace" type="submit">Salir</button></form></header>""".format(
        e(aj["negocio"]), csrf(ses))
    aviso = '<div class="aviso ok">{}</div>'.format(e(msg)) if msg else ""
    return pagina(titulo + " — Panel", barra + '<main class="pmain">' + aviso + cuerpo + "</main>", "panel")


def entrar(aj, crear, error=""):
    err = '<div class="aviso error">{}</div>'.format(e(error)) if error else ""
    if crear:
        campos = """<p class="suave">Es la primera vez: crea la contraseña del panel (mínimo 8 caracteres).</p>
<label>Contraseña nueva<input type="password" name="clave" required minlength="8" autocomplete="new-password"></label>
<label>Repítela<input type="password" name="clave2" required minlength="8" autocomplete="new-password"></label>"""
    else:
        campos = '<label>Contraseña<input type="password" name="clave" required autocomplete="current-password"></label>'
    cuerpo = """<main class="cont angosto"><form class="caja" method="post" action="/admin/entrar">
<h1>Panel de {}</h1>{}{}<button class="btn" type="submit">Entrar</button></form></main>""".format(
        e(aj["negocio"]), err, campos)
    return pagina("Entrar — Panel", cuerpo, "panel")


def lista_solicitudes(ses, aj, filas, filtro, msg=""):
    filtros = '<a class="chip{}" href="/admin">Todas</a>'.format("" if filtro else " on") + "".join(
        '<a class="chip{}" href="/admin?estado={}">{}</a>'.format(" on" if filtro == k else "", k, v)
        for k, v in ESTADOS_SOL.items())
    cuerpo_t = "".join("""<tr><td><a href="/admin/solicitud/{id}">S-{id}</a></td><td>{fecha}</td><td>{tipo}</td>
<td>{nom}</td><td>{tel}</td><td><span class="estado e-{est}">{estado}</span></td></tr>""".format(
        id=r["id"], fecha=e(fecha_local(r["creada"], hora=False)), tipo=e(SERVICIOS.get(r["tipo"], r["tipo"])),
        nom=e(r["nombre"]), tel=e(r["telefono"]), est=e(r["estado"]), estado=ESTADOS_SOL.get(r["estado"], ""))
        for r in filas) or '<tr><td colspan="6" class="suave">No hay solicitudes.</td></tr>'
    cuerpo = """<h1>Solicitudes</h1><div class="chips">{}</div>
<table class="tabla"><thead><tr><th>N.º</th><th>Fecha</th><th>Servicio</th><th>Cliente</th><th>Teléfono</th><th>Estado</th></tr></thead>
<tbody>{}</tbody></table>""".format(filtros, cuerpo_t)
    return panel("Solicitudes", cuerpo, ses, aj, msg)


def tabla_docs(docs):
    return "".join("""<tr><td><a href="/admin/doc/{id}">{num}</a></td><td>{clase}</td><td>{cli}</td><td>{serv}</td>
<td>{total}</td><td><span class="estado e-{est}">{estado}</span></td></tr>""".format(
        id=d["id"], num=e(d["numero"]), clase=CLASES[d["clase"]], cli=e(d["cliente"]),
        serv=e(SERVICIOS.get(d["servicio"], "")), total=dinero(d["total"]), est=e(d["estado"]),
        estado=ESTADOS_DOC.get(d["estado"], "")) for d in docs)


def lista_documentos(ses, aj, docs, msg=""):
    cuerpo = """<h1>Documentos</h1>
<form class="fila" method="post" action="/admin/doc/nuevo">{csrf}
<select name="servicio">{servs}</select><button class="btn" type="submit">Nueva proforma en blanco</button></form>
<table class="tabla"><thead><tr><th>N.º</th><th>Clase</th><th>Cliente</th><th>Servicio</th><th>Total</th><th>Estado</th></tr></thead>
<tbody>{filas}</tbody></table>""".format(
        csrf=csrf(ses), servs=opciones(list(SERVICIOS.items())),
        filas=tabla_docs(docs) or '<tr><td colspan="6" class="suave">Todavía no hay documentos.</td></tr>')
    return panel("Documentos", cuerpo, ses, aj, msg)


def solicitud(ses, aj, s, datos, docs, vehiculo, msg=""):
    etiquetas = {"licencia": "Licencia de conducir", "uso": "Uso", "inicio": "Fecha en que lo necesita",
                 "semanas": "Semanas", "notas": "Notas del cliente", "direccion": "Dirección o zona",
                 "descripcion": "Descripción del trabajo"}
    extra = "".join("<div><dt>{}</dt><dd>{}</dd></div>".format(e(t), e(datos.get(k)))
                    for k, t in etiquetas.items() if datos.get(k))
    if vehiculo is not None:
        extra += "<div><dt>Vehículo</dt><dd>{} {}</dd></div>".format(e(vehiculo["nombre"]), e(vehiculo["anio"]))
    c = csrf(ses)
    botones = ""
    if s["tipo"] == "carro" and s["estado"] == "nueva":
        botones += """<form method="post" action="/admin/solicitud/{id}/estado">{c}
<button class="btn" name="estado" value="aprobada">Aprobar aplicación</button>
<button class="btn borde" name="estado" value="rechazada" data-confirm="¿Rechazar esta aplicación?">Rechazar</button></form>""".format(id=s["id"], c=c)
    if s["estado"] not in ("rechazada",) and not (s["tipo"] == "carro" and s["estado"] == "nueva"):
        botones += """<form method="post" action="/admin/solicitud/{id}/documento">{c}
<button class="btn" name="clase" value="proforma">Crear proforma</button>
<button class="btn borde" name="clase" value="contrato">Crear contrato directo</button></form>""".format(id=s["id"], c=c)
    if s["estado"] == "rechazada":
        botones += """<form method="post" action="/admin/solicitud/{id}/estado">{c}
<button class="btn borde" name="estado" value="nueva">Reabrir</button></form>""".format(id=s["id"], c=c)
    cuerpo = """<p><a href="/admin">← Solicitudes</a></p>
<h1>Solicitud S-{id} · {tipo} <span class="estado e-{est}">{estado}</span></h1>
<dl class="datos caja"><div><dt>Cliente</dt><dd>{nom}</dd></div>
<div><dt>Teléfono</dt><dd>{tel} · <a href="{wa}" target="_blank" rel="noopener">WhatsApp</a></dd></div>
<div><dt>Correo</dt><dd>{correo}</dd></div><div><dt>Recibida</dt><dd>{fecha}</dd></div>{extra}</dl>
<div class="fila">{botones}</div>
<h2>Documentos de esta solicitud</h2>
<table class="tabla"><tbody>{docs}</tbody></table>
<form class="caja" method="post" action="/admin/solicitud/{id}/notas">{c}
<label>Notas internas (el cliente no las ve)<textarea name="notas" rows="3" maxlength="3000">{notas}</textarea></label>
<button class="btn borde" type="submit">Guardar notas</button></form>""".format(
        id=s["id"], tipo=e(SERVICIOS.get(s["tipo"], "")), est=e(s["estado"]), estado=ESTADOS_SOL.get(s["estado"], ""),
        nom=e(s["nombre"]), tel=e(s["telefono"]), wa=e(wa_link(s["telefono"])), correo=e(s["correo"]) or "—",
        fecha=e(fecha_local(s["creada"])), extra=extra, botones=botones, c=c, notas=e(s["notas"]),
        docs=tabla_docs(docs) or '<tr><td class="suave">Ninguno todavía.</td></tr>')
    return panel("Solicitud S-{}".format(s["id"]), cuerpo, ses, aj, msg)


def documento_admin(ses, aj, doc, enlace, hijo, msg=""):
    c = csrf(ses)
    editable = doc["estado"] in ("borrador", "cambios", "enviada")
    clase = CLASES[doc["clase"]]
    volver = '<a href="/admin/solicitud/{0}">← Solicitud S-{0}</a>'.format(doc["solicitud_id"]) \
        if doc["solicitud_id"] else '<a href="/admin/documentos">← Documentos</a>'
    cab = '<p>{}</p><h1>{} {} <span class="estado e-{}">{}</span></h1>'.format(
        volver, clase, e(doc["numero"]), e(doc["estado"]), ESTADOS_DOC.get(doc["estado"], ""))

    compartir = ""
    if doc["estado"] in ("enviada", "cambios", "firmada"):
        texto = "Hola {}, aquí está tu {} de {} para revisar y firmar: {}".format(
            doc["cliente"], clase.lower(), aj["negocio"], enlace)
        mail = "mailto:{}?subject={}&body={}".format(
            quote(doc["correo"] or ""), quote("{} {} — {}".format(clase, doc["numero"], aj["negocio"])), quote(texto))
        compartir = """<div class="caja"><h3>Enlace para el cliente</h3>
<input class="copiable" readonly value="{enl}">
<div class="fila"><button class="btn borde" type="button" data-copiar="{enl}">Copiar enlace</button>
<a class="btn" href="{wa}" target="_blank" rel="noopener">Enviar por WhatsApp</a>
<a class="btn borde" href="{sms}">Enviar por mensaje de texto</a>
<a class="btn borde" href="{mail}">Enviar por correo</a>
<a class="btn borde" href="{enl}" target="_blank">Ver como cliente</a></div></div>""".format(
            enl=e(enlace), wa=e(wa_link(doc["telefono"], texto)), sms=e(sms_link(doc["telefono"], texto)), mail=e(mail))

    pedido = ""
    if doc["estado"] == "cambios":
        pedido = '<div class="aviso"><b>El cliente pidió cambios:</b>{}<p>Corrige el documento y vuelve a enviarlo.</p></div>'.format(
            parrafos(doc["cambios"]))

    if not editable:
        extra = ""
        if doc["estado"] == "firmada" and doc["clase"] == "proforma":
            if hijo is not None:
                extra = '<p><a class="btn" href="/admin/doc/{}">Ver el contrato {}</a></p>'.format(hijo["id"], e(hijo["numero"]))
            else:
                extra = '<form method="post" action="/admin/doc/{}/contrato">{}<button class="btn" type="submit">Generar contrato con estos datos</button></form>'.format(doc["id"], c)
        cuerpo = cab + compartir + extra + hoja(doc, aj) + \
            '<button class="btn borde" type="button" data-imprimir>Imprimir o guardar en PDF</button>'
        return panel("{} {}".format(clase, doc["numero"]), cuerpo, ses, aj, msg)

    partidas = json.loads(doc["partidas"] or "[]") or [{"desc": "", "monto": ""}]
    filas = "".join("""<tr><td><input name="p_desc" maxlength="300" value="{}"></td>
<td><input name="p_monto" type="number" step="0.01" min="0" value="{}"></td>
<td><button class="enlace" type="button" data-quitar>Quitar</button></td></tr>""".format(
        e(p.get("desc")), e(num(p.get("monto")) if p.get("monto") not in ("", None) else "")) for p in partidas)
    cuerpo = cab + pedido + compartir + """
<form class="caja" method="post" action="/admin/doc/{id}/guardar">{c}
<div class="rejilla">
  <label>Cliente *<input name="cliente" required maxlength="120" value="{cli}"></label>
  <label>Teléfono<input name="telefono" maxlength="30" value="{tel}"></label>
  <label>Correo<input name="correo" type="email" maxlength="120" value="{correo}"></label>
  <label>Servicio<select name="servicio">{servs}</select></label>
</div>
<label>Detalle del trabajo o de la renta<textarea name="detalle" rows="3" maxlength="3000">{detalle}</textarea></label>
<p class="etq">Conceptos y montos</p>
<table class="partidas-ed" data-partidas><tbody>{filas}</tbody></table>
<div class="fila entre"><button class="enlace" type="button" data-agregar>+ Agregar concepto</button>
<p class="total">Total: <b data-total>{total}</b></p></div>
<label>{etq_texto}<textarea name="texto" rows="{alto}" maxlength="20000">{texto}</textarea></label>
<div class="fila">
  <button class="btn borde" name="accion" value="guardar">Guardar borrador</button>
  <button class="btn" name="accion" value="enviar">{enviar}</button>
</div></form>
<form method="post" action="/admin/doc/{id}/anular">{c}
<button class="enlace peligro" type="submit" data-confirm="¿Anular este documento? El cliente ya no podrá firmarlo.">Anular documento</button></form>
""".format(id=doc["id"], c=c, cli=e(doc["cliente"]), tel=e(doc["telefono"]), correo=e(doc["correo"]),
           servs=opciones(list(SERVICIOS.items()), doc["servicio"]), detalle=e(doc["detalle"]), filas=filas,
           total=dinero(doc["total"]), texto=e(doc["texto"]),
           etq_texto="Texto del contrato" if doc["clase"] == "contrato" else "Condiciones de la proforma",
           alto=22 if doc["clase"] == "contrato" else 6,
           enviar="Guardar y volver a enviar" if doc["estado"] != "borrador" else "Guardar y generar enlace para el cliente")
    return panel("{} {}".format(clase, doc["numero"]), cuerpo, ses, aj, msg)


def _form_vehiculo(c, v=None):
    g = (lambda k, d="": v[k] if v is not None else d)
    return """<form class="caja" method="post" action="/admin/vehiculos/guardar">{c}
<input type="hidden" name="id" value="{id}">
<div class="rejilla">
  <label>Marca y modelo *<input name="nombre" required maxlength="80" value="{nombre}"></label>
  <label>Año<input name="anio" maxlength="8" value="{anio}"></label>
  <label>Renta semanal (USD)<input name="semanal" type="number" step="0.01" min="0" value="{sem}"></label>
  <label>Depósito (USD)<input name="deposito" type="number" step="0.01" min="0" value="{dep}"></label>
  <label>Millas incluidas por semana<input name="millas" type="number" min="0" value="{mi}"></label>
  <label>Precio por milla extra (USD)<input name="milla_extra" type="number" step="0.01" min="0" value="{ext}"></label>
</div>
<label>Descripción corta<input name="descripcion" maxlength="300" value="{desc}"></label>
<label>Foto (se ajusta sola de tamaño)<input type="file" accept="image/*" data-foto><input type="hidden" name="foto_data"></label>
<label class="check"><input type="checkbox" name="activo" value="1"{act}> Visible en la página</label>
<button class="btn" type="submit">Guardar vehículo</button></form>""".format(
        c=c, id=g("id"), nombre=e(g("nombre")), anio=e(g("anio")), sem=num(g("semanal", 0)), dep=num(g("deposito", 0)),
        mi=int(g("millas", 0) or 0), ext=num(g("milla_extra", 0)), desc=e(g("descripcion")),
        act=" checked" if (v is None or v["activo"]) else "")


def vehiculos_admin(ses, aj, vehiculos, msg=""):
    c = csrf(ses)
    items = "".join("""<details class="acordeon"><summary><img src="{foto}" alt=""> {nom} {anio} — {sem}/semana {oculto}</summary>
{form}<form method="post" action="/admin/vehiculos/{id}/borrar">{c}
<button class="enlace peligro" type="submit" data-confirm="¿Borrar este vehículo?">Borrar vehículo</button></form></details>""".format(
        foto=e(foto_url(v["foto"], "carro.svg")), nom=e(v["nombre"]), anio=e(v["anio"]), sem=dinero(v["semanal"]),
        oculto="" if v["activo"] else '<span class="estado">Oculto</span>', form=_form_vehiculo(c, v), id=v["id"], c=c)
        for v in vehiculos)
    cuerpo = "<h1>Vehículos</h1>{}<h2>Agregar vehículo</h2>{}".format(
        items or '<p class="suave">No hay vehículos.</p>', _form_vehiculo(c))
    return panel("Vehículos", cuerpo, ses, aj, msg)


def ajustes_admin(ses, aj, msg="", error=""):
    err = '<div class="aviso error">{}</div>'.format(e(error)) if error else ""
    firma = '<img class="firma-actual" src="{}" alt="Firma actual">'.format(e(aj["firma_negocio"])) if aj["firma_negocio"] \
        else '<p class="suave">Todavía no hay firma guardada.</p>'
    cuerpo = """<h1>Ajustes</h1>{err}
<form class="caja" method="post" action="/admin/ajustes">{c}
<h3>Datos del negocio</h3>
<div class="rejilla">
  <label>Nombre del negocio<input name="negocio" maxlength="80" value="{negocio}"></label>
  <label>Teléfono / WhatsApp<input name="telefono" maxlength="30" value="{telefono}"></label>
  <label>Correo<input name="correo" type="email" maxlength="120" value="{correo}"></label>
  <label>Zona<input name="zona" maxlength="120" value="{zona}"></label>
  <label>Enlace al servicio de movilidad<input name="movilidad_url" type="url" maxlength="200" value="{mov}"></label>
  <label>Modelo de la máquina<input name="maquina_nombre" maxlength="80" value="{maq}"></label>
</div>
<div class="rejilla">
  <label>Foto de retiro de basura<input type="file" accept="image/*" data-foto><input type="hidden" name="foto_basura_data"></label>
  <label>Foto de la máquina<input type="file" accept="image/*" data-foto><input type="hidden" name="foto_maquina_data"></label>
</div>
<label>Requisitos para rentar (uno por línea)<textarea name="requisitos" rows="6" maxlength="3000">{req}</textarea></label>
<h3>Textos de los documentos</h3>
<label>Condiciones de la proforma<textarea name="cond_proforma" rows="5" maxlength="5000">{cond}</textarea></label>
<p class="suave">En las plantillas de contrato puedes usar: {{{{negocio}}}}, {{{{cliente}}}}, {{{{telefono}}}}, {{{{detalle}}}}, {{{{partidas}}}},
{{{{total}}}}, {{{{fecha}}}} y, para carros, {{{{vehiculo}}}}, {{{{licencia}}}}, {{{{inicio}}}}, {{{{semanas}}}}, {{{{semanal}}}}, {{{{deposito}}}},
{{{{millas}}}}, {{{{milla_extra}}}}.</p>
<label>Plantilla del contrato de renta de carro<textarea name="tpl_carro" rows="14" maxlength="20000">{tplc}</textarea></label>
<label>Plantilla del contrato de servicio (basura y máquina)<textarea name="tpl_servicio" rows="14" maxlength="20000">{tpls}</textarea></label>
<h3>Firma del negocio en los contratos</h3>
<label>Nombre de quien firma por el negocio<input name="firmante" maxlength="120" value="{firmante}"></label>
{firma}
<p class="etq">Dibuja una firma nueva solo si quieres cambiarla</p>
<canvas class="pad" width="700" height="220"></canvas><input type="hidden" name="firma" data-opcional>
<button class="enlace" type="button" data-limpiar>Borrar</button>
<h3>Cambiar contraseña</h3>
<div class="rejilla">
  <label>Contraseña actual<input type="password" name="clave_actual" autocomplete="current-password"></label>
  <label>Contraseña nueva (mínimo 8)<input type="password" name="clave_nueva" minlength="8" autocomplete="new-password"></label>
</div>
<button class="btn" type="submit">Guardar ajustes</button></form>""".format(
        err=err, c=csrf(ses), negocio=e(aj["negocio"]), telefono=e(aj["telefono"]), correo=e(aj["correo"]),
        zona=e(aj["zona"]), mov=e(aj["movilidad_url"]), maq=e(aj["maquina_nombre"]), req=e(aj["requisitos"]),
        cond=e(aj["cond_proforma"]), tplc=e(aj["tpl_carro"]), tpls=e(aj["tpl_servicio"]),
        firmante=e(aj["firmante"]), firma=firma)
    return panel("Ajustes", cuerpo, ses, aj, msg)
