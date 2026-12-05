"""Pygame application and click-based controls for the scenario."""
from pathlib import Path
import traceback

import pygame

from core.loader import load_scenario
from core.simulation import Simulation
from ui import config, theme
from ui.events import EventWatcher
from ui.renderer import Renderer, SPEEDS


class App:
    def __init__(self, scenario_path=None) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((config.SCREEN_WIDTH, config.SCREEN_HEIGHT),
                                              pygame.SCALED | pygame.RESIZABLE)
        pygame.display.set_caption(config.TITLE)
        self.clock = pygame.time.Clock()
        self.running = True
        self.paused = True
        self.menu_active = True
        self.deploy_kind = None
        self.selected_soldier = None
        self.selected_origin_id = None
        self.transport_mode = "walking"
        self.last_selected_by_tower = {}
        self.message = ""

        project_dir = Path(__file__).resolve().parents[1]
        if scenario_path is None:
            scenario_path = project_dir / "data" / "escenario_02.json"
        else:
            scenario_path = Path(scenario_path)
            if not scenario_path.is_absolute():
                scenario_path = project_dir / scenario_path
        self.scenario_path = scenario_path.resolve()
        self.scenario_data = load_scenario(self.scenario_path)
        self.simulation = Simulation(self.scenario_data)
        self.renderer = Renderer(self.screen)
        self.scenarios = [(path.resolve(), self._scenario_title(path))
                          for path in sorted((project_dir / "data").glob("*.json"))]
        self.speed = 1
        self._reset_view_state()

    @staticmethod
    def _scenario_title(path):
        try:
            return load_scenario(path)["metadata"].get("name") or path.stem
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return path.stem

    def _reset_view_state(self):
        """Clear the log and selection; used whenever a match is (re)built."""
        self.scenario_name = self.scenario_data["metadata"].get("name") or self.scenario_path.stem
        self.events = []
        self.watcher = EventWatcher(self.simulation)
        self.selected_soldier = None
        self.selected_origin_id = None
        self.deploy_kind = None
        self.transport_mode = "walking"
        self.paused = True
        self.last_selected_by_tower.clear()

    def _log(self, message, color=theme.TEXT):
        self.events.append((self.simulation.current_time, message, color))
        del self.events[:-50]

    def _poll_events(self):
        for message, color in self.watcher.poll(self.simulation):
            self._log(message, color)

    def run(self) -> None:
        try:
            while self.running:
                dt = min(self.clock.tick(config.FPS) / 1000.0, 0.05)
                self._handle_events()
                if not self.paused and not self.menu_active and not self.renderer.help_open:
                    # Same step size at any speed, so the rules behave identically.
                    for _ in range(self.speed):
                        self.simulation.update(dt)
                        self._poll_events()
                    if self.simulation.is_game_over:
                        self.paused = True
                        self.message = {
                            "win_elimination": "Victoria: convoy eliminado.",
                            "win_resistance": "Victoria: resistencia hasta el límite.",
                            "lose": "Derrota: el convoy llegó a la salida.",
                        }.get(self.simulation.result, "Simulación terminada.")
                self._draw()
        except Exception as error:
            traceback.print_exc()
            self._show_runtime_error(error)
        finally:
            pygame.quit()

    def _show_runtime_error(self, error) -> None:
        """Keep the window open and show the failure instead of vanishing."""
        self.screen.fill((18, 24, 34))
        title = pygame.font.SysFont("segoeui", 24, bold=True)
        body = pygame.font.SysFont("segoeui", 17)
        self.screen.blit(title.render("La simulación encontró un error", True, (255, 190, 120)), (48, 48))
        details = f"{type(error).__name__}: {error}"
        self.screen.blit(body.render(details[:100], True, (232, 236, 235)), (48, 98))
        self.screen.blit(body.render("El error también se imprimió en la consola.", True, (166, 184, 190)), (48, 137))
        self.screen.blit(body.render("Cierra esta ventana con Escape o con el botón X.", True, (166, 184, 190)), (48, 169))
        pygame.display.flip()
        waiting = True
        while waiting:
            event = pygame.event.wait()
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                waiting = False

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_click(event.pos, pygame.key.get_mods())
            elif event.type == pygame.KEYDOWN:
                self._handle_key(event.key)

    def _handle_key(self, key):
        if self.renderer.help_open:
            if key in (pygame.K_ESCAPE, pygame.K_RETURN):
                self.renderer.help_open = False
            return
        if self.menu_active:
            if key == pygame.K_RETURN:
                self._handle_action("menu_start")
            return
        if key == pygame.K_ESCAPE:
            self.deploy_kind = None
            self.selected_soldier = None
            self.selected_origin_id = None
            self.message = "Selección cancelada."
            return
        if key == pygame.K_TAB:
            views = ("all", "elevated", "maze")
            view = self.renderer.map.view
            self.renderer.map.view = views[(views.index(view) + 1) % len(views)]
            return
        action = {pygame.K_SPACE: "start", pygame.K_v: "speed", pygame.K_t: "view_mst",
                  pygame.K_h: "help", pygame.K_1: "infantry", pygame.K_2: "sniper",
                  pygame.K_3: "artillery", pygame.K_q: "walking", pygame.K_w: "motorcycle",
                  pygame.K_e: "helicopter"}.get(key)
        if action and not self.simulation.is_game_over:
            self._handle_action(action)

    def _handle_click(self, point, modifiers=0) -> None:
        button = self.renderer.hit_button(point)
        if button:
            self._handle_action(button)
            return
        if self.menu_active or self.renderer.help_open or self.simulation.is_game_over:
            return
        vertex_id = self.renderer.hit_map(point)
        if vertex_id is None:
            return
        if vertex_id == self.simulation.base_id:
            vertex_id = "base"
        if (self.selected_soldier and modifiers & pygame.KMOD_SHIFT
                and vertex_id == self.selected_origin_id):
            self._add_selected_soldier(vertex_id)
            return
        before = len(self.simulation.transit_order) + len(self.simulation.helicopter_flights)
        if vertex_id == "base":
            self._click_base()
        else:
            self._click_tower(vertex_id)
        if len(self.simulation.transit_order) + len(self.simulation.helicopter_flights) > before:
            self._log(self.message, theme.ACCENT)
        self._poll_events()

    def _handle_action(self, button) -> None:
        if button == "help":
            self.renderer.help_open = True
            return
        if button == "help_close":
            self.renderer.help_open = False
            return
        if button.startswith("scenario_"):
            self._load(self.scenarios[int(button.split("_")[1])][0])
            return
        if button == "load_scenario":
            self._choose_scenario()
            return
        if button == "menu_quit":
            self.running = False
            return
        if button == "menu_start":
            if self.simulation.is_game_over and not self._load(self.scenario_path):
                return
            self.menu_active = False
            self.paused = True
            self.message = "Planifica tu defensa y pulsa «Iniciar combate»."
            return
        if button in ("restart", "result_restart"):
            if self._load(self.scenario_path):
                self.message = "Nueva partida. Planifica y pulsa «Iniciar combate»."
            return
        if button == "menu":
            self.menu_active = True
            self.paused = True
            self.message = ""
            return
        if button.startswith("tab_"):
            self.renderer.tab = button[4:]
            return
        if button == "view_mst":
            self.renderer.map.show_mst = not self.renderer.map.show_mst
            return
        if button.startswith("view_"):
            self.renderer.map.view = button[5:]
            return
        if button == "speed":
            self.speed = SPEEDS[(SPEEDS.index(self.speed) + 1) % len(SPEEDS)]
            return
        if self.simulation.is_game_over:
            return
        if button == "start":
            self.paused = not self.paused
            return
        if button in ("walking", "motorcycle", "helicopter"):
            self.transport_mode = button
            self.message = {
                "walking": "A pie: un soldado por orden.",
                "motorcycle": "Moto: dos plazas. Shift+clic en el origen agrega el segundo soldado.",
                "helicopter": (
                    f"Helicóptero: cuatro plazas; Shift+clic agrega pasajeros. "
                    f"${self.simulation.helicopter.cost}/vuelo, quedan {self.simulation.helicopter.uses_left} usos."
                ),
            }[button]
            return
        if button in ("infantry", "sniper", "artillery"):
            self.deploy_kind = button
            self.selected_soldier = None
            self.selected_origin_id = None
            names = {"infantry": "Infantería", "sniper": "Francotirador", "artillery": "Artillería"}
            self.message = f"{names[button]}: clic en una torre para desplegar."

    def _choose_scenario(self):
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            filename = filedialog.askopenfilename(
                title="Selecciona un escenario",
                filetypes=(("Escenarios JSON", "*.json"), ("Todos los archivos", "*.*")),
            )
            root.destroy()
            if filename:
                self._load(Path(filename))
        except (ImportError, RuntimeError, OSError) as error:
            self.message = f"No se pudo abrir el selector de archivos: {error}"

    def _load(self, path):
        """(Re)load source data so graph mutations from a match do not persist."""
        try:
            scenario = load_scenario(path)
            simulation = Simulation(scenario)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            self.message = f"No se pudo cargar el JSON: {error}"
            return False
        self.scenario_path = Path(path).resolve()
        self.scenario_data = scenario
        self.simulation = simulation
        self._reset_view_state()
        self.message = "Escenario cargado."
        return True

    def _add_selected_soldier(self, vertex_id):
        selected = self.selected_soldier if isinstance(self.selected_soldier, list) else [self.selected_soldier]
        # Allow the second passenger to be selected before changing from the
        # default walking mode to motorcycle.
        limit = {"walking": 2, "motorcycle": 2, "helicopter": 4}[self.transport_mode]
        if len(selected) >= limit:
            self.message = f"Este transporte admite como máximo {limit} soldados."
            return
        vertex = self.simulation.elevated.vertices[self.simulation.base_id if vertex_id == "base" else vertex_id]
        available = [soldier for soldier in self.simulation.soldiers
                     if soldier.position is vertex and not soldier.in_transit and soldier not in selected]
        if not available:
            self.message = "No hay otro soldado disponible en esa posición."
            return
        selected.append(sorted(available, key=lambda soldier: soldier.id)[0])
        self.selected_soldier = selected
        self.message = f"Grupo seleccionado: {len(selected)} soldado(s)."
        if self.transport_mode == "walking" and len(selected) == 2:
            self.message += " Elige MOTO o HELI para enviarlos juntos."
        else:
            self.message += " Elige transporte y destino."

    def _send_selected(self, destination_vertex):
        soldiers = self.selected_soldier if isinstance(self.selected_soldier, list) else [self.selected_soldier]
        limits = {"walking": 1, "motorcycle": 2, "helicopter": 4}
        if len(soldiers) > limits[self.transport_mode]:
            self.message = f"{self.transport_mode.upper()} admite {limits[self.transport_mode]} soldado(s) por orden."
            return
        if self.transport_mode == "helicopter":
            accepted = self.simulation.request_helicopter_transport(soldiers, destination_vertex)
        else:
            mode = "walking" if self.transport_mode == "walking" else "motorcycle"
            if mode == "motorcycle" and not self.simulation.available_motorcycle_at(soldiers[0].position):
                self.message = "No hay una moto disponible en el origen seleccionado."
                return
            destination = next(
                (tower for tower in self.simulation.towers if tower.vertex is destination_vertex),
                destination_vertex,
            )
            accepted = self.simulation.request_transport(soldiers, destination, mode)
        if accepted:
            mode_name = {"walking": "a pie", "motorcycle": "en moto", "helicopter": "en helicóptero"}[self.transport_mode]
            target = next((tower.id for tower in self.simulation.towers
                           if tower.vertex is destination_vertex), destination_vertex.id)
            self.message = f"{len(soldiers)} soldado(s) en camino {mode_name} hacia {target}."
            self.selected_soldier = None
            self.selected_origin_id = None
        else:
            error = getattr(self.simulation, "last_transport_error", None) or ""
            if "No path from" in error:
                self.message = "Sin ruta terrestre: un puente roto bloquea el paso. Espera su reconstrucción o usa HELI."
            elif "capacity" in error.lower() or "capacidad" in error.lower():
                self.message = "La torre no tiene capacidad libre para todo el grupo."
            else:
                self.message = error or "Orden rechazada: verifica origen, ruta y recursos."

    def _click_base(self) -> None:
        if self.deploy_kind:
            if self.simulation.buy_soldier(self.deploy_kind):
                soldier = self.simulation.soldiers[-1]
                self.selected_soldier = [soldier]
                self.selected_origin_id = "base"
                self.message = f"{soldier.id} listo en la base. Elige un destino."
                self.deploy_kind = None
            else:
                self.message = "No se pudo comprar: revisa el presupuesto."
            return

        if self.selected_soldier:
            base = self.simulation.elevated.vertices[self.simulation.base_id]
            selected = self.selected_soldier if isinstance(self.selected_soldier, list) else [self.selected_soldier]
            if all(soldier.position is not None and soldier.position.id == base.id for soldier in selected):
                self.selected_soldier = None
                self.selected_origin_id = None
                self.message = "Selección cancelada."
            else:
                self._send_selected(base)
            return
        available = [s for s in self.simulation.soldiers if s.tower is None and not s.in_transit
                     and s.position is not None and s.position.id == self.simulation.base_id]
        if available:
            previous = self.last_selected_by_tower.get("base")
            soldier = next((s for s in available if s.id > previous), available[0]) if previous else available[0]
            self.last_selected_by_tower["base"] = soldier.id
            self.selected_soldier = [soldier]
            self.selected_origin_id = "base"
            self.message = f"{soldier.id} seleccionada. Clic en una torre de destino."
        else:
            self.message = "La base está vacía. Elige un tipo de unidad primero."

    def _click_tower(self, vertex_id: str) -> None:
        tower = next((t for t in self.simulation.towers if t.vertex.id == vertex_id), None)
        if self.deploy_kind:
            if tower is None:
                self.message = "Elige una de las torres elevadas para desplegar."
                return
            kind = self.deploy_kind
            self.deploy_kind = None
            if not self.simulation.buy_soldier(kind):
                self.message = "No se pudo comprar: revisa el presupuesto."
                return
            soldier = self.simulation.soldiers[-1]
            self.selected_soldier = [soldier]
            self.selected_origin_id = "base"
            if self.transport_mode in ("motorcycle", "helicopter"):
                self.message = (f"{soldier.id} listo en la base. Shift+clic BASE agrega pasajeros; "
                                f"clic en {tower.id} envía el grupo.")
                return
            self._send_selected(tower.vertex)
            return

        if self.selected_soldier:
            vertex = self.simulation.elevated.vertices[vertex_id]
            selected = self.selected_soldier if isinstance(self.selected_soldier, list) else [self.selected_soldier]
            if all(soldier.position is vertex for soldier in selected):
                self.selected_soldier = None
                self.selected_origin_id = None
                self.message = "Selección cancelada."
                return
            self._send_selected(vertex)
            return

        if tower and tower.soldiers:
            available = tower.soldiers
        else:
            vertex = self.simulation.elevated.vertices[vertex_id]
            available = [soldier for soldier in self.simulation.soldiers
                         if soldier.tower is None and not soldier.in_transit and soldier.position is vertex]
        if available:
            selection_key = tower.id if tower else vertex_id
            previous = self.last_selected_by_tower.get(selection_key)
            soldier = next((s for s in available if s.id > previous), available[0]) if previous else available[0]
            self.last_selected_by_tower[selection_key] = soldier.id
            self.selected_soldier = [soldier]
            self.selected_origin_id = vertex_id
            self.message = f"{soldier.id} seleccionada. Clic en destino."
        elif tower:
            self.message = f"{tower.id} no tiene soldados todavía."
        else:
            self.message = "Nodo de paso: selecciona una torre o la base."

    def _draw(self) -> None:
        self.renderer.draw(self)
        pygame.display.flip()
