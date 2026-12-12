import io
import os
from functools import wraps
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from flask import Flask, jsonify, render_template, request, session, send_file
import openpyxl

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "alba-peru-secret-key-2026-secure")

# ==============================================================================
# 1. CONFIGURACIÓN DE BASE DE DATOS POSTGRESQL (Aiven Cloud / Local pgAdmin 4)
# ==============================================================================
# En Render configura la variable de entorno DATABASE_URL con la Service URI de Aiven
# En local, configura PG_PASSWORD en tu entorno o reemplaza "TU_CONTRASEÑA_POSTGRES"
DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    pg_host = os.environ.get("PG_HOST", "localhost")
    pg_port = os.environ.get("PG_PORT", "5432")
    pg_user = os.environ.get("PG_USER", "postgres")
    pg_pass = os.environ.get("PG_PASSWORD", "TU_CONTRASEÑA_POSTGRES")
    pg_db = os.environ.get("PG_DATABASE", "albadbaulas")
    DATABASE_URL = f"postgresql://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{pg_db}"

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

db_pool = ConnectionPool(
    conninfo=DATABASE_URL,
    min_size=1,
    max_size=5,
    open=False,
    kwargs={"row_factory": dict_row}
)


def get_db_connection():
    if db_pool.closed:
        db_pool.open()
    return db_pool.connection()


# ==============================================================================
# 2. CONFIGURACIÓN DE SEDES Y CREDENCIALES DE ADMINISTRADORES
# ==============================================================================
SEDES_CONFIG = {
    "norte": {
        "nombre": "Sede Norte",
        "tabla": "alumnossedenorte"
    },
    "sanjuan": {
        "nombre": "Sede San Juan",
        "tabla": "alumnossedesanjuan"
    },
    "santaelena": {
        "nombre": "Sede Santa Elena",
        "tabla": "alumnossedesantaelena"
    }
}

ADMIN_USERS = {
    "AdminNorte": {
        "password": os.environ.get("ADMIN_NORTE_PASS", "NorteAlba2026!"),
        "sede": "norte"
    },
    "AdminSanJuan": {
        "password": os.environ.get("ADMIN_SANJUAN_PASS", "SanJuanAlba2026!"),
        "sede": "sanjuan"
    },
    "AdminSantaElena": {
        "password": os.environ.get("ADMIN_SANTAELENA_PASS", "SantaElenaAlba2026!"),
        "sede": "santaelena"
    }
}


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "admin_user" not in session or "admin_sede" not in session:
            return jsonify({"ok": False, "mensaje": "No autorizado. Inicie sesión nuevamente."}), 401
        return f(*args, **kwargs)
    return decorated_function


# ==============================================================================
# 3. RUTAS DE VISTAS HTML
# ==============================================================================
@app.route("/")
def index():
    return render_template("index.html")


# ==============================================================================
# 4. API PÚBLICA: BUSCADOR DE SALÓN POR DNI
# ==============================================================================
@app.route("/api/buscar", methods=["GET"])
def buscar_alumno():
    dni = request.args.get("q", "").strip()

    if not dni or not dni.isdigit() or len(dni) != 8:
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": "Ingrese un número de DNI válido (8 dígitos)."
        }), 400

    try:
        resultados = []
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for clave_sede, info in SEDES_CONFIG.items():
                    tabla = info["tabla"]
                    nombre_sede = info["nombre"]
                    query = f"""
                        SELECT id AS "Id",
                               codigobiometrico AS "CodigoBiometrico",
                               dni AS "DNI",
                               apellidosnombres AS "ApellidosNombres",
                               salon AS "Salon"
                        FROM {tabla}
                        WHERE dni = %s
                    """
                    cur.execute(query, (dni,))
                    filas = cur.fetchall()
                    for alumno in filas:
                        alumno["Sede"] = nombre_sede
                        resultados.append(alumno)

        if resultados:
            return jsonify({
                "encontrado": True,
                "datos": resultados
            })

        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": "No se encontró ningún alumno registrado con ese DNI."
        })

    except Exception as e:
        print(f"[ERROR /api/buscar]: {e}")
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": f"Error de conexión con la base de datos: {str(e)}"
        }), 500


# ==============================================================================
# 5. API DE AUTENTICACIÓN ADMINISTRATIVA
# ==============================================================================
@app.route("/api/admin/status", methods=["GET"])
@app.route("/api/admin/session", methods=["GET"])
def admin_status():
    if "admin_user" in session and "admin_sede" in session:
        clave_sede = session["admin_sede"]
        info_sede = SEDES_CONFIG[clave_sede]
        return jsonify({
            "autenticado": True,
            "usuario": session["admin_user"],
            "sede_key": clave_sede,
            "sede": info_sede["nombre"],
            "tabla": info_sede["tabla"]
        })
    return jsonify({"autenticado": False})


@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(silent=True) or {}
    usuario = data.get("usuario", "").strip()
    password = (data.get("clave") or data.get("password") or "").strip()

    user_info = ADMIN_USERS.get(usuario)
    if not user_info or user_info["password"] != password:
        return jsonify({
            "ok": False,
            "mensaje": "Usuario o contraseña incorrectos."
        }), 401

    clave_sede = user_info["sede"]
    info_sede = SEDES_CONFIG[clave_sede]
    session["admin_user"] = usuario
    session["admin_sede"] = clave_sede

    return jsonify({
        "ok": True,
        "usuario": usuario,
        "sede_key": clave_sede,
        "sede": info_sede["nombre"],
        "tabla": info_sede["tabla"]
    })


@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return jsonify({"ok": True})


# ==============================================================================
# 6. API CRUD MULTI-SEDE (AISLADO POR SESIÓN)
# ==============================================================================
@app.route("/api/admin/alumnos", methods=["GET"])
@login_required
def listar_alumnos():
    clave_sede = session["admin_sede"]
    tabla = SEDES_CONFIG[clave_sede]["tabla"]
    busqueda = (request.args.get("filtro") or request.args.get("q") or "").strip()

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                if busqueda:
                    like_param = f"%{busqueda}%"
                    query = f"""
                        SELECT id AS "Id",
                               codigobiometrico AS "CodigoBiometrico",
                               dni AS "DNI",
                               apellidosnombres AS "ApellidosNombres",
                               salon AS "Salon"
                        FROM {tabla}
                        WHERE dni ILIKE %s
                           OR apellidosnombres ILIKE %s
                           OR salon ILIKE %s
                           OR codigobiometrico ILIKE %s
                        ORDER BY apellidosnombres ASC
                    """
                    cur.execute(query, (like_param, like_param, like_param, like_param))
                else:
                    query = f"""
                        SELECT id AS "Id",
                               codigobiometrico AS "CodigoBiometrico",
                               dni AS "DNI",
                               apellidosnombres AS "ApellidosNombres",
                               salon AS "Salon"
                        FROM {tabla}
                        ORDER BY apellidosnombres ASC
                    """
                    cur.execute(query)

                alumnos = cur.fetchall()
                return jsonify({
                    "ok": True,
                    "datos": alumnos,
                    "alumnos": alumnos,
                    "total": len(alumnos)
                })

    except Exception as e:
        print(f"[ERROR listar_alumnos]: {e}")
        return jsonify({
            "ok": False,
            "mensaje": f"Error al conectar con PostgreSQL: {str(e)}"
        }), 500


@app.route("/api/admin/alumnos", methods=["POST"])
@login_required
def crear_alumno():
    clave_sede = session["admin_sede"]
    tabla = SEDES_CONFIG[clave_sede]["tabla"]
    data = request.get_json(silent=True) or {}

    codigo = str(data.get("CodigoBiometrico", "")).strip()
    dni = str(data.get("DNI", "")).strip()
    nombres = str(data.get("ApellidosNombres", "")).strip().upper()
    salon = str(data.get("Salon", "")).strip().upper()

    if not codigo or not dni or not nombres or not salon:
        return jsonify({
            "ok": False,
            "mensaje": "Todos los campos (Código Biométrico, DNI, Apellidos y Nombres, Salón) son obligatorios."
        }), 400

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                query = f"""
                    INSERT INTO {tabla} (codigobiometrico, dni, apellidosnombres, salon)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                """
                cur.execute(query, (codigo, dni, nombres, salon))
            conn.commit()
        return jsonify({"ok": True, "mensaje": "Alumno registrado correctamente."})

    except psycopg.errors.UniqueViolation:
        return jsonify({
            "ok": False,
            "mensaje": "El DNI o el Código Biométrico ya se encuentra registrado en esta sede."
        }), 409
    except Exception as e:
        print(f"[ERROR crear_alumno]: {e}")
        return jsonify({"ok": False, "mensaje": f"Error al registrar: {str(e)}"}), 500


@app.route("/api/admin/alumnos/<dni_actual>", methods=["PUT"])
@login_required
def actualizar_alumno(dni_actual):
    clave_sede = session["admin_sede"]
    tabla = SEDES_CONFIG[clave_sede]["tabla"]
    data = request.get_json(silent=True) or {}

    codigo = str(data.get("CodigoBiometrico", "")).strip()
    nuevo_dni = str(data.get("DNI", "")).strip()
    nombres = str(data.get("ApellidosNombres", "")).strip().upper()
    salon = str(data.get("Salon", "")).strip().upper()

    if not codigo or not nuevo_dni or not nombres or not salon:
        return jsonify({
            "ok": False,
            "mensaje": "Todos los campos son obligatorios."
        }), 400

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                query = f"""
                    UPDATE {tabla}
                    SET codigobiometrico = %s,
                        dni = %s,
                        apellidosnombres = %s,
                        salon = %s
                    WHERE dni = %s
                """
                cur.execute(query, (codigo, nuevo_dni, nombres, salon, dni_actual.strip()))
                if cur.rowcount == 0:
                    return jsonify({"ok": False, "mensaje": "Alumno no encontrado."}), 404
            conn.commit()
        return jsonify({"ok": True, "mensaje": "Datos actualizados correctamente."})

    except psycopg.errors.UniqueViolation:
        return jsonify({
            "ok": False,
            "mensaje": "El nuevo DNI o Código Biométrico ya pertenece a otro alumno en esta sede."
        }), 409
    except Exception as e:
        print(f"[ERROR actualizar_alumno]: {e}")
        return jsonify({"ok": False, "mensaje": f"Error al actualizar: {str(e)}"}), 500


@app.route("/api/admin/alumnos/<dni>", methods=["DELETE"])
@login_required
def eliminar_alumno(dni):
    clave_sede = session["admin_sede"]
    tabla = SEDES_CONFIG[clave_sede]["tabla"]

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(f"DELETE FROM {tabla} WHERE dni = %s", (dni.strip(),))
                if cur.rowcount == 0:
                    return jsonify({"ok": False, "mensaje": "Alumno no encontrado."}), 404
            conn.commit()
        return jsonify({"ok": True, "mensaje": "Alumno eliminado correctamente."})

    except Exception as e:
        print(f"[ERROR eliminar_alumno]: {e}")
        return jsonify({"ok": False, "mensaje": f"Error al eliminar: {str(e)}"}), 500


@app.route("/api/admin/alumnos/eliminar-todos", methods=["DELETE"])
@app.route("/api/admin/eliminar-todo", methods=["DELETE"])
@login_required
def eliminar_todos_alumnos():
    clave_sede = session["admin_sede"]
    tabla = SEDES_CONFIG[clave_sede]["tabla"]

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(f"TRUNCATE TABLE {tabla} RESTART IDENTITY")
            conn.commit()
        return jsonify({
            "ok": True,
            "mensaje": f"Se eliminaron todos los registros de {SEDES_CONFIG[clave_sede]['nombre']}."
        })

    except Exception as e:
        print(f"[ERROR eliminar_todos_alumnos]: {e}")
        return jsonify({"ok": False, "mensaje": f"Error al vaciar la tabla: {str(e)}"}), 500


# ==============================================================================
# 7. CARGA MASIVA Y PLANTILLA EXCEL (.xlsx)
# ==============================================================================
@app.route("/api/admin/plantilla-excel", methods=["GET"])
@login_required
def descargar_plantilla_excel():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Alumnos"
    ws.append(["CodigoBiometrico", "DNI", "ApellidosNombres", "Salon"])
    ws.append(["BIO-001", "71234567", "PEREZ GOMEZ JUAN CARLOS", "A-101"])
    ws.append(["BIO-002", "72345678", "QUISPE HUAMAN MARIA ELENA", "B-202"])

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="Plantilla_Alumnos_Alba.xlsx"
    )


@app.route("/api/admin/subir-excel", methods=["POST"])
@login_required
def subir_excel():
    clave_sede = session["admin_sede"]
    tabla = SEDES_CONFIG[clave_sede]["tabla"]

    if "archivo" not in request.files:
        return jsonify({"ok": False, "mensaje": "No se seleccionó ningún archivo."}), 400

    archivo = request.files["archivo"]
    if not archivo.filename.lower().endswith(".xlsx"):
        return jsonify({"ok": False, "mensaje": "Formato inválido. Suba un archivo Excel (.xlsx)."}), 400

    try:
        wb = openpyxl.load_workbook(archivo, data_only=True)
        ws = wb.active

        registros_validos = []
        filas_omitidas = 0

        for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or len(row) < 4:
                filas_omitidas += 1
                continue

            codigo = str(row[0] or "").strip()
            dni_raw = str(row[1] or "").strip()
            if dni_raw.endswith(".0"):
                dni_raw = dni_raw[:-2]
            nombres = str(row[2] or "").strip().upper()
            salon = str(row[3] or "").strip().upper()

            if not codigo or not dni_raw or not nombres or not salon:
                filas_omitidas += 1
                continue

            registros_validos.append((codigo, dni_raw, nombres, salon))

        if not registros_validos:
            return jsonify({
                "ok": False,
                "mensaje": "El archivo no contiene registros válidos (verifique que las 4 columnas estén llenas)."
            }), 400

        upsert_sql = f"""
            INSERT INTO {tabla} (codigobiometrico, dni, apellidosnombres, salon)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (dni) DO UPDATE SET
                codigobiometrico = EXCLUDED.codigobiometrico,
                apellidosnombres = EXCLUDED.apellidosnombres,
                salon = EXCLUDED.salon
        """

        procesados = 0
        errores_duplicado_bio = 0

        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for reg in registros_validos:
                    try:
                        cur.execute("SAVEPOINT sp_fila")
                        cur.execute(upsert_sql, reg)
                        cur.execute("RELEASE SAVEPOINT sp_fila")
                        procesados += 1
                    except psycopg.errors.UniqueViolation:
                        cur.execute("ROLLBACK TO SAVEPOINT sp_fila")
                        errores_duplicado_bio += 1
            conn.commit()

        mensaje = f"Se cargaron/actualizaron {procesados} alumnos en {SEDES_CONFIG[clave_sede]['nombre']}."
        if filas_omitidas > 0:
            mensaje += f" ({filas_omitidas} filas vacías o incompletas omitidas)."
        if errores_duplicado_bio > 0:
            mensaje += f" ({errores_duplicado_bio} filas omitidas por Código Biométrico duplicado)."

        return jsonify({
            "ok": True,
            "mensaje": mensaje,
            "procesados": procesados,
            "omitidas": filas_omitidas + errores_duplicado_bio
        })

    except Exception as e:
        print(f"[ERROR subir_excel]: {e}")
        return jsonify({
            "ok": False,
            "mensaje": f"Error al procesar el archivo Excel: {str(e)}"
        }), 500


# ==============================================================================
# 8. PUNTO DE ENTRADA
# ==============================================================================
if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=puerto, debug=True)
