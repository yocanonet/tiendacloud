"""
TiendaCloud - Catálogo de productos desplegado en Azure Container Apps.

Proyecto final de Servicios Cloud (UTP).
La app no guarda estado: cualquier réplica puede atender cualquier petición,
por eso Azure puede crear o quitar réplicas según la carga.
"""
import os
import signal
import socket
import threading
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# Identificador de la réplica (contenedor) que atiende la petición.
# Azure Container Apps entrega el nombre de la réplica en CONTAINER_APP_REPLICA_NAME.
# Si no existe, se usa el hostname más un código aleatorio creado al iniciar el contenedor.
REPLICA = os.environ.get("CONTAINER_APP_REPLICA_NAME") or f"{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
VERSION = os.environ.get("APP_VERSION", "local")[:7]
CLAVE_DEMO = os.environ.get("CLAVE_DEMO", "")
INICIO = time.time()

PRODUCTOS = [
    {"id": 1, "nombre": "Laptop Lenovo IdeaPad 3", "categoria": "Laptops", "precio": 2199, "stock": 8},
    {"id": 2, "nombre": "Laptop HP Victus 15", "categoria": "Laptops", "precio": 3499, "stock": 5},
    {"id": 3, "nombre": "Laptop ASUS Vivobook 14", "categoria": "Laptops", "precio": 1899, "stock": 12},
    {"id": 4, "nombre": "Mouse Logitech G203", "categoria": "Accesorios", "precio": 89, "stock": 40},
    {"id": 5, "nombre": "Teclado mecánico Redragon Kumara", "categoria": "Accesorios", "precio": 159, "stock": 25},
    {"id": 6, "nombre": "Audífonos HyperX Cloud Stinger", "categoria": "Accesorios", "precio": 199, "stock": 18},
    {"id": 7, "nombre": "Monitor Samsung 24\" 75Hz", "categoria": "Monitores", "precio": 549, "stock": 10},
    {"id": 8, "nombre": "Monitor LG UltraGear 27\" 144Hz", "categoria": "Monitores", "precio": 1099, "stock": 6},
    {"id": 9, "nombre": "Disco SSD Kingston 1TB NVMe", "categoria": "Almacenamiento", "precio": 279, "stock": 30},
    {"id": 10, "nombre": "Memoria USB SanDisk 128GB", "categoria": "Almacenamiento", "precio": 49, "stock": 60},
    {"id": 11, "nombre": "Router TP-Link Archer AX23", "categoria": "Redes", "precio": 299, "stock": 15},
    {"id": 12, "nombre": "Repetidor Wi-Fi TP-Link RE315", "categoria": "Redes", "precio": 119, "stock": 20},
]


@app.after_request
def agregar_cabeceras(respuesta):
    # Permite ver en el navegador y en las pruebas qué réplica respondió.
    respuesta.headers["X-Replica"] = REPLICA
    respuesta.headers["X-Version"] = VERSION
    return respuesta


@app.get("/")
def inicio():
    categorias = sorted({p["categoria"] for p in PRODUCTOS})
    return render_template("index.html", categorias=categorias, replica=REPLICA, version=VERSION)


@app.get("/api/productos")
def listar_productos():
    categoria = request.args.get("categoria", "").strip().lower()
    texto = request.args.get("q", "").strip().lower()
    resultado = [
        p for p in PRODUCTOS
        if (not categoria or p["categoria"].lower() == categoria)
        and (not texto or texto in p["nombre"].lower())
    ]
    return jsonify({"total": len(resultado), "productos": resultado, "replica": REPLICA})


@app.get("/api/productos/<int:producto_id>")
def ver_producto(producto_id):
    for p in PRODUCTOS:
        if p["id"] == producto_id:
            return jsonify(p)
    return jsonify({"error": "Producto no encontrado"}), 404


@app.get("/api/salud")
def salud():
    # Endpoint de salud: lo usan las pruebas y el monitoreo.
    return jsonify({
        "estado": "ok",
        "replica": REPLICA,
        "version": VERSION,
        "segundos_activo": int(time.time() - INICIO),
        "hora_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })


@app.post("/api/simular-falla")
def simular_falla():
    """Apaga esta réplica a propósito para la prueba de falla.

    Solo funciona si se envía la clave correcta en la cabecera X-Clave-Demo.
    Azure detecta que el contenedor se detuvo y lo vuelve a levantar solo.
    """
    if not CLAVE_DEMO or request.headers.get("X-Clave-Demo") != CLAVE_DEMO:
        return jsonify({"error": "No autorizado"}), 403

    def apagar():
        time.sleep(1)
        os.kill(1, signal.SIGTERM)  # detiene el proceso principal del contenedor

    threading.Thread(target=apagar, daemon=True).start()
    return jsonify({"mensaje": "La réplica se apagará en 1 segundo", "replica": REPLICA})


@app.errorhandler(404)
def no_encontrado(_):
    return jsonify({"error": "Ruta no encontrada"}), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
