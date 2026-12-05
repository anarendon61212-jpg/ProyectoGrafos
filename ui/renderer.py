"""Screen composition: top bar, side panel, event log and overlays."""
import pygame

from algorithms.dijkstra import dijkstra, build_path
from core.weights import elevated_walking_time
from entities.soldiers import SOLDIER_STATS
from ui import theme, widgets as w
from ui.map_view import MapView, current_dangers, path_vertices

SPEEDS = (1, 2, 4)
MODES = (("walking", "A pie", "Q"), ("motorcycle", "Moto", "W"), ("helicopter", "Helicóptero", "E"))
RESULTS = {
    "win_elimination": ("¡VICTORIA!", "Convoy neutralizado. La ruta está a salvo.", theme.ACCENT),
    "win_resistance": ("¡VICTORIA!", "Resististe hasta el límite de tiempo.", theme.ACCENT),
    "lose": ("DERROTA", "Una máquina del convoy alcanzó la salida.", theme.RED),
}


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.map = MapView(screen)
        self.tab = "command"
        self.help_open = False
        self.buttons = {}
        self.mouse = (0, 0)

    # ---- input -------------------------------------------------------
    def hit_button(self, point):
        for name, rect in reversed(list(self.buttons.items())):
            if rect.collidepoint(point):
                return name
        for name, rect in self.map.toolbar.items():
            if rect.collidepoint(point):
                return f"view_{name}"
        return None

    def hit_map(self, point):
        if self.map.view == "maze" or not theme.MAP.collidepoint(point):
            return None
        for key, rect in self.map.hits.items():
            if rect.collidepoint(point):
                return key
        return None

    def _button(self, name, rect, label, **style):
        self.buttons[name] = rect
        w.button(self.screen, rect, label, self.mouse, **style)

    # ---- frame -------------------------------------------------------
    def draw(self, app):
        sim = app.simulation
        self.mouse = pygame.mouse.get_pos()
        self.screen.fill(theme.BG)
        if app.menu_active:
            self.buttons, self.map.toolbar = {}, {}
            self._menu(app)
        else:
            blocked = self.help_open or sim.is_game_over
            hover = (-1, -1) if blocked else self.mouse
            self.buttons = {}
            selected = app.selected_soldier
            self.map.draw(sim, selected, app.transport_mode, hover, pygame.time.get_ticks())
            self._hud(app)
            self._side(app)
            self._log(app)
            if sim.is_game_over and not self.help_open:
                self._result(sim)
        if self.help_open:
            self._help()

    def _hud(self, app):
        sim = app.simulation
        pygame.draw.rect(self.screen, theme.PANEL, theme.HUD)
        pygame.draw.line(self.screen, theme.BORDER, (0, 72), (1280, 72))
        w.text(self.screen, "OPERACIÓN CORREDOR", 18, theme.TEXT, (18, 14), True)
        w.text(self.screen, app.scenario_name, 12, theme.MUTED, (18, 42), max_width=250)

        def stat(x, label, value, color=theme.TEXT):
            w.text(self.screen, label, 11, theme.MUTED, (x, 12), True)
            w.text(self.screen, value, 20, color, (x, 28), True)

        limit = sim.params["max_time"]
        stat(286, "TIEMPO", f"{sim.current_time:.0f} / {limit} s")
        w.bar(self.screen, pygame.Rect(286, 59, 130, 5), sim.current_time / limit, theme.BLUE)
        stat(446, "DISPONIBLE", f"${sim.economy.available:,.0f}", theme.GOLD)
        w.text(self.screen, f"Reservado: ${sim.economy.reserved:,.0f}", 11, theme.MUTED, (446, 54))
        machines = sim.convoy.machines
        alive = sum(m.is_alive() for m in machines)
        stat(596, "CONVOY", f"{alive} / {len(machines)}", theme.RED)
        w.bar(self.screen, pygame.Rect(596, 59, 110, 5),
              sum(m.hp for m in machines) / max(1, sum(m.max_hp for m in machines)), theme.RED)
        state = "TERMINADO" if sim.is_game_over else "PAUSA" if app.paused else "COMBATE"
        stat(730, "ESTADO", state, theme.GOLD if app.paused else theme.ACCENT)

        label = "Pausar" if not app.paused else "Iniciar combate" if sim.current_time == 0 else "Reanudar"
        self._button("start", pygame.Rect(870, 18, 150, 38), label, primary=app.paused)
        self._button("speed", pygame.Rect(1028, 18, 48, 38), f"x{app.speed}")
        self._button("restart", pygame.Rect(1084, 18, 78, 38), "Reiniciar", size=12)
        self._button("menu", pygame.Rect(1168, 18, 52, 38), "Menú", size=12)
        self._button("help", pygame.Rect(1228, 18, 38, 38), "?")

    # ---- side panel --------------------------------------------------
    def _side(self, app):
        w.box(self.screen, theme.SIDE, theme.PANEL, 14, theme.BORDER)
        x = theme.SIDE.x + 16
        self._button("tab_command", pygame.Rect(x, 100, 148, 32), "Mando",
                     active=self.tab == "command", size=13)
        self._button("tab_analysis", pygame.Rect(x + 156, 100, 148, 32), "Análisis",
                     active=self.tab == "analysis", size=13)
        if self.tab == "command":
            self._command(app, x)
        else:
            self._analysis(app.simulation, x)

    def _heading(self, label, x, y):
        w.text(self.screen, label, 12, theme.MUTED, (x, y), True)

    def _command(self, app, x):
        sim = app.simulation
        self._heading("1 · RECLUTAR", x, 146)
        for i, (kind, stats) in enumerate(SOLDIER_STATS.items()):
            rect = pygame.Rect(x, 166 + i * 56, 304, 50)
            self._button(kind, rect, "", active=app.deploy_kind == kind)
            color = theme.SOLDIER[kind]
            pygame.draw.circle(self.screen, color, (x + 26, rect.centery), 15)
            w.text(self.screen, theme.SOLDIER_LETTER[kind], 15, theme.BG,
                   (x + 26, rect.centery), True, "center")
            w.text(self.screen, theme.SOLDIER_NAME[kind], 14, theme.TEXT, (x + 52, rect.y + 6), True)
            w.text(self.screen, f"Daño {stats['damage']} · Alc. {stats['range']} · "
                   f"{stats['frequency']:g}/s", 11, theme.MUTED, (x + 52, rect.y + 28))
            affordable = sim.economy.available >= stats["cost"]
            w.text(self.screen, f"${stats['cost']}", 14, theme.GOLD if affordable else theme.RED,
                   (rect.right - 12, rect.y + 8), True, "topright")
            w.text(self.screen, f"[{i + 1}]", 11, theme.MUTED, (rect.right - 12, rect.y + 28),
                   anchor="topright")

        self._heading("2 · TRANSPORTE", x, 342)
        for i, (mode, label, key) in enumerate(MODES):
            rect = pygame.Rect(x + i * 103, 362, 98, 36)
            self._button(mode, rect, label, active=app.transport_mode == mode, size=13)
            w.text(self.screen, f"[{key}]", 10, theme.MUTED, (rect.centerx, rect.bottom + 3),
                   anchor="midtop")
        heli = sim.helicopter
        info = {
            "walking": "1 soldado por orden. Gratis y no desgasta puentes.",
            "motorcycle": "Hasta 2 soldados. Gratis; desgasta 1 punto cada puente.",
            "helicopter": f"Hasta 4. ${heli.cost} por vuelo. Quedan {heli.uses_left} de {heli.max_uses} usos.",
        }[app.transport_mode]
        for i, line in enumerate(w.wrap(info, 12, 304)[:2]):
            w.text(self.screen, line, 12, theme.MUTED, (x, 420 + i * 17))

        self._heading("3 · SELECCIÓN Y DESTINO", x, 464)
        card = pygame.Rect(x, 484, 304, 92)
        w.box(self.screen, card, theme.CARD, 10, theme.BORDER)
        selected = app.selected_soldier or []
        if selected:
            first = selected[0]
            origin = first.tower.id if first.tower else first.position.id if first.position else "en camino"
            w.text(self.screen, f"{len(selected)} soldado(s) en {origin}", 14, theme.GOLD,
                   (x + 12, card.y + 8), True)
            names = ", ".join(f"{s.id} {theme.SOLDIER_NAME[s.kind]}" for s in selected)
            for i, line in enumerate(w.wrap(names, 12, 280)[:2]):
                w.text(self.screen, line, 12, theme.TEXT, (x + 12, card.y + 32 + i * 16))
            w.text(self.screen, "Clic en destino · Shift+clic agrupa · Esc", 11, theme.MUTED,
                   (x + 12, card.y + 70))
        else:
            hint = (f"Clic en una torre para enviar: {theme.SOLDIER_NAME[app.deploy_kind]}."
                    if app.deploy_kind else
                    "Elige una unidad arriba, o haz clic en la base o una torre para mover soldados.")
            for i, line in enumerate(w.wrap(hint, 13, 280)[:4]):
                w.text(self.screen, line, 13, theme.TEXT, (x + 12, card.y + 12 + i * 20))

        self._heading("AVISO", x, 590)
        for i, line in enumerate(w.wrap(app.message, 13, 304)[:5]):
            w.text(self.screen, line, 13, theme.GOLD, (x, 610 + i * 18))

    def _analysis(self, sim, x):
        y = 146

        def section(title, rows):
            nonlocal y
            self._heading(title, x, y)
            y += 20
            for row in rows:
                for line in w.wrap(row, 12, 304):
                    if y > 686:
                        return
                    w.text(self.screen, line, 12, theme.TEXT, (x, y))
                    y += 17
            y += 12

        total = sum(elevated_walking_time(e) for e in sim.mst_edges)
        section("ÁRBOL DE EXPANSIÓN MÍNIMA (KRUSKAL)", [
            f"{len(sim.mst_edges)} aristas · peso total {total:.1f} s",
            ", ".join(e.id for e in sim.mst_edges)])
        rows = [f"Cobertura total {sim.coverage_ratio:.0%} · K = {sim.params['K']}"]
        dist, _ = dijkstra(sim.elevated, sim.base_id, elevated_walking_time)
        for tower in sim.towers:
            rows.append(f"{tower.id} en {tower.vertex.id} · Rv {tower.vertex.vigilance_radius:g}"
                        f" · a {dist[tower.vertex.id]:.1f} s de la base (hoy)")
        section("TORRES ELEGIDAS", rows)

        dangers, alpha = current_dangers(sim), sim.params["alpha"]
        start = sim.convoy.current_vertex
        costs, previous = dijkstra(sim.maze, start, lambda e: e.length / e.speed + alpha * dangers[e.id],
                                   sim.exit_id)
        # Prefer the route actually being followed (it honours the no-backtrack rule).
        best = path_vertices(start, sim.convoy.route or build_path(previous, sim.exit_id))
        section("CONVOY: RUTA ACTUAL", [
            f"w = t + α·P, con α = {alpha:g}",
            " → ".join(best),
            f"Menor costo desde {start}: {costs[sim.exit_id]:.1f}",
            f"Tiempo mínimo inicial sin defensas: {sim.initial_shortest_time:.1f} s"])

    def _log(self, app):
        w.box(self.screen, theme.LOG, theme.PANEL, 14, theme.BORDER)
        self._heading("BITÁCORA · qué pasó y por qué", theme.LOG.x + 16, theme.LOG.y + 9)
        if not app.events:
            w.text(self.screen, "Planifica en pausa y pulsa «Iniciar combate» (Espacio).", 13,
                   theme.MUTED, (theme.LOG.x + 16, theme.LOG.y + 34))
        for i, (time, message, color) in enumerate(reversed(app.events[-4:])):
            y = theme.LOG.y + 30 + i * 18
            w.text(self.screen, f"{time:6.1f} s", 12, theme.MUTED, (theme.LOG.x + 16, y))
            w.text(self.screen, message, 12, color, (theme.LOG.x + 80, y), max_width=800)

    # ---- full screens ------------------------------------------------
    def _menu(self, app):
        for x in range(0, 1281, 48):
            pygame.draw.line(self.screen, (16, 24, 35), (x, 0), (x, 720))
        for y in range(0, 721, 48):
            pygame.draw.line(self.screen, (16, 24, 35), (0, y), (1280, y))
        w.text(self.screen, "ESTRUCTURAS DE DATOS · SIMULADOR ESTRATÉGICO", 14, theme.ACCENT, (96, 92), True)
        w.text(self.screen, "La derrota del dictador", 50, theme.TEXT, (92, 118), True)
        w.text(self.screen, "General P. Tardo", 50, theme.GOLD, (92, 180), True)
        w.text(self.screen, "Defiende el corredor y detén al convoy antes de que llegue a la salida.",
               17, theme.MUTED, (96, 260))

        self._heading("ELIGE UN ESCENARIO", 96, 312)
        for i, (path, name) in enumerate(app.scenarios[:5]):
            self._button(f"scenario_{i}", pygame.Rect(96, 334 + i * 48, 520, 40), name,
                         active=path == app.scenario_path)
        self._button("load_scenario", pygame.Rect(96, 334 + min(5, len(app.scenarios)) * 48, 520, 36),
                     "Abrir otro archivo JSON…", size=13)

        sim = app.simulation
        card = pygame.Rect(690, 334, 494, 232)
        w.box(self.screen, card, theme.PANEL, 14, theme.BORDER)
        w.text(self.screen, "INFORME DE MISIÓN", 12, theme.MUTED, (716, 356), True)
        w.text(self.screen, app.scenario_name, 18, theme.TEXT, (716, 380), True, max_width=440)
        facts = (("Torres", len(sim.towers)), ("Máquinas", len(sim.convoy.machines)),
                 ("Presupuesto", f"${sim.economy.available:,.0f}"), ("Cobertura", f"{sim.coverage_ratio:.0%}"),
                 ("Nodos elevados", len(sim.elevated.vertices)), ("Nodos laberinto", len(sim.maze.vertices)))
        for i, (label, value) in enumerate(facts):
            px, py = 716 + (i % 3) * 156, 428 + (i // 3) * 66
            w.text(self.screen, value, 22, theme.ACCENT, (px, py), True)
            w.text(self.screen, label, 11, theme.MUTED, (px, py + 30))

        self._button("menu_start", pygame.Rect(690, 582, 250, 52), "JUGAR", primary=True, size=18)
        self._button("help", pygame.Rect(952, 582, 138, 52), "Cómo jugar")
        self._button("menu_quit", pygame.Rect(1102, 582, 82, 52), "Salir")
        w.text(self.screen, app.message, 13, theme.GOLD, (96, 640), max_width=1080)

    def _veil(self, size):
        veil = pygame.Surface((1280, 720), pygame.SRCALPHA)
        veil.fill((4, 8, 14, 195))
        self.screen.blit(veil, (0, 0))
        card = pygame.Rect((0, 0), size)
        card.center = (640, 360)
        w.box(self.screen, card, theme.PANEL, 18, theme.BORDER, 2)
        return card

    def _result(self, sim):
        self.buttons, self.map.toolbar = {}, {}
        title, description, color = RESULTS[sim.result]
        card = self._veil((620, 340))
        w.text(self.screen, title, 40, color, (640, card.y + 55), True, "center")
        w.text(self.screen, description, 16, theme.TEXT, (640, card.y + 100), anchor="center")
        dead = [m for m in sim.convoy.machines if not m.is_alive()]
        facts = (("Tiempo", f"{sim.current_time:.1f} s"), ("Destruidas", f"{len(dead)}/{len(sim.convoy.machines)}"),
                 ("Soldados", len(sim.soldiers)), ("Saldo", f"${sim.economy.available:,.0f}"))
        for i, (label, value) in enumerate(facts):
            x = card.x + 95 + i * 143
            w.text(self.screen, value, 22, theme.GOLD, (x, card.y + 160), True, "center")
            w.text(self.screen, label, 12, theme.MUTED, (x, card.y + 190), anchor="center")
        self._button("result_restart", pygame.Rect(card.x + 60, card.y + 245, 240, 52),
                     "Jugar de nuevo", primary=True)
        self._button("menu", pygame.Rect(card.x + 320, card.y + 245, 240, 52), "Volver al menú")

    def _help(self):
        self.buttons, self.map.toolbar = {}, {}
        card = self._veil((760, 520))
        w.text(self.screen, "Cómo jugar", 28, theme.TEXT, (card.x + 36, card.y + 28), True)
        rows = (
            ("Objetivo", "Destruye el convoy o resiste hasta el límite. Pierdes si una máquina llega a la salida."),
            ("Reclutar", "Elige una unidad (1, 2, 3) y haz clic en una torre."),
            ("Mover", "Clic en la base o torre para seleccionar, elige transporte (Q, W, E) y clic en destino."),
            ("Agrupar", "Shift+clic en el mismo origen suma pasajeros (moto 2, helicóptero 4)."),
            ("Inspeccionar", "Pasa el ratón sobre torres y aristas para ver tiempos, peligro y alcances."),
            ("Capas", "Tab cambia entre Todo, Red elevada y Laberinto. T muestra el árbol MST."),
            ("Tiempo", "Espacio pausa o reanuda. V cambia la velocidad. Se puede ordenar en pausa."),
            ("Mapa", "Letras I/F/A = tipo de soldado. Aro dorado en una torre = cupo reservado."),
        )
        y = card.y + 84
        for title, body in rows:
            w.text(self.screen, title, 14, theme.GOLD, (card.x + 36, y), True)
            lines = w.wrap(body, 14, 550)
            for i, line in enumerate(lines):
                w.text(self.screen, line, 14, theme.TEXT, (card.x + 170, y + i * 20))
            y += 20 * len(lines) + 18
        self._button("help_close", pygame.Rect(card.centerx - 90, card.bottom - 66, 180, 44),
                     "Entendido", primary=True)
