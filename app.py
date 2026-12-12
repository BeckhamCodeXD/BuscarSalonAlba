import io
import os
from functools import wraps
import mysql.connector
from mysql.connector import pooling
from flask import Flask, jsonify, render_template, request, session, send_file
import openpyxl

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "alba-peru-secret-key-2026-secure")

# Configuración de conexión a MySQL con Pool para soportar picos de 3000+ consultas
DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", 3306)),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "tu_nueva_clave"),
    "database": os.environ.get("MYSQL_DATABASE", "AlbaDbAulas"),
    "charset": "utf8mb4",
    "ssl_disabled": False
}

db_pool = None

def get_db_connection():
    global db_pool
    try:
        if db_pool is None:
            db_pool = pooling.MySQLConnectionPool(
                pool_name="alba_pool",
                pool_size=5,
                pool_reset_session=True,
                **DB_CONFIG
            )
        return db_pool.get_connection()
    except Exception:
        return mysql.connector.connect(**DB_CONFIG)

# Cuentas de Administrador y asignación estricta de tabla/sede
ADMIN_ACCOUNTS = {
    "AdminNorte": {
        "password": os.environ.get("ADMIN_NORTE_PASS", "AlbaNorte1"),
        "sede": "Sede Norte",
        "tabla": "alumnossedenorte"
    },
    "AdminSanJuan": {
        "password": os.environ.get("ADMIN_SANJUAN_PASS", "AlbaSanJuan1"),
        "sede": "Sede San Juan",
        "tabla": "alumnossedesanjuan"
    },
    "AdminSantaElena": {
        "password": os.environ.get("ADMIN_SANTAELENA_PASS", "AlbaSantaElena1"),
        "sede": "Sede Santa Elena",
        "tabla": "alumnossedesantaelena"
    }
}

ALLOWED_TABLES = {"alumnossedenorte", "alumnossedesanjuan", "alumnossedesantaelena"}

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        admin_user = session.get("admin_user")
        if not admin_user or admin_user not in ADMIN_ACCOUNTS:
            return jsonify({"ok": False, "mensaje": "No autorizado. Inicie sesión como administrador."}), 401
        return f(*args, **kwargs)
    return decorated

def get_current_admin_table():
    admin_user = session.get("admin_user")
    info = ADMIN_ACCOUNTS.get(admin_user)
    if not info or info["tabla"] not in ALLOWED_TABLES:
        raise ValueError("Tabla de administrador no válida.")
    return info["tabla"], info["sede"]

@app.route("/")
def index():
    return render_template("index.html")

# =========================================================================
# ENDPOINT PÚBLICO: BÚSQUEDA EXCLUSIVA POR DNI (MUESTRA CÓDIGO BIOMÉTRICO)
# =========================================================================
@app.route("/api/buscar", methods=["GET"])
def buscar():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": "Ingrese su número de DNI."
        })

    if not q.isdigit() or len(q) != 8:
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": "Ingrese un número de DNI válido de 8 dígitos."
        })

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
            SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'Norte' AS Sede
            FROM alumnossedenorte
            WHERE DNI = %s

            UNION ALL

            SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'San Juan' AS Sede
            FROM alumnossedesanjuan
            WHERE DNI = %s

            UNION ALL

            SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'Santa Elena' AS Sede
            FROM alumnossedesantaelena
            WHERE DNI = %s
        """
        cursor.execute(sql, (q, q, q))
        filas = cursor.fetchall()

        cursor.close()
        conn.close()

        if not filas:
            return jsonify({
                "encontrado": False,
                "datos": [],
                "mensaje": f"No se encontró ningún estudiante registrado con el DNI '{q}'."
            })

        return jsonify({
            "encontrado": True,
            "datos": filas,
            "mensaje": "OK"
        })

    except mysql.connector.Error as err:
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": f"Error de MySQL: {err.msg}"
        }), 500
    except Exception as e:
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": f"Error inesperado: {str(e)}"
        }), 500

# =========================================================================
# ENDPOINTS DE AUTENTICACIÓN ADMINISTRADOR
# =========================================================================
@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(silent=True) or {}
    usuario = str(data.get("usuario", "")).strip()
    clave = str(data.get("clave", "")).strip()

    cuenta = ADMIN_ACCOUNTS.get(usuario)
    if cuenta and cuenta["password"] == clave:
        session["admin_user"] = usuario
        return jsonify({
            "ok": True,
            "usuario": usuario,
            "sede": cuenta["sede"],
            "tabla": cuenta["tabla"],
            "mensaje": f"Bienvenido, {usuario} ({cuenta['sede']})"
        })

    return jsonify({
        "ok": False,
        "mensaje": "Usuario o contraseña de administrador incorrectos."
    }), 401

@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    session.pop("admin_user", None)
    return jsonify({"ok": True, "mensaje": "Sesión cerrada correctamente."})

@app.route("/api/admin/status", methods=["GET"])
def admin_status():
    admin_user = session.get("admin_user")
    if admin_user and admin_user in ADMIN_ACCOUNTS:
        cuenta = ADMIN_ACCOUNTS[admin_user]
        return jsonify({
            "autenticado": True,
            "usuario": admin_user,
            "sede": cuenta["sede"],
            "tabla": cuenta["tabla"]
        })
    return jsonify({"autenticado": False})

# =========================================================================
# CRUD ADMINISTRADOR (AISLADO POR SEDE/TABLA DE LA CUENTA LOGUEADA)
# =========================================================================
@app.route("/api/admin/alumnos", methods=["GET"])
@admin_required
def admin_listar_alumnos():
    tabla, sede = get_current_admin_table()
    filtro = request.args.get("filtro", "").strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        if filtro:
            like = f"%{filtro}%"
            sql = f"""
                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon
                FROM {tabla}
                WHERE DNI LIKE %s OR CodigoBiometrico LIKE %s OR ApellidosNombres LIKE %s OR Salon LIKE %s
                ORDER BY ApellidosNombres ASC
            """
            cursor.execute(sql, (like, like, like, like))
        else:
            sql = f"""
                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon
                FROM {tabla}
                ORDER BY ApellidosNombres ASC
            """
            cursor.execute(sql)

        alumnos = cursor.fetchall()
        cursor.close()
        conn.close()

        return jsonify({
            "ok": True,
            "sede": sede,
            "tabla": tabla,
            "total": len(alumnos),
            "datos": alumnos
        })
    except mysql.connector.Error as err:
        return jsonify({"ok": False, "mensaje": f"Error MySQL: {err.msg}"}), 500

@app.route("/api/admin/alumnos", methods=["POST"])
@admin_required
def admin_crear_alumno():
    tabla, _ = get_current_admin_table()
    data = request.get_json(silent=True) or {}

    codigo_bio = str(data.get("CodigoBiometrico", "")).strip()
    dni = str(data.get("DNI", "")).strip()
    nombres = str(data.get("ApellidosNombres", "")).strip().upper()
    salon = str(data.get("Salon", "")).strip().upper()

    if not dni.isdigit() or len(dni) != 8:
        return jsonify({"ok": False, "mensaje": "El DNI debe tener exactamente 8 dígitos numéricos."}), 400
    if not nombres or not salon:
        return jsonify({"ok": False, "mensaje": "Apellidos y Nombres, y Salón son obligatorios."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(f"SELECT 1 FROM {tabla} WHERE DNI = %s", (dni,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"ok": False, "mensaje": f"Ya existe un alumno con DNI {dni} en esta sede."}), 409

        sql = f"""
            INSERT INTO {tabla} (CodigoBiometrico, DNI, ApellidosNombres, Salon)
            VALUES (%s, %s, %s, %s)
        """
        cursor.execute(sql, (codigo_bio or None, dni, nombres, salon))
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({"ok": True, "mensaje": "Alumno registrado correctamente."})
    except mysql.connector.Error as err:
        return jsonify({"ok": False, "mensaje": f"Error MySQL: {err.msg}"}), 500

@app.route("/api/admin/alumnos/<dni_original>", methods=["PUT"])
@admin_required
def admin_actualizar_alumno(dni_original):
    tabla, _ = get_current_admin_table()
    data = request.get_json(silent=True) or {}

    codigo_bio = str(data.get("CodigoBiometrico", "")).strip()
    dni_nuevo = str(data.get("DNI", "")).strip()
    nombres = str(data.get("ApellidosNombres", "")).strip().upper()
    salon = str(data.get("Salon", "")).strip().upper()

    if not dni_nuevo.isdigit() or len(dni_nuevo) != 8:
        return jsonify({"ok": False, "mensaje": "El DNI debe tener exactamente 8 dígitos numéricos."}), 400
    if not nombres or not salon:
        return jsonify({"ok": False, "mensaje": "Apellidos y Nombres, y Salón son obligatorios."}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        if dni_nuevo != dni_original:
            cursor.execute(f"SELECT 1 FROM {tabla} WHERE DNI = %s", (dni_nuevo,))
            if cursor.fetchone():
                cursor.close()
                conn.close()
                return jsonify({"ok": False, "mensaje": f"El nuevo DNI {dni_nuevo} ya pertenece a otro alumno."}), 409

        sql = f"""
            UPDATE {tabla}
            SET CodigoBiometrico = %s, DNI = %s, ApellidosNombres = %s, Salon = %s
            WHERE DNI = %s
        """
        cursor.execute(sql, (codigo_bio or None, dni_nuevo, nombres, salon, dni_original))
        conn.commit()
        afectados = cursor.rowcount
        cursor.close()
        conn.close()

        if afectados == 0:
            return jsonify({"ok": False, "mensaje": "No se encontró el alumno para actualizar."}), 404

        return jsonify({"ok": True, "mensaje": "Datos del alumno actualizados."})
    except mysql.connector.Error as err:
        return jsonify({"ok": False, "mensaje": f"Error MySQL: {err.msg}"}), 500

@app.route("/api/admin/alumnos/<dni>", methods=["DELETE"])
@admin_required
def admin_eliminar_alumno(dni):
    tabla, _ = get_current_admin_table()
    dni_clean = str(dni).strip()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {tabla} WHERE DNI = %s", (dni_clean,))
        conn.commit()
        afectados = cursor.rowcount
        cursor.close()
        conn.close()

        if afectados == 0:
            return jsonify({"ok": False, "mensaje": "No se encontró el alumno seleccionado."}), 404

        return jsonify({"ok": True, "mensaje": f"Alumno con DNI {dni_clean} eliminado correctamente."})
    except mysql.connector.Error as err:
        return jsonify({"ok": False, "mensaje": f"Error MySQL: {err.msg}"}), 500

@app.route("/api/admin/alumnos/eliminar-todos", methods=["DELETE"])
@admin_required
def admin_eliminar_todos():
    tabla, sede = get_current_admin_table()

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"TRUNCATE TABLE {tabla}")
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({"ok": True, "mensaje": f"Todos los registros de {sede} ({tabla}) fueron eliminados."})
    except mysql.connector.Error as err:
        return jsonify({"ok": False, "mensaje": f"Error MySQL: {err.msg}"}), 500

@app.route("/api/admin/plantilla-excel", methods=["GET"])
@admin_required
def admin_descargar_plantilla():
    _, sede = get_current_admin_table()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Alumnos"

    headers = ["CodigoBiometrico", "DNI", "ApellidosNombres", "Salon"]
    ws.append(headers)
    ws.append(["1045", "61144235", "QUISPE HUAMAN JUAN CARLOS", "A-101"])
    ws.append(["1046", "72485910", "MENDOZA LOPEZ MARIA FERNANDA", "B-203"])

    for col_letter, width in [("A", 20), ("B", 15), ("C", 38), ("D", 16)]:
        ws.column_dimensions[col_letter].width = width

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    nombre_archivo = f"Plantilla_{sede.replace(' ', '_')}.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=nombre_archivo,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

@app.route("/api/admin/subir-excel", methods=["POST"])
@admin_required
def admin_subir_excel():
    tabla, sede = get_current_admin_table()

    if "archivo" not in request.files:
        return jsonify({"ok": False, "mensaje": "No se seleccionó ningún archivo Excel."}), 400

    archivo = request.files["archivo"]
    if not archivo.filename.lower().endswith(".xlsx"):
        return jsonify({"ok": False, "mensaje": "El archivo debe tener extensión .xlsx"}), 400

    try:
        wb = openpyxl.load_workbook(archivo, data_only=True)
        ws = wb.active

        filas_excel = list(ws.iter_rows(values_only=True))
        if len(filas_excel) < 2:
            return jsonify({"ok": False, "mensaje": "El archivo Excel está vacío o solo tiene encabezados."}), 400

        # Detectar columnas por encabezado (flexible con mayúsculas/espacios/tildes)
        encabezados = [str(c).strip().lower() if c is not None else "" for c in filas_excel[0]]

        def buscar_col(opciones, default_idx):
            for idx, h in enumerate(encabezados):
                h_norm = h.replace("ó", "o").replace("í", "i").replace("_", "").replace(" ", "")
                if h_norm in opciones:
                    return idx
            return default_idx

        idx_bio = buscar_col({"codigobiometrico", "biometrico", "codigo", "codbiometrico"}, 0)
        idx_dni = buscar_col({"dni", "documento", "numdni"}, 1)
        idx_nom = buscar_col({"apellidosnombres", "apellidosynombres", "nombres", "alumno", "estudiante"}, 2)
        idx_sal = buscar_col({"salon", "aula"}, 3)

        registros_validos = []
        errores = 0

        for row in filas_excel[1:]:
            if not row or all(v is None or str(v).strip() == "" for v in row):
                continue

            raw_bio = row[idx_bio] if idx_bio < len(row) else ""
            raw_dni = row[idx_dni] if idx_dni < len(row) else ""
            raw_nom = row[idx_nom] if idx_nom < len(row) else ""
            raw_sal = row[idx_sal] if idx_sal < len(row) else ""

            # Limpiar DNI (por si Excel lo leyó como float ej. 61144235.0 o perdió cero inicial)
            dni_str = str(raw_dni).strip()
            if dni_str.endswith(".0"):
                dni_str = dni_str[:-2]
            dni_digits = "".join(ch for ch in dni_str if ch.isdigit())
            if len(dni_digits) == 7:
                dni_digits = "0" + dni_digits

            bio_str = str(raw_bio).strip() if raw_bio is not None else ""
            if bio_str.endswith(".0"):
                bio_str = bio_str[:-2]

            nom_str = str(raw_nom).strip().upper() if raw_nom is not None else ""
            sal_str = str(raw_sal).strip().upper() if raw_sal is not None else ""

            if len(dni_digits) != 8 or not nom_str or not sal_str:
                errores += 1
                continue

            registros_validos.append((bio_str or None, dni_digits, nom_str, sal_str))

        if not registros_validos:
            return jsonify({
                "ok": False,
                "mensaje": "No se encontraron filas válidas. Verifique las columnas: CodigoBiometrico, DNI, ApellidosNombres, Salon."
            }), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Inserta nuevos alumnos y actualiza si el DNI ya existe en esa sede
        sql = f"""
            INSERT INTO {tabla} (CodigoBiometrico, DNI, ApellidosNombres, Salon)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                CodigoBiometrico = VALUES(CodigoBiometrico),
                ApellidosNombres = VALUES(ApellidosNombres),
                Salon = VALUES(Salon)
        """
        cursor.executemany(sql, registros_validos)
        conn.commit()
        cursor.close()
        conn.close()

        msg_extra = f" ({errores} fila(s) omitidas por datos incompletos)." if errores > 0 else "."
        return jsonify({
            "ok": True,
            "mensaje": f"Se procesaron {len(registros_validos)} alumno(s) en {sede}{msg_extra}"
        })

    except mysql.connector.Error as err:
        return jsonify({"ok": False, "mensaje": f"Error MySQL al importar: {err.msg}"}), 500
    except Exception as e:
        return jsonify({"ok": False, "mensaje": f"Error al leer el archivo Excel: {str(e)}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
