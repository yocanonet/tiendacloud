"""
Prueba de carga para TiendaCloud.

Simula muchos usuarios entrando al catálogo a la vez (como en un Cyber Wow)
y mide tiempos de respuesta, errores y qué réplicas atendieron.

Uso (en Azure Cloud Shell o cualquier PC con Python 3):
    python3 carga.py https://TU-APP.azurecontainerapps.io 50 120

    argumento 1: URL de la app
    argumento 2: usuarios simultáneos (por defecto 50)
    argumento 3: duración en segundos (por defecto 120)

Al final guarda los resultados en resultados_carga.csv
"""
import csv
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter

URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"
USUARIOS = int(sys.argv[2]) if len(sys.argv) > 2 else 50
DURACION = int(sys.argv[3]) if len(sys.argv) > 3 else 120
INTERVALO = 10  # cada cuántos segundos se muestra un resumen

RUTAS = [
    "/api/productos",
    "/api/productos?categoria=Laptops",
    "/api/productos?q=monitor",
    "/api/productos/3",
    "/",
]

registros = []  # (segundo, latencia_ms, ok, replica)
candado = threading.Lock()
inicio = time.time()
fin = inicio + DURACION


def usuario(n):
    i = n
    while time.time() < fin:
        ruta = RUTAS[i % len(RUTAS)]
        i += 1
        t0 = time.time()
        ok, replica = False, "-"
        try:
            with urllib.request.urlopen(URL + ruta, timeout=15) as r:
                r.read()
                ok = r.status == 200
                replica = r.headers.get("X-Replica", "-")
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        latencia = (time.time() - t0) * 1000
        with candado:
            registros.append((int(t0 - inicio), latencia, ok, replica))


def p95(valores):
    if not valores:
        return 0
    valores = sorted(valores)
    return valores[int(len(valores) * 0.95) - 1] if len(valores) > 1 else valores[0]


print(f"Prueba de carga: {URL}")
print(f"{USUARIOS} usuarios simultáneos durante {DURACION} s\n")
print(f"{'Tiempo':>7} | {'Peticiones':>10} | {'Errores':>7} | {'Prom. ms':>8} | {'Réplicas activas':>16}")
print("-" * 62)

hilos = [threading.Thread(target=usuario, args=(n,), daemon=True) for n in range(USUARIOS)]
for h in hilos:
    h.start()

desde = 0
filas_tiempo = []
while time.time() < fin + 1:
    time.sleep(INTERVALO)
    hasta = int(time.time() - inicio)
    with candado:
        tramo = [r for r in registros if desde <= r[0] < hasta]
    if tramo:
        lat = [r[1] for r in tramo]
        errores = sum(1 for r in tramo if not r[2])
        replicas = len({r[3] for r in tramo if r[3] != "-"})
        print(f"{hasta:>6}s | {len(tramo):>10} | {errores:>7} | {statistics.mean(lat):>8.0f} | {replicas:>16}")
        filas_tiempo.append([hasta, len(tramo), errores, round(statistics.mean(lat)), replicas])
    desde = hasta
    if time.time() >= fin:
        break

for h in hilos:
    h.join(timeout=20)

total = len(registros)
exitosas = sum(1 for r in registros if r[2])
latencias = [r[1] for r in registros if r[2]]
por_replica = Counter(r[3] for r in registros if r[2])

print("\n========== RESUMEN ==========")
print(f"Peticiones totales:     {total}")
print(f"Peticiones exitosas:    {exitosas} ({exitosas / total * 100:.1f}%)" if total else "Sin peticiones")
print(f"Peticiones por segundo: {total / DURACION:.1f}")
if latencias:
    print(f"Tiempo promedio:        {statistics.mean(latencias):.0f} ms")
    print(f"Tiempo p95:             {p95(latencias):.0f} ms")
    print(f"Tiempo máximo:          {max(latencias):.0f} ms")
print(f"Réplicas que atendieron: {len(por_replica)}")
for replica, cantidad in por_replica.most_common():
    print(f"  - {replica}: {cantidad} peticiones")

with open("resultados_carga.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["segundo", "peticiones", "errores", "promedio_ms", "replicas_activas"])
    w.writerows(filas_tiempo)
print("\nResultados guardados en resultados_carga.csv")
