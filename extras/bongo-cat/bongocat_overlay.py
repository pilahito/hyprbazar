#!/usr/bin/env python3
"""Coloca el Bongo Cat real en Hyprland. No lee ni cambia archivos del juego."""

import argparse
import json
import re
import subprocess
import sys
import time

CLASSES = {"BongoCat.x86_64", "steam_app_3419430"}
ADDR = re.compile(r"0x[0-9a-fA-F]+")
WSNAME = re.compile(r"[-A-Za-z0-9_.]+")
TOLERANCE = 2


class Error(RuntimeError):
    pass


def ctl(*args):
    try:
        p = subprocess.run(
            ["hyprctl", *args], text=True, capture_output=True, timeout=5, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Error(f"No se pudo consultar Hyprland: {e}") from e
    if p.returncode:
        raise Error((p.stderr or p.stdout).strip() or "Error de hyprctl.")
    return p.stdout.strip()


def rows(command):
    try:
        data = json.loads(ctl("-j", command))
    except ValueError as e:
        raise Error(f"Respuesta JSON no válida de hyprctl {command}.") from e
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise Error(f"Respuesta inesperada de hyprctl {command}.")
    return data


def is_cat(client):
    return (
        client.get("class") in CLASSES
        and client.get("title") == "BongoCat"
        and client.get("xwayland") is True
        and client.get("mapped") is True
        and not client.get("hidden", False)
    )


def unique_cat(clients):
    hits = [c for c in clients if is_cat(c)]
    if not hits:
        raise Error("Abre el Bongo Cat de Steam; no veo su ventana XWayland.")
    if len(hits) != 1:
        raise Error("Hay varias ventanas de Bongo Cat. No se modificará ninguna.")
    cat = hits[0]
    address = cat.get("address")
    if not isinstance(address, str) or not ADDR.fullmatch(address):
        raise Error("Identificador de ventana no válido.")
    return cat


def monitor_for(monitors, connector):
    hits = [
        m for m in monitors
        if not m.get("disabled", False)
        and m.get("mirrorOf") in (None, "", "none")
        and (m.get("name") == connector if connector else m.get("focused") is True)
    ]
    if len(hits) != 1:
        names = ", ".join(str(m.get("name", "?")) for m in monitors)
        raise Error(f"No se identificó un único monitor. Conectores: {names}.")
    return hits[0]


def destination(monitor, workspaces):
    active = monitor.get("activeWorkspace", {})
    wsid, name = active.get("id"), active.get("name", "")
    if active.get("type") == "special" or not isinstance(name, str) or not name:
        raise Error("El monitor no tiene un espacio de trabajo normal activo.")
    if name.startswith("special"):
        raise Error("No se mueve el gato a espacios especiales.")
    hits = [
        w for w in workspaces
        if w.get("name") == name and (wsid is None or w.get("id") == wsid)
        and w.get("monitor") == monitor.get("name")
        and not w.get("special", False)
    ]
    if len(hits) != 1:
        raise Error("El espacio activo no pertenece al monitor seleccionado.")
    if type(wsid) is int and wsid > 0 and name == str(wsid):
        return name, str(wsid)
    if WSNAME.fullmatch(name):
        return name, "name:" + name
    raise Error("El nombre del espacio usa caracteres no admitidos por esta herramienta.")


def pair(value):
    if not isinstance(value, list) or len(value) != 2 or any(type(x) is not int for x in value):
        raise Error("Hyprland no devolvió una geometría válida.")
    return tuple(value)


def position(cat, monitor):
    # The real game owns the transparent canvas. Never resize it via the compositor.
    if monitor.get("transform") != 0 or monitor.get("scale") != 1:
        raise Error("Este modo requiere un monitor sin rotación y con escala 100 %. No se moverá.")
    x, y = pair([monitor.get("x"), monitor.get("y")])
    w, h = pair([monitor.get("width"), monitor.get("height")])
    cw, ch = pair(cat.get("size"))
    if not (0 < cw <= w and 0 < ch <= h):
        raise Error("El lienzo del gato no cabe en ese monitor. No se redimensionará ni se moverá.")
    return x, y


def dispatch(address, method, args, invoke=ctl):
    # Method and args are internal constants, a validated workspace, or validated integers.
    result = invoke("dispatch", f'hl.dsp.window.{method}({{window="address:{address}",{args}}})')
    if result.lower() != "ok":
        raise Error(f"Hyprland no confirmó {method}: {result or 'sin respuesta'}.")


def describe(cat, monitors):
    monitor = next((m.get("name") for m in monitors if m.get("id") == cat.get("monitor")), "?")
    x, y = pair(cat.get("at"))
    w, h = pair(cat.get("size"))
    ws = cat.get("workspace", {}).get("name", "?")
    print(f"Bongo Cat · {monitor} · espacio {ws} · {w}×{h} en ({x}, {y}) · "
          f"{'fijado' if cat.get('pinned') else 'sin fijar'}")


def apply(cat, monitor, workspaces, read_cat, invoke=ctl, pause=time.sleep):
    wsname, workspace = destination(monitor, workspaces)
    x, y = position(cat, monitor)
    original_size = pair(cat.get("size"))
    if cat.get("floating") is not True or cat.get("fullscreen") != 0:
        raise Error("La ventana debe estar flotante y fuera de pantalla completa. No se tocará.")
    addr = cat["address"]
    target = monitor["id"]

    def current():
        live = read_cat()
        if live.get("address") != addr:
            raise Error("La ventana original se cerró o cambió. Operación interrumpida.")
        return live

    def located(win):
        ax, ay = pair(win.get("at"))
        return (
            win.get("monitor") == target
            and win.get("workspace", {}).get("name") == wsname
            and abs(ax - x) <= TOLERANCE and abs(ay - y) <= TOLERANCE
            and pair(win.get("size")) == original_size
        )

    def cmd(method, args):
        current()
        dispatch(addr, method, args, invoke)

    live = current()
    if located(live) and live.get("pinned") is True:
        return live
    needs_placement = not located(live)
    unfixed = False
    try:
        if needs_placement and live.get("pinned") is True:
            cmd("pin", 'action="unset"')
            unfixed = True
        if needs_placement:
            live = current()
            if live.get("workspace", {}).get("name") != wsname or live.get("monitor") != target:
                cmd("move", f'workspace="{workspace}",follow=false')
            cmd("move", f"x={x},y={y},relative=false")
        if not current().get("pinned"):
            cmd("pin", 'action="set"')
            unfixed = False
        for _ in range(5):
            live = current()
            if located(live) and live.get("pinned") is True:
                return live
            pause(0.08)
        raise Error("Hyprland no confirmó monitor, espacio, geometría y fijación; comprueba el estado.")
    finally:
        if unfixed:
            try:
                cmd("pin", 'action="set"')
            except Error:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--estado", action="store_true", help="Consulta sin cambios.")
    mode.add_argument("--aplicar", action="store_true", help="Coloca y fija el gato.")
    parser.add_argument("--monitor", metavar="CONECTOR", help="Ej. DP-1. Por defecto: monitor activo.")
    args = parser.parse_args()
    try:
        monitors = rows("monitors")
        if args.estado:
            print("Conectores disponibles:", ", ".join(str(m.get("name", "?")) for m in monitors))
        cat = unique_cat(rows("clients"))
        if args.aplicar:
            monitor = monitor_for(monitors, args.monitor)
            cat = apply(cat, monitor, rows("workspaces"), lambda: unique_cat(rows("clients")))
        elif args.monitor:
            monitor = monitor_for(monitors, args.monitor)
            dest, _ = destination(monitor, rows("workspaces"))
            print(f"Destino: {monitor['name']}, espacio {dest}.")
        describe(cat, monitors)
    except Error as e:
        print(f"Bongo Cat: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
