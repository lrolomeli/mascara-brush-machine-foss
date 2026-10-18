# HMI Ma1 - imagen Debian slim con Qt/X11 para correr la app.
#
# Build:  docker build -t ma1-hmi .
# Run:    ./run_hmi_docker.sh
#
# El binario necesita un servidor grafico (X11/XWayland) y red hacia el PLC.

FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    QT_QPA_PLATFORM=xcb

RUN apt-get update && apt-get install -y --no-install-recommends \
      libgl1 libegl1 libglib2.0-0 libdbus-1-3 \
      libxkbcommon0 libxkbcommon-x11-0 \
      libfontconfig1 libfreetype6 fonts-noto-core fonts-dejavu-core \
      libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
      libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 \
      libxcb-xkb1 libxcb-xfixes0 libxcb-util1 \
      libx11-6 libxext6 libxrender1 libxi6 libxtst6 libsm6 libice6 \
      xauth x11-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --upgrade pip && python -m pip install -r requirements.txt

COPY . .

CMD ["python", "-m", "hmi.main"]
