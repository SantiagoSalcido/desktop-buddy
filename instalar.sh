#!/bin/bash
# Instalacion del buddy en la Raspberry. Se corre una sola vez.
#   bash ~/desktop-buddy/instalar.sh
# Se puede volver a correr sin problema si algo salio mal.

set -e
cd "$(dirname "$0")"
PROY="$(pwd)"
USUARIO="$(whoami)"

echo
echo "=== Buddy: instalacion ==="
echo "usuario: $USUARIO"
echo "proyecto: $PROY"
echo

# --- red ---------------------------------------------------------------
if ! ping -c1 -W3 deb.debian.org >/dev/null 2>&1; then
    echo "SIN INTERNET. Enchufa el cable de red y volve a correr esto."
    exit 1
fi
echo "[ok] hay internet"

# --- pantalla ----------------------------------------------------------
RES="$(cat /sys/class/graphics/fb0/virtual_size 2>/dev/null || echo '?')"
echo "[i]  resolucion detectada: $RES  (se espera 800,480)"

# --- dependencias ------------------------------------------------------
echo "[..] instalando pygame (tarda unos minutos)"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-pygame
# SDL2 dibuja por OpenGL cuando usa kmsdrm, asi que necesita EGL y Mesa.
# Raspberry Pi OS Lite no los trae porque no tiene escritorio: sin esto
# pygame falla con "EGL not initialized".
sudo apt-get install -y -qq libegl1 libegl-mesa0 libgbm1 libgl1-mesa-dri
echo "[ok] pygame instalado"

# Permisos para dibujar en pantalla sin escritorio.
sudo usermod -aG video,render,input "$USUARIO"

# El venv de Windows no sirve aca.
rm -rf venv __pycache__

# --- que driver de video anda ------------------------------------------
# Solo estos existen en SDL2 sin escritorio. fbcon era de SDL 1.2 y no sirve.
echo "[..] probando drivers de video"
DRIVER=""
ULTIMO_ERROR=""
for d in kmsdrm x11 wayland; do
    SALIDA=$(SDL_VIDEODRIVER=$d python3 - 2>&1 <<'PY'
import pygame
pygame.init()
pygame.display.set_mode((800, 480), pygame.FULLSCREEN)
pygame.quit()
PY
)
    if [ $? -eq 0 ]; then DRIVER=$d; break; fi
    ULTIMO_ERROR="$d: $SALIDA"
    echo "     $d no anda"
done

if [ -z "$DRIVER" ]; then
    echo
    echo "Ningun driver de video funciono. El error del ultimo intento:"
    echo "  $ULTIMO_ERROR"
    echo
    echo "Datos para diagnosticar:"
    echo "  /dev/dri: $(ls /dev/dri 2>&1 | tr '\n' ' ')"
    echo "  grupos:   $(groups)"
    echo "  kms en config.txt: $(grep -c 'vc4-kms' /boot/firmware/config.txt 2>/dev/null || echo '?')"
    exit 1
fi
echo "[ok] driver de video: $DRIVER"

# --- servicio ----------------------------------------------------------
sudo tee /etc/systemd/system/buddy.service >/dev/null <<EOF
[Unit]
Description=Desktop Buddy
After=multi-user.target

[Service]
Type=simple
User=$USUARIO
WorkingDirectory=$PROY
Environment=BUDDY_KIOSK=1
Environment=SDL_VIDEODRIVER=$DRIVER
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable -q buddy
sudo systemctl restart buddy
echo "[ok] servicio instalado y arrancado"

echo
echo "=== listo ==="
echo "Deberia verse el buddy en pantalla."
echo
echo "  sudo systemctl status buddy    -> como esta"
echo "  sudo journalctl -u buddy -n 40 -> errores"
echo "  sudo systemctl stop buddy      -> pararlo"
echo
echo "Probalo de verdad con:  sudo reboot"
