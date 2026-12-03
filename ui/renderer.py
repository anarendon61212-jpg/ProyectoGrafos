"""Drawing functions for the game graphs."""
import pygame
from ui import colors, config


class Renderer:
    def __init__(self, screen):
        self.screen = screen

    def _map_coords(self, x, y):
        screen_x = config.MARGIN_X + x * 0.8
        screen_y = config.MARGIN_Y + y * 0.8
        return int(screen_x), int(screen_y)

    def draw_graph(self, graph, edge_color, node_color):
        for edge in graph.get_all_edges():
            if not edge.enabled:
                continue
                
            start_pos = self._map_coords(edge.u.x, edge.u.y)
            end_pos = self._map_coords(edge.v.x, edge.v.y)

            current_color = edge_color
            if getattr(edge, 'is_bridge', False):
                current_color = colors.EDGE_BRIDGE
                
            pygame.draw.line(self.screen, current_color, start_pos, end_pos, 2)

        for vertex in graph.vertices.values():
            pos = self._map_coords(vertex.x, vertex.y)

            current_color = node_color
            if getattr(vertex, 'is_base', False):
                current_color = colors.POSITION_BASE
            elif getattr(vertex, 'type', '') == "Candidate":
                current_color = colors.POSITION_CANDIDATE
            elif getattr(vertex, 'type', '') == "Heliport":
                current_color = colors.POSITION_HELIPORT
            elif getattr(vertex, 'is_entry', False) or getattr(vertex, 'is_exit', False):
                current_color = colors.MAZE_NODE
                
            pygame.draw.circle(self.screen, current_color, pos, 6)