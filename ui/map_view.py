"""Tactical map: both graphs drawn top-down on a shared coordinate system."""
import math

import pygame

from algorithms.dijkstra import dijkstra, build_path
from core.weights import elevated_walking_time, elevated_motorcycle_time
from systems.danger import danger_map
from ui import theme, widgets as w

LIFT = 30  # pixels the elevated network floats above the ground
VIEWS = (("all", "Todo"), ("elevated", "Red elevada"), ("maze", "Laberinto"))


def current_dangers(sim):
    soldiers = [s for tower in sim.towers for s in tower.soldiers]
    return danger_map(sim.maze, soldiers, sim.params["beta"])


def path_vertices(start_id, edges):
    ids = [start_id]
    for edge in edges:
        ids.append(edge.v.id if edge.u.id == ids[-1] else edge.u.id)
    return ids


class MapView:
    def __init__(self, screen):
        self.screen = screen
        self.view = "all"
        self.show_mst = False
        self.hits = {}
        self.toolbar = {}

    # ---- coordinates -------------------------------------------------
    def _fit(self, sim):
        """Uniform scale so distances and range circles stay truthful."""
        points = list(sim.maze.vertices.values()) + list(sim.elevated.vertices.values())
        x0, x1 = min(p.x for p in points), max(p.x for p in points)
        y0, y1 = min(p.y for p in points), max(p.y for p in points)
        area = pygame.Rect(theme.MAP.x + 64, theme.MAP.y + 104,
                           theme.MAP.width - 128, theme.MAP.height - 168)
        self.scale = min(area.width / max(1, x1 - x0), area.height / max(1, y1 - y0))
        self.origin = (area.centerx - (x0 + x1) / 2 * self.scale,
                       area.centery - (y0 + y1) / 2 * self.scale)

    def ground(self, x, y):
        return (round(self.origin[0] + x * self.scale), round(self.origin[1] + y * self.scale))

    def high(self, vertex):
        x, y = self.ground(vertex.x, vertex.y)
        return (x, y - LIFT)

    def convoy_point(self, sim):
        return self.ground(*sim._get_convoy_position())

    # ---- main --------------------------------------------------------
    def draw(self, sim, selected, mode, mouse, ticks):
        self._fit(sim)
        w.box(self.screen, theme.MAP, theme.MAP_BG, 14)
        previous_clip = self.screen.get_clip()
        self.screen.set_clip(theme.MAP)
        for x in range(theme.MAP.x + 30, theme.MAP.right, 40):
            pygame.draw.line(self.screen, theme.GRID, (x, theme.MAP.y), (x, theme.MAP.bottom))
        for y in range(theme.MAP.y + 30, theme.MAP.bottom, 40):
            pygame.draw.line(self.screen, theme.GRID, (theme.MAP.x, y), (theme.MAP.right, y))
        hovered = self._hovered_vertex(mouse)
        self._ranges(sim, hovered, selected)
        if self.view != "elevated":
            self._maze(sim, ticks)
        else:
            self._maze_ghost(sim)
        if self.view != "maze":
            self._elevated(sim, selected, mode, hovered, ticks)
        else:
            self._tower_ghosts(sim)
        if self.view != "elevated":
            self._convoy(sim)
        self._shots(sim)
        if self.view != "maze":
            self._travellers(sim, ticks)
        self._legend()
        self._toolbar(mouse)
        self._tooltip(sim, mouse, hovered)
        self.screen.set_clip(previous_clip)
        pygame.draw.rect(self.screen, theme.BORDER, theme.MAP, 1, border_radius=14)

    def _hovered_vertex(self, mouse):
        if self.view == "maze":
            return None
        return next((key for key, rect in self.hits.items() if rect.collidepoint(mouse)), None)

    # ---- layers ------------------------------------------------------
    def _circle(self, center, radius, color, alpha_fill, alpha_line):
        layer = pygame.Surface(theme.MAP.size, pygame.SRCALPHA)
        local = (center[0] - theme.MAP.x, center[1] - theme.MAP.y)
        radius = max(2, round(radius * self.scale))
        pygame.draw.circle(layer, (*color, alpha_fill), local, radius)
        pygame.draw.circle(layer, (*color, alpha_line), local, radius, 2)
        self.screen.blit(layer, theme.MAP.topleft)

    def _ranges(self, sim, hovered, selected):
        """Ranges only appear for the hovered or selected tower (less noise)."""
        focus = {s.tower for s in (selected or []) if s.tower}
        focus |= {t for t in sim.towers if t.vertex.id == hovered}
        for tower in focus:
            center = self.ground(tower.vertex.x, tower.vertex.y)
            self._circle(center, tower.vertex.vigilance_radius, theme.BLUE, 10, 90)
            for soldier in tower.soldiers:
                self._circle(center, soldier.effective_range(sim.params["beta"]),
                             theme.SOLDIER[soldier.kind], 18, 160)

    def _maze(self, sim, ticks):
        pos = {k: self.ground(v.x, v.y) for k, v in sim.maze.vertices.items()}
        edges = sim.maze.get_all_edges()
        for edge in edges:
            pygame.draw.line(self.screen, theme.ROAD_EDGE, pos[edge.u.id], pos[edge.v.id], 18)
        for vertex_pos in pos.values():
            pygame.draw.circle(self.screen, theme.ROAD_EDGE, vertex_pos, 9)
        dangers = current_dangers(sim)
        for edge in edges:
            a, b = pos[edge.u.id], pos[edge.v.id]
            danger = dangers[edge.id]
            color = theme.ROAD
            if danger > 0:
                heat = min(1.0, danger / 160)
                color = (round(96 + 90 * heat), round(62 - 20 * heat), 52)
            pygame.draw.line(self.screen, color, a, b, 14)
            if edge.id in sim.covered_corridor_ids:
                w.dashed(self.screen, (74, 154, 142), a, b, 2, 4, 8)
        # Planned route (shortest time) before the fight, live route afterwards.
        start = sim.convoy.current_vertex
        route = sim.convoy.route
        _, previous = dijkstra(sim.maze, start, lambda e: e.length / e.speed
                               + sim.params["alpha"] * dangers[e.id], sim.exit_id)
        if route:
            ids = path_vertices(start, route)
        else:
            ids = path_vertices(start, build_path(previous, sim.exit_id))
        for a, b in zip(ids, ids[1:]):
            w.dashed(self.screen, theme.ROUTE, pos[a], pos[b], 4, 10, 8, ticks / 50)
        for edge in edges:
            if dangers[edge.id] > 0:
                a, b = pos[edge.u.id], pos[edge.v.id]
                w.chip(self.screen, f"P {dangers[edge.id]:.0f}",
                       ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2), theme.RED)
        for vertex in sim.maze.vertices.values():
            p = pos[vertex.id]
            if vertex.is_entry or vertex.is_exit:
                color = theme.ACCENT if vertex.is_entry else theme.RED
                pygame.draw.circle(self.screen, theme.BG, p, 13)
                pygame.draw.circle(self.screen, color, p, 10, 3)
                w.chip(self.screen, "ENTRADA" if vertex.is_entry else "SALIDA",
                       (p[0], p[1] + 25), color)
            else:
                pygame.draw.circle(self.screen, theme.MUTED, p, 4)
                if self.view == "maze":
                    w.text(self.screen, vertex.id, 11, theme.MUTED, (p[0] + 9, p[1] + 7))

    def _maze_ghost(self, sim):
        for edge in sim.maze.get_all_edges():
            pygame.draw.line(self.screen, (30, 41, 55), self.ground(edge.u.x, edge.u.y),
                             self.ground(edge.v.x, edge.v.y), 10)

    def _tower_ghosts(self, sim):
        for tower in sim.towers:
            p = self.ground(tower.vertex.x, tower.vertex.y)
            pygame.draw.circle(self.screen, theme.BLUE, p, 15, 2)
            w.chip(self.screen, tower.id, (p[0], p[1] - 26), theme.BLUE)

    def _preview(self, sim, selected, mode, hovered):
        """Route and duration of the order the player is about to give."""
        if not selected or not hovered or selected[0].position is None:
            return
        origin = selected[0].position
        target = sim.elevated.vertices[hovered]
        if origin is target:
            return
        end = self.high(target)
        if mode == "helicopter":
            seconds = sim.helicopter.flight_duration(origin, target)
            w.dashed(self.screen, theme.PURPLE, self.high(origin), end, 3)
        else:
            weight = elevated_walking_time if mode == "walking" else elevated_motorcycle_time
            dist, prev = dijkstra(sim.elevated, origin.id, weight, target.id)
            seconds = dist[target.id]
            if seconds == float("inf"):
                w.chip(self.screen, "SIN RUTA", (end[0], end[1] + 28), theme.RED)
                return
            ids = path_vertices(origin.id, build_path(prev, target.id))
            for a, b in zip(ids, ids[1:]):
                pygame.draw.line(self.screen, theme.GOLD, self.high(sim.elevated.vertices[a]),
                                 self.high(sim.elevated.vertices[b]), 6)
        # Show the estimate before the player confirms the order.
        w.chip(self.screen, f"{seconds:.1f} s", (end[0], end[1] + 28), theme.GOLD)

    def _elevated(self, sim, selected, mode, hovered, ticks):
        vertices = sim.elevated.vertices
        mst = {e.id for e in sim.mst_edges}
        for vertex in vertices.values():
            pygame.draw.line(self.screen, theme.BORDER, self.ground(vertex.x, vertex.y),
                             self.high(vertex), 2)
        for edge in sim.elevated.get_all_edges():
            a, b = self.high(edge.u), self.high(edge.v)
            if self.show_mst and edge.id in mst:
                pygame.draw.line(self.screen, theme.MST, a, b, 11)
            if edge.is_bridge and not edge.enabled:
                w.dashed(self.screen, theme.RED, a, b, 4, 6, 9)
            elif edge.is_bridge:
                pygame.draw.line(self.screen, theme.BG, a, b, 7)
                pygame.draw.line(self.screen, theme.BRIDGE, a, b, 5)
                w.dashed(self.screen, (112, 84, 58), a, b, 5, 2, 8)
            else:
                pygame.draw.line(self.screen, theme.PATH, a, b, 3)
        self._preview(sim, selected, mode, hovered)
        for edge in sim.elevated.get_all_edges():
            if not edge.is_bridge:
                continue
            a, b = self.high(edge.u), self.high(edge.v)
            middle = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
            if not edge.enabled:
                left = max(0.0, (edge.rebuild_at or sim.current_time) - sim.current_time)
                w.chip(self.screen, f"ROTO {left:.0f}s", middle, theme.RED)
            elif edge.current_resistance < edge.max_resistance:
                w.chip(self.screen, f"{edge.current_resistance}/{edge.max_resistance}",
                       middle, theme.GOLD)

        self.hits = {}
        towers = {t.vertex.id: t for t in sim.towers}
        chosen = {s.position.id for s in (selected or []) if s.position}
        for key, vertex in vertices.items():
            p = self.high(vertex)
            self.hits[key] = pygame.Rect(p[0] - 20, p[1] - 20, 40, 40)
            if key in chosen:
                pulse = 25 + round(2 * math.sin(ticks / 180))
                pygame.draw.circle(self.screen, theme.GOLD, p, pulse, 3)
            elif key == hovered:
                pygame.draw.circle(self.screen, theme.TEXT, p, 24, 1)
            if key in towers:
                self._tower(towers[key], p)
            elif key == sim.base_id:
                w.box(self.screen, pygame.Rect(p[0] - 18, p[1] - 15, 36, 30), (92, 72, 30), 7,
                      theme.GOLD, 2)
                w.text(self.screen, "★", 18, theme.GOLD, p, anchor="center")
                w.chip(self.screen, "BASE", (p[0], p[1] - 27), theme.GOLD)
            elif vertex.type == "Heliport":
                pygame.draw.circle(self.screen, theme.CARD, p, 14)
                pygame.draw.circle(self.screen, theme.PURPLE, p, 14, 2)
                w.text(self.screen, "H", 15, theme.PURPLE, p, True, "center")
            elif vertex.type == "Candidate":
                pygame.draw.circle(self.screen, theme.CARD, p, 10)
                pygame.draw.circle(self.screen, theme.BLUE, p, 10, 2)
            else:
                pygame.draw.circle(self.screen, theme.PATH, p, 7)
            if self.view == "elevated" and key not in towers and key != sim.base_id:
                w.text(self.screen, key, 11, theme.MUTED, (p[0] + 12, p[1] + 8))
            bikes = sim.motorcycle_count_at(vertex)
            if bikes:
                w.chip(self.screen, f"Moto x{bikes}", (p[0], p[1] + (46 if key in towers else 27)),
                       theme.MUTED, size=10)

        # Soldiers waiting at a non-tower position.
        groups = {}
        for soldier in sim.soldiers:
            if soldier.tower is None and not soldier.in_transit and soldier.position:
                groups.setdefault(soldier.position.id, []).append(soldier)
        for key, group in groups.items():
            p = self.high(vertices[key])
            for i, soldier in enumerate(group[:6]):
                at = (p[0] + 28 + i * 17, p[1])
                self._soldier(soldier.kind, at, soldier in (selected or []))
            if len(group) > 6:
                w.chip(self.screen, f"+{len(group) - 6}", (p[0] + 134, p[1]), theme.TEXT)

    def _tower(self, tower, p):
        body = pygame.Rect(p[0] - 20, p[1] - 17, 40, 34)
        w.box(self.screen, body, (30, 66, 108), 7, theme.BLUE, 2)
        for x in range(body.x + 3, body.right - 6, 13):
            pygame.draw.rect(self.screen, theme.BLUE, (x, body.y - 5, 8, 6))
        w.text(self.screen, tower.id, 14, theme.TEXT, p, True, "center")
        # Three slots: filled = soldier, hollow ring in gold = reserved.
        for i in range(tower.MAX_SOLDIERS):
            at = (p[0] - 15 + i * 15, p[1] + 26)
            if i < len(tower.soldiers):
                self._soldier(tower.soldiers[i].kind, at)
            else:
                pygame.draw.circle(self.screen, theme.BG, at, 6)
                reserved = i < len(tower.soldiers) + tower.reserved_slots
                pygame.draw.circle(self.screen, theme.GOLD if reserved else theme.BORDER, at, 6, 2)

    def _soldier(self, kind, at, selected=False):
        pygame.draw.circle(self.screen, theme.BG, at, 9)
        pygame.draw.circle(self.screen, theme.SOLDIER[kind], at, 7)
        w.text(self.screen, theme.SOLDIER_LETTER[kind], 10, theme.BG, at, True, "center")
        if selected:
            pygame.draw.circle(self.screen, theme.GOLD, at, 11, 2)

    def _travellers(self, sim, ticks):
        for order in sim.transit_order:
            if order.current_vertex is None:
                continue
            p = self.high(order.current_vertex)
            if order.route:
                edge = order.route[0]
                end = edge.v if edge.u is order.current_vertex else edge.u
                q = self.high(end)
                p = (p[0] + (q[0] - p[0]) * order.progress, p[1] + (q[1] - p[1]) * order.progress)
            if order.motorcycle is not None:
                for dx in (-8, 8):
                    pygame.draw.circle(self.screen, theme.TEXT, (p[0] + dx, p[1] + 8), 5, 2)
                pygame.draw.line(self.screen, theme.GOLD, (p[0] - 8, p[1] + 8), (p[0] + 8, p[1] + 8), 3)
            for i, soldier in enumerate(order.soldiers):
                self._soldier(soldier.kind, (p[0] + i * 12, p[1] - 3))
            if order.status == "waiting":
                w.chip(self.screen, "DETENIDO", (p[0], p[1] - 22), theme.RED)
        for flight in sim.helicopter_flights:
            a = self.high(flight.segment_origin)
            b = self.high(flight.segment_destination)
            t = min(1.0, flight.time_elapsed / max(flight.current_leg_time, 0.001))
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 30
            spin = 22 * abs(math.cos(ticks / 60)) + 4
            pygame.draw.ellipse(self.screen, theme.PURPLE, (x - 14, y - 8, 28, 17))
            pygame.draw.line(self.screen, theme.PURPLE, (x + 10, y), (x + 27, y - 6), 4)
            pygame.draw.line(self.screen, theme.TEXT, (x - spin, y - 12), (x + spin, y - 12), 2)
            w.chip(self.screen, f"x{len(flight.soldiers)}", (x, y - 24), theme.PURPLE)

    def _convoy(self, sim):
        machines = sim.convoy.machines
        for machine in machines:
            if not machine.is_alive() and machine.destroyed_at:
                x, y = self.ground(*machine.destroyed_at)
                x += (machine.formation_slot % 5 - 2) * 9
                pygame.draw.line(self.screen, theme.MUTED, (x - 4, y - 4), (x + 4, y + 4), 2)
                pygame.draw.line(self.screen, theme.MUTED, (x + 4, y - 4), (x - 4, y + 4), 2)
        alive = [m for m in machines if m.is_alive()]
        if not alive:
            return
        x, y = self.convoy_point(sim)
        # One compact column per machine type: icon, count and total health.
        groups = [[m for m in alive if m.kind == kind] for kind in ("tank", "truck", "robot")]
        groups = [g for g in groups if g]
        frame = pygame.Rect(0, 0, len(groups) * 30 + 6, 34)
        frame.center = (x, y)
        w.box(self.screen, frame, (58, 24, 28), 8, theme.RED, 2)
        for i, group in enumerate(groups):
            cx = frame.x + 18 + i * 30
            self._machine(group[0].kind, cx - 4, frame.y + 14)
            w.text(self.screen, len(group), 11, theme.TEXT, (cx + 8, frame.y + 11), True, "center")
            health = sum(m.hp for m in group) / sum(m.max_hp for m in group)
            w.bar(self.screen, pygame.Rect(cx - 12, frame.y + 24, 24, 4), health,
                  theme.ACCENT if health > 0.5 else theme.GOLD)
        w.chip(self.screen, f"CONVOY {len(alive)}/{len(machines)}", (x, frame.y - 9), theme.RED)

    def _machine(self, kind, x, y):
        color = (255, 150, 135)
        if kind == "tank":
            pygame.draw.rect(self.screen, color, (x - 8, y - 2, 16, 6), border_radius=3)
            pygame.draw.rect(self.screen, color, (x - 4, y - 7, 8, 6))
            pygame.draw.line(self.screen, color, (x, y - 5), (x + 10, y - 5), 2)
        elif kind == "truck":
            pygame.draw.rect(self.screen, color, (x - 9, y - 6, 11, 9))
            pygame.draw.rect(self.screen, color, (x + 3, y - 3, 6, 6))
            for dx in (-5, 5):
                pygame.draw.circle(self.screen, theme.TEXT, (x + dx, y + 3), 2)
        else:
            pygame.draw.rect(self.screen, color, (x - 5, y - 4, 10, 8), border_radius=2)
            pygame.draw.circle(self.screen, color, (x, y - 7), 3)

    def _shots(self, sim):
        if self.view == "elevated":
            return
        target = self.convoy_point(sim)
        for tower in sim.towers:
            for soldier in tower.soldiers:
                if soldier.last_shot_at is None:
                    continue
                age = sim.current_time - soldier.last_shot_at
                if 0 <= age <= 0.2:
                    color = theme.SOLDIER[soldier.kind]
                    pygame.draw.line(self.screen, color, self.high(tower.vertex), target, 2)
                    radius = 26 if soldier.kind == "artillery" else 9
                    pygame.draw.circle(self.screen, color, target, radius, 3)

    # ---- overlays ----------------------------------------------------
    def _toolbar(self, mouse):
        self.toolbar = {}
        x = theme.MAP.x + 12
        for key, label in VIEWS + (("mst", "Árbol MST"),):
            rect = pygame.Rect(x, theme.MAP.y + 10, 104, 28)
            active = self.show_mst if key == "mst" else self.view == key
            w.button(self.screen, rect, label, mouse, active, size=12,
                     accent=theme.MST if key == "mst" else theme.GOLD)
            self.toolbar[key] = rect
            x += 110 if key != "maze" else 124

    def _legend(self):
        items = (("Puente", theme.BRIDGE), ("Camino", theme.PATH), ("Ruta convoy", theme.ROUTE),
                 ("Vigilado", (74, 154, 142)), ("Peligro (P)", theme.RED), ("MST", theme.MST))
        rect = pygame.Rect(theme.MAP.x + 12, theme.MAP.bottom - 32, 600, 24)
        w.box(self.screen, rect, theme.PANEL, 8, theme.BORDER)
        x = rect.x + 12
        for label, color in items:
            pygame.draw.line(self.screen, color, (x, rect.centery), (x + 18, rect.centery), 4)
            x = w.text(self.screen, label, 11, theme.TEXT, (x + 24, rect.centery),
                       anchor="midleft").right + 16

    def _tooltip(self, sim, mouse, hovered):
        if not theme.MAP.collidepoint(mouse) or any(r.collidepoint(mouse) for r in self.toolbar.values()):
            return
        lines = []
        if hovered:
            vertex = sim.elevated.vertices[hovered]
            tower = next((t for t in sim.towers if t.vertex is vertex), None)
            names = {"Base": "Base", "Candidate": "Candidato", "Transit": "Tránsito",
                     "Heliport": "Helipuerto"}
            lines.append(f"{tower.id} · Torre ({hovered})" if tower else f"{hovered} · {names[vertex.type]}")
            if tower:
                lines.append(f"Ocupación {len(tower.soldiers)}/3 · reservas {tower.reserved_slots}")
                lines.append(f"Radio de vigilancia {vertex.vigilance_radius:g}")
                lines += [f"{s.id} {theme.SOLDIER_NAME[s.kind]} · alcance "
                          f"{s.effective_range(sim.params['beta']):g}" for s in tower.soldiers]
            lines.append(f"Motos disponibles: {sim.motorcycle_count_at(vertex)}")
        else:
            graph_edges, place = (sim.maze.get_all_edges(), self.ground) if self.view != "elevated" else ([], None)
            candidates = [(e, self.high(e.u), self.high(e.v)) for e in sim.elevated.get_all_edges()
                          if self.view != "maze"]
            candidates += [(e, place(e.u.x, e.u.y), place(e.v.x, e.v.y)) for e in graph_edges]
            for edge, a, b in candidates:
                if self._near(mouse, a, b):
                    lines = self._edge_lines(sim, edge)
                    break
        if not lines:
            return
        width = max(theme.font(12).size(line)[0] for line in lines) + 28
        rect = pygame.Rect(mouse[0] + 18, mouse[1] + 14, width, 18 * len(lines) + 14)
        rect.clamp_ip(theme.MAP)
        w.box(self.screen, rect, (8, 12, 19), 8, theme.GOLD)
        for i, line in enumerate(lines):
            w.text(self.screen, line, 12, theme.TEXT if i else theme.GOLD,
                   (rect.x + 12, rect.y + 7 + i * 18), bold=i == 0)

    @staticmethod
    def _near(point, a, b):
        p, a, b = pygame.Vector2(point), pygame.Vector2(a), pygame.Vector2(b)
        d = b - a
        if not d.length_squared():
            return False
        t = max(0.0, min(1.0, (p - a).dot(d) / d.length_squared()))
        return p.distance_to(a + d * t) <= 7

    def _edge_lines(self, sim, edge):
        ends = f"{edge.id}: {edge.u.id} ↔ {edge.v.id}"
        if hasattr(edge, "walking_time"):
            lines = [ends, f"A pie {edge.walking_time:g} s · en moto {edge.motorcycle_time:g} s"]
            if edge.is_bridge:
                lines.append(f"Puente: resistencia {edge.current_resistance}/{edge.max_resistance}")
            return lines
        time = edge.length / edge.speed
        danger = current_dangers(sim)[edge.id]
        weight = time + sim.params["alpha"] * danger
        return [ends, f"t = {time:.1f} s · P = {danger:.1f}",
                f"w = t + α·P = {weight:.1f}"]
