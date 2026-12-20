"""Base de datos (SQLite) y valores iniciales de VR2 Rentas."""
import hashlib
import os
import secrets
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("VR2_DATA", os.path.join(BASE, "data"))
DB_PATH = os.path.join(DATA_DIR, "vr2.db")
UPLOADS = os.path.join(DATA_DIR, "uploads")

SCHEMA = """
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sesiones (id TEXT PRIMARY KEY, csrf TEXT NOT NULL, creada REAL NOT NULL);
CREATE TABLE IF NOT EXISTS vehiculos (
    id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, anio TEXT DEFAULT '',
    semanal REAL DEFAULT 0, deposito REAL DEFAULT 0, millas INTEGER DEFAULT 0,
    milla_extra REAL DEFAULT 0, foto TEXT DEFAULT '', descripcion TEXT DEFAULT '',
    activo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS solicitudes (
    id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, nombre TEXT NOT NULL, telefono TEXT DEFAULT '',
    correo TEXT DEFAULT '', datos TEXT DEFAULT '{}', estado TEXT DEFAULT 'nueva',
    notas TEXT DEFAULT '', creada TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documentos (
    id INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL, solicitud_id INTEGER, origen_id INTEGER,
    clase TEXT NOT NULL, numero TEXT NOT NULL, servicio TEXT DEFAULT '', cliente TEXT DEFAULT '',
    telefono TEXT DEFAULT '', correo TEXT DEFAULT '', detalle TEXT DEFAULT '',
    partidas TEXT DEFAULT '[]', total REAL DEFAULT 0, texto TEXT DEFAULT '',
    estado TEXT DEFAULT 'borrador', cambios TEXT DEFAULT '', firma TEXT, firmante TEXT,
    firmada TEXT, firma_ip TEXT, firma_ua TEXT, huella TEXT, creada TEXT NOT NULL, enviada TEXT);
"""

COND_PROFORMA = """Esta proforma es válida por 7 días a partir de su fecha de emisión.
Los montos están en dólares (USD).
Al aceptar y firmar esta proforma confirmas que estás de acuerdo con el detalle y el monto. Después recibirás el contrato, con estos mismos datos, para firmarlo también.
Si algo no está correcto, usa "Pedir cambios" antes de firmar."""

REQUISITOS = """Llenar la aplicación de renta: sin aplicación no se aparta el vehículo.
Licencia de conducir vigente.
Ser conductor autorizado: cada persona que maneje el carro debe quedar registrada.
Pagar el depósito al firmar.
Usar el carro dentro de las millas semanales incluidas; la milla extra se cobra aparte.
Firmar el acuerdo con firma electrónica: primero la proforma y luego el contrato."""

TPL_CARRO = """CONTRATO DE RENTA DE VEHÍCULO

1. PARTES. Este contrato se celebra entre {{negocio}} ("el Arrendador") y {{cliente}}, teléfono {{telefono}}, licencia de conducir n.º {{licencia}} ("el Cliente").

2. VEHÍCULO. El Arrendador entrega en renta al Cliente el vehículo {{vehiculo}}.

3. PLAZO. La renta es semanal. Inicia el {{inicio}} y tiene una duración prevista de {{semanas}} semana(s). Se renueva cada semana mientras el Cliente esté al día en sus pagos y ninguna de las partes la dé por terminada.

4. PRECIO Y PAGO. La renta es de {{semanal}} por semana, pagadera por adelantado al inicio de cada semana. Monto a pagar al firmar: {{total}}, que corresponde a:
{{partidas}}

5. DEPÓSITO. El Cliente entrega un depósito de {{deposito}}. Se devuelve al terminar la renta, una vez recibido el vehículo, menos los saldos pendientes, daños, multas, peajes o limpieza que correspondan.

6. MILLAS. La renta incluye {{millas}} millas por semana. Cada milla adicional se cobra a {{milla_extra}}.

7. USO Y CONDUCTORES. El vehículo solo puede ser manejado por el Cliente y por los conductores autorizados por escrito por el Arrendador. Puede usarse para trabajo en plataformas de transporte y entregas. No puede usarse para actividades ilegales, carreras, remolque, ni fuera de los Estados Unidos, y no puede subarrendarse.

8. SEGURO. [COMPLETAR: quién contrata el seguro, qué cobertura tiene y cuál es el deducible a cargo del Cliente.]

9. CUIDADO, DAÑOS Y MANTENIMIENTO. El Cliente recibe el vehículo en buen estado y debe devolverlo igual, salvo el desgaste normal. Debe avisar de inmediato de cualquier accidente, falla o luz de advertencia. El mantenimiento programado corre por cuenta del Arrendador. Los daños causados por mal uso o negligencia corren por cuenta del Cliente.

10. MULTAS, PEAJES Y COMBUSTIBLE. Las multas, infracciones, peajes y el combustible durante la renta son responsabilidad del Cliente.

11. DEVOLUCIÓN Y TERMINACIÓN. Cualquiera de las partes puede terminar la renta avisando con [COMPLETAR] días de anticipación. Si el Cliente no paga a tiempo o incumple este contrato, el Arrendador puede darlo por terminado y recuperar el vehículo.

12. FIRMA ELECTRÓNICA. Las partes aceptan que este contrato se firme electrónicamente y que esa firma tiene la misma validez que una firma en papel.

Fecha de emisión: {{fecha}}."""

TPL_SERVICIO = """CONTRATO DE SERVICIO

1. PARTES. Este contrato se celebra entre {{negocio}} ("el Prestador") y {{cliente}}, teléfono {{telefono}} ("el Cliente").

2. TRABAJO. El Prestador realizará el siguiente trabajo:
{{detalle}}

3. PRECIO. El precio total acordado es de {{total}}, que corresponde a:
{{partidas}}

4. PAGO. [COMPLETAR: cuándo y cómo se paga, por ejemplo un anticipo al firmar y el resto al terminar.]

5. FECHA Y ACCESO. El trabajo se agenda de común acuerdo una vez firmado este contrato. El Cliente debe dar acceso al lugar y confirmar que tiene derecho a disponer de lo que se va a retirar o mover.

6. CAMBIOS. Este precio cubre únicamente el trabajo descrito. Si al llegar el trabajo es distinto o mayor de lo descrito, se cotiza la diferencia antes de continuar.

7. MATERIALES NO ACEPTADOS. No se retiran materiales peligrosos (químicos, pintura líquida, asbesto, combustibles) salvo acuerdo expreso por escrito.

8. CANCELACIÓN. [COMPLETAR: con cuánta anticipación se puede cancelar sin costo.]

9. RESPONSABILIDAD. El Prestador trabaja con el cuidado razonable. El Cliente debe avisar antes de empezar de tuberías, cables, líneas de servicios u otros elementos ocultos en el área de trabajo.

10. FIRMA ELECTRÓNICA. Las partes aceptan que este contrato se firme electrónicamente y que esa firma tiene la misma validez que una firma en papel.

Fecha de emisión: {{fecha}}."""

DEFAULTS = {
    "negocio": "VR2 Rentas",
    "telefono": "(913) 704-2031",
    "correo": "",
    "zona": "Kansas City y alrededores",
    "movilidad_url": "https://vr2service.com",
    "requisitos": REQUISITOS,
    "cond_proforma": COND_PROFORMA,
    "tpl_carro": TPL_CARRO,
    "tpl_servicio": TPL_SERVICIO,
    "maquina_nombre": "AGT YRST14",
    "foto_basura": "",
    "foto_maquina": "",
    "firmante": "",
    "firma_negocio": "",
    "clave": "",
}


def connect():
    os.makedirs(UPLOADS, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    return con


def init():
    con = connect()
    with con:
        con.executescript(SCHEMA)
        if con.execute("SELECT COUNT(*) FROM vehiculos").fetchone()[0] == 0:
            con.execute(
                "INSERT INTO vehiculos (nombre, anio, semanal, deposito, millas, milla_extra, descripcion)"
                " VALUES (?,?,?,?,?,?,?)",
                ("Volkswagen Jetta", "2017", 235, 300, 1500, 0.25,
                 "Carro listo para trabajar en Uber, Lyft, Amazon Flex y entregas."),
            )
    con.close()


def ajustes(con):
    aj = dict(DEFAULTS)
    for r in con.execute("SELECT clave, valor FROM ajustes"):
        aj[r["clave"]] = r["valor"]
    return aj


def guardar_ajuste(con, clave, valor):
    con.execute(
        "INSERT INTO ajustes (clave, valor) VALUES (?,?) ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor",
        (clave, valor),
    )


def hash_clave(clave, sal=None):
    sal = sal or secrets.token_hex(16)
    h = hashlib.scrypt(clave.encode("utf-8"), salt=bytes.fromhex(sal), n=2 ** 14, r=8, p=1).hex()
    return sal + "$" + h


def verificar_clave(clave, guardada):
    try:
        sal, _ = guardada.split("$", 1)
    except ValueError:
        return False
    return secrets.compare_digest(hash_clave(clave, sal), guardada)
