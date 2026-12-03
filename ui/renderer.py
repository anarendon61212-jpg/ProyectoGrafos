"""Temporary, replaceable shape renderer for the tactical scene."""
import pygame

from entities.soldiers import SOLDIER_STATS
from ui import colors


class Renderer:
    PANEL = pygame.Rect(910, 24, 344, 672)
    SCENE = pygame.Rect(24, 24, 862, 672)
    KINDS = ("infantry", "sniper", "artillery")

    def __init__(self, screen, scenario_label="ESCENARIO 02"):
        self.screen = screen
        self.scenario_label = scenario_label
        self.font = pygame.font.SysFont("segoeui", 16)
        self.small = pygame.font.SysFont("segoeui", 13)
        self.title = pygame.font.SysFont("segoeui", 24, bold=True)
        self.bold = pygame.font.SysFont("segoeui", 16, bold=True)
        self.kind_buttons = {}
        self.start_button = pygame.Rect(938, 624, 296, 44)
        self.elevated_hits = {}
        self.base_hit = None

    def draw(self, simulation, paused, deploy_kind=None, selected_soldier=None, message=""):
        self.screen.fill((12, 19, 28))
        self._rounded(self.SCENE, (18, 30, 43), 18)
        self._draw_ground(simulation)
        self._draw_maze(simulation)
        self._draw_convoy(simulation)
        self._draw_elevated(simulation, selected_soldier)
        self._draw_base_soldiers(simulation, selected_soldier)
        self._draw_panel(simulation, paused, deploy_kind, selected_soldier, message)

    def hit_button(self, point):
        if self.start_button.collidepoint(point):
            return "start"
        for kind, rect in self.kind_buttons.items():
            if rect.collidepoint(point):
                return kind
        return None

    def hit_map(self, point):
        if self.base_hit and self.base_hit.collidepoint(point):
            return "base"
        for vertex_id, rect in reversed(list(self.elevated_hits.items())):
            if rect.collidepoint(point):
                return vertex_id
        return None

    def _project_ground(self, x, y, simulation):
        maze = list(simulation.maze.vertices.values())
        x0, x1 = min(v.x for v in maze), max(v.x for v in maze)
        y0, y1 = min(v.y for v in maze), max(v.y for v in maze)
        # Shallow isometric projection gives the road plane depth while keeping
        # the scenario coordinates readable and easy to replace with sprites.
        return (round(120 + (x - x0) * 1.45 + (y - y0) * 0.62),
                round(310 + (x - x0) * 0.24 + (y - y0) * 0.95))

    def _project_elevated_ground(self, x, y, simulation):
        elevated = list(simulation.elevated.vertices.values())
        maze = list(simulation.maze.vertices.values())
        ex0, ex1 = min(v.x for v in elevated), max(v.x for v in elevated)
        ey0, ey1 = min(v.y for v in elevated), max(v.y for v in elevated)
        mx0, mx1 = min(v.x for v in maze), max(v.x for v in maze)
        my0, my1 = min(v.y for v in maze), max(v.y for v in maze)
        gx = mx0 + (x - ex0) / max(1, ex1 - ex0) * (mx1 - mx0)
        gy = my0 + (y - ey0) / max(1, ey1 - ey0) * (my1 - my0)
        return self._project_ground(gx, gy, simulation)

    def _draw_ground(self, simulation):
        vertices = list(simulation.maze.vertices.values())
        x0, x1 = min(v.x for v in vertices), max(v.x for v in vertices)
        y0, y1 = min(v.y for v in vertices), max(v.y for v in vertices)
        points = [self._project_ground(x, y, simulation)
                  for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        pygame.draw.polygon(self.screen, (22, 41, 49), points)
        pygame.draw.polygon(self.screen, (51, 83, 84), points, 2)
        for i in range(1, 10):
            t = i / 10
            a = self._lerp(points[0], points[1], t)
            b = self._lerp(points[3], points[2], t)
            pygame.draw.line(self.screen, (28, 50, 56), a, b, 1)

    def _draw_maze(self, simulation):
        positions = {key: self._project_ground(v.x, v.y, simulation)
                     for key, v in simulation.maze.vertices.items()}
        for edge in simulation.maze.get_all_edges():
            a, b = positions[edge.u.id], positions[edge.v.id]
            pygame.draw.line(self.screen, (8, 14, 21), (a[0], a[1] + 5), (b[0], b[1] + 5), 15)
            pygame.draw.line(self.screen, (89, 111, 117), a, b, 10)
            pygame.draw.line(self.screen, (156, 172, 169), a, b, 1)
            if simulation.convoy.route and edge in simulation.convoy.route:
                pygame.draw.line(self.screen, (240, 177, 77), a, b, 3)
        for vertex in simulation.maze.vertices.values():
            p = positions[vertex.id]
            color = (111, 224, 174) if vertex.is_entry else (255, 112, 105) if vertex.is_exit else (190, 202, 196)
            pygame.draw.ellipse(self.screen, (6, 14, 20), (p[0] - 9, p[1] + 3, 18, 9))
            pygame.draw.circle(self.screen, color, p, 5)
            self._text(vertex.id, self.small, (177, 190, 195), (p[0] + 9, p[1] + 5))

    def _draw_elevated(self, simulation, selected_soldier):
        towers = {tower.vertex.id: tower for tower in simulation.towers}
        ground = {key: self._project_elevated_ground(v.x, v.y, simulation)
                  for key, v in simulation.elevated.vertices.items()}
        heights = {key: (112 if key in towers else 54 if key == simulation.base_id else 68)
                   for key in simulation.elevated.vertices}
        self.elevated_hits = {}
        self.base_hit = None

        # Bridges and elevated walks sit above the road plane, joining raised decks.
        for edge in simulation.elevated.get_all_edges():
            a0, b0 = ground[edge.u.id], ground[edge.v.id]
            a, b = (a0[0], a0[1] - heights[edge.u.id]), (b0[0], b0[1] - heights[edge.v.id])
            color = (185, 127, 65) if edge.is_bridge and edge.enabled else (105, 111, 111) if edge.is_bridge else (80, 146, 164)
            pygame.draw.line(self.screen, (7, 14, 22), (a[0], a[1] + 5), (b[0], b[1] + 5), 10 if edge.is_bridge else 7)
            pygame.draw.line(self.screen, color, a, b, 7 if edge.is_bridge else 4)
            if edge.is_bridge:
                pygame.draw.line(self.screen, (235, 185, 107), (a[0], a[1] - 5), (b[0], b[1] - 5), 2)

        # Back-to-front draw order lets nearby towers cover the nodes behind them.
        vertices = sorted(simulation.elevated.vertices.values(), key=lambda v: ground[v.id][1])
        for vertex in vertices:
            anchor = ground[vertex.id]
            z = heights[vertex.id]
            top = (anchor[0], anchor[1] - z)
            pygame.draw.line(self.screen, (29, 65, 75), (anchor[0], anchor[1]), top, 5)
            if vertex.id in towers:
                tower = towers[vertex.id]
                rect = pygame.Rect(top[0] - 18, top[1] - 15, 36, 30)
                pygame.draw.ellipse(self.screen, (7, 13, 20), (anchor[0] - 23, anchor[1] - 5, 46, 13))
                pygame.draw.polygon(self.screen, (35, 84, 103), [rect.bottomleft, rect.bottomright,
                    (rect.right - 6, anchor[1]), (rect.left + 6, anchor[1])])
                pygame.draw.rect(self.screen, (66, 153, 170), rect, border_radius=4)
                pygame.draw.rect(self.screen, (143, 221, 220), rect, 2, border_radius=4)
                pygame.draw.line(self.screen, (178, 235, 223), (rect.left - 3, rect.bottom - 2),
                                 (rect.right + 3, rect.bottom - 2), 3)
                for i, soldier in enumerate(tower.soldiers):
                    color = self._soldier_color(soldier.kind)
                    self._unit((rect.left + 8 + i * 9, rect.top - 8), color, 4)
                if selected_soldier and selected_soldier.tower is tower:
                    pygame.draw.rect(self.screen, (255, 222, 126), rect.inflate(10, 10), 2, border_radius=7)
                label = f"{tower.id}  {len(tower.soldiers)}/{tower.MAX_SOLDIERS}"
            else:
                self._diamond(top, (63, 121, 135), (132, 193, 197))
                label = "BASE" if vertex.id == simulation.base_id else vertex.id
                if vertex.id == simulation.base_id:
                    pygame.draw.circle(self.screen, (250, 201, 91), top, 5)
            self.elevated_hits[vertex.id] = pygame.Rect(top[0] - 24, top[1] - 24, 48, 48)
            if vertex.id == simulation.base_id:
                self.base_hit = pygame.Rect(top[0] - 30, top[1] - 38, 60, 68)
            self._text(label, self.small, (211, 226, 229), (top[0] - 22, top[1] - 29))

        for order in simulation.transit_order:
            if not order.route:
                continue
            current = order.destination_vertex.id
            for edge in reversed(order.route):
                current = edge.v.id if edge.u.id == current else edge.u.id
            edge = order.route[0]
            start_id = current
            end_id = edge.v.id if edge.u.id == start_id else edge.u.id
            a0, b0 = ground[start_id], ground[end_id]
            a = (a0[0], a0[1] - heights[start_id])
            b = (b0[0], b0[1] - heights[end_id])
            p = self._lerp(a, b, order.progress)
            for i, _soldier in enumerate(order.soldiers):
                self._unit((p[0] + i * 10, p[1] - i * 3), self._soldier_color(order.soldiers[i].kind), 5)

    def _draw_convoy(self, simulation):
        x, y = self._convoy_position(simulation)
        p = self._project_ground(x, y, simulation)
        pygame.draw.ellipse(self.screen, (5, 12, 18), (p[0] - 24, p[1] + 3, 48, 13))
        for dx, color in ((-12, (239, 166, 75)), (0, (240, 105, 99)), (12, (106, 218, 172))):
            self._unit((p[0] + dx, p[1] - 8), color, 6)
        self._text("CONVOY", self.small, (255, 151, 129), (p[0] - 25, p[1] - 25))

    def _draw_base_soldiers(self, simulation, selected_soldier):
        available = [s for s in simulation.soldiers if s.tower is None and not s.in_transit
                     and s.position is not None and s.position.id == simulation.base_id]
        if not available:
            return
        p = self._project_elevated_ground(simulation.elevated.vertices[simulation.base_id].x,
                                          simulation.elevated.vertices[simulation.base_id].y, simulation)
        top = (p[0], p[1] - 54)
        for i, soldier in enumerate(available):
            selected = soldier is selected_soldier
            self._unit((top[0] - 12 + i * 12, top[1] - 24), self._soldier_color(soldier.kind), 5)
            if selected:
                pygame.draw.circle(self.screen, (255, 222, 126), (int(top[0] - 12 + i * 12), int(top[1] - 24)), 9, 2)

    def _draw_panel(self, simulation, paused, deploy_kind, selected_soldier, message):
        self._rounded(self.PANEL, (25, 36, 49), 18)
        self._text("DEFENSA TÁCTICA", self.title, (230, 241, 239), (938, 46))
        self._text(f"PANEL DE MANDO  /  {self.scenario_label}", self.small, (142, 164, 173), (940, 81))
        pygame.draw.line(self.screen, (58, 76, 89), (938, 112), (1234, 112), 1)

        self._text("ESTADO", self.bold, (217, 230, 229), (938, 133))
        state = "PAUSADO" if paused else "EN MARCHA"
        self._text(f"{state}    {simulation.current_time:05.1f}s", self.font, (250, 196, 106), (938, 159))
        alive = sum(m.is_alive() for m in simulation.convoy.machines)
        self._text(f"Convoy: {alive}/{len(simulation.convoy.machines)} unidades", self.small,
                   (166, 187, 190), (938, 184))
        self._text(f"Presupuesto: ${simulation.economy.available:,.0f}", self.small,
                   (166, 187, 190), (938, 205))

        pygame.draw.line(self.screen, (58, 76, 89), (938, 232), (1234, 232), 1)
        self._text("COMPRAR Y DESPLEGAR", self.bold, (217, 230, 229), (938, 251))
        self._text("Elige un tipo y haz clic en una torre.", self.small,
                   (148, 170, 177), (938, 275))
        self.kind_buttons = {}
        for i, kind in enumerate(self.KINDS):
            rect = pygame.Rect(938, 302 + i * 54, 296, 43)
            self.kind_buttons[kind] = rect
            active = kind == deploy_kind
            self._rounded(rect, (46, 77, 89) if active else (34, 51, 65), 8)
            if active:
                pygame.draw.rect(self.screen, (250, 196, 106), rect, 2, border_radius=8)
            name = {"infantry": "Infantería", "sniper": "Francotirador", "artillery": "Artillería"}[kind]
            self._text(name, self.bold, (223, 236, 232), (951, rect.y + 5))
            self._text(f"${SOLDIER_STATS[kind]['cost']}", self.small, (155, 181, 184), (951, rect.y + 24))
            self._unit((1208, rect.y + 21), self._soldier_color(kind), 6)

        pygame.draw.line(self.screen, (58, 76, 89), (938, 475), (1234, 475), 1)
        self._text("ÓRDENES", self.bold, (217, 230, 229), (938, 494))
        if selected_soldier:
            origin = selected_soldier.tower.id if selected_soldier.tower else "base"
            hint = f"{selected_soldier.id} desde {origin}: clic en destino"
        elif deploy_kind:
            hint = "Clic en una torre para desplegar."
        else:
            hint = "Clic en una torre para elegir una unidad."
        self._text(hint, self.small, (159, 183, 185), (938, 520))
        self._text("Clic en torre o base para enviar la unidad.", self.small,
                   (132, 157, 165), (938, 542))
        self._text(message[:40], self.small, (250, 196, 106) if message else (132, 157, 165), (938, 571))
        self.start_button = pygame.Rect(938, 624, 296, 44)
        self._rounded(self.start_button, (48, 105, 96) if paused else (110, 67, 61), 9)
        self._text("REANUDAR" if paused else "PAUSAR", self.bold, (234, 245, 238), (1040, 637))

    def _convoy_position(self, simulation):
        convoy = simulation.convoy
        if not convoy.route:
            vertex = simulation.maze.vertices[convoy.current_vertex]
            return vertex.x, vertex.y
        edge = convoy.route[0]
        if edge.u.id == convoy.current_vertex:
            a, b = edge.u, edge.v
        else:
            a, b = edge.v, edge.u
        t = convoy.transit_progress
        return (a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t)

    def _soldier_color(self, kind):
        return {"infantry": (100, 229, 177), "sniper": (130, 175, 255),
                "artillery": (255, 174, 91)}.get(kind, (225, 228, 220))

    def _unit(self, point, color, size):
        x, y = int(point[0]), int(point[1])
        pygame.draw.ellipse(self.screen, (7, 13, 19), (x - size - 2, y + size - 1, (size + 2) * 2, 6))
        pygame.draw.rect(self.screen, color, pygame.Rect(x - size, y - size, size * 2, size * 2), border_radius=2)
        pygame.draw.rect(self.screen, (220, 239, 229), pygame.Rect(x - size, y - size, size * 2, size * 2), 1, border_radius=2)

    def _diamond(self, point, fill, rim):
        x, y = point
        points = [(x, y - 9), (x + 15, y), (x, y + 7), (x - 15, y)]
        pygame.draw.polygon(self.screen, fill, points)
        pygame.draw.polygon(self.screen, rim, points, 2)

    def _text(self, value, font, color, point):
        self.screen.blit(font.render(value, True, color), point)

    def _rounded(self, rect, color, radius):
        pygame.draw.rect(self.screen, color, rect, border_radius=radius)

    @staticmethod
    def _lerp(a, b, t):
        return (round(a[0] + (b[0] - a[0]) * t), round(a[1] + (b[1] - a[1]) * t))
