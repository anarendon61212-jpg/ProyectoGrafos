"""Pygame application and click-based controls for the scenario."""
from pathlib import Path
import traceback

import pygame

from core.loader import load_scenario
from core.simulation import Simulation
from ui import colors, config
from ui.renderer import Renderer


class App:
    def __init__(self, scenario_path=None) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((config.SCREEN_WIDTH, config.SCREEN_HEIGHT))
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
        self.message = "Elige una unidad o selecciona un tipo para desplegar."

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
        self.renderer = Renderer(self.screen, self.scenario_path.stem.replace("_", " ").upper())

    def run(self) -> None:
        try:
            while self.running:
                dt = min(self.clock.tick(config.FPS) / 1000.0, 0.05)
                self._handle_events()
                if not self.paused and not self.menu_active:
                    self.simulation.update(dt)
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
                if event.key == pygame.K_SPACE:
                    self.paused = not self.paused
                elif event.key == pygame.K_ESCAPE:
                    self.deploy_kind = None
                    self.selected_soldier = None
                    self.selected_origin_id = None
                    self.message = "Selección cancelada."

    def _handle_click(self, point, modifiers=0) -> None:
        button = self.renderer.hit_button(point)
        if button == "menu_start":
            if self.simulation.is_game_over:
                try:
                    self._reset_simulation()
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                    self.message = f"No se pudo reiniciar: {error}"
                    return
            self.menu_active = False
            self.paused = False
            self.message = "Defensa activa. Elige un tipo de unidad para desplegar."
            return
        if button == "menu_load":
            self._choose_scenario()
            return
        if button == "menu_quit":
            self.running = False
            return
        if button == "result_restart":
            try:
                self._reset_simulation()
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                self.message = f"No se pudo reiniciar: {error}"
                return
            self.paused = False
            self.message = "Nueva partida iniciada."
            return
        if button == "result_menu":
            self.menu_active = True
            self.paused = True
            self.deploy_kind = None
            self.selected_soldier = None
            self.selected_origin_id = None
            self.message = "Elige una opción para continuar."
            return
        if self.menu_active or self.simulation.is_game_over:
            return
        if button == "start":
            self.paused = not self.paused
            return
        if button == "load_scenario":
            self._choose_scenario()
            return
        if button in ("walking", "motorcycle", "helicopter"):
            self.transport_mode = button
            self.renderer.selected_mode = button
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
            return

        vertex_id = self.renderer.hit_map(point)
        if vertex_id is None:
            return
        if (self.selected_soldier and modifiers & pygame.KMOD_SHIFT
                and vertex_id == self.selected_origin_id):
            self._add_selected_soldier(vertex_id)
            return
        if vertex_id == "base":
            self._click_base()
            return
        self._click_tower(vertex_id)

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
            if not filename:
                return
            scenario = load_scenario(filename)
            self.scenario_path = Path(filename).resolve()
            self.scenario_data = scenario
            self.simulation = Simulation(scenario)
            self.renderer.scenario_label = Path(filename).stem.replace("_", " ").upper()
            self.selected_soldier = None
            self.selected_origin_id = None
            self.last_selected_by_tower.clear()
            self.deploy_kind = None
            self.transport_mode = "walking"
            self.paused = True
            self.message = "Escenario cargado. Pulsa reanudar para comenzar."
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            self.message = f"No se pudo cargar el JSON: {error}"

    def _reset_simulation(self):
        """Reload source data so graph mutations from the last match do not persist."""
        self.scenario_data = load_scenario(self.scenario_path)
        self.simulation = Simulation(self.scenario_data)
        self.deploy_kind = None
        self.selected_soldier = None
        self.selected_origin_id = None
        self.last_selected_by_tower.clear()
        self.transport_mode = "walking"
        self.renderer.selected_mode = "walking"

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
        self.renderer.draw(
            self.simulation,
            self.paused,
            self.deploy_kind,
            self.selected_soldier,
            self.message,
            self.transport_mode,
            self.menu_active,
        )
        pygame.display.flip()
