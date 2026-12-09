# Imagen base liviana de Python
FROM python:3.12-slim

# Versión del código (la pone GitHub Actions al construir la imagen)
ARG VERSION=local
ENV APP_VERSION=$VERSION \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Primero las dependencias, para aprovechar la caché de Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Luego el código de la aplicación
COPY app.py .
COPY templates/ templates/

# Usuario sin privilegios de administrador (buena práctica de seguridad)
RUN useradd --create-home appuser
USER appuser

EXPOSE 8080

# Gunicorn es el servidor web de producción: 2 procesos con 4 hilos cada uno
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "4", "--preload", "--access-logfile", "-", "app:app"]
