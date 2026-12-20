# VR2 Rentas

Sitio web para renta de carros, retiro de basura y renta de mini skid steer en Kansas City, con panel privado, proformas, contratos y firma electrónica.

## Qué hace

- **Página pública:** servicios, vehículos con precios y requisitos, aplicación para rentar un carro y solicitud de cotización para basura y la máquina. Enlaza al servicio de movilidad en vr2service.com.
- **Panel privado** (`/admin`): solicitudes, aprobar o rechazar aplicaciones, armar proformas, generar contratos, vehículos y ajustes.
- **Documentos para el cliente:** el cliente recibe un enlace privado, revisa la proforma, pide cambios o la firma con el dedo o el mouse. Luego firma el contrato con los mismos datos. Cada firma guarda nombre, fecha, hora, IP y una huella SHA-256 del documento.

## Cómo arrancarlo

Solo necesita Python 3.10 o superior, sin instalar paquetes:

```
python app.py
```

Abrir http://localhost:8000. El panel está en http://localhost:8000/admin; la primera visita pide crear la contraseña.

Los datos se guardan en `data/` (base SQLite y fotos subidas). Se puede cambiar con la variable `VR2_DATA`; el puerto, con `PORT`. En un hosting, `app.py` expone `application` como app WSGI.

## Demostración

`vr2-rentas-demo.html` muestra las pantallas con datos de ejemplo, sin servidor. Se regenera con `python hacer_demo.py`.

## Pendiente

- Completar los contratos (partes marcadas `[COMPLETAR]`) y que los revise un abogado.
- Fotos reales de vehículos, basura y la máquina (se suben desde el panel).
- Avisos por correo o mensaje cuando llega una solicitud.
- Hosting y dominio. Al publicar, crear la contraseña del panel de inmediato.
