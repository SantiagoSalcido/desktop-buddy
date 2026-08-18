import os
import random
import re
import sys

import pygame

import animation

# Modo kiosco: pantalla completa, sin cursor y sin debug. Se prende solo
# en la Raspberry con la variable de entorno BUDDY_KIOSK=1, asi en Windows
# seguis desarrollando en ventana y con el menu a mano.
KIOSK = os.environ.get("BUDDY_KIOSK") == "1"

if KIOSK:
    # Sin audio: la Pi no lo necesita y evita que pygame se cuelgue
    # esperando un dispositivo de sonido que no existe.
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

pygame.init()

# Mismo tamano que el ipistbit de 5", asi lo que ves aca es lo que vas a
# ver en la Raspberry (cambia el tamano fisico, no la proporcion).
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 480
flags = (pygame.FULLSCREEN | pygame.SCALED) if KIOSK else 0
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)
pygame.display.set_caption("Desktop Buddy")
if KIOSK:
    pygame.mouse.set_visible(False)

clock = pygame.time.Clock()

FLOOR_Y = SCREEN_HEIGHT - 40  # donde apoyan los pies

# Animaciones que pueden dispararse como "especial". Agregar una nueva
# aca la mete a la rotacion sin tocar nada mas.
# Los especiales de la rotacion. Los que tienen varios angulos se nombran
# solo con la base: al elegirlos se sortea el angulo, asi no cuentan como
# dos entradas y no salen el doble de seguido que los demas.
SPECIALS = ["sleep", "phone", "painting", "baby", "couch", "coffee",
            "headphones"]

# Cada cuanto se dispara un especial, en segundos.
ESPERA_ESPECIAL = (60, 120)


def proximo_especial():
    return 60 * random.randint(*ESPERA_ESPECIAL)

def es_especial(name):
    """True tambien para las variantes de angulo: headphones@south."""
    return name.split("@")[0] in SPECIALS


def elegir_especial(name=None):
    """Devuelve el nombre concreto a correr, sorteando el angulo si hay.

    En SPECIALS los especiales con angulos figuran una sola vez, para que no
    salgan mas seguido que el resto; el angulo se sortea aca.
    """
    base = name or random.choice(SPECIALS)
    if base in anims:
        return base
    variantes = animation.angles_of(anims, base)
    return random.choice(variantes) if variantes else base

# De nombre de animacion a pose, para poder forzar un idle desde el menu.
ANIM_POSE = {v: k for k, v in animation.POSE_ANIMS.items()}

# Todo lo que se puede tunear desde el menu. Se llena al cargar la libreria,
# asi que incluye una entrada por cada angulo.
TUNABLES = []

anims = {}
caras = {}      # los 8 frames de rotacion, para armar los giros
turn = None     # el giro en curso, si hay
SPRITE_SIZE = 124
# Cuanto canvas vacio rodea al personaje, ya escalado. El sprite es mucho
# mas grande que el dibujo, asi que sin esto las paredes y el piso quedan
# donde termina el canvas y no donde termina ella.
foot_offset = 0
body_left = 0
body_right = 0


def load_anims(keep=None):
    """Carga (o recarga) la libreria y recalcula el anclaje al piso."""
    global anims, SPRITE_SIZE, foot_offset, body_left, body_right, caras
    global TUNABLES
    anims = animation.load_library()
    caras = animation.load_rotation()
    TUNABLES = list(anims)

    # Al recargar por un cambio de escala conservamos lo que veniste tuneando.
    for name, vals in (keep or {}).items():
        anim = anims.get(name)
        if anim is None:
            continue
        if isinstance(anim, animation.Sequence):
            anim.initial.set_fps(vals["fps"])
            anim.end.set_fps(vals["fps"])
            for c in anim.loop_clips:
                c.set_fps(vals["loop_fps"])
            anim.loops_range = vals["loops"]
            for prop, off in zip(anim.props, vals.get("offsets", ())):
                prop.offset = list(off)
        else:
            anim.set_fps(vals["fps"])

    # El personaje ocupa una parte chica del canvas, asi que si posicionamos
    # por el canvas queda flotando. Medimos donde terminan los pies.
    recompute_metrics()


def recompute_metrics():
    """Pasa las medidas del arte a pixeles de pantalla.

    Es lo unico que depende de la escala ahora que los frames se guardan
    sin escalar, asi que cambiar de escala no necesita recargar nada.
    """
    global SPRITE_SIZE, foot_offset, body_left, body_right
    ref = anims["walk"].frames[0] if anims["walk"].valid else None
    S = animation.SCALE
    if ref is not None:
        SPRITE_SIZE = ref.get_width() * S
        body = ref.get_bounding_rect()
        foot_offset = body.bottom * S
        body_left = body.left * S
        body_right = (ref.get_width() - body.right) * S
    else:
        SPRITE_SIZE = foot_offset = 124 * S
        body_left = body_right = 0


def walk_limits():
    """Hasta donde puede llegar char_x para que el cuerpo toque cada borde.

    Se mide contra el dibujo, no contra el canvas: si no, da la vuelta con
    todo el aire del sprite de margen.
    """
    lo = -body_left
    hi = SCREEN_WIDTH - SPRITE_SIZE + body_right
    return lo, hi


def tunable_clip(name):
    """El Clip cuya velocidad se tunea: en las de tres partes, el loop."""
    anim = anims.get(name)
    return anim.loop if isinstance(anim, animation.Sequence) else anim


def part_clips(name):
    """La entrada y la salida, si la animacion es de tres partes."""
    anim = anims.get(name)
    if isinstance(anim, animation.Sequence):
        return anim.initial, anim.end
    return ()


def tuning():
    """Lo que hay tuneado ahora, para no perderlo al recargar."""
    out = {}
    for name in TUNABLES:
        anim = anims.get(name)
        if anim is None:
            continue
        if isinstance(anim, animation.Sequence):
            # La entrada y la salida comparten la clave fps del registro,
            # asi que se tunean juntas.
            out[name] = {"fps": anim.initial.fps, "loop_fps": anim.loop.fps,
                         "loops": anim.loops_range,
                         "offsets": [list(p.offset) for p in anim.props]}
        else:
            out[name] = {"fps": anim.fps}
    return out


load_anims()

# ---------------------------------------------------------------- personaje
char_x = SCREEN_WIDTH // 2 - SPRITE_SIZE // 2
char_y = FLOOR_Y - foot_offset
char_speed = 2
facing = 1  # 1 derecha, -1 izquierda

# ---------------------------------------------------------------- estado
state = "idle"
state_timer = 0
state_duration = random.randint(60, 180)

idle_variant = animation.SOUTH_EAST
SOUTH_IDLE_CHANCE = 0.25  # cada cuanto el idle es el de frente

# Cuanto se queda en la pose correcta antes de arrancar el especial.
# No es una pausa tecnica: es para que el idle correcto se vea correr
# un rato y la entrada al especial no parezca un salto.
SETTLE_FRAMES = (60, 150)  # 1 a 2.5 segundos

current_special = SPECIALS[0]
target_x = 0      # donde termina parada (y donde se ancla el prop)
approach_x = 0    # donde frena de caminar, si el Initial trae walk_in
walk_in_from = 0  # desde donde arranca el tramo que cubre el Initial
special_side = 1  # +1 el especial pasa hacia la derecha, -1 espejado
WALK_SPEED = 2

special_timer = 0
special_cooldown = proximo_especial()

# Colores planos de reserva, por si todavia no hay PNG en Backgrounds/.
FALLBACK_BG = [
    (40, 40, 60),
    (60, 40, 40),
    (40, 60, 40),
    (50, 40, 70),
    (30, 60, 60),
]
backgrounds = []   # [(nombre, surface)] cargados de la carpeta
current_bg = 0


def load_backgrounds():
    global backgrounds, current_bg
    backgrounds = animation.load_backgrounds(SCREEN_WIDTH, SCREEN_HEIGHT)
    if backgrounds:
        current_bg %= len(backgrounds)


def draw_background():
    if backgrounds:
        screen.blit(backgrounds[current_bg][1], (0, 0))
    else:
        screen.fill(FALLBACK_BG[current_bg % len(FALLBACK_BG)])


def bg_name():
    return backgrounds[current_bg][0] if backgrounds else "color plano"


def next_background():
    global current_bg
    cuantos = len(backgrounds) or len(FALLBACK_BG)
    current_bg = (current_bg + 1) % max(1, cuantos)


load_backgrounds()


def enter_idle(variant=None):
    """Entra a idle. Sin variante: casi siempre el 3/4, a veces el de frente."""
    global state, state_timer, state_duration, idle_variant
    state = "idle"
    state_timer = 0
    state_duration = random.randint(60, 180)
    if variant is None:
        variant = (animation.SOUTH if random.random() < SOUTH_IDLE_CHANCE
                   else animation.SOUTH_EAST)
    # Si la pose de salida no tiene idle propio, cae al sur.
    idle_variant = variant if variant in animation.POSE_ANIMS else animation.SOUTH
    current_animation().reset()


def prop_spot(anim):
    """Elige donde cae el prop y de que lado, dejando a los dos en pantalla.

    Devuelve (char_x, lado). El lado es +1 si el prop va a su derecha y -1
    si va a su izquierda; en ese caso se espeja todo el especial, personaje
    y prop juntos, asi la escena funciona igual mirando para cualquier lado.
    """
    lo, hi = walk_limits()
    usables = [p for p in anim.props if p.valid]
    if not usables:
        return random.randint(int(lo), int(hi)), 1

    S = animation.SCALE
    # Con el prop a la derecha manda su borde derecho; a la izquierda, el
    # izquierdo. Cada lado deja una franja distinta de posiciones validas.
    tope_der = min(SCREEN_WIDTH - (p.offset[0] + p.frames[0].get_width()) * S
                   for p in usables)
    piso_izq = max((p.offset[0] + p.frames[0].get_width()) * S - SPRITE_SIZE
                   for p in usables)

    opciones = []
    if lo <= min(hi, tope_der):
        opciones.append((1, lo, min(hi, tope_der)))
    if max(lo, piso_izq) <= hi:
        opciones.append((-1, max(lo, piso_izq), hi))

    if not opciones:
        return max(0, min(char_x, SCREEN_WIDTH - SPRITE_SIZE)), 1
    lado, a, b = random.choice(opciones)
    return random.randint(int(a), int(b)), lado


def final_facing(anim):
    """Hacia donde va a mirar durante el especial, ya considerando el lado."""
    return (animation.pose_facing(anim.enter_pose) or 1) * special_side


def walk_in_span(anim):
    """Cuanto avanza durante los frames de caminata del Initial, con signo.

    Es el tramo que ella NO camina por su cuenta: frena antes y lo cubre la
    animacion, asi la caminata del arte se ve como avance y no en el lugar.
    """
    if not anim.walk_in:
        return 0
    frames = anim.walk_in * anim.initial.ticks_per_frame
    return final_facing(anim) * frames * WALK_SPEED


def begin_special(name=None):
    """Pide un especial. Con props, primero cae el prop y ella camina hasta el."""
    global state, state_timer, current_special, target_x, approach_x
    global special_side
    current_special = elegir_especial(name)
    anim = anims[current_special]
    special_side = 1

    # Los props del especial anterior se van recien ahora: el cuadro queda
    # a la vista hasta que empieza otra cosa, no desaparece al terminar.
    for otra in anims.values():
        if isinstance(otra, animation.Sequence) and otra is not anim:
            otra.leave_props()

    if any(p.valid for p in getattr(anim, "props", ())):
        target_x, special_side = prop_spot(anim)
        anim.drop_props(anchor_x=target_x, anchor_facing=special_side)
        # Si el Initial trae caminata util, frena antes y ese tramo lo cubre
        # la animacion. Se calcula cuanto avanzaria en esos frames.
        approach_x = target_x - walk_in_span(anim)
        state = "going"
        state_timer = 0
        anims["walk"].reset()
        return

    continue_special()


def continue_special():
    """Ya esta donde tiene que estar: gira si hace falta y arranca."""
    global state, state_timer, state_duration, idle_variant, turn, facing

    anim = anims[current_special]
    needed = anim.enter_pose

    # La direccion se fija siempre, no solo cuando hay que girar: si no,
    # entrando desde una pose que ya coincidia se quedaba con la direccion
    # en la que venia caminando y el especial salia espejado.
    canonico = animation.pose_facing(needed)
    if canonico is not None:
        facing = canonico * special_side

    if needed is not None and needed != idle_variant:
        # Girar hasta la pose que pide, usando los frames de rotacion.
        turn = animation.build_turn(caras, idle_variant, needed)
        idle_variant = needed
        if turn is not None:
            state = "turning"
            state_timer = 0
            return

    if state == "idle" and (needed is None or idle_variant == needed):
        start_special()
        return

    # Se pone en la pose correcta y la deja correr un rato antes de arrancar.
    # Si esa pose no tiene idle (east, por ejemplo), no hay nada que mostrar
    # durante el acomodo: se arranca de una.
    if settle_anim() is None:
        start_special()
        return
    state = "transition"
    state_timer = 0
    state_duration = random.randint(*SETTLE_FRAMES)
    settle_anim().reset()


def settle_anim():
    """El idle de la pose actual, o el frame de rotacion si no tiene idle."""
    nombre = animation.POSE_ANIMS.get(idle_variant)
    return anims[nombre] if nombre else None


def after_turn():
    """Terminado el giro: si la pose tiene idle se acomoda, si no arranca."""
    global state, state_timer, state_duration
    if settle_anim() is not None:
        state = "transition"
        state_timer = 0
        state_duration = random.randint(*SETTLE_FRAMES)
        settle_anim().reset()
    else:
        # Poses sin idle (east): girar y arrancar de una, sin pausa muerta.
        start_special()


def plant_feet(antes, despues, anim=None):
    """Mueve a char_x lo justo para que los pies no salten al cambiar de clip.

    Dos animaciones distintas pueden tenerla dibujada en distinto lugar del
    canvas. En vez de exigir que el arte coincida, se compensa la diferencia.

    Si la animacion tiene props ya apoyados, se mueven con ella: el prop se
    anclo antes de este ajuste, y si no lo acompaña queda corrido — y como
    el ajuste depende de que venia haciendo antes, el corrimiento cambiaria
    en cada corrida.
    """
    global char_x
    a, b = animation.feet_x(antes), animation.feet_x(despues)
    if a is None or b is None:
        return
    # feet_x devuelve pixeles del arte; char_x esta en pixeles de pantalla.
    delta = int(round((a - b) * animation.SCALE))
    char_x += delta
    if anim is not None and getattr(anim, "props", ()):
        anim.anchor_x += delta


def start_special():
    """Arranca el especial ya elegido y reprograma el proximo disparo."""
    global state, state_timer, special_timer, special_cooldown, walk_in_from
    anterior = current_animation().current(facing)
    state = "special"
    state_timer = 0
    anims[current_special].reset()
    plant_feet(anterior, anims[current_special].current(facing),
               anim=anims[current_special])
    walk_in_from = char_x
    special_timer = 0
    special_cooldown = proximo_especial()


def current_animation():
    if state == "special":
        return anims[current_special]
    if state in ("walking", "going"):
        return anims["walk"]
    if state == "turning" and turn is not None:
        return turn
    # idle y transition muestran los dos el idle de la pose actual.
    return settle_anim() or anims["idle_south"]


def draw_props(front):
    """Dibuja las capas extra visibles, detras o delante del personaje.

    Recorre todas las animaciones y no solo la que esta corriendo, porque
    el prop tiene que verse tambien mientras cae (ella todavia camina) y
    mientras se va (la animacion ya termino).

    El offset esta en pixeles del arte sin escalar, asi que se multiplica
    por la escala al dibujar.
    """
    for a in anims.values():
        if not isinstance(a, animation.Sequence):
            continue
        for prop in a.props:
            if prop.front != front or not prop.visible:
                continue
            img = animation.scaled(prop.current(a.anchor_facing))
            ox, oy = prop.offset
            S = animation.SCALE
            if a.anchor_facing < 0:
                x = a.anchor_x + SPRITE_SIZE - ox * S - img.get_width()
            else:
                x = a.anchor_x + ox * S
            screen.blit(img, (x, char_y + (oy + prop.y_anim) * S))


def change_scale(delta):
    """Reescala en vivo, conservando el tuneo y dejando los pies en el piso."""
    global char_x, char_y, target_x, approach_x, walk_in_from
    before = animation.SCALE
    if animation.set_scale(before + delta) == before:
        return

    # Todo lo que guarda una posicion en pixeles de pantalla hay que
    # reescalarlo, o el prop queda anclado con la medida vieja y se separa
    # de ella. Se mide relativo al personaje, que es lo que no cambia.
    razon = animation.SCALE / before
    pivote = char_x

    def reajustar(x):
        return pivote + int(round((x - pivote) * razon))

    target_x, approach_x = reajustar(target_x), reajustar(approach_x)
    walk_in_from = reajustar(walk_in_from)
    anclados = [a for a in anims.values()
                if isinstance(a, animation.Sequence) and a.props]
    for a in anclados:
        a.anchor_x = reajustar(a.anchor_x)
    # Nada de recargar animaciones: los frames no dependen de la escala.
    # Recargarlas ademas destruia las anclas de los props, porque se
    # reconstruian los objetos.
    recompute_metrics()
    load_backgrounds()   # los fondos si van escalados
    char_y = FLOOR_Y - foot_offset

    # El clamp puede mover al personaje para que no quede fuera de los
    # limites nuevos. Ese movimiento tambien tiene que arrastrar a los props,
    # o quedan separados de ella justo despues de haberlos reajustado.
    lo, hi = walk_limits()
    antes = char_x
    char_x = lo if lo >= hi else max(lo, min(char_x, hi))
    corrimiento = char_x - antes
    if corrimiento:
        target_x += corrimiento
        approach_x += corrimiento
        walk_in_from += corrimiento
        for a in anclados:
            a.anchor_x += corrimiento
    current_animation().reset()


def entry_body(src, name):
    """Ubica el cuerpo del dict de una animacion en el registro.

    Cuenta llaves en vez de buscar un cierre fijo, porque las entradas
    conviven en dos formatos: de una sola linea y de varias.
    """
    head = re.search(r'^\s*"%s"\s*:\s*\{' % re.escape(name), src, re.M)
    if not head:
        return None
    start = src.index("{", head.start())
    depth = 0
    for i in range(start, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return start + 1, i
    return None


def set_key(body, key, value, comment=""):
    """Cambia (o agrega) una clave dentro del cuerpo de una entrada.

    Reemplaza solo el valor, no el resto de la linea: en las entradas de
    una sola linea, comerse hasta el final borraria las otras claves.
    El comentario se regenera solo si ya habia uno, asi no queda mintiendo.
    """
    # El valor puede ser una tupla: hay que tomarla entera antes de cortar
    # en la primera coma, o "(2, 5)" se guardaria como "(2".
    # Y los rangos excluyen \r: si no, en archivos con finales de linea de
    # Windows se comeria el \r y git marcaria la linea como cambiada.
    pat = re.compile(r'("%s"\s*:\s*)(\([^)]*\)|[^,}\r\n]+)(,?)([^\r\n]*)'
                     % re.escape(key))
    match = pat.search(body)
    if match:
        rest = match.group(4)
        if comment and rest.lstrip().startswith("#"):
            rest = f"  # {comment}"
        return body[:match.start()] + f'"{key}": {value}{match.group(3) or ","}' \
            + rest + body[match.end():]
    # No estaba: la agregamos respetando el formato de la entrada.
    if "\n" in body:
        return body.rstrip() + f'\n        "{key}": {value},'
    return f' "{key}": {value},' + body


def set_offsets(body, offsets):
    """Reescribe los offset de los props, en el orden en que estan listados.

    Los props viven en una lista de diccionarios anidada, asi que en vez de
    buscarlos por nombre se reemplaza el enesimo "offset" del bloque.
    """
    if not offsets:
        return body
    pat = re.compile(r'("offset"\s*:\s*)\((-?\d+)\s*,\s*(-?\d+)\)')
    salida, ultimo, i = [], 0, 0
    for m in pat.finditer(body):
        if i >= len(offsets):
            break
        ox, oy = offsets[i]
        salida.append(body[ultimo:m.start()])
        salida.append(f'{m.group(1)}({int(ox)}, {int(oy)})')
        ultimo, i = m.end(), i + 1
    salida.append(body[ultimo:])
    return "".join(salida)


def save_tuning():
    """Escribe escala y velocidades de todas las animaciones en el registro."""
    path = os.path.abspath(animation.__file__)
    # newline="" en los dos lados para no reescribir los finales de linea
    # de todo el archivo y ensuciar el diff de git.
    with open(path, encoding="utf-8", newline="") as fh:
        src = fh.read()

    src = re.sub(r"^SCALE = [^\r\n]*", f"SCALE = {animation.SCALE}", src,
                 count=1, flags=re.M)

    def limpio(v):
        return int(v) if float(v).is_integer() else v

    for name, vals in tuning().items():
        # Los angulos comparten la misma entrada del registro: headphones@south
        # y headphones@south-east salen de "headphones".
        span = entry_body(src, name.split("@")[0])
        if span is None:
            continue
        body = src[span[0]:span[1]]

        if isinstance(anims[name], animation.Sequence):
            ini, end = part_clips(name)
            loop = tunable_clip(name)
            body = set_key(body, "fps", limpio(vals["fps"]),
                           f"entrada {ini.cycle_seconds:.1f}s, "
                           f"salida {end.cycle_seconds:.1f}s")
            body = set_key(body, "loop_fps", limpio(vals["loop_fps"]),
                           f"{len(loop.frames)} frames -> una vuelta cada "
                           f"~{loop.cycle_seconds:.1f}s")
            body = set_key(body, "loops", tuple(vals["loops"]))
            body = set_offsets(body, vals.get("offsets", ()))
        else:
            clip = anims[name]
            body = set_key(body, "fps", limpio(vals["fps"]),
                           f"{len(clip.frames)} frames -> una vuelta cada "
                           f"~{clip.cycle_seconds:.1f}s")

        src = src[:span[0]] + body + src[span[1]:]

    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(src)
    return f"guardado en animation.py (SCALE={animation.SCALE})"


# ------------------------------------------------------------- menu de debug
# Cada fila sabe como mostrarse, como cambiar de valor y que hace al ENTER.
MENU_ROWS = ["anim", "fps", "parts_fps", "loops", "prop", "prop_x", "prop_y",
             "scale", "save"]
menu_open = False
menu_row = 0
menu_pick = 0  # cual animacion esta seleccionada en la fila "anim"
prop_pick = 0  # cual prop de esa animacion


def props_of(name):
    return list(getattr(anims.get(name), "props", ()))


def selected_prop(name):
    ps = props_of(name)
    return ps[prop_pick % len(ps)] if ps else None

# Cuanto se queda mostrando lo que elegiste antes de volver a la rutina.
INSPECT_FRAMES = 60 * 20


def menu_label(row):
    name = TUNABLES[menu_pick]
    anim = anims[name]
    clip = tunable_clip(name)

    if row == "anim":
        if es_especial(name):
            hint = "ENTER para correrla"
        elif name in ANIM_POSE:
            hint = "ENTER para quedarse en este idle"
        else:
            hint = "ENTER para ponerla a caminar"
        return "Animacion", f"< {name} >", hint

    if row == "fps":
        que = "del loop" if isinstance(anim, animation.Sequence) else ""
        return (f"Velocidad {que}".strip(), f"< {clip.fps} fps >",
                f"{clip.cycle_seconds:.2f}s por vuelta, {len(clip.frames)} frames")

    if row == "parts_fps":
        parts = part_clips(name)
        if not parts:
            return ("Velocidad entrada/salida", "< - >",
                    "esta animacion no tiene entrada ni salida")
        ini, end = parts
        return ("Velocidad entrada/salida", f"< {ini.fps} fps >",
                f"entrada {ini.cycle_seconds:.2f}s, salida {end.cycle_seconds:.2f}s")

    if row == "loops":
        if not isinstance(anim, animation.Sequence):
            return ("Repeticiones", "< - >",
                    "solo aplica a las animaciones de tres partes")
        lo, hi = anim.loops_range
        secs = clip.cycle_seconds
        return ("Repeticiones", f"< {lo}-{hi} >",
                f"el loop dura entre {lo * secs:.1f}s y {hi * secs:.1f}s")

    if row in ("prop", "prop_x", "prop_y"):
        prop = selected_prop(name)
        if prop is None:
            etiqueta = {"prop": "Prop", "prop_x": "Prop X", "prop_y": "Prop Y"}[row]
            return etiqueta, "< - >", "esta animacion no tiene props"
        if row == "prop":
            return ("Prop", f"< {prop.name} >",
                    f"{prop_pick % len(props_of(name)) + 1} de "
                    f"{len(props_of(name))}, "
                    f"{'delante' if prop.front else 'detras'} de ella")
        eje = 0 if row == "prop_x" else 1
        return (f"Prop {'X' if eje == 0 else 'Y'}", f"< {prop.offset[eje]} >",
                f"offset ({prop.offset[0]}, {prop.offset[1]}) en pixeles del arte")

    if row == "scale":
        return "Escala", f"< {animation.SCALE}x >", f"sprite {SPRITE_SIZE}px en pantalla"

    return "Guardar al registro", "", "ENTER para escribir animation.py"


def menu_change(row, delta):
    global menu_pick, prop_pick
    name = TUNABLES[menu_pick]
    if row == "anim":
        menu_pick = (menu_pick + delta) % len(TUNABLES)
        prop_pick = 0
    elif row == "prop":
        if props_of(name):
            prop_pick = (prop_pick + delta) % len(props_of(name))
    elif row in ("prop_x", "prop_y"):
        prop = selected_prop(name)
        if prop is not None:
            prop.offset[0 if row == "prop_x" else 1] += delta
    elif row == "fps":
        clip = tunable_clip(name)
        step = 0.25 if clip.fps < 4 else 1
        clip.set_fps(clip.fps + step * delta)
    elif row == "parts_fps":
        parts = part_clips(name)
        if parts:
            step = 0.25 if parts[0].fps < 4 else 1
            nueva = parts[0].fps + step * delta
            for clip in parts:
                clip.set_fps(nueva)
    elif row == "loops":
        anim = anims[name]
        if isinstance(anim, animation.Sequence):
            lo, hi = anim.loops_range
            lo = max(1, lo + delta)
            anim.loops_range = (lo, max(lo, hi + delta))
    elif row == "scale":
        change_scale(delta)


def run_selected():
    """Corre lo que este elegido en el menu, para poder mirarlo."""
    global state, state_timer, state_duration, char_speed, facing
    global special_timer
    name = TUNABLES[menu_pick]
    # El menu se queda abierto: la gracia es poder mirar la animacion
    # y seguir moviendo los valores sin tener que reabrirlo.

    if es_especial(name):
        begin_special(name)
        return

    # Un idle o el walk: los dejamos correr un rato largo para poder
    # mirarlos, y corremos el reloj del especial para que no interrumpa.
    special_timer = 0
    if name in ANIM_POSE:
        enter_idle(ANIM_POSE[name])
    else:
        state = "walking"
        char_speed = random.choice([-2, 2])
        facing = 1 if char_speed > 0 else -1
        anims["walk"].reset()
    state_timer = 0
    state_duration = INSPECT_FRAMES


def menu_enter(row):
    global saved_msg, saved_timer
    if row == "anim":
        run_selected()
    elif row == "save":
        saved_msg = save_tuning()
        saved_timer = 150
        print(saved_msg)


############# DEBUG ############
font = pygame.font.SysFont("monospace", 14)
font_big = pygame.font.SysFont("monospace", 16, bold=True)
show_debug = not KIOSK   # en la Pi arranca limpio; [D] lo prende igual
saved_msg = ""
saved_timer = 0
#################################


running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        # Un tap en la pantalla tactil cambia el fondo. SDL ademas inventa
        # un click de mouse por cada tap, asi que ese se ignora cuando viene
        # del tactil: si no, un solo toque saltearia dos fondos.
        elif event.type == pygame.FINGERDOWN:
            next_background()
        elif (event.type == pygame.MOUSEBUTTONDOWN
              and not getattr(event, "touch", False)):
            next_background()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                menu_open = not menu_open
            elif menu_open:
                if event.key == pygame.K_UP:
                    menu_row = (menu_row - 1) % len(MENU_ROWS)
                elif event.key == pygame.K_DOWN:
                    menu_row = (menu_row + 1) % len(MENU_ROWS)
                elif event.key == pygame.K_LEFT:
                    menu_change(MENU_ROWS[menu_row], -1)
                elif event.key == pygame.K_RIGHT:
                    menu_change(MENU_ROWS[menu_row], 1)
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    menu_enter(MENU_ROWS[menu_row])
                elif event.key == pygame.K_ESCAPE:
                    menu_open = False
            elif event.key == pygame.K_d:
                show_debug = not show_debug
            elif event.key == pygame.K_w and state == "special":
                anims[current_special].finish_early()
            elif pygame.K_1 <= event.key <= pygame.K_9:
                # Atajo: 1, 2, 3... corre el especial N de la lista.
                i = event.key - pygame.K_1
                if i < len(SPECIALS) and state != "special":
                    begin_special(SPECIALS[i])
            elif event.key == pygame.K_ESCAPE:
                running = False

    state_timer += 1
    special_timer += 1
    if saved_timer > 0:
        saved_timer -= 1

    # Los props caen o se van solos, corra lo que corra.
    for a in anims.values():
        if isinstance(a, animation.Sequence):
            a.update_props()

    # Disparo del especial. No interrumpe otro especial ni un giro.
    if (state not in ("special", "transition", "turning", "going")
            and special_timer >= special_cooldown):
        begin_special()

    if state == "idle":
        if state_timer >= state_duration:
            state = "walking"
            state_timer = 0
            state_duration = random.randint(60, 240)
            char_speed = random.choice([-2, 2])
            facing = 1 if char_speed > 0 else -1
            anims["walk"].reset()

    elif state == "walking":
        lo, hi = walk_limits()
        if lo >= hi:
            # Sprite mas ancho que la pantalla: no hay por donde caminar.
            # Sin este caso, abajo se rebotaria contra las dos paredes a la vez.
            char_x = lo
        else:
            char_x += char_speed
            # Al rebotar hay que devolverla adentro del limite, no solo
            # invertir: si queda pisando el borde, el frame siguiente vuelve
            # a rebotar y se traba vibrando en el lugar.
            # Y se usa abs() en vez de negar, asi rebotar dos veces seguidas
            # contra la misma pared no la manda de vuelta hacia ella.
            if char_x <= lo:
                char_x, char_speed = lo, abs(char_speed)
            elif char_x >= hi:
                char_x, char_speed = hi, -abs(char_speed)
            facing = 1 if char_speed > 0 else -1
        if state_timer >= state_duration:
            enter_idle()

    elif state == "special":
        # La duracion la marca la animacion, no un timer: loopea un numero
        # random de veces y despues toca la salida.
        anim = anims[current_special]

        # Tramo que cubre la caminata del propio Initial: se avanza al ritmo
        # de la animacion, no de un timer, asi los pasos y el desplazamiento
        # van sincronizados.
        if anim.walk_in and anim.phase == "initial":
            ini = anim.initial
            total = anim.walk_in * ini.ticks_per_frame
            hecho = min(total, ini.index * ini.ticks_per_frame + ini.tick)
            char_x = int(round(walk_in_from +
                               (anim.anchor_x - walk_in_from) * hecho / total))

        if anim.finished or not anim.valid:
            # El prop NO se va aca: se queda hasta que arranque otro especial.
            # Queda en la pose donde la deja la animacion, sin corte visual.
            ultimo = anim.current(facing)
            enter_idle(anim.exit_pose)
            plant_feet(ultimo, current_animation().current(facing))
            special_timer = 0
            special_cooldown = proximo_especial()

    elif state == "going":
        # Camina hasta donde cayo el prop. Termina cuando llega, no por
        # timer: si lo marcara un contador, una distancia larga arrancaria
        # la animacion con ella a mitad de camino.
        dx = approach_x - char_x
        if abs(dx) <= 2:
            char_x = approach_x
            # Espera a que el prop deje de rebotar antes de arrancar.
            if anims[current_special].props_ready():
                continue_special()
        else:
            char_speed = 2 if dx > 0 else -2
            facing = 1 if char_speed > 0 else -1
            char_x += char_speed

    elif state == "turning":
        if turn is None or turn.finished or not turn.valid:
            after_turn()

    elif state == "transition":
        if state_timer >= state_duration:
            start_special()

    anim = current_animation()
    anim.update()

    draw_background()

    draw_props(front=False)

    frame = animation.scaled(anim.current(facing))
    if frame is None:
        pygame.draw.rect(screen, (255, 100, 100),
                         (char_x, char_y, SPRITE_SIZE, SPRITE_SIZE))
    else:
        screen.blit(frame, (char_x, char_y))

    draw_props(front=True)

    ############ DEBUG ###########
    if show_debug and not menu_open:
        if state == "transition":
            info = f" (acomodando a {idle_variant} -> {current_special})"
        elif state == "idle":
            info = f" ({idle_variant})"
        else:
            info = ""
        lines = [
            f"State: {state}{info}",
            f"State Timer: {state_timer}/{state_duration}",
            f"Special Timer: {special_timer}/{special_cooldown}",
            f"Anim: {anim.name} -> {anim.debug}",
            f"Escala: {animation.SCALE}x   Facing: {'R' if facing > 0 else 'L'}",
            "[TAB] menu   [1-9] correr especial   [W] terminar   [ESC] salir",
        ]
        for i, line in enumerate(lines):
            screen.blit(font.render(line, True, (200, 200, 200)), (10, 10 + i * 18))

    if menu_open:
        panel = pygame.Surface((460, 368), pygame.SRCALPHA)
        panel.fill((15, 15, 25, 235))
        pygame.draw.rect(panel, (90, 90, 130), panel.get_rect(), 1)
        screen.blit(panel, (10, 10))

        screen.blit(font_big.render("DEBUG", True, (230, 230, 255)), (24, 22))
        for i, row in enumerate(MENU_ROWS):
            label, value, hint = menu_label(row)
            selected = i == menu_row
            color = (255, 240, 150) if selected else (185, 185, 200)
            y = 48 + i * 34
            if selected:
                pygame.draw.rect(screen, (45, 45, 70), (16, y - 4, 448, 32))
            screen.blit(font.render(label, True, color), (24, y))
            screen.blit(font.render(value, True, color), (250, y))
            screen.blit(font.render(hint, True, (120, 120, 145)), (24, y + 15))

        screen.blit(font.render("flechas mover/cambiar   ENTER accion   TAB cerrar",
                                True, (140, 140, 165)), (24, 356))

        # Estado al costado: el menu queda abierto mientras corre la
        # animacion, asi que hace falta poder ver que esta pasando.
        estado = [f"{state}" + (f" ({idle_variant})" if state == "idle" else ""),
                  f"{anim.name}", f"{anim.debug}"]
        for i, line in enumerate(estado):
            screen.blit(font.render(line, True, (150, 150, 175)),
                        (486, 20 + i * 18))

    if saved_timer > 0:
        screen.blit(font.render(saved_msg, True, (120, 255, 120)),
                    (10, SCREEN_HEIGHT - 24))
    ##############################

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()
