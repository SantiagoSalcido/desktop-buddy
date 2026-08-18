# Instalar en la Raspberry Pi 3B+

Esto se hace **una sola vez**. Después prendés y aparece el buddy, sin tocar
nada nunca más.

Cada paso trae cómo comprobar que salió bien. Si algo no da lo esperado,
pará ahí — seguir adelante solo hace más difícil encontrar qué falló.

Hardware: Pi 3B+ (1 GB), pantalla de 5" 800x480 por DSI.

---

## 1. Flashear la tarjeta

Con **Raspberry Pi Imager** en tu PC.

- Modelo: Raspberry Pi 3
- Sistema: **Raspberry Pi OS Lite (64-bit)**
- Almacenamiento: la microSD

Antes de escribir, entrá al engranaje de configuración:

- Nombre del equipo: `buddy`
- Usuario y contraseña (anotalos)
- Wi-Fi con tu red — **revisá el país**, si está mal el wifi no levanta
- **SSH activado**

Lite y no la versión con escritorio porque en 1 GB el escritorio se come unos
400 MB, arranca más lento, y no lo vas a ver nunca.

---

## 2. Primer arranque

Metés la tarjeta, conectás la pantalla, prendés y esperás un minuto.

```bash
ssh TU_USUARIO@buddy.local
```

**Comprobación:** entrás y ves el prompt.

Si no resuelve `buddy.local`, buscá la IP en tu router y usá `ssh
TU_USUARIO@192.168.x.x`. Si tampoco, el wifi no levantó: sacá la tarjeta,
volvé al Imager y revisá red y país.

---

## 3. La pantalla, antes que nada

Es lo más probable que falle y lo más molesto de descubrir tarde.

```bash
cat /sys/class/graphics/fb0/virtual_size
```

**Comprobación:** tiene que decir `800,480`.

Si dice otra cosa o el archivo no existe:

```bash
sudo nano /boot/firmware/config.txt
```

Agregá al final:

```
dtoverlay=vc4-kms-v3d
max_framebuffers=2
```

Si tu pantalla trae un overlay propio del fabricante, va acá también.
`sudo reboot`, volvés a entrar y comprobás de nuevo.

**Si no llegás a 800x480, avisame el número antes de seguir.** La app está
armada para esa resolución y conviene ajustarla en vez de pelear con la Pi.

---

## 4. Dependencias

```bash
sudo apt update
sudo apt install -y python3-pygame git
```

pygame del sistema y no por pip: en la Pi compilarlo desde pip tarda muchísimo
y suele fallar por librerías de desarrollo que faltan.

Tu usuario necesita permiso para dibujar en pantalla sin escritorio:

```bash
sudo usermod -aG video,render,input $USER
```

Cerrá la sesión SSH y volvé a entrar para que tome los grupos.

**Comprobación:**

```bash
groups
```

Tiene que aparecer `video` y `render` en la lista.

---

## 5. Probar que la Pi puede dibujar

Antes de traer el proyecto, comprobá que pygame puede pintar la pantalla.
Esto llena la pantalla de rojo tres segundos:

```bash
SDL_VIDEODRIVER=kmsdrm python3 -c "
import pygame, time
pygame.init()
s = pygame.display.set_mode((800,480), pygame.FULLSCREEN)
s.fill((200,40,40)); pygame.display.flip(); time.sleep(3)"
```

**Comprobación:** la pantalla se pone roja.

Si tira error, probá cambiando `kmsdrm` por `fbcon` y después por `directfb`.
El que funcione es el que va en el servicio más adelante — anotalo.

Este paso separa dos problemas que si no se mezclan: "la Pi no puede dibujar"
y "mi app tiene un bug". Si el rojo aparece, lo que venga después es del
proyecto y no del sistema.

---

## 6. El proyecto

Si está en GitHub:

```bash
cd ~
git clone TU_REPO desktop-buddy
```

O copiándolo desde tu PC, en PowerShell de Windows:

```powershell
scp -r C:\Users\santi\Documents\GitHub\desktop-buddy TU_USUARIO@buddy.local:~/
```

Sacá lo que no sirve en la Pi:

```bash
cd ~/desktop-buddy
rm -rf venv __pycache__
```

El `venv` tiene binarios de Windows y no funciona acá.

**Comprobación:**

```bash
ls animations/
```

Tienen que estar todas las carpetas de animaciones y `Backgrounds`.

---

## 7. Probarlo a mano

```bash
cd ~/desktop-buddy
BUDDY_KIOSK=1 SDL_VIDEODRIVER=kmsdrm python3 main.py
```

**Comprobación:** aparece a pantalla completa, sin cursor y sin el panel de
debug. `Ctrl+C` desde el SSH lo corta.

Anotá cuánto tarda desde que apretás Enter hasta que aparece. Carga 356 PNG
al iniciar y en la Pi puede ser bastante más que en la PC.

Si va lento, abrí `main.py` y cambiá `clock.tick(60)` por `clock.tick(30)`.
Las animaciones corren a 12, así que no se nota.

---

## 8. Que arranque solo

Recién ahora, con todo lo anterior funcionando.

```bash
sudo nano /etc/systemd/system/buddy.service
```

Cambiá `TU_USUARIO` por el tuyo, y `kmsdrm` por el driver que te funcionó
en el paso 5:

```ini
[Unit]
Description=Desktop Buddy
After=multi-user.target

[Service]
Type=simple
User=TU_USUARIO
WorkingDirectory=/home/TU_USUARIO/desktop-buddy
Environment=BUDDY_KIOSK=1
Environment=SDL_VIDEODRIVER=kmsdrm
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable buddy
sudo systemctl start buddy
```

**Comprobación:**

```bash
sudo systemctl status buddy
```

Tiene que decir `active (running)` y el buddy estar en pantalla.

`Restart=always` hace que si se cae vuelva sola a los 3 segundos. En algo que
va a estar prendido todo el día eso vale más que entender por qué se cayó de
madrugada.

---

## 9. La prueba de verdad

```bash
sudo reboot
```

**Comprobación:** prende y aparece el buddy sin que toques nada.

A partir de acá ya está. Los pasos anteriores no se repiten.

---

## 10. Esconder el texto del arranque

Opcional, y **dejalo para el final** porque un error acá deja la Pi sin
arrancar.

```bash
sudo nano /boot/firmware/cmdline.txt
```

Es **una sola línea**. Agregá al final, separado por espacios, sin apretar
Enter en ningún momento:

```
quiet loglevel=0 logo.nologo vt.global_cursor_default=0
```

Si después de esto no arranca, meté la tarjeta en la PC y sacá lo que
agregaste — ese archivo se ve desde Windows.

---

## Comandos para después

```bash
sudo systemctl status buddy      # como esta
sudo journalctl -u buddy -f      # errores en vivo
sudo systemctl stop buddy        # pararlo para probar a mano
sudo systemctl restart buddy     # despues de cambiar codigo
```

Actualizar el código:

```bash
cd ~/desktop-buddy && git pull && sudo systemctl restart buddy
```

---

## Si algo falla

**Pantalla negra y el servicio dice running:** casi seguro es el driver de
video. Pará el servicio y volvé al paso 5 probando los otros.

**Se reinicia en loop:** `sudo journalctl -u buddy -n 50` te muestra el error
de Python.

**Arranca pero se ve chico o cortado:** la resolución no es 800x480. Volvé al
paso 3.

**Va a pocos cuadros por segundo:** `clock.tick(30)` en `main.py`.

**No entra más por SSH:** meté la tarjeta en la PC y revisá `cmdline.txt`, que
es lo último que se toca y lo más fácil de romper.
