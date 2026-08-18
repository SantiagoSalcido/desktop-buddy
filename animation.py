"""Carga y reproduccion de animaciones por frames.

Agregar una animacion nueva = agregar una linea en ANIMATIONS.
No hace falta escribir logica: lo que cambia entre una animacion y otra
son datos (carpeta, fps, si loopea, hacia donde mira el arte).

Estructura en disco:

    animations/Walk/*.png              loop simple
    animations/Idle/Corner/*.png       loop simple
    animations/Sleep/Initial/*.png     \\
    animations/Sleep/Sleep-loop/*.png   > animacion de tres partes
    animations/Sleep/End/*.png         /

Los frames se ordenan alfabeticamente, asi que el sufijo numerado del
export (_0001, _0002, ...) alcanza.
"""

import os
import random
import re

import pygame

ANIM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "animations")

GAME_FPS = 60
DEFAULT_FPS = 12
TURN_FPS = 12  # velocidad del giro entre poses

# Escala de los sprites. Entera y por vecino mas cercano, que es lo que
# mantiene el pixel art nitido: con escalas fraccionarias unos pixeles
# salen de 2 y otros de 3 y el dibujo queda irregular.
# Tuneala en vivo con - y + y guarda con G.
SCALE = 3

# Los frames se guardan SIN escalar y se escalan al dibujar. Guardarlos ya
# escalados costaba 420 MB a 3x (y varios segundos de arranque en una Pi 3B+,
# que tiene 1 GB). Sin escalar son unos 45 MB y el escalado se hace sobre los
# pocos frames que se ven en cada momento.
_escalados = {}          # cache acotada: surface original -> surface escalada
_CACHE_MAX = 48


def scaled(surf):
    """La version escalada de un frame, reutilizando la del frame anterior.

    Una animacion a 12 fps repite el mismo frame durante 5 cuadros de juego,
    asi que cachear aunque sea unos pocos evita rehacer el mismo trabajo.
    """
    if surf is None or SCALE == 1:
        return surf
    hit = _escalados.get(surf)
    if hit is not None:
        return hit
    out = pygame.transform.scale(
        surf, (surf.get_width() * SCALE, surf.get_height() * SCALE))
    if len(_escalados) >= _CACHE_MAX:
        _escalados.clear()
    _escalados[surf] = out
    return out


def clear_scaled():
    _escalados.clear()

# Hacia donde mira el arte tal como lo exportaste. El codigo voltea solo
# cuando hace falta, asi que si algun dia exportas al reves cambias esto
# y nada mas. RIGHT/LEFT son de perfil; NONE es para poses sin direccion
# (idle de frente, por ejemplo) que nunca se voltean.
RIGHT = "right"
LEFT = "left"
NONE = None

# Poses de enganche: son las 8 direcciones de Faces(Rotation), en el orden
# en que estan alrededor del circulo. Ese orden es lo que permite calcular
# un giro por el camino mas corto entre dos poses.
# Ojo: esto NO es lo mismo que faces. faces describe como exportaste el
# arte (render); pose describe desde donde engancha (comportamiento).
NORTH = "north"
NORTH_EAST = "north-east"
EAST = "east"
SOUTH_EAST = "south-east"
SOUTH = "south"
SOUTH_WEST = "south-west"
WEST = "west"
NORTH_WEST = "north-west"

ROTATION = [NORTH, NORTH_EAST, EAST, SOUTH_EAST,
            SOUTH, SOUTH_WEST, WEST, NORTH_WEST]
ROTATION_DIR = "Faces(Rotation)"


# ---------------------------------------------------------------------------
# El registro: una linea por animacion.
#
#   path       carpeta dentro de animations/
#   fps        velocidad de reproduccion
#   loop_fps   velocidad solo del loop (la entrada y la salida siguen en fps).
#              Sirve para que un loop corto no se repita tan seguido.
#              Tunealo en vivo con [ y ] y despues pega el numero aca.
#   faces      RIGHT / LEFT / NONE  (hacia donde mira el arte exportado)
#   parts      si esta, es animacion de tres partes (entrada, loop, salida)
#   duration   cuanto dura el loop, en segundos (min, max). Las vueltas se
#              calculan solas. Es preferible a loops: el numero de vueltas
#              cambia de significado cada vez que tuneas el fps o agregas
#              frames, los segundos no.
#   loops      rango de repeticiones, si preferis fijarlo a mano
#   loop_main  nombre de la variacion que hace de loop normal. Las otras
#              entran como acento cada tantas vueltas, en vez de sortearse
#              todas por igual (que da dos acentos seguidos muy seguido)
#   loop_every cada cuantas vueltas del principal entra un acento
#   angles     lista de angulos; se arma una version por cada uno y se
#              elige uno al azar al empezar. Las carpetas de parts pasan a
#              ser <parte>/<angulo>
#   once       True para que corra una sola vez y se quede en el ultimo frame
#   enter_pose pose en la que tiene que estar para empezar (None = cualquiera)
#   exit_pose  pose en la que la deja al terminar (None = la misma que entro)
#   loop_set   True si el path del loop es una carpeta con una subcarpeta por
#              variacion; en cada vuelta se elige una al azar
#   skip       cuantos frames saltear al principio de cada parte, por si el
#              export trae algo que el codigo ya hace (por ejemplo una
#              caminata, cuando ella ya camino hasta ahi con walk)
#   walk_in    cuantos frames del principio del Initial son una caminata que
#              SI avanza. Ella frena antes y esos frames cubren el ultimo
#              tramo, asi no camina en el lugar. Alternativa a skip: sirve
#              cuando el arte la traslada hacia donde mira; si la traslada
#              al reves, usa skip.
#   props      capas extra (caballete, cuadro) con su propio desplazamiento
#   trim_seams False para NO saltear los frames repetidos entre partes
#              (por defecto se saltean solos, ver build)
# ---------------------------------------------------------------------------
ANIMATIONS = {
    "walk":            {"path": "Walk",            "fps": 10, "faces": RIGHT},
    "idle_south":      {"path": "Idle/South",      "fps": 6, "faces": NONE},
    "idle_south-east": {"path": "Idle/South-East", "fps": 6, "faces": RIGHT},
    "sleep": {
        "path": "Sleep",
        "fps": 12,
        "faces": RIGHT,
        "parts": ("Initial", "Sleep-loop", "End"),
        "loop_fps": 3.25,  # 6 frames -> una vuelta cada ~1.8s
        "duration": (60, 120),
        "enter_pose": SOUTH,
        "exit_pose": SOUTH,
    },
    "phone": {
        "path": "Phone",
        "fps": 12,
        "faces": RIGHT,
        "parts": ("Initial", "phone-loop", "End"),
        "loop_fps": 3.5,  # 16 frames -> una vuelta cada ~4.5s
        "duration": (60, 120),
        "enter_pose": SOUTH,
        "exit_pose": SOUTH,
    },
    "painting": {
        "path": "Painting",
        "fps": 12,
        "faces": RIGHT,
        "parts": ("Initial", "Loops/Strokes", "End"),
        # El loop no es una animacion sola: son 6 trazos y en cada vuelta
        # se elige uno al azar.
        "loop_set": True,
        # Los primeros 11 frames del Initial son ella caminando hasta el
        # caballete, pero de eso ya se encarga el estado que camina hasta el
        # prop. Si se dejaran, frena y despues vuelve a caminar en el lugar.
        "skip": {"initial": 11},
        "loop_fps": 12,
        "duration": (60, 120),
        # Esta abre al este y cierra al sur. Es la animacion que rompe la
        # regla de abrir y cerrar igual, por eso las poses son dos campos.
        "enter_pose": EAST,
        "exit_pose": SOUTH,
        "props": [
            # El caballete y las etapas son de 64x64, no de 124x124, asi que
            # necesitan desplazamiento. Se ajusta con las flechas en el menu.
            {"path": "Loops/Canvas/canvas.png", "offset": (64, 31)},
            {"stages": "Loops/Paintings/Moonlight painting", "offset": (65, 23)},
        ],
    },
    "baby": {
        "path": "Baby",
        "fps": 6,
        "faces": RIGHT,
        "parts": ("Initial", "Loop", "End"),
        "loop_fps": 6,
        "duration": (60, 120),
        "enter_pose": SOUTH_EAST,
        "exit_pose": SOUTH_EAST,
    },
    "couch": {
        "path": "Couch-Southwest",
        # Dibujada mirando al suroeste, o sea a la izquierda: por eso faces
        # es LEFT. Si fuera RIGHT el codigo la espejaria y quedaria al reves.
        "faces": LEFT,
        "fps": 12,
        "parts": ("Initial", "Loop", "End"),
        "loop_fps": 4,
        "duration": (60, 120),
        # Los primeros 11 frames del Initial son caminata, y el arte la
        # traslada hacia donde mira: sirven como avance real.
        "walk_in": 11,
        "enter_pose": SOUTH_WEST,
        "exit_pose": SOUTH_WEST,
        "props": [
            # Punto de partida: el sofa extraido no es el mismo dibujo que
            # el de los frames, asi que esto se termina de ajustar mirando.
            {"path": "Couch.png", "offset": (-3, 2)},
        ],
    },
    "coffee": {
        "path": "Coffee",
        "fps": 12,
        "faces": RIGHT,
        "parts": ("Initial", "Loop", "End"),
        "loop_set": True,
        # El idle de la taza es el loop normal y el sorbo entra cada 3 a 5
        # vueltas. Sorteando entre los dos saldrian sorbos seguidos.
        "loop_main": "Cofee-idle",
        "loop_every": (3, 5),
        "loop_fps": 8,
        "duration": (60, 120),
        "enter_pose": SOUTH,
        "exit_pose": SOUTH,
    },
    "headphones": {
        "path": "Headphones",
        "fps": 12,
        "faces": RIGHT,
        "parts": ("Initial", "Loop", "End"),
        # Dos angulos dibujados: se elige uno al azar al empezar y se
        # mantiene. La pose de enganche sale del nombre del angulo.
        "angles": ("South", "South-East"),
        "loop_fps": 8,
        "duration": (60, 120),
    },
}

# Que animacion de idle corresponde a cada pose. Las poses sin idle (east,
# por ejemplo) son validas igual: se llega girando y se arranca de una.
POSE_ANIMS = {SOUTH: "idle_south", SOUTH_EAST: "idle_south-east"}


def _clave(nombre):
    """Nombre de carpeta sin mayusculas, guiones ni espacios, para comparar."""
    return re.sub(r"[-_ ]", "", nombre).lower()


def resolve_dir(path):
    """La ruta real de una carpeta, tolerando diferencias de escritura.

    Los exports no siempre nombran igual: "South-East" en una parte y
    "SouthEast" en otra. En vez de exigir que coincidan, se busca la que
    coincide ignorando guiones, espacios y mayusculas.
    """
    partes = path.split("/")
    actual = ANIM_DIR
    for p in partes:
        exacto = os.path.join(actual, p)
        if os.path.isdir(exacto):
            actual = exacto
            continue
        if not os.path.isdir(actual):
            return None
        buscado = _clave(p)
        hallado = next((d for d in sorted(os.listdir(actual))
                        if _clave(d) == buscado
                        and os.path.isdir(os.path.join(actual, d))), None)
        if hallado is None:
            return None
        actual = os.path.join(actual, hallado)
    return actual


def load_frames(path, faces=RIGHT):
    """Carga los PNG de una carpeta y precalcula la version volteada.

    Devuelve (frames, frames_flipped). Voltear una vez al cargar evita
    crear un Surface nuevo en cada frame del render.

    Si la carpeta no existe o esta vacia devuelve listas vacias, para que
    el programa siga corriendo mientras faltan exports.
    """
    folder = resolve_dir(path)
    if folder is None:
        return [], []
    names = sorted(n for n in os.listdir(folder) if n.lower().endswith(".png"))
    # Si hay archivos numerados, solo esos son frames. Un PNG suelto en la
    # carpeta (una referencia, un export de prueba) no es parte de la
    # animacion, y si se colara podria hasta ordenar antes del frame 1.
    numerados = [n for n in names if re.search(r"_\d+\.png$", n, re.I)]
    if numerados:
        names = numerados
    # Sin escalar: el escalado ocurre al dibujar.
    frames = [pygame.image.load(os.path.join(folder, n)).convert_alpha()
              for n in names]
    if faces is NONE:
        return frames, frames
    flipped = [pygame.transform.flip(f, True, False) for f in frames]
    return frames, flipped


def feet_x(surf):
    """Centro horizontal de los pies dentro del sprite, en pixeles del arte.

    Sirve para empalmar dos animaciones sin que pegue un salto: si el arte
    la tiene dibujada en distinto lugar del canvas, se compensa moviendo
    al personaje en vez de pedir que el arte coincida.
    """
    if surf is None:
        return None
    r = surf.get_bounding_rect()
    if r.height == 0:
        return None
    alto = 3
    tira = surf.subsurface(pygame.Rect(r.x, r.bottom - alto, r.width, alto))
    t = tira.get_bounding_rect()
    return r.x + t.x + t.width / 2


def pose_facing(pose):
    """Hacia donde mira una pose: 1 derecha, -1 izquierda, None indistinto.

    Sur y norte no tienen lado, asi que conservan el que traiga el personaje.
    """
    if pose is None:
        return None
    if "east" in pose:
        return 1
    if "west" in pose:
        return -1
    return None


def turn_path(desde, hasta):
    """Las poses intermedias para girar por el camino mas corto.

    Devuelve la lista sin la pose de partida y terminando en la de llegada.
    Como ROTATION esta en orden circular, el giro es moverse por ese anillo.
    """
    if desde == hasta or desde not in ROTATION or hasta not in ROTATION:
        return []
    i, j = ROTATION.index(desde), ROTATION.index(hasta)
    n = len(ROTATION)
    horario = (j - i) % n
    paso = 1 if horario <= n - horario else -1
    largo = min(horario, n - horario)
    return [ROTATION[(i + paso * k) % n] for k in range(1, largo + 1)]


class Clip:
    """Una secuencia de frames. Puede loopear o correr una sola vez."""

    def __init__(self, frames, flipped=None, fps=DEFAULT_FPS, looping=True,
                 faces=RIGHT, name=""):
        self.frames = frames
        self.flipped = flipped if flipped is not None else frames
        # Se llama looping y no loop para no chocar con Sequence.loop,
        # que es un Clip entero y no un booleano.
        self.looping = looping
        self.faces = faces
        self.name = name
        self.enter_pose = None
        self.exit_pose = None
        self.walk_in = 0
        self.props = ()
        self.set_fps(fps)
        self.reset()

    def set_fps(self, fps):
        """Cambia la velocidad. Se puede tocar en vivo para tunear."""
        self.fps = max(0.25, fps)
        self.ticks_per_frame = max(1, round(GAME_FPS / self.fps))

    @property
    def cycle_seconds(self):
        """Cuanto tarda una vuelta completa, en segundos."""
        return len(self.frames) * self.ticks_per_frame / GAME_FPS

    def reset(self):
        self.index = 0
        self.tick = 0
        self.finished = False

    def drop_first(self):
        """Saca el primer frame (se usa para las costuras repetidas)."""
        if not self.valid:
            return
        if self.flipped is not self.frames:
            self.flipped.pop(0)
        self.frames.pop(0)
        self.reset()

    @property
    def valid(self):
        return len(self.frames) > 0

    def update(self):
        """Avanza un tick de juego. Marca finished al terminar si no loopea."""
        if not self.valid or self.finished:
            return
        self.tick += 1
        if self.tick < self.ticks_per_frame:
            return
        self.tick = 0
        self.index += 1
        if self.index >= len(self.frames):
            if self.looping:
                self.index = 0
            else:
                self.index = len(self.frames) - 1
                self.finished = True

    def current(self, facing=1):
        """Frame actual, ya orientado. facing: 1 derecha, -1 izquierda."""
        if not self.valid:
            return None
        if self.faces is NONE:
            return self.frames[self.index]
        mirrored = (facing < 0) if self.faces == RIGHT else (facing > 0)
        source = self.flipped if mirrored else self.frames
        return source[self.index]

    @property
    def debug(self):
        return f"frame {self.index + 1}/{len(self.frames) or 1}"


class Prop:
    """Una capa extra que se dibuja junto al personaje (caballete, cuadro).

    Puede ser una imagen fija o un conjunto de etapas. En el segundo caso
    la etapa se elige por progreso, no por tiempo: la pintura avanza cuando
    la animacion avanza, no a un fps propio.

    El offset esta en pixeles del arte sin escalar; el escalado lo aplica
    el render. Asi el numero que ves en el menu y guardas no depende de
    la escala a la que estabas mirando.
    """

    # Caida y salida, en pixeles del arte por frame de juego.
    DROP_FROM = -190   # arranca bien arriba del borde de la pantalla
    GRAVITY = 1.1
    BOUNCE = 0.38      # cuanto rebota: 0 seria un golpe seco
    MAX_BOUNCES = 2
    LEAVE_PUSH = 0.55

    def __init__(self, frames, flipped, offset=(0, 0), front=False, name=""):
        self.frames = frames
        self.flipped = flipped
        self.offset = list(offset)
        self.front = front
        self.name = name
        self.progress = 0.0
        self.phase = "off"   # off | dropping | on | leaving
        self.y_anim = 0.0    # desplazamiento vertical de la entrada/salida
        self.vel = 0.0
        self.bounces = 0

    @property
    def valid(self):
        return len(self.frames) > 0

    @property
    def visible(self):
        return self.phase != "off" and self.valid

    @property
    def settled(self):
        return self.phase == "on"

    def start_drop(self):
        self.phase = "dropping"
        self.y_anim = self.DROP_FROM
        self.vel = 0.0
        self.bounces = 0

    def start_leave(self):
        if self.phase != "off":
            self.phase = "leaving"
            self.vel = -6.0

    def update_entrance(self):
        """Un frame de la caida o de la salida."""
        if self.phase == "dropping":
            self.vel += self.GRAVITY
            self.y_anim += self.vel
            if self.y_anim >= 0:
                self.y_anim = 0.0
                if self.bounces >= self.MAX_BOUNCES or self.vel < 3:
                    self.phase = "on"
                    self.vel = 0.0
                else:
                    self.vel = -self.vel * self.BOUNCE
                    self.bounces += 1
        elif self.phase == "leaving":
            self.vel -= self.LEAVE_PUSH
            self.y_anim += self.vel
            if self.y_anim <= self.DROP_FROM:
                self.phase = "off"

    def current(self, facing=1):
        if not self.valid:
            return None
        i = min(len(self.frames) - 1,
                int(self.progress * len(self.frames)))
        return (self.flipped if facing < 0 else self.frames)[i]


class Sequence:
    """Animacion de tres partes: entrada -> loop xN -> salida.

    Las repeticiones del loop se sortean en cada reset: eso es lo que hace
    que la misma animacion dure distinto cada vez sin cortarse a media pose.

    El loop puede ser una lista de variaciones (los trazos de pintura): en
    cada vuelta se elige una al azar.
    """

    def __init__(self, initial, loops_clips, end, loops=(3, 8), name="",
                 props=(), duration=None, main=None, every=(3, 5)):
        self.name = name
        self.loops_range = loops
        # Con duration se declara cuanto tiene que durar el loop en segundos
        # y las vueltas se calculan. Es mas estable que fijar un numero de
        # repeticiones, porque ese numero cambia de significado cada vez que
        # se tunea el fps o se agregan frames.
        self.duration = duration
        # Loop principal y acentos: el principal se repite y cada tantas
        # vueltas se cuela uno de los otros. Sortear entre todos daria dos
        # acentos seguidos con demasiada frecuencia.
        self.main_name = main
        self.every = every
        self.enter_pose = None
        self.exit_pose = None
        self.walk_in = 0
        self.props = list(props)
        self.anchor_x = 0
        self.anchor_facing = 1
        self.initial = initial
        self.loop_clips = list(loops_clips)
        self.loop = self.loop_clips[0]
        self.end = end
        self.reset()

    def props_ready(self):
        """True cuando todos los props terminaron de caer."""
        return all(p.settled for p in self.props if p.valid)

    def drop_props(self, anchor_x=0, anchor_facing=1):
        """Suelta los props y los planta en un lugar fijo de la pantalla.

        Se guarda donde cayeron en vez de dibujarlos relativos al personaje:
        si no, mientras ella camina hacia el prop, el prop caminaria con ella.
        """
        self.anchor_x = anchor_x
        self.anchor_facing = anchor_facing
        # El progreso se reinicia al soltar el prop, no al arrancar la
        # animacion: si no, el lienzo cae mostrando la pintura anterior y
        # recien se pone en blanco cuando empieza a pintar.
        self.set_progress(0.0)
        for p in self.props:
            p.start_drop()

    def leave_props(self):
        for p in self.props:
            p.start_leave()

    def update_props(self):
        for p in self.props:
            p.update_entrance()

    @property
    def main_clip(self):
        for c in self.loop_clips:
            if c.name.split(":")[-1] == self.main_name:
                return c
        return None

    def pick_loop(self):
        """Elige la variacion de esta vuelta."""
        if len(self.loop_clips) <= 1:
            self.loop.reset()
            return

        principal = self.main_clip
        if principal is None:
            # Sin principal declarado: todas por igual, al azar.
            self.loop = random.choice(self.loop_clips)
        elif self.hasta_acento <= 0:
            # Toca acento: cualquiera menos el principal.
            otros = [c for c in self.loop_clips if c is not principal]
            self.loop = random.choice(otros) if otros else principal
            self.hasta_acento = random.randint(*self.every)
        else:
            self.loop = principal
            self.hasta_acento -= 1
        self.loop.reset()

    @property
    def valid(self):
        return self.initial.valid or self.loop.valid or self.end.valid

    def reset(self):
        self.initial.reset()
        self.end.reset()
        self.hasta_acento = random.randint(*self.every)
        self.loops_done = 0
        self.finished = False
        self.pick_loop()

        if self.duration:
            # Cuantas vueltas entran en el tiempo pedido. Con un loop
            # principal se mide sobre el, que es el que se repite; sin el,
            # sobre el promedio de las variaciones. Usar la que toco primero
            # daba duraciones muy dispares cuando los largos difieren.
            if self.main_clip is not None:
                vuelta = self.main_clip.cycle_seconds
            else:
                validos = [c.cycle_seconds for c in self.loop_clips if c.valid]
                vuelta = sum(validos) / len(validos) if validos else 1
            vuelta = max(0.1, vuelta)
            segundos = random.uniform(*self.duration)
            self.loops_target = max(1, round(segundos / vuelta))
        else:
            self.loops_target = random.randint(*self.loops_range)

        self.set_progress(0.0)
        if self.initial.valid:
            self.phase = "initial"
        elif self.loop.valid:
            self.phase = "loop"
        else:
            self.phase = "end"

    def set_progress(self, valor):
        """Reparte el progreso 0..1 a los props que tienen etapas."""
        valor = max(0.0, min(1.0, valor))
        self.progress = valor
        for prop in self.props:
            prop.progress = valor

    def finish_early(self):
        """Corta el loop: termina el ciclo en curso y pasa a la salida."""
        if self.phase == "loop":
            self.loops_target = self.loops_done + 1

    def _active(self):
        return getattr(self, self.phase)

    def update(self):
        if self.finished:
            return

        if self.phase == "initial":
            self.initial.update()
            if self.initial.finished or not self.initial.valid:
                self.phase = "loop" if self.loop.valid else "end"

        elif self.phase == "loop":
            before = self.loop.index
            self.loop.update()
            # El wrap del indice marca una repeticion completa.
            if self.loop.index < before:
                self.loops_done += 1
                # El progreso avanza al terminar la vuelta, nunca a mitad:
                # si cambiara mientras el pincel esta en otro lado, se nota.
                self.set_progress(self.loops_done / self.loops_target)
                if self.loops_done >= self.loops_target:
                    self.phase = "end"
                    self.end.reset()
                else:
                    # Vuelta nueva, variacion nueva.
                    self.pick_loop()

        elif self.phase == "end":
            self.end.update()
            if self.end.finished or not self.end.valid:
                self.finished = True

    def current(self, facing=1):
        frame = self._active().current(facing)
        if frame is None:
            # Fallback por si a esa parte le faltan los PNG.
            for part in (self.loop, self.initial, self.end):
                if part.valid:
                    return part.current(facing)
        return frame

    @property
    def debug(self):
        extra = f" [{self.loop.name.split(':')[-1]}]" if len(self.loop_clips) > 1 else ""
        pct = f" {self.progress * 100:.0f}%" if self.props else ""
        return f"{self.phase} {self.loops_done}/{self.loops_target}{extra}{pct}"


def realign(clip, tamano, dx, dy, faces):
    """Redibuja los frames de un clip en otro lienzo, corridos (dx, dy).

    Sirve cuando las partes de una animacion vienen en lienzos de distinto
    tamano: en vez de pedir que el arte coincida, se reencuadra al cargar y
    el resto del codigo no se entera.
    """
    if not clip.valid:
        return
    nuevos = []
    for f in clip.frames:
        s = pygame.Surface(tamano, pygame.SRCALPHA)
        s.blit(f, (dx, dy))
        nuevos.append(s)
    clip.frames = nuevos
    clip.flipped = (nuevos if faces is NONE
                    else [pygame.transform.flip(f, True, False) for f in nuevos])


def anclar_a(clip, referencia, faces):
    """Deja un clip alineado con el frame de referencia, por los pies.

    Compara el primer frame del clip contra la referencia y corrige la
    diferencia. Como el corrimiento es constante, el movimiento interno de
    la animacion se conserva.
    """
    if not clip.valid or referencia is None:
        return
    tamano = referencia.get_size()
    a, b = feet_x(referencia), feet_x(clip.frames[0])
    ra, rb = referencia.get_bounding_rect(), clip.frames[0].get_bounding_rect()
    if a is None or b is None:
        return
    dx = int(round(a - b))
    dy = ra.bottom - rb.bottom
    if dx or dy or clip.frames[0].get_size() != tamano:
        realign(clip, tamano, dx, dy, faces)


def same_frame(a, b):
    """True si dos surfaces son el mismo dibujo pixel por pixel."""
    return pygame.image.tostring(a, "RGBA") == pygame.image.tostring(b, "RGBA")


# Cuantos pixeles pueden diferir y aun considerarse el mismo dibujo. Sin
# esta tolerancia, dos trazos que difieren en 1 pixel del frame de empalme
# no se recortan y muestran un frame casi repetido.
SEAM_TOLERANCE = 8


def near_frame(a, b, tol=SEAM_TOLERANCE):
    """True si dos surfaces son practicamente el mismo dibujo."""
    if a.get_size() != b.get_size():
        return False
    pa = pygame.image.tostring(a, "RGBA")
    pb = pygame.image.tostring(b, "RGBA")
    if pa == pb:
        return True
    distintos = sum(1 for i in range(0, len(pa), 4)
                    if pa[i:i + 4] != pb[i:i + 4])
    return distintos <= tol


def trim_seams(initial, loop, end):
    """Saca los frames repetidos entre una parte y la siguiente.

    Al exportar por partes es normal que el ultimo frame de una sea el
    primero de la otra: sirve para ver que enganchan. Pero al reproducirlas
    seguidas ese dibujo aparece dos veces y se ve un hipo. Se detecta solo
    comparando los pixeles, asi no hay que configurarlo por animacion.
    """
    dropped = []
    if initial.valid and loop.valid and near_frame(initial.frames[-1], loop.frames[0]):
        loop.drop_first()
        dropped.append("loop")
    if loop.valid and end.valid and near_frame(loop.frames[-1], end.frames[0]):
        end.drop_first()
        dropped.append("end")
    return dropped


def load_image(path):
    """Carga un PNG suelto (un prop) con la escala aplicada."""
    full = os.path.join(ANIM_DIR, *path.split("/"))
    if not os.path.isfile(full):
        return [], []
    img = pygame.image.load(full).convert_alpha()
    return [img], [pygame.transform.flip(img, True, False)]


def build_prop(base, spec):
    """Un prop: una imagen fija o una carpeta de etapas."""
    if "stages" in spec:
        frames, flipped = load_frames(f"{base}/{spec['stages']}", RIGHT)
        nombre = spec["stages"].split("/")[-1]
    else:
        frames, flipped = load_image(f"{base}/{spec['path']}")
        nombre = spec["path"].split("/")[-1]
    return Prop(frames, flipped, offset=spec.get("offset", (0, 0)),
                front=spec.get("front", False), name=nombre)


def build_angles(name, spec):
    """Una animacion con varios angulos: se arma una version por cada uno.

    El angulo se elige al empezar el especial y no cambia durante la
    animacion — si cambiara entre partes, ella giraria de golpe a la mitad.
    Cada angulo trae su propia pose de enganche.
    """
    variantes = {}
    for ang in spec["angles"]:
        sub = dict(spec)
        sub.pop("angles")
        sub["parts"] = tuple(f"{p}/{ang}" for p in spec["parts"])
        sub["enter_pose"] = ang.lower()
        sub["exit_pose"] = spec.get("exit_pose", ang.lower())
        variantes[ang] = build(f"{name}:{ang}", sub)
    return variantes


def build(name, spec):
    """Arma un Clip o un Sequence a partir de una entrada del registro."""
    fps = spec.get("fps", DEFAULT_FPS)
    faces = spec.get("faces", RIGHT)
    path = spec["path"]

    if "parts" in spec:
        loop_fps = spec.get("loop_fps", fps)
        ini_path, loop_path, end_path = spec["parts"]

        saltos = spec.get("skip", {})

        def clip(sub, looping, velocidad, etiqueta, salto_key=None):
            frames, flipped = load_frames(f"{path}/{sub}", faces)
            n = saltos.get(salto_key or etiqueta, 0)
            if n:
                frames, flipped = frames[n:], flipped[n:]
            return Clip(frames, flipped, fps=velocidad, looping=looping,
                        faces=faces, name=f"{name}:{etiqueta}")

        initial = clip(ini_path, False, fps, "initial")
        end = clip(end_path, False, fps, "end")

        if spec.get("loop_set"):
            # Una subcarpeta por variacion del loop.
            carpeta = resolve_dir(f"{path}/{loop_path}")
            subs = sorted(d for d in os.listdir(carpeta)
                          if os.path.isdir(os.path.join(carpeta, d))) \
                if carpeta else []
            loops = [clip(f"{loop_path}/{s}", True, loop_fps, s) for s in subs]
            loops = [c for c in loops if c.valid] or [clip(loop_path, True,
                                                          loop_fps, "loop")]
        else:
            loops = [clip(loop_path, True, loop_fps, "loop")]

        # Alinear por los pies antes de comparar costuras: si las partes
        # vienen en lienzos de distinto tamano, sin esto ni se detectan los
        # frames repetidos ni la animacion engancha.
        if initial.valid:
            for c in loops:
                anclar_a(c, initial.frames[-1], faces)
            if loops and loops[0].valid:
                anclar_a(end, loops[0].frames[-1], faces)

        if spec.get("trim_seams", True):
            # El primer frame se recorta por variacion, pero el End es uno
            # solo: si lo recortaramos una vez por trazo, le comeriamos
            # tantos frames como variaciones haya.
            for c in loops:
                if initial.valid and c.valid and near_frame(initial.frames[-1],
                                                            c.frames[0]):
                    c.drop_first()
            if end.valid and any(c.valid and near_frame(c.frames[-1],
                                                        end.frames[0])
                                 for c in loops):
                end.drop_first()

        props = [build_prop(path, p) for p in spec.get("props", ())]
        anim = Sequence(initial, loops, end, loops=spec.get("loops", (3, 8)),
                        name=name, props=props,
                        duration=spec.get("duration"),
                        main=spec.get("loop_main"),
                        every=spec.get("loop_every", (3, 5)))
    else:
        frames, flipped = load_frames(path, faces)
        anim = Clip(frames, flipped, fps=fps,
                    looping=not spec.get("once", False),
                    faces=faces, name=name)

    anim.walk_in = spec.get("walk_in", 0)
    anim.enter_pose = spec.get("enter_pose")
    # Sin exit_pose, cierra donde abrio: es el caso normal.
    anim.exit_pose = spec.get("exit_pose", anim.enter_pose)
    return anim


BACKGROUND_DIR = "Backgrounds"


def load_backgrounds(ancho, alto):
    """Carga los fondos, agrandados hasta cubrir la pantalla y apoyados abajo.

    Se agranda lo justo para tapar el ancho y el alto, conservando la
    proporcion, y lo que sobra se recorta. El anclaje es abajo y no al
    centro porque lo que tiene que coincidir es la linea del suelo: si se
    centrara, el piso subiria o bajaria y el personaje quedaria flotando.

    Un fondo de 256x160 sale a 3.125x en vez de 3x, o sea que su pixel
    queda un poco mas grande que el del personaje. Es el precio de que
    cubra sin repetir bordes; con uno de 267 de ancho el factor da 3x justo.
    """
    carpeta = os.path.join(ANIM_DIR, BACKGROUND_DIR)
    if not os.path.isdir(carpeta):
        return []
    salida = []
    for n in sorted(x for x in os.listdir(carpeta) if x.lower().endswith(".png")):
        img = pygame.image.load(os.path.join(carpeta, n)).convert()
        factor = max(ancho / img.get_width(), alto / img.get_height())
        img = pygame.transform.scale(
            img, (round(img.get_width() * factor),
                  round(img.get_height() * factor)))
        lienzo = pygame.Surface((ancho, alto))
        lienzo.blit(img, ((ancho - img.get_width()) // 2,
                          alto - img.get_height()))
        salida.append((os.path.splitext(n)[0], lienzo))
    return salida


def load_rotation():
    """Los 8 frames de Faces(Rotation), indexados por direccion."""
    caras = {}
    for pose in ROTATION:
        frames, flipped = load_image(f"{ROTATION_DIR}/{pose}.png")
        if frames:
            caras[pose] = (frames[0], flipped[0])
    return caras


def build_turn(caras, desde, hasta, fps=TURN_FPS):
    """Un Clip con el giro de una pose a otra, o None si no hace falta.

    Usa los frames de rotacion que ya dibujaste: no hay arte nuevo, solo
    reproducirlos en el orden del camino mas corto.
    """
    camino = [p for p in turn_path(desde, hasta) if p in caras]
    if not camino:
        return None
    frames = [caras[p][0] for p in camino]
    flipped = [caras[p][1] for p in camino]
    return Clip(frames, flipped, fps=fps, looping=False, faces=RIGHT,
                name=f"turn:{desde}->{hasta}")


def load_library():
    """Carga todo el registro. Devuelve {nombre: Clip | Sequence}.

    Una entrada con "angles" se expande a una animacion por angulo, con el
    nombre "base@angulo". Quien las corre elige una al azar.
    """
    lib = {}
    for name, spec in ANIMATIONS.items():
        if "angles" in spec:
            for ang, anim in build_angles(name, spec).items():
                lib[f"{name}@{ang.lower()}"] = anim
        else:
            lib[name] = build(name, spec)
    return lib


def angles_of(lib, name):
    """Todas las variantes de angulo de una animacion, o ella misma."""
    variantes = [k for k in lib if k.split("@")[0] == name]
    return sorted(variantes) if variantes else []


def set_scale(value):
    """Cambia la escala. Los frames no se recargan: solo se tira la cache."""
    global SCALE
    SCALE = max(1, min(8, int(value)))
    clear_scaled()
    return SCALE

