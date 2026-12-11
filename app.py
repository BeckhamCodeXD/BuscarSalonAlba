import pyodbc
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)


def get_db_connection():
    """
    Establece y retorna una conexión a la base de datos SQL Server AlbaDbAulas.
    Selecciona automáticamente ODBC Driver 17 o 18 según disponibilidad en el sistema.
    """
    available_drivers = pyodbc.drivers()
    if "ODBC Driver 17 for SQL Server" in available_drivers:
        driver = "{ODBC Driver 17 for SQL Server}"
    elif "ODBC Driver 18 for SQL Server" in available_drivers:
        driver = "{ODBC Driver 18 for SQL Server}"
    else:
        # Fallback predeterminado si no se detecta en la lista
        driver = "{ODBC Driver 17 for SQL Server}"

    # --- Autenticación de Windows (Trusted_Connection) ---
    conn_str = (
        f"DRIVER={driver};"
        "SERVER=localhost;"
        "DATABASE=AlbaDbAulas;"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )

    # --- Alternativa con usuario y contraseña (SQL Server Authentication) ---
    # conn_str = (
    #     f"DRIVER={driver};"
    #     "SERVER=localhost;"
    #     "DATABASE=AlbaDbAulas;"
    #     "UID=sa;"
    #     "PWD=tu_clave;"
    #     "TrustServerCertificate=yes;"
    # )

    return pyodbc.connect(conn_str, timeout=5)


@app.route("/")
def index():
    """Renderiza la interfaz principal del buscador."""
    return render_template("index.html")


@app.route("/api/buscar", methods=["GET"])
def buscar():
    """
    Busca alumnos en la tabla AlumnosAulas:
    - Búsqueda exacta por DNI o CodigoBiometrico si el parámetro es numérico.
    - Búsqueda parcial (LIKE) por ApellidosNombres si el parámetro no es numérico.
    Devuelve JSON con:
        encontrado: bool
        datos: list
        mensaje: str
    """
    query_param = request.args.get("q", "").strip()

    if not query_param:
        return (
            jsonify(
                {
                    "encontrado": False,
                    "datos": [],
                    "mensaje": "Por favor, ingrese un DNI, Código Biométrico o Apellidos y Nombres.",
                }
            ),
            400,
        )

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Determinar el tipo de búsqueda según si el valor ingresado es numérico
        if query_param.isdigit():
            # Coincidencia exacta por DNI o Código Biométrico
            sql = """
                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, Sede
                FROM AlumnosAulas
                WHERE DNI = ? OR CodigoBiometrico = ?
            """
            cursor.execute(sql, (query_param, query_param))
        else:
            # Búsqueda parcial por Apellidos y Nombres
            sql = """
                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, Sede
                FROM AlumnosAulas
                WHERE ApellidosNombres LIKE ?
            """
            cursor.execute(sql, (f"%{query_param}%",))

        rows = cursor.fetchall()

        datos = []
        for row in rows:
            datos.append(
                {
                    "CodigoBiometrico": str(row.CodigoBiometrico or "").strip(),
                    "DNI": str(row.DNI or "").strip(),
                    "ApellidosNombres": str(row.ApellidosNombres or "").strip(),
                    "Salon": str(row.Salon or "").strip(),
                    "Sede": str(row.Sede or "").strip(),
                }
            )

        cursor.close()

        if datos:
            return jsonify(
                {
                    "encontrado": True,
                    "datos": datos,
                    "mensaje": f"Se encontraron {len(datos)} coincidencia(s).",
                }
            )
        else:
            return jsonify(
                {
                    "encontrado": False,
                    "datos": [],
                    "mensaje": f'No se encontró ningún alumno con el criterio "{query_param}".',
                }
            )

    except pyodbc.Error as odbc_err:
        return (
            jsonify(
                {
                    "encontrado": False,
                    "datos": [],
                    "mensaje": f"Error de conexión con la base de datos SQL Server: {str(odbc_err)}",
                }
            ),
            500,
        )
    except Exception as ex:
        return (
            jsonify(
                {
                    "encontrado": False,
                    "datos": [],
                    "mensaje": f"Error interno en el servidor: {str(ex)}",
                }
            ),
            500,
        )
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
