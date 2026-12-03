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
            
    def draw_towers(self, towers):
        """Draw the chosen towers as solid cyan circles over their candidates."""
        for tower in towers:
            pos = self._map_coords(tower.vertex.x, tower.vertex.y)
            pygame.draw.circle(self.screen, colors.TOWER, pos, 10)
            pygame.draw.circle(self.screen, colors.PANEL_BORDER, pos, 10, 2) # Borde

    def draw_convoy(self, convoy):
        """Draw the convoy as a single red circle at its current position."""
        if convoy.current_vertex is None:
            return
            
        # If the convoy is moving, interpolate position
        if convoy.route:
            edge = convoy.route[0]
            if edge.u.id == convoy.current_vertex:
                x1, y1 = edge.u.x, edge.u.y
                x2, y2 = edge.v.x, edge.v.y
            else:
                x1, y1 = edge.v.x, edge.v.y
                x2, y2 = edge.u.x, edge.u.y
                
            cx = x1 + (x2 - x1) * convoy.transit_progress
            cy = y1 + (y2 - y1) * convoy.transit_progress
        else:
            # Stopped at a vertex
            v = convoy.current_vertex # this is an id
            # We need the actual vertex object, we'll assume the caller has it
            # For safety, we just won't draw if we don't have coordinates.
            # But we'll fix this in the App.
            return

        pos = self._map_coords(cx, cy)
        pygame.draw.circle(self.screen, colors.CONVOY, pos, 8)            