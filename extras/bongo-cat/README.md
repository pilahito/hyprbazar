# Bongo Cat en CachyOS / Hyprland

Utilidad independiente **solo visual** para colocar y fijar la ventana real de Bongo Cat
(Steam, app 3419430). No instala un mod, no modifica preferencias ni archivos del juego,
no enfoca ventanas, no envía teclas ni clics, y no toca puntuaciones o recompensas.

## Uso

Requisitos: Python 3, una sesión local de Hyprland con la interfaz Lua de hyprctl
(0.57.2 es la referencia) y el juego ya abierto en XWayland. Este asistente
requiere que esa ventana ya sea flotante y no esté a pantalla completa.
Abre una terminal en la misma sesión de escritorio:

    python3 /ruta/al/bongocat_overlay.py --estado
    python3 /ruta/al/bongocat_overlay.py --aplicar --monitor DP-1
    python3 /ruta/al/bongocat_overlay.py --estado --monitor DP-1

Sustituye DP-1 por el conector que muestre el primer comando. Sin --monitor se
usa el monitor activo. Comprueba visualmente que solo aparece el gato y que
las ventanas normales se pueden usar. Para quitar la colocación temporal,
cierra el juego con sus controles normales; esta utilidad no configura arranque
automático ni deja reglas persistentes.

## Qué hace y qué no

- Solo opera si encuentra una ventana mapeada y visible con título exacto BongoCat
  y clase BongoCat.x86_64 o steam_app_3419430, usando XWayland. No toca otras
  ventanas. Si hay varias candidatas, no actúa.
- Comprueba que el espacio activo normal pertenece al conector elegido y cambia
  de espacio sin seguir al gato. Después alinea y fija la ventana.
- No redimensiona el lienzo transparente. Si no cabe, la escala no es del 100 %
  o el monitor está rotado, se detiene antes de cambiar nada. Si el lienzo es
  menor que el monitor, alinea su esquina superior izquierda sin estirarlo.
- No altera la transparencia: depende del juego y del entorno. Si se ve el
  contador, F2 es un control del propio juego; este asistente no lo pulsa.
- No promete que el juego implemente clic a través del fondo. Sin soporte para
  transparencia en la propia ventana, esta herramienta no lo sustituye.

El [hilo oficial de pruebas Linux](https://steamcommunity.com/app/3419430/discussions/0/573792389464878955/)
documenta que la beta nativa de Linux funciona sobre X11. El uso bajo
Hyprland aquí es mediante XWayland; no se anuncia soporte nativo Wayland.

## Pruebas

    python3 -m unittest -v

Pruebas con un sustituto de hyprctl: selección unívoca, movimientos por
dirección absoluta y espacio válido, fijación, idempotencia, rechazo de casos
inseguros, sin redimensionar y verificación de ACK. No sustituyen una prueba de
este script en una sesión real de Hyprland.
