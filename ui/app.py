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
        self.paused = False
        self.deploy_kind = None
        self.selected_soldier = None
        self.last_selected_by_tower = {}
        self.message = "Elige una unidad o selecciona un tipo para desplegar."

        project_dir = Path(__file__).resolve().parents[1]
        if scenario_path is None:
            scenario_path = project_dir / "data" / "escenario_02.json"
        else:
            scenario_path = Path(scenario_path)
            if not scenario_path.is_absolute():
                scenario_path = project_dir / scenario_path
        self.scenario_data = load_scenario(scenario_path)
        self.simulation = Simulation(self.scenario_data)
        self.renderer = Renderer(self.screen, scenario_path.stem.replace("_", " ").upper())

    def run(self) -> None:
        try:
            while self.running:
                dt = min(self.clock.tick(config.FPS) / 1000.0, 0.05)
                self._handle_events()
                if not self.paused:
                    self.simulation.update(dt)
                    if self.simulation.is_game_over:
                        self.paused = True
                        self.message = "Defensa exitosa." if self.simulation.result == "win" else "El convoy escapó."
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
                self._handle_click(event.pos)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    self.paused = not self.paused
                elif event.key == pygame.K_ESCAPE:
                    self.deploy_kind = None
                    self.selected_soldier = None
                    self.message = "Selección cancelada."

    def _handle_click(self, point) -> None:
        button = self.renderer.hit_button(point)
        if button == "start":
            self.paused = not self.paused
            return
        if button in ("infantry", "sniper", "artillery"):
            self.deploy_kind = button
            self.selected_soldier = None
            names = {"infantry": "Infantería", "sniper": "Francotirador", "artillery": "Artillería"}
            self.message = f"{names[button]}: clic en una torre para desplegar."
            return

        vertex_id = self.renderer.hit_map(point)
        if vertex_id is None:
            return
        if vertex_id == "base":
            self._click_base()
            return
        self._click_tower(vertex_id)

    def _click_base(self) -> None:
        if self.deploy_kind:
            if self.simulation.buy_soldier(self.deploy_kind):
                self.selected_soldier = self.simulation.soldiers[-1]
                self.message = f"{self.selected_soldier.id} listo en la base. Elige una torre."
                self.deploy_kind = None
            else:
                self.message = "No se pudo comprar: revisa el presupuesto."
            return

        if self.selected_soldier:
            soldier = self.selected_soldier
            base = self.simulation.elevated.vertices[self.simulation.base_id]
            if soldier.position is not None and soldier.position.id == base.id:
                self.selected_soldier = None
                self.message = "Selección cancelada."
            elif self.simulation.request_transport([soldier], base, "walking"):
                self.selected_soldier = None
                self.message = f"Orden enviada: {soldier.id} regresa a la base."
            else:
                self.message = "No se pudo ordenar el regreso a la base."
            return
        available = [s for s in self.simulation.soldiers if s.tower is None and not s.in_transit
                     and s.position is not None and s.position.id == self.simulation.base_id]
        if available:
            previous = self.last_selected_by_tower.get("base")
            soldier = next((s for s in available if s.id > previous), available[0]) if previous else available[0]
            self.last_selected_by_tower["base"] = soldier.id
            self.selected_soldier = soldier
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
            if self.simulation.request_transport([soldier], tower, "walking"):
                self.message = f"{soldier.id} va hacia {tower.id}."
            else:
                self.selected_soldier = soldier
                self.message = f"{soldier.id} quedó en la base; no hay ruta o espacio."
            return

        if self.selected_soldier:
            if tower is None:
                self.message = "Ese nodo no es una torre de destino."
                return
            if self.selected_soldier.tower is tower:
                self.selected_soldier = None
                self.message = "Selección cancelada."
                return
            soldier = self.selected_soldier
            if self.simulation.request_transport([soldier], tower, "walking"):
                self.selected_soldier = None
                self.message = f"Orden enviada: {soldier.id} hacia {tower.id}."
            else:
                self.message = "Orden rechazada: revisa la ruta y los espacios libres."
            return

        if tower and tower.soldiers:
            previous = self.last_selected_by_tower.get(tower.id)
            soldier = next((s for s in tower.soldiers if s.id > previous), tower.soldiers[0]) if previous else tower.soldiers[0]
            self.last_selected_by_tower[tower.id] = soldier.id
            self.selected_soldier = soldier
            self.message = f"{self.selected_soldier.id} seleccionada. Clic en otra torre."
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
        )
        pygame.display.flip()
