# ui/app.py
"""Main application object: owns the pygame loop and screen stack."""
import pygame

from ui import colors, config
from ui.renderer import Renderer
from core.loader import load_scenario # Importamos el loader


class App:
    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode(
            (config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
        )
        pygame.display.set_caption(config.TITLE)
        self.clock = pygame.time.Clock()
        self.running = True

        try:
            self.scenario = load_scenario("data/escenario_01.json")
        except Exception as e:
            print(f"Error cargando escenario: {e}")
            self.scenario = None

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
        pass

    def _draw(self) -> None:
        self.screen.fill(colors.BACKGROUND)
        
        if self.scenario:
            self.renderer.draw_graph(
                self.scenario["maze"], 
                edge_color=colors.MAZE_EDGE, 
                node_color=colors.MAZE_NODE
            )
            self.renderer.draw_graph(
                self.scenario["elevated"], 
                edge_color=colors.EDGE_PATH, 
                node_color=colors.POSITION_TRANSIT
            )
            
        pygame.display.flip()