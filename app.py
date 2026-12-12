import os
import mysql.connector
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# Configuración de conexión a MySQL
DB_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", 3306)),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "tu_nueva_clave"),
    "database": os.environ.get("MYSQL_DATABASE", "AlbaDbAulas"),
    "charset": "utf8mb4",
    "ssl_disabled": False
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

        # Búsqueda exacta únicamente por DNI en las 3 sedes (tablas en minúsculas para Linux/Aiven)
        sql = """
            SELECT DNI, ApellidosNombres, Salon, 'Norte' AS Sede
            FROM alumnossedenorte
            WHERE DNI = %s

            UNION ALL

            SELECT DNI, ApellidosNombres, Salon, 'San Juan' AS Sede
            FROM alumnossedesanjuan
            WHERE DNI = %s

            UNION ALL

            SELECT DNI, ApellidosNombres, Salon, 'Santa Elena' AS Sede
            FROM alumnossedesantaelena
            WHERE DNI = %s
        """
        params = (q, q, q)

        cursor.execute(sql, params)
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

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)