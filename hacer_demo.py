"""Genera un solo HTML de demostración (sin servidor) para compartir.

Uso:  python hacer_demo.py  ->  crea ..\\vr2-rentas-demo.html
Las pantallas son las reales del sistema con datos de ejemplo; los formularios no envían nada.
"""
import base64
import json
import os
import re

import db
import views as V

AQUI = os.path.dirname(os.path.abspath(__file__))
V.pagina = lambda titulo, cuerpo, clase="": cuerpo  # solo el contenido, sin <html>

aj = dict(db.DEFAULTS, firmante="VR2 Rentas")
ses = {"csrf": "demo"}
veh = {"id": 1, "nombre": "Volkswagen Jetta", "anio": "2017", "semanal": 235, "deposito": 300, "millas": 1500,
       "milla_extra": 0.25, "foto": "", "descripcion": "Carro listo para trabajar en Uber, Lyft, Amazon Flex y entregas.",
       "activo": 1}
sols = [
    {"id": 3, "tipo": "maquina", "nombre": "Cliente de ejemplo C", "telefono": "(913) 555-0103", "correo": "",
     "estado": "nueva", "notas": "", "creada": "2026-12-06T16:10:00Z"},
    {"id": 2, "tipo": "basura", "nombre": "Cliente de ejemplo B", "telefono": "(913) 555-0102", "correo": "",
     "estado": "cotizada", "notas": "", "creada": "2026-12-05T20:30:00Z"},
    {"id": 1, "tipo": "carro", "nombre": "Cliente de ejemplo A", "telefono": "(913) 555-0101", "correo": "",
     "estado": "aprobada", "notas": "", "creada": "2026-12-04T15:00:00Z"},
]
partidas = [{"desc": "Retiro de escombros de remodelación de baño", "monto": 280},
            {"desc": "Retiro de sofá y colchón", "monto": 90}, {"desc": "Tarifa de disposición", "monto": 45}]
doc = {"id": 1, "token": "demo", "solicitud_id": 2, "origen_id": None, "clase": "proforma", "numero": "P-0001",
       "servicio": "basura", "cliente": "Cliente de ejemplo B", "telefono": "(913) 555-0102", "correo": "",
       "detalle": "Retirar los escombros de una remodelación de baño, un sofá y un colchón. Todo está en el garaje.\nLugar: Overland Park, KS",
       "partidas": json.dumps(partidas, ensure_ascii=False), "total": 415, "texto": aj["cond_proforma"],
       "estado": "enviada", "cambios": "", "firma": "", "firmante": "", "firmada": "", "firma_ip": "", "firma_ua": "",
       "huella": "", "creada": "2026-12-06T15:00:00Z", "enviada": "2026-12-06T15:20:00Z"}
firmado = dict(doc, estado="firmada", firma="data:,", firmante="Cliente de ejemplo B", firmada="2026-12-06T18:05:00Z",
               firma_ip="(IP del cliente)", huella="(huella SHA-256 del documento)")

pantallas = [
    ("publica", "Página pública", "publica", V.inicio(aj, [veh])),
    ("cliente", "Lo que firma el cliente", "publica",
     '<div id="por-firmar">' + V.documento_cliente(doc, aj) + '</div><div id="ya-firmado" hidden>'
     + V.documento_cliente(firmado, aj) + "</div>"),
    ("solicitudes", "Panel: solicitudes", "panel", V.lista_solicitudes(ses, aj, sols, "")),
    ("solicitud", "Panel: una solicitud", "panel",
     V.solicitud(ses, aj, sols[1], {"direccion": "Overland Park, KS",
                                    "descripcion": "Retirar los escombros de una remodelación de baño, un sofá y un colchón. Todo está en el garaje."},
                 [doc], None)),
    ("documento", "Panel: armar la proforma", "panel",
     V.documento_admin(ses, aj, doc, "https://tu-dominio.com/d/enlace-privado-del-cliente", None)),
]


def leer(*ruta):
    with open(os.path.join(AQUI, *ruta), encoding="utf-8") as f:
        return f.read()


def incrustar_svg(html):
    def cambio(m):
        datos = base64.b64encode(leer("static", "img", m.group(1)).encode("utf-8")).decode()
        return "data:image/svg+xml;base64," + datos
    return re.sub(r"/static/img/([a-z]+\.svg)", cambio, html)


botones = "".join('<button type="button" data-ver="{}">{}</button>'.format(i, e) for i, e, _, _ in pantallas)
secciones = "".join('<section class="vista {}" data-vista="{}" hidden>{}</section>'.format(c, i, h)
                    for i, _, c, h in pantallas)

DEMO_CSS = """
.demo-barra{background:#e8a917;color:#111;padding:10px 16px;display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:.9rem}
.demo-barra b{font-family:"Barlow Condensed",Arial,sans-serif;text-transform:uppercase;font-size:1.05rem}
.demo-barra button{font:600 .85rem Barlow,Arial,sans-serif;padding:8px 14px;border-radius:99px;border:1px solid #111;background:transparent;color:#111;cursor:pointer}
.demo-barra button.on{background:#111;color:#fff}
.demo-nota{flex-basis:100%;margin:0;font-size:.8rem}
.demo-aviso{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#fff;color:#111;padding:12px 18px;border-radius:10px;box-shadow:0 8px 30px rgba(0,0,0,.6);z-index:20;max-width:90vw;font-weight:600}
[data-imprimir]{display:none}
.demo-botones{display:flex;gap:8px;flex-wrap:wrap}
@media (max-width:760px){
  .demo-barra{padding:8px 12px 10px}
  .demo-botones{flex:0 0 100%;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}
  .demo-botones button{white-space:nowrap;flex:none}
  .demo-nota{font-size:.75rem}
}
"""

DEMO_JS = """
(function () {
  var vistas = document.querySelectorAll('[data-vista]'), botones = document.querySelectorAll('[data-ver]'), aviso;
  function ver(id) {
    vistas.forEach(function (v) { v.hidden = v.getAttribute('data-vista') !== id; });
    botones.forEach(function (b) { b.classList.toggle('on', b.getAttribute('data-ver') === id); });
    window.scrollTo(0, 0);
  }
  function avisar(texto) {
    if (aviso) aviso.remove();
    aviso = document.createElement('div'); aviso.className = 'demo-aviso'; aviso.textContent = texto;
    document.body.appendChild(aviso);
    setTimeout(function () { if (aviso) { aviso.remove(); aviso = null; } }, 3500);
  }
  botones.forEach(function (b) { b.addEventListener('click', function () { ver(b.getAttribute('data-ver')); }); });
  document.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var f = ev.target;
    if (f.hasAttribute('data-firma-form')) {
      var firma = f.querySelector('input[name=firma]').value;
      if (!firma) { avisar('Dibuja tu firma en el recuadro blanco.'); return; }
      var hecho = document.getElementById('ya-firmado');
      hecho.querySelector('.firma-caja img').src = firma;
      hecho.querySelector('.firma-caja b').textContent = f.querySelector('input[name=firmante]').value;
      document.getElementById('por-firmar').hidden = true; hecho.hidden = false; window.scrollTo(0, 0);
      avisar('Así queda la proforma firmada. En el sistema real se guarda con fecha, hora e IP.');
      return;
    }
    avisar('Demostración: en el sistema real este formulario se guarda y aparece en el panel.');
  }, true);
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest('a[href]');
    if (!a) return;
    var h = a.getAttribute('href');
    if (h.charAt(0) === '#' || /^https?:\\/\\/(wa\\.me|vr2service)/.test(h)) return;
    ev.preventDefault();
    if (h === '/') ver('publica');
    else if (/^\\/admin\\/solicitud\\//.test(h)) ver('solicitud');
    else if (/^\\/admin\\/doc\\//.test(h)) ver('documento');
    else if (/^\\/admin(\\?|$)/.test(h)) ver('solicitudes');
    else if (/\\/d\\//.test(h)) ver('cliente');
    else avisar('Demostración: esta parte solo funciona en el sistema real.');
  });
  ver('publica');
})();
"""

html = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VR2 Rentas — demostración</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600&family=Barlow+Condensed:wght@600;700&display=swap">
<style>{css}{demo_css}</style></head><body>
<div class="demo-barra"><b>Demostración de VR2 Rentas</b><div class="demo-botones">{botones}</div>
<p class="demo-nota">Pantallas reales con datos de ejemplo. Los formularios no guardan nada; prueba la firma en "Lo que firma el cliente".</p></div>
{secciones}
<script>{js}</script><script>{demo_js}</script></body></html>""".format(
    css=leer("static", "style.css"), demo_css=DEMO_CSS, botones=botones, secciones=incrustar_svg(secciones),
    js=leer("static", "app.js"), demo_js=DEMO_JS)

salida = os.path.join(os.path.dirname(AQUI), "vr2-rentas-demo.html")
with open(salida, "w", encoding="utf-8") as f:
    f.write(html)
print("Creado:", salida, "({:,} bytes)".format(len(html.encode("utf-8"))))
