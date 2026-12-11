import os
import mysql.connector
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# Configuración de conexión a MySQL (ajusta password si tu usuario root tiene clave)
DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", 3306)),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "tu_nueva_clave"),
    "database": os.environ.get("MYSQL_DATABASE", "AlbaDbAulas"),
    "charset": "utf8mb4"
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/buscar", methods=["GET"])
def buscar():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({
            "encontrado": False,
            "datos": [],
            "mensaje": "Ingrese un DNI, código biométrico o apellidos."
        })

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        if q.isdigit():
            # Búsqueda exacta por DNI o Código Biométrico en las 3 sedes
            sql = """
                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'Norte' AS Sede
                FROM AlumnosSedeNorte
                WHERE DNI = %s OR CodigoBiometrico = %s

                UNION ALL

                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'San Juan' AS Sede
                FROM AlumnosSedeSanJuan
                WHERE DNI = %s OR CodigoBiometrico = %s

                UNION ALL

                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'Santa Elena' AS Sede
                FROM AlumnosSedeSantaElena
                WHERE DNI = %s OR CodigoBiometrico = %s
            """
            params = (q, q, q, q, q, q)
        else:
            # Búsqueda parcial por Apellidos y Nombres en las 3 sedes
            like_q = f"%{q}%"
            sql = """
                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'Norte' AS Sede
                FROM AlumnosSedeNorte
                WHERE ApellidosNombres LIKE %s

                UNION ALL

                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'San Juan' AS Sede
                FROM AlumnosSedeSanJuan
                WHERE ApellidosNombres LIKE %s

                UNION ALL

                SELECT CodigoBiometrico, DNI, ApellidosNombres, Salon, 'Santa Elena' AS Sede
                FROM AlumnosSedeSantaElena
                WHERE ApellidosNombres LIKE %s

                ORDER BY ApellidosNombres
                LIMIT 15
            """
            params = (like_q, like_q, like_q)

        cursor.execute(sql, params)
        filas = cursor.fetchall()

        cursor.close()
        conn.close()

        if not filas:
            return jsonify({
                "encontrado": False,
                "datos": [],
                "mensaje": f"No se encontraron resultados para '{q}'."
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

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)