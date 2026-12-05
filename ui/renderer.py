"""Temporary, replaceable shape renderer for the tactical scene."""
import pygame

from entities.soldiers import SOLDIER_STATS
from systems.danger import danger_map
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
        self.transport_buttons = {}
        self.menu_buttons = {}
        self.result_buttons = {}
        self.start_button = pygame.Rect(938, 624, 296, 44)
        self.load_button = pygame.Rect(0, 0, 0, 0)
        self.elevated_hits = {}
        self.base_hit = None

    def draw(self, simulation, paused, deploy_kind=None, selected_soldier=None, message="",
             selected_mode="walking", menu_active=False):
        self.screen.fill((12, 19, 28))
        self._rounded(self.SCENE, (18, 30, 43), 18)
        self._draw_ground(simulation)
        self._draw_maze(simulation)
        self._draw_convoy(simulation)
        self._draw_elevated(simulation, selected_soldier)
        self._draw_base_soldiers(simulation, selected_soldier)
        self._draw_shots(simulation)
        self._draw_legend()
        self._draw_panel(simulation, paused, deploy_kind, selected_soldier, message, selected_mode)
        if menu_active:
            self._draw_main_menu(simulation)
        elif simulation.is_game_over:
            self._draw_result(simulation)

    def hit_button(self, point):
        for button, rect in self.menu_buttons.items():
            if rect.collidepoint(point):
                return button
        for button, rect in self.result_buttons.items():
            if rect.collidepoint(point):
                return button
        if self.start_button.collidepoint(point):
            return "start"
        if self.load_button.collidepoint(point):
            return "load_scenario"
        for kind, rect in self.kind_buttons.items():
            if rect.collidepoint(point):
                return kind
        for mode, rect in self.transport_buttons.items():
            if rect.collidepoint(point):
                return mode
        return None

    def _draw_main_menu(self, simulation):
        self.menu_buttons = {}
        veil = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        veil.fill((7, 13, 21, 205))
        self.screen.blit(veil, (0, 0))
        card = pygame.Rect(104, 92, 1072, 536)
        self._rounded(card, (20, 34, 47), 22)
        pygame.draw.rect(self.screen, (62, 91, 103), card, 1, border_radius=22)

        eyebrow = pygame.font.SysFont("segoeui", 14, bold=True)
        hero = pygame.font.SysFont("segoeui", 42, bold=True)
        subtitle = pygame.font.SysFont("segoeui", 19)
        self._text("CENTRO DE MANDO  /  SIMULADOR ESTRATÉGICO", eyebrow,
                   (106, 216, 187), (154, 145))
        self._text("DEFENSA", hero, (236, 244, 239), (150, 184))
        self._text("TÁCTICA", hero, (106, 216, 187), (150, 232))
        self._text("Planifica tus despliegues. Protege la ruta. Detén el convoy.",
                   subtitle, (177, 197, 199), (154, 294))

        info = pygame.Rect(682, 145, 414, 244)
        self._rounded(info, (26, 46, 59), 15)
        self._text("MISIÓN ACTUAL", self.bold, (232, 240, 234), (712, 171))
        self._text(self._ellipsize(self.scenario_label, self.font, 350), self.font,
                   (106, 216, 187), (712, 207))
        pygame.draw.line(self.screen, (66, 91, 101), (712, 242), (1065, 242), 1)
        details = (
            ("01", "Despliega unidades en las torres"),
            ("02", "Elige rutas y medios de transporte"),
            ("03", "Impide que el convoy alcance la salida"),
        )
        for i, (number, label) in enumerate(details):
            y = 264 + i * 38
            self._text(number, eyebrow, (250, 196, 106), (715, y))
            self._text(label, self.small, (199, 214, 213), (752, y + 1))

        stats = f"{len(simulation.towers)} torres  ·  {len(simulation.maze.vertices)} nodos  ·  {len(simulation.convoy.machines)} máquinas"
        self._text(stats, self.small, (139, 164, 171), (154, 359))
        buttons = (
            ("menu_start", pygame.Rect(154, 465, 272, 58), "INICIAR MISIÓN", (55, 129, 111)),
            ("menu_load", pygame.Rect(444, 465, 250, 58), "ELEGIR ESCENARIO", (39, 65, 78)),
            ("menu_quit", pygame.Rect(712, 465, 165, 58), "SALIR", (39, 65, 78)),
        )
        for name, rect, label, fill in buttons:
            self.menu_buttons[name] = rect
            self._rounded(rect, fill, 10)
            pygame.draw.rect(self.screen, (87, 133, 131), rect, 1, border_radius=10)
            caption = self.bold.render(label, True, (237, 245, 239))
            self.screen.blit(caption, caption.get_rect(center=rect.center))
        self._text("Espacio pausa la partida  ·  Esc cancela la selección", self.small,
                   (139, 164, 171), (154, 558))

    def _draw_result(self, simulation):
        self.result_buttons = {}
        veil = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        veil.fill((5, 10, 17, 190))
        self.screen.blit(veil, (0, 0))
        card = pygame.Rect(326, 192, 628, 336)
        self._rounded(card, (22, 38, 51), 20)
        pygame.draw.rect(self.screen, (72, 119, 111), card, 2, border_radius=20)

        won = simulation.result in ("win_elimination", "win_resistance")
        accent = (106, 216, 171) if won else (255, 145, 125)
        title = "¡MISIÓN COMPLETADA!" if won else "EL CONVOY ESCAPÓ"
        headline = pygame.font.SysFont("segoeui", 31, bold=True)
        body = pygame.font.SysFont("segoeui", 17)
        self._text(title, headline, accent, (card.x + 42, card.y + 39))
        descriptions = {
            "win_elimination": "Convoy neutralizado. La ruta está a salvo.",
            "win_resistance": "Resististe hasta el final del tiempo límite.",
            "lose": "El convoy alcanzó la salida. Reorganiza tu defensa.",
        }
        self._text(descriptions.get(simulation.result, "La partida ha terminado."), body,
                   (202, 216, 215), (card.x + 44, card.y + 102))
        self._text(f"Tiempo de misión: {simulation.current_time:.1f} s", self.small,
                   (143, 169, 174), (card.x + 44, card.y + 140))
        pygame.draw.line(self.screen, (64, 87, 98), (card.x + 42, card.y + 178),
                         (card.right - 42, card.y + 178), 1)

        buttons = (
            ("result_restart", pygame.Rect(card.x + 44, card.y + 220, 260, 54),
             "JUGAR DE NUEVO", (48, 119, 103)),
            ("result_menu", pygame.Rect(card.x + 324, card.y + 220, 260, 54),
             "VOLVER AL MENÚ", (39, 65, 78)),
        )
        for name, rect, label, fill in buttons:
            self.result_buttons[name] = rect
            self._rounded(rect, fill, 10)
            caption = self.bold.render(label, True, (237, 245, 239))
            self.screen.blit(caption, caption.get_rect(center=rect.center))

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
        return self._project_ground(x, y, simulation)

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
        active_soldiers = [soldier for tower in simulation.towers for soldier in tower.soldiers]
        dangers = danger_map(simulation.maze, active_soldiers, simulation.params["beta"])
        maze_vertices = list(simulation.maze.vertices.values())
        world_extent = max(max(v.x for v in maze_vertices) - min(v.x for v in maze_vertices),
                           max(v.y for v in maze_vertices) - min(v.y for v in maze_vertices))
        for tower in simulation.towers:
            center = self._project_ground(tower.vertex.x, tower.vertex.y, simulation)
            radius = tower.vertex.vigilance_radius
            if 0 < radius <= world_extent:
                radius_x = round(radius * (1.45 ** 2 + 0.62 ** 2) ** 0.5)
                radius_y = round(radius * (0.24 ** 2 + 0.95 ** 2) ** 0.5)
                ring = pygame.Rect(center[0] - radius_x, center[1] - radius_y,
                                   radius_x * 2, radius_y * 2)
                pygame.draw.ellipse(self.screen, (54, 125, 108), ring, 1)
            for soldier in tower.soldiers:
                shot_range = soldier.effective_range(simulation.params["beta"])
                radius_x = round(shot_range * (1.45 ** 2 + 0.62 ** 2) ** 0.5)
                radius_y = round(shot_range * (0.24 ** 2 + 0.95 ** 2) ** 0.5)
                ring = pygame.Rect(center[0] - radius_x, center[1] - radius_y,
                                   radius_x * 2, radius_y * 2)
                pygame.draw.ellipse(self.screen, self._soldier_color(soldier.kind), ring, 1)
        for edge in simulation.maze.get_all_edges():
            a, b = positions[edge.u.id], positions[edge.v.id]
            pygame.draw.line(self.screen, (8, 14, 21), (a[0], a[1] + 5), (b[0], b[1] + 5), 15)
            pygame.draw.line(self.screen, (89, 111, 117), a, b, 10)
            pygame.draw.line(self.screen, (156, 172, 169), a, b, 1)
            if edge.id in simulation.covered_corridor_ids:
                pygame.draw.line(self.screen, (84, 206, 163), a, b, 4)
            danger = dangers[edge.id]
            if danger > 0:
                intensity = min(1.0, danger / 160.0)
                danger_color = (round(239 - 25 * intensity),
                                round(158 - 78 * intensity),
                                round(77 - 18 * intensity))
                pygame.draw.line(self.screen, danger_color, a, b, 4)
                midpoint = self._lerp(a, b, 0.5)
                badge = self.small.render(f"P={danger:.0f}", True, (255, 229, 207))
                badge_rect = badge.get_rect(center=(midpoint[0], midpoint[1] - 12))
                self._rounded(badge_rect.inflate(6, 4), (74, 38, 35), 4)
                self.screen.blit(badge, badge_rect)
            if simulation.convoy.route and edge in simulation.convoy.route:
                pygame.draw.line(self.screen, (240, 177, 77), a, b, 3)
            elif edge in simulation.initial_shortest_path:
                pygame.draw.line(self.screen, (110, 162, 205), a, b, 3)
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

        # Keep the complete elevated network visible. Non-MST corridors used
        # to appear only while a soldier was travelling over them, then vanish
        # as soon as the order finished. Helicopter flight segments remain
        # separate and are never drawn as elevated edges.
        visible_edges = {edge.id: edge for edge in simulation.elevated.get_all_edges()}
        broken_bridges = []
        worn_bridges = []
        edges = sorted(visible_edges.values(),
                       key=lambda edge: (ground[edge.u.id][1] + ground[edge.v.id][1]) / 2)
        for edge in edges:
            a0, b0 = ground[edge.u.id], ground[edge.v.id]
            a, b = (a0[0], a0[1] - heights[edge.u.id]), (b0[0], b0[1] - heights[edge.v.id])
            if edge.is_bridge:
                self._draw_walkway(a, b, damaged=not edge.enabled)
            else:
                # Regular links stay traversable but do not have bridge
                # resistance; draw them differently so they cannot be
                # mistaken for a collapsed (or breakable) bridge.
                pygame.draw.line(self.screen, (7, 14, 22), (a[0], a[1] + 4),
                                 (b[0], b[1] + 4), 9)
                pygame.draw.line(self.screen, (105, 128, 136), a, b, 4)
                pygame.draw.line(self.screen, (165, 184, 187), a, b, 1)
            if edge.is_bridge and not edge.enabled:
                midpoint = self._lerp(a, b, 0.5)
                remaining = max(0, edge.rebuild_at - simulation.current_time) if edge.rebuild_at else 0
                broken_bridges.append((midpoint, remaining))
            elif edge.is_bridge and edge.current_resistance < edge.max_resistance:
                midpoint = self._lerp(a, b, 0.5)
                worn_bridges.append((midpoint, edge.current_resistance, edge.max_resistance))

        # Back-to-front draw order lets nearby towers cover the nodes behind them.
        vertices = sorted(simulation.elevated.vertices.values(), key=lambda v: ground[v.id][1])
        for vertex in vertices:
            anchor = ground[vertex.id]
            z = heights[vertex.id]
            top = (anchor[0], anchor[1] - z)
            self.elevated_hits[vertex.id] = pygame.Rect(top[0] - 22, top[1] - 20, 44, 40)
            if vertex.id in towers:
                tower = towers[vertex.id]
                pygame.draw.line(self.screen, (25, 53, 61), (anchor[0], anchor[1]), top, 7)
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
                selected_units = selected_soldier if isinstance(selected_soldier, (list, tuple, set)) else [selected_soldier]
                if any(unit is not None and unit.tower is tower for unit in selected_units):
                    pygame.draw.rect(self.screen, (255, 222, 126), rect.inflate(10, 10), 2, border_radius=7)
                label = f"{tower.id}  {len(tower.soldiers)}/{tower.MAX_SOLDIERS} Rv{tower.vertex.vigilance_radius:g}"
                self._text(label, self.small, (211, 226, 229), (top[0] - 34, top[1] - 29))
                self._draw_motorcycle_badge((rect.right + 6, rect.bottom + 5),
                                            simulation.motorcycle_count_at(vertex))
            elif vertex.id == simulation.base_id:
                pygame.draw.line(self.screen, (25, 53, 61), (anchor[0], anchor[1]), top, 6)
                self._draw_platform(top, (66, 103, 111), 34, 20)
                pygame.draw.circle(self.screen, (250, 201, 91), top, 4)
                self.base_hit = pygame.Rect(top[0] - 25, top[1] - 24, 50, 48)
                self._text("BASE", self.small, (236, 219, 164), (top[0] - 17, top[1] - 27))
                self._draw_motorcycle_badge((top[0] + 19, top[1] + 13),
                                            simulation.motorcycle_count_at(vertex))
            elif vertex.type == "Heliport":
                self._draw_platform(top, (74, 119, 145), 30, 18)
                pygame.draw.circle(self.screen, (151, 220, 230), top, 4)
                self._text("HELIPUERTO", self.small, (194, 225, 231), (top[0] - 34, top[1] - 27))
                self._draw_motorcycle_badge((top[0] + 19, top[1] + 11),
                                            simulation.motorcycle_count_at(vertex))
            else:
                self._draw_platform(top, (75, 111, 116), 22, 12)
                bike_count = simulation.motorcycle_count_at(vertex)
                if bike_count:
                    self._draw_motorcycle_badge((top[0] + 16, top[1] + 7), bike_count)

        for order in simulation.transit_order:
            if not order.route:
                if order.status == "waiting" and order.current_vertex is not None:
                    p = ground[order.current_vertex.id]
                    if order.motorcycle is not None:
                        self._draw_motorcycle((p[0], p[1] - heights[order.current_vertex.id] - 9))
                    self._unit((p[0], p[1] - heights[order.current_vertex.id] - 14),
                               (235, 203, 116), 5)
                    if getattr(order, "blocked_by_bridge", False):
                        self._text("DETENIDO · PUENTE ROTO", self.small, (255, 170, 140),
                                   (p[0] + 8, p[1] - heights[order.current_vertex.id] - 31))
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
            if order.motorcycle is not None:
                self._draw_motorcycle((p[0], p[1] + 4))
            for i, _soldier in enumerate(order.soldiers):
                rider_offset = -10 if order.motorcycle is not None else 0
                self._unit((p[0] + i * 10, p[1] - i * 3 + rider_offset),
                           self._soldier_color(order.soldiers[i].kind), 5)

        # Show the aircraft in flight without drawing its segment or route.
        for flight in simulation.helicopter_flights:
            start, end = flight.segment_origin, flight.segment_destination
            progress = min(1.0, flight.time_elapsed / max(flight.current_leg_time, 0.001))
            a0 = self._project_elevated_ground(start.x, start.y, simulation)
            b0 = self._project_elevated_ground(end.x, end.y, simulation)
            ground_point = self._lerp(a0, b0, progress)
            self._draw_helicopter((ground_point[0], ground_point[1] - 175))

        # Keep a clear repair marker above towers and units so a collapsed
        # bridge cannot look like a missing drawing or an unexplained delay.
        for midpoint, remaining in broken_bridges:
            x, y = midpoint
            pygame.draw.line(self.screen, (255, 106, 91), (x - 7, y + 4), (x + 7, y + 18), 3)
            pygame.draw.line(self.screen, (255, 106, 91), (x + 7, y + 4), (x - 7, y + 18), 3)
            badge = self.small.render(f"PUENTE ROTO · {remaining:.0f}s", True, (255, 225, 213))
            badge_rect = badge.get_rect(center=(x, y - 8))
            self._rounded(badge_rect.inflate(8, 4), (91, 39, 39), 5)
            self.screen.blit(badge, badge_rect)

        # Show accumulated motorcycle damage before a bridge collapses, so
        # resistance loss is visible instead of appearing to have no effect.
        for midpoint, resistance, maximum in worn_bridges:
            x, y = midpoint
            badge = self.small.render(f"PUENTE {resistance}/{maximum}", True, (255, 226, 168))
            badge_rect = badge.get_rect(center=(x, y - 10))
            self._rounded(badge_rect.inflate(8, 4), (83, 63, 36), 5)
            self.screen.blit(badge, badge_rect)


    def _draw_walkway(self, a, b, damaged=False):
        """Consistent raised bridge deck with rails, planks and support beams."""
        deck = (86, 83, 72) if damaged else (151, 106, 63)
        rail = (128, 120, 99) if damaged else (224, 182, 122)
        segments = ((0.0, 0.43), (0.57, 1.0)) if damaged else ((0.0, 1.0),)
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = max(1.0, (dx * dx + dy * dy) ** 0.5)
        nx, ny = -dy / length, dx / length
        for t0, t1 in segments:
            left, right = self._lerp(a, b, t0), self._lerp(a, b, t1)
            pygame.draw.line(self.screen, (7, 14, 22), (left[0], left[1] + 6),
                             (right[0], right[1] + 6), 13)
            pygame.draw.line(self.screen, (62, 48, 38), (left[0], left[1] + 3),
                             (right[0], right[1] + 3), 10)
            pygame.draw.line(self.screen, deck, left, right, 7)
            for side in (-1, 1):
                rail_left = (round(left[0] + nx * side * 5), round(left[1] + ny * side * 5 - 4))
                rail_right = (round(right[0] + nx * side * 5), round(right[1] + ny * side * 5 - 4))
                pygame.draw.line(self.screen, rail, rail_left, rail_right, 2)
            for t in (0.18, 0.38, 0.62, 0.82):
                if t0 < t < t1:
                    plank = self._lerp(a, b, t)
                    across_a = (round(plank[0] + nx * 4), round(plank[1] + ny * 4))
                    across_b = (round(plank[0] - nx * 4), round(plank[1] - ny * 4))
                    pygame.draw.line(self.screen, rail, across_a, across_b, 1)
            for t in (0.28, 0.72):
                if t0 < t < t1:
                    support = self._lerp(a, b, t)
                    pygame.draw.line(self.screen, (65, 51, 40), support,
                                     (support[0], support[1] + 17), 3)

    def _draw_helicopter(self, center):
        """Temporary helicopter silhouette; its flight path stays invisible."""
        x, y = center
        pygame.draw.ellipse(self.screen, (7, 13, 20), (x - 17, y + 10, 34, 8))
        pygame.draw.line(self.screen, (207, 218, 212), (x - 22, y - 8), (x + 22, y - 8), 2)
        pygame.draw.line(self.screen, (207, 218, 212), (x, y - 10), (x, y - 4), 2)
        pygame.draw.ellipse(self.screen, (63, 163, 147), (x - 11, y - 6, 21, 12))
        pygame.draw.ellipse(self.screen, (151, 222, 203), (x - 1, y - 5, 9, 8))
        pygame.draw.line(self.screen, (63, 163, 147), (x + 9, y), (x + 20, y - 5), 3)
        pygame.draw.line(self.screen, (214, 179, 101), (x + 18, y - 7), (x + 23, y - 3), 2)
        pygame.draw.line(self.screen, (212, 218, 207), (x - 7, y + 7), (x + 8, y + 7), 2)

    def _draw_motorcycle_badge(self, center, count):
        x, y = map(int, center)
        if count <= 0:
            self._text("M0", self.small, (143, 165, 172), (x - 5, y - 8))
            return
        self._draw_motorcycle((x - 4, y))
        self._text(f"x{count}", self.small, (235, 216, 164), (x + 5, y - 8))

    def _draw_motorcycle(self, center):
        x, y = map(int, center)
        pygame.draw.ellipse(self.screen, (7, 13, 20), (x - 10, y + 5, 22, 5))
        pygame.draw.circle(self.screen, (26, 34, 40), (x - 6, y + 2), 4)
        pygame.draw.circle(self.screen, (26, 34, 40), (x + 7, y + 2), 4)
        pygame.draw.circle(self.screen, (193, 201, 192), (x - 6, y + 2), 2, 1)
        pygame.draw.circle(self.screen, (193, 201, 192), (x + 7, y + 2), 2, 1)
        pygame.draw.line(self.screen, (223, 171, 82), (x - 6, y + 1), (x, y - 3), 2)
        pygame.draw.line(self.screen, (223, 171, 82), (x, y - 3), (x + 7, y + 1), 2)
        pygame.draw.line(self.screen, (223, 171, 82), (x - 1, y - 5), (x + 4, y - 5), 2)

    def _draw_platform(self, center, color, width, height):
        x, y = center
        top = [(x, y - height // 2), (x + width // 2, y),
               (x, y + height // 2), (x - width // 2, y)]
        side = [(x - width // 2, y), (x, y + height // 2),
                (x + width // 2, y), (x + width // 2, y + 5),
                (x, y + height // 2 + 5), (x - width // 2, y + 5)]
        pygame.draw.polygon(self.screen, (37, 63, 68), side)
        pygame.draw.polygon(self.screen, color, top)
        pygame.draw.polygon(self.screen, (149, 190, 184), top, 1)

    def _draw_convoy(self, simulation):
        x, y = self._convoy_position(simulation)
        p = self._project_ground(x, y, simulation)
        machines = simulation.convoy.machines
        alive_machines = [machine for machine in machines if machine.is_alive()]
        alive_count = len(alive_machines)
        pygame.draw.circle(self.screen, (255, 213, 116), p, 7, 1)
        for index, machine in enumerate(alive_machines):
            offset_x, offset_y = self._formation_offset(index, len(alive_machines))
            self._draw_machine(machine, (p[0] + offset_x, p[1] + offset_y))
        for machine in machines:
            if machine.is_alive() or machine.destroyed_at is None:
                continue
            dead_x, dead_y = machine.destroyed_at
            wreck_center = self._project_ground(dead_x, dead_y, simulation)
            offset_x, offset_y = self._formation_offset(machine.formation_slot, len(machines))
            center = (wreck_center[0] + offset_x, wreck_center[1] + offset_y)
            self._draw_machine(machine, center, destroyed=True)
        self._text(f"CONVOY {alive_count}/{len(machines)}", self.small,
                   (255, 151, 129), (p[0] - 36, p[1] - 39))

    def _draw_shots(self, simulation):
        target = self._project_ground(*self._convoy_position(simulation), simulation)
        for tower in simulation.towers:
            start_ground = self._project_elevated_ground(tower.vertex.x, tower.vertex.y, simulation)
            start = (start_ground[0], start_ground[1] - 112)
            for soldier in tower.soldiers:
                if soldier.last_shot_at is None:
                    continue
                age = simulation.current_time - soldier.last_shot_at
                if 0 <= age <= 0.16:
                    color = self._soldier_color(soldier.kind)
                    pygame.draw.line(self.screen, color, start, target, 2)
                    pygame.draw.circle(self.screen, (255, 236, 177), target, 4, 1)

    @staticmethod
    def _formation_offset(index, count):
        columns = min(5, max(1, count))
        rows = max(1, (count + columns - 1) // columns)
        row, column = divmod(index, columns)
        units_in_row = min(columns, count - row * columns)
        return (round((column - (units_in_row - 1) / 2) * 22),
                round((row - (rows - 1) / 2) * 22))

    def _draw_machine(self, machine, center, destroyed=False):
        """Small replaceable vehicle shapes; offsets are visual only."""
        x, y = center
        body = (81, 88, 91) if destroyed else {
            "tank": (171, 135, 80),
            "truck": (193, 157, 94),
            "robot": (109, 177, 153),
        }.get(machine.kind, (200, 200, 200))
        pygame.draw.ellipse(self.screen, (5, 12, 18), (x - 10, y + 5, 20, 6))
        if destroyed:
            pygame.draw.rect(self.screen, (49, 58, 65), pygame.Rect(x - 8, y - 5, 16, 9), border_radius=3)
            pygame.draw.line(self.screen, (230, 116, 88), (x - 5, y - 3), (x + 5, y + 3), 2)
            pygame.draw.line(self.screen, (230, 116, 88), (x + 5, y - 3), (x - 5, y + 3), 2)
            pygame.draw.circle(self.screen, (118, 111, 96), (x + 7, y - 7), 3)
        elif machine.kind == "tank":
            pygame.draw.rect(self.screen, body, pygame.Rect(x - 8, y - 4, 16, 8), border_radius=2)
            pygame.draw.rect(self.screen, (123, 103, 73), pygame.Rect(x - 4, y - 7, 8, 4), border_radius=2)
            pygame.draw.line(self.screen, (219, 196, 144), (x + 1, y - 5), (x + 8, y - 5), 2)
            pygame.draw.line(self.screen, (61, 69, 68), (x - 8, y + 4), (x + 8, y + 4), 2)
        elif machine.kind == "truck":
            pygame.draw.rect(self.screen, body, pygame.Rect(x - 9, y - 5, 11, 8), border_radius=2)
            pygame.draw.rect(self.screen, (224, 206, 164), pygame.Rect(x + 2, y - 4, 7, 7), border_radius=2)
            pygame.draw.circle(self.screen, (47, 55, 61), (x - 5, y + 4), 2)
            pygame.draw.circle(self.screen, (47, 55, 61), (x + 6, y + 4), 2)
        else:
            pygame.draw.circle(self.screen, body, (x, y - 1), 5)
            pygame.draw.circle(self.screen, (213, 230, 207), (x, y - 7), 3)
            pygame.draw.line(self.screen, body, (x - 6, y - 1), (x - 9, y + 3), 2)
            pygame.draw.line(self.screen, body, (x + 6, y - 1), (x + 9, y + 3), 2)

        if not destroyed:
            bar = pygame.Rect(x - 9, y + 7, 18, 3)
            pygame.draw.rect(self.screen, (37, 45, 52), bar)
            fraction = max(0.0, min(1.0, machine.hp / machine.max_hp))
            hp_color = (107, 219, 153) if fraction > 0.5 else (244, 193, 91) if fraction > 0.25 else (247, 112, 98)
            pygame.draw.rect(self.screen, hp_color, pygame.Rect(bar.x, bar.y, round(bar.width * fraction), bar.height))

    def _draw_base_soldiers(self, simulation, selected_soldier):
        available = [s for s in simulation.soldiers if s.tower is None and not s.in_transit
                     and s.position is not None]
        selected_units = selected_soldier if isinstance(selected_soldier, (list, tuple, set)) else [selected_soldier]
        grouped = {}
        for soldier in available:
            grouped.setdefault(soldier.position.id, []).append(soldier)
        for vertex_id, soldiers in grouped.items():
            vertex = simulation.elevated.vertices[vertex_id]
            p = self._project_elevated_ground(vertex.x, vertex.y, simulation)
            height = 54 if vertex_id == simulation.base_id else 68
            top = (p[0], p[1] - height)
            for i, soldier in enumerate(soldiers):
                position = (top[0] - 12 + i * 12, top[1] - 24)
                self._unit(position, self._soldier_color(soldier.kind), 5)
                if any(unit is soldier for unit in selected_units):
                    pygame.draw.circle(self.screen, (255, 222, 126), position, 9, 2)

    def _draw_panel(self, simulation, paused, deploy_kind, selected_soldier, message, selected_mode):
        self._rounded(self.PANEL, (25, 36, 49), 18)
        self._text("DEFENSA TÁCTICA", self.title, (230, 241, 239), (938, 46))
        self._text(f"PANEL DE MANDO  /  {self.scenario_label}", self.small, (142, 164, 173), (940, 81))
        pygame.draw.line(self.screen, (58, 76, 89), (938, 112), (1234, 112), 1)

        self._text("ESTADO", self.bold, (217, 230, 229), (938, 133))
        if simulation.is_game_over:
            state = "VICTORIA" if simulation.result in ("win_elimination", "win_resistance") else "DERROTA"
            state_color = (111, 224, 174) if state == "VICTORIA" else (255, 134, 122)
        else:
            state = "PAUSADO" if paused else "EN MARCHA"
            state_color = (250, 196, 106)
        self._text(f"{state}    {simulation.current_time:05.1f}s", self.font, state_color, (938, 159))
        alive = sum(m.is_alive() for m in simulation.convoy.machines)
        self._text(f"Convoy: {alive}/{len(simulation.convoy.machines)} máquinas", self.small,
                   (166, 187, 190), (938, 184))
        self._text(f"Presupuesto: ${simulation.economy.available:,.0f}", self.small,
                   (166, 187, 190), (938, 205))
        metrics = (f"Cob. {simulation.coverage_ratio:.0%} · Ruta {simulation.initial_shortest_time:.0f}s"
                   f" · Heli {simulation.helicopter.uses_left}/{simulation.helicopter.max_uses}")
        self._text(self._ellipsize(metrics, self.small, 296), self.small,
                   (111, 224, 174), (938, 225))

        pygame.draw.line(self.screen, (58, 76, 89), (938, 250), (1234, 250), 1)
        self._text("COMPRAR Y DESPLEGAR", self.bold, (217, 230, 229), (938, 264))
        self._text("Pulsa un tipo y luego elige una torre.", self.small,
                   (148, 170, 177), (938, 285))
        self.kind_buttons = {}
        for i, kind in enumerate(self.KINDS):
            rect = pygame.Rect(938, 307 + i * 50, 296, 41)
            self.kind_buttons[kind] = rect
            active = kind == deploy_kind
            self._rounded(rect, (46, 77, 89) if active else (34, 51, 65), 8)
            if active:
                pygame.draw.rect(self.screen, (250, 196, 106), rect, 2, border_radius=8)
            name = {"infantry": "Infantería", "sniper": "Francotirador", "artillery": "Artillería"}[kind]
            self._text(name, self.bold, (223, 236, 232), (951, rect.y + 5))
            self._text(f"${SOLDIER_STATS[kind]['cost']}", self.small, (155, 181, 184), (951, rect.y + 24))
            self._unit((1208, rect.y + 21), self._soldier_color(kind), 6)

        pygame.draw.line(self.screen, (58, 76, 89), (938, 470), (1234, 470), 1)
        self._text("MOVER UNIDADES", self.bold, (217, 230, 229), (938, 486))
        if selected_soldier:
            selected_units = selected_soldier if isinstance(selected_soldier, (list, tuple, set)) else [selected_soldier]
            origin = (selected_units[0].tower.id if selected_units[0].tower else
                      selected_units[0].position.id if selected_units[0].position else "transit")
            hint = f"PASO 3 · Destino para {len(selected_units)} unidad(es) desde {origin}."
        elif deploy_kind:
            if selected_mode in ("motorcycle", "helicopter"):
                hint = "PASO 2 · Compra en BASE; Shift+clic agrega pasajeros."
            else:
                hint = "PASO 2 · Clic en una torre para comprar y enviar."
        else:
            hint = "PASO 1 · Elige un tipo o un soldado en el mapa."
        self._text(self._ellipsize(hint, self.small, 296), self.small,
                   (159, 183, 185), (938, 509))
        origin_vertex = (selected_units[0].position if selected_soldier and selected_units
                         else simulation.elevated.vertices[simulation.base_id])
        motorcycle_count = simulation.motorcycle_count_at(origin_vertex)
        mode_help = {
            "walking": "A pie: mueve 1 soldado por orden.",
            "motorcycle": f"Moto: 2 plazas · {motorcycle_count} aquí · Shift+clic agrupa.",
            "helicopter": (f"Heli: máx. 4 · ${simulation.helicopter.cost}/vuelo · "
                           f"usos {simulation.helicopter.uses_left}/{simulation.helicopter.max_uses}."),
        }.get(selected_mode, "")
        self._text(self._ellipsize(mode_help, self.small, 296), self.small,
                   (132, 157, 165), (938, 532))
        feedback = pygame.Rect(934, 554, 304, 43)
        self._rounded(feedback, (18, 29, 40), 7)
        for i, line in enumerate(self._wrap_text(message, self.small, 280, 2)):
            self._text(line, self.small, (250, 196, 106) if message else (132, 157, 165),
                       (946, 559 + 16 * i))
        self.transport_buttons = {}
        modes = (("walking", "A PIE"), ("motorcycle", "MOTO"), ("helicopter", "HELI"), ("load", "ABRIR JSON"))
        widths = (60, 60, 65, 91)
        x = 938
        for (mode, label), width in zip(modes, widths):
            rect = pygame.Rect(x, 606, width, 28)
            x += width + 5
            if mode != "load":
                self.transport_buttons[mode] = rect
            else:
                self.load_button = rect
            active = mode == selected_mode
            self._rounded(rect, (46, 77, 89) if active else (34, 51, 65), 6)
            label_image = self.small.render(label, True, (223, 236, 232))
            self.screen.blit(label_image, label_image.get_rect(center=rect.center))
        self.start_button = pygame.Rect(938, 650, 296, 36)
        self._rounded(self.start_button, (48, 105, 96) if paused else (110, 67, 61), 9)
        label = "REANUDAR" if paused else "PAUSAR SIMULACIÓN"
        label_image = self.bold.render(label, True, (234, 245, 238))
        self.screen.blit(label_image, label_image.get_rect(center=self.start_button.center))

    def _draw_legend(self):
        rect = pygame.Rect(42, 42, 286, 106)
        self._rounded(rect, (13, 23, 34), 9)
        self._text("CLAVES DEL MAPA", self.small, (164, 184, 190), (54, 48))
        items = (("Red torres (MST)", (151, 106, 63)),
                 ("Corredores convoy", (89, 111, 117)),
                 ("Radio torre Rv", (54, 125, 108)), ("Vigilado", (84, 206, 163)),
                 ("Peligro activo", (223, 91, 59)), ("Ruta convoy", (240, 177, 77)),
                 ("Ruta inicial", (110, 162, 205)), ("Alcance disparo", (225, 230, 205)))
        for i, (label, color) in enumerate(items):
            col, row = i % 2, i // 2
            x, y = 55 + col * 137, 69 + row * 18
            if label == "Radio torre Rv":
                pygame.draw.ellipse(self.screen, color, (x, y + 2, 18, 10), 1)
            elif label == "Alcance disparo":
                pygame.draw.ellipse(self.screen, color, (x, y + 2, 18, 10), 1)
            else:
                pygame.draw.line(self.screen, color, (x, y + 7), (x + 19, y + 7), 3)
            self._text(label, self.small, (213, 226, 229), (x + 25, y))

    @staticmethod
    def _ellipsize(text, font, max_width):
        if font.size(text)[0] <= max_width:
            return text
        suffix = "…"
        while text and font.size(text + suffix)[0] > max_width:
            text = text[:-1]
        return text.rstrip() + suffix

    def _wrap_text(self, text, font, max_width, max_lines):
        words = text.split()
        lines = []
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if line and font.size(candidate)[0] > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = self._ellipsize(lines[-1], font, max_width)
        return lines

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
