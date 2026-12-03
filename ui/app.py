# ui/app.py
"""Main application object: owns the pygame loop and screen stack."""
import pygame

from ui import colors, config
from ui.renderer import Renderer
from core.loader import load_scenario 
from core.simulation import Simulation # Importamos la simulación
from entities.towers import Tower # Para probar


class App:
    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode(
            (config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
        )
        pygame.display.set_caption(config.TITLE)
        self.clock = pygame.time.Clock()
        self.running = True
        
        # Cargar escenario y crear simulación
        try:
            self.scenario_data = load_scenario("data/escenario_01.json")
            self.simulation = Simulation(self.scenario_data)
            
            # --- PRUEBA TEMPORAL DE TORRES ---
            # Creamos una torre en el candidato solo para ver que se dibuja
            candidate_vertex = None
            for v in self.simulation.elevated.vertices.values():
                if v.type == "Candidate":
                    candidate_vertex = v
                    break
            if candidate_vertex:
                test_tower = Tower("T1", candidate_vertex, height=0.0)
                self.simulation.towers.append(test_tower)
            # ---------------------------------

        except Exception as e:
            print(f"Error cargando escenario: {e}")
            self.scenario_data = None
            self.simulation = None

        self.renderer = Renderer(self.screen)

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(config.FPS) / 1000.0
            self._handle_events()
            self._update(dt)
            self._draw()

        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

    def _update(self, dt: float) -> None:
        if self.simulation:
            self.simulation.update(dt)

    def _draw(self) -> None:
        self.screen.fill(colors.BACKGROUND)
        
        if self.scenario_data:
            # Dibujar el laberinto
            self.renderer.draw_graph(
                self.scenario_data["maze"], 
                edge_color=colors.MAZE_EDGE, 
                node_color=colors.MAZE_NODE
            )
            # Dibujar el grafo elevado
            self.renderer.draw_graph(
                self.scenario_data["elevated"], 
                edge_color=colors.EDGE_PATH, 
                node_color=colors.POSITION_TRANSIT
            )
            
        if self.simulation:
            # Dibujar torres
            self.renderer.draw_towers(self.simulation.towers)
            
            # Dibujar convoy
            # (Para que se mueva, tu compañero debe hacer que simulation.update mueva el convoy)
            if not self.simulation.convoy.is_defeated():
                self.renderer.draw_convoy(self.simulation.convoy)
            
        pygame.display.flip()