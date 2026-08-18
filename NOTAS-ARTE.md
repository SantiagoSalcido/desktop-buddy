# Convenciones para exportar

Reglas que el código ya asume. Si el export las respeta, entra sin tocar nada.

## Siempre

- **Canvas de 124×124.** Los 235 PNG del proyecto lo cumplen. El código deduce
  de ahí dónde están los pies y el ancho del cuerpo, así que un canvas distinto
  rompe el anclaje al piso y los límites de caminata.
- **La personaje siempre en el mismo lugar del canvas** (ocupa x 49..75, y 34..93).
- **Cada animación abre y cierra en la misma pose.** Hoy `south` para los
  especiales. Es lo que evita el salto al entrar y salir.
- **Numeración con sufijo** (`_0001`, `_0002`). Se ordenan alfabéticamente.
- Podés repetir el frame de empalme entre partes: el código detecta el duplicado
  y lo saltea solo.

## Animaciones de tres partes

Carpetas `Initial/`, `<algo>-loop/`, `End/`. El límite de 17 frames de Pixellab
no es problema: para eso están las partes.

El loop tiene que **cerrar sobre sí mismo** — el último frame engancha con el
primero. Si en cambio es un movimiento de una sola dirección, al loopear
va a saltar de vuelta al inicio cada vuelta. (Nos pasó con `Sleep-loop`.)

## Trazos de pintura

Varias animaciones de trazo (horizontal, vertical, etc.) que el código elige
al azar entre vuelta y vuelta.

- **Cada trazo abre y cierra en la misma pose**, no solo la animación completa.
  Si un trazo termina distinto de como empieza el siguiente, el salto aparece
  al cambiar de trazo.

## Cuadros

El caballete va como prop aparte, así que un cuadro nuevo son solo las etapas
de la pintura — el atril no se repite.

Tres cosas separadas:

1. **Trazos**: solo ella con el pincel, sin caballete.
2. **Caballete**: un PNG con el atril y el lienzo en blanco. Si alguna parte
   queda por delante de ella, ese pedazo va en un archivo aparte.
3. **Cada cuadro**: una carpeta, un PNG por etapa. Solo la pintura, casi todo
   transparente salvo el área del lienzo. Se dibuja encima del caballete.

Orden de dibujo: caballete → pintura → (frente del caballete, si lo hay).

Sobre las etapas (4-6: boceto, color base, sombras, detalles, terminado):

- No son frames: no corren a un fps, se intercambian según el progreso. No hay
  timing que ajustar, pero los saltos entre etapas tienen que sentirse parejos.
- La primera es el lienzo prácticamente vacío.
- La cantidad puede variar entre cuadros, el código no asume ninguna.
- No hace falta que coincida con la cantidad de vueltas de trazos: el progreso
  es un número de 0 a 1 y la etapa se calcula.
- La etapa avanza al terminar un trazo, nunca a mitad.

## Props (sofá, caballete, etc.)

**Exportalos en el mismo canvas de 124×124, con ella dibujada en su lugar de
siempre, y después borrala.** El prop queda posicionado relativo a ella, y el
código lo dibuja en las mismas coordenadas — sin cálculo de posición y
funcionando en cualquier escala.

- Si el prop no entra en 124×124, usá un canvas más grande. El desplazamiento
  se ajusta con las flechas en el menú de debug y se guarda; no hay que
  calcularlo a mano.
- **Un archivo por capa de profundidad.** El respaldo del sofá va detrás de
  ella y el borde de adelante por delante: son dos archivos.
- La entrada y la salida del prop las hace el código (cae, rebota, y al
  terminar se va hacia arriba). No hace falta dibujarlas.

## Decidido y pendiente de implementar

- El prop cae en un x al azar dentro de los límites de caminata, ella camina
  hasta ahí, y recién entonces arranca la animación.
- Como el prop comparte las coordenadas de ella, **el x donde cae es el x al
  que tiene que llegar** — quedan alineados solos.
- Ese estado de "ir hasta el prop" termina cuando llega, no por timer.
