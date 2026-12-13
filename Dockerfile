# Imagen oficial de Playwright: ya trae Chromium y las ~60 librerías de sistema
# que necesita. Eso elimina de raíz el paso apt-get (`playwright install-deps`)
# que en los runners de GitHub tardaba 6-10 min y provocaba las caídas falsas
# de healthchecks.
#
# La etiqueta debe coincidir con la versión de playwright de requirements.txt
# (1.44.0). Verificado que existe: jammy = Ubuntu 22.04 = Python 3.10.
FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

WORKDIR /app

# tini como proceso 1 del contenedor. Sin él, python queda de PID 1 y nadie
# recoge a los hijos de Chromium que quedan huérfanos: terminan pero quedan como
# zombis ocupando un PID para siempre. Así se agotó el cupo de 1000 PIDs dos
# veces (15-sep y dic-2026); el barrido con pkill no sirve porque a un zombi no
# se le puede matar, solo recoger. Es la recomendación oficial de Playwright
# para Docker (--init). tini también reenvía SIGTERM a python, así que la
# parada limpia de loop.py sigue funcionando igual.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/*

# Las dependencias primero: así el caché de Docker no se invalida al tocar el
# código, que es lo que más cambia.
COPY requirements.txt .
# tzdata: la imagen no trae la base de zonas horarias y el código usa
# ZoneInfo("America/Santiago") para mostrar la hora de Chile. En los runners de
# GitHub venía con el sistema; acá hay que pedirla. Es específica del contenedor,
# por eso va aquí y no en requirements.txt (que comparte con GitHub Actions).
RUN pip install --no-cache-dir -r requirements.txt tzdata

COPY monitor.py effects_guard.py loop.py ./

# Sin buffer: Railway lee stdout en vivo y queremos ver los logs al instante.
ENV PYTHONUNBUFFERED=1

# -s: si algún día Railway pone su propio proceso 1 delante, tini igual se
# registra como "recolector" de huérfanos y sigue recogiendo zombis.
ENTRYPOINT ["/usr/bin/tini", "-s", "--"]
CMD ["python", "loop.py"]
