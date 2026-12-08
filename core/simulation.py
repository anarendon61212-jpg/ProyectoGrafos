import math

from algorithms.dijkstra import dijkstra, build_path
from core.weights import convoy_weight
from systems.danger import danger_map
from entities.convoy import Convoy
from systems.economy import Economy
from entities.helicopter import Helicopter
from entities.motorcycle import Motorcycle
from systems.ground_transport import create_transport_order
from algorithms.mst import kruskal_mst
from systems.tower_planner import plan_towers
from entities.towers import Tower
from core.weights import elevated_walking_time, elevated_motorcycle_time
from entities.orders import HelicopterOrder
from systems.air_transport import plan_distribution

class Simulation:
    def __init__(self, scenario_data):
        self.params = scenario_data["params"]
        self.elevated = scenario_data["elevated"]
        self.maze = scenario_data["maze"]
        self.base_id = scenario_data["base_id"]
        self.entry_id = scenario_data["entry_id"]
        self.exit_id = scenario_data["exit_id"]
        self.initial_shortest_path = scenario_data.get("initial_shortest_path", [])
        self.initial_shortest_time = scenario_data.get("initial_shortest_time", 0.0)
        
        self.current_time = 0.0
        self.is_game_over = False
        self.result = None
        
        self.economy = Economy(self.params["budget"])
        self.helicopter = Helicopter(
            "H1", 
            self.params["helicopter_speed"], 
            self.params["helicopter_cost"], 
            self.params["helicopter_max_uses"]
        )
        self.motorcycles = []
        motorcycle_stock = scenario_data.get("motorcycles", {self.base_id: 1})
        for vertex_id, count in motorcycle_stock.items():
            for index in range(count):
                self.motorcycles.append(Motorcycle(
                    f"MC-{vertex_id}-{index + 1}", self.elevated.vertices[vertex_id]
                ))
        self.soldier_counter = 0
        
        self.convoy = Convoy(scenario_data["convoy"])
        self.convoy.current_vertex = self.entry_id
        
        self.towers = []
        self.soldiers = []
        self.transit_order = []
        self.helicopter_flights = []
        self.last_transport_error = None
        self.mst_edges = []
        self.covered_corridor_ids = set()
        self.coverage_ratio = 0.0
        self._plan_initial_towers()

    def _plan_initial_towers(self):
        """Build the MST and select the initial tower positions."""
        tree_edges, _ = kruskal_mst(self.elevated, self.base_id, elevated_walking_time)
        self.mst_edges = tree_edges
        
        candidate_ids = []
        vigilance_radii = {}
        
        for vid, vertex in self.elevated.vertices.items():
            if vertex.type == "Candidate":
                candidate_ids.append(vid)
                vigilance_radii[vid] = vertex.vigilance_radius
                
        if not candidate_ids:
            return

        k_max = self.params["K"]
        d0 = self.params["D0"]
        
        chosen_ids, covered_length, total_length = plan_towers(
            elevated_graph=self.elevated,
            maze_graph=self.maze,
            base_id=self.base_id,
            candidate_ids=candidate_ids,
            vigilance_radii=vigilance_radii,
            tree_edges=tree_edges,
            weight_fn=elevated_walking_time,
            K=k_max,
            D0=d0
        )
        self.coverage_ratio = covered_length / total_length if total_length else 0.0
        for tower_id in chosen_ids:
            vertex = self.elevated.vertices[tower_id]
            radius = vigilance_radii[tower_id]
            for edge in self.maze.get_all_edges():
                midpoint_x = (edge.u.x + edge.v.x) / 2.0
                midpoint_y = (edge.u.y + edge.v.y) / 2.0
                if math.hypot(midpoint_x - vertex.x, midpoint_y - vertex.y) <= radius:
                    self.covered_corridor_ids.add(edge.id)
        
        for i, vid in enumerate(chosen_ids):
            vertex = self.elevated.vertices[vid]
            tower = Tower(f"T{i+1}", vertex, self.params.get("tower_height", 0.0))
            self.towers.append(tower)
            
    def request_helicopter_transport(self, soldiers, destination_vertex):
        """Start a helicopter transport operation."""
        try:
            if not self.helicopter.can_fly():
                raise ValueError("No hay usos disponibles para el helicóptero.")
            if not isinstance(soldiers, (list, tuple)) or not soldiers or len(soldiers) > 4:
                raise ValueError("El helicóptero solo puede llevar 4 soldados.")
            if len({id(soldier) for soldier in soldiers}) != len(soldiers):
                raise ValueError("La lista contiene soldados repetidos.")
            if any(soldier not in self.soldiers or soldier.in_transit or soldier.position is None
                   for soldier in soldiers):
                raise ValueError("Todos los soldados deben estar disponibles en una posición.")
            origin = soldiers[0].position
            if not hasattr(origin, "id") or self.elevated.vertices.get(origin.id) is not origin:
                raise ValueError("El origen debe pertenecer al grafo elevado.")
            if any(soldier.position is not origin for soldier in soldiers):
                raise ValueError("Todos los soldados deben estar en la misma posición.")
            if any(soldier.tower is not None and soldier not in soldier.tower.soldiers
                   for soldier in soldiers):
                raise ValueError("La ocupación actual de una torre no coincide con el soldado.")
            if (not hasattr(destination_vertex, "id")
                    or self.elevated.vertices.get(destination_vertex.id) is not destination_vertex):
                raise ValueError("El destino debe pertenecer al grafo elevado.")
            if origin is destination_vertex:
                raise ValueError("El origen y el destino del vuelo deben ser distintos.")
            if self.economy.available < self.helicopter.cost:
                raise ValueError("No hay presupuesto para el helicóptero.")

            # Plan every stop before reserving slots for incoming passengers.
            reservations = plan_distribution(soldiers, destination_vertex, self.towers)
            current_position = destination_vertex
            distribution_legs = []
            for tower, count in reservations:
                leg_time = self.helicopter.flight_duration(current_position, tower.vertex)
                distribution_legs.append((tower, count, leg_time))
                current_position = tower.vertex
            return_time = self.helicopter.flight_duration(
                current_position, self.elevated.vertices[self.base_id]
            )
            flight_time = self.helicopter.flight_duration(origin, destination_vertex)
            for tower, count in reservations:
                tower.reserved_slots += count
            self.helicopter.fly(soldiers, origin, destination_vertex)
            for soldier in soldiers:
                if soldier.tower is not None:
                    soldier.tower.remove_soldier(soldier)
                soldier.in_transit = True
            # Funds stay reserved until the whole operation ends.
            self.economy.reserve_funds(self.helicopter.cost)
            order = HelicopterOrder(
                soldiers, origin, destination_vertex, flight_time, distribution_legs, return_time
            )
            self.helicopter_flights.append(order)
            return True
        except (ValueError, AttributeError, TypeError) as e:
            print(f"Error al enviar helicóptero: {e}")
            return False

    def update(self, dt):
        """Advance the logical simulation clock."""
        if self.is_game_over:
            return

        self.current_time += dt

        self._update_bridges()
        self._update_soldiers(dt)
        # Resolve attacks before checking whether the convoy reaches the exit.
        self._update_combat(dt)
        self._update_convoy(dt)
        self._update_helicopter_flights(dt)
        self._check_game_over()
        
    def _update_helicopter_flights(self, dt):
        """Advance each flight, distribution stop, and return leg."""
        for flight in list(self.helicopter_flights):
            remaining_dt = dt
            while flight in self.helicopter_flights:
                needed = max(0.0, flight.current_leg_time - flight.time_elapsed)
                used = min(remaining_dt, needed)
                flight.time_elapsed += used
                remaining_dt -= used
                if flight.time_elapsed < flight.current_leg_time:
                    break

                if flight.returning:
                    for soldier in flight.soldiers:
                        soldier.position = self.elevated.vertices[self.base_id]
                        soldier.in_transit = False
                    # Operation completed: turn the reservation into spending.
                    self.economy.release_reserved_funds(self.helicopter.cost)
                    self.economy.spent += self.helicopter.cost
                    flight.status = "finished"
                    self.helicopter_flights.remove(flight)
                    break

                if flight.leg_index == -1:
                    flight.leg_index = 0
                    flight.segment_origin = flight.destination
                else:
                    tower, count, _ = flight.distribution_legs[flight.leg_index]
                    group = flight.soldiers[:count]
                    flight.soldiers = flight.soldiers[count:]
                    tower.reserved_slots -= count
                    for soldier in group:
                        tower.add_soldier(soldier)
                    flight.segment_origin = tower.vertex
                    flight.leg_index += 1

                if flight.leg_index < len(flight.distribution_legs):
                    tower, _, leg_time = flight.distribution_legs[flight.leg_index]
                    flight.segment_destination = tower.vertex
                    flight.current_leg_time = leg_time
                    flight.status = "distributing"
                else:
                    flight.distribution_complete = True
                    flight.returning = True
                    flight.segment_destination = self.elevated.vertices[self.base_id]
                    flight.current_leg_time = flight.return_time
                    flight.status = "returning"
                flight.time_elapsed = 0.0
                if remaining_dt <= 0 and flight.current_leg_time > 0:
                    break


    def _update_bridges(self):
        for edge in self.elevated.get_all_edges():
            if edge.is_bridge and not edge.enabled:
                if self.current_time >= edge.rebuild_at:
                    edge.enabled = True
                    edge.current_resistance = edge.max_resistance
                    edge.rebuild_at = None
                    edge.workers_on_rebuild = 0

    def _update_soldiers(self, dt):
        for order in list(self.transit_order):
            remaining_dt = dt
            while order in self.transit_order:
                if not order.route:
                    if order.status == "waiting":
                        self._reroute_transport(order)
                        if order.status == "waiting":
                            break
                    else:
                        self._finish_transport(order)
                        break
                edge = order.route[0]
                if not edge.enabled and order.progress <= 0.0:
                    # An order that has not entered a closed bridge must find
                    # another route (or wait for the bridge to be rebuilt).
                    # Orders already on the segment are allowed to finish it.
                    self._reroute_transport(order)
                    if order.status == "waiting" or not order.route:
                        break
                    edge = order.route[0]

                order.status = "moving"
                duration = edge.walking_time if order.mode == "walking" else edge.motorcycle_time
                time_to_vertex = duration * (1.0 - order.progress)
                used = min(remaining_dt, time_to_vertex)
                order.progress += used / duration
                remaining_dt -= used
                if order.progress < 1.0:
                    break

                order.progress = 0.0
                order.current_vertex = edge.v if edge.u is order.current_vertex else edge.u
                order.route.pop(0)
                if order.mode == "motorcycle" and edge.is_bridge and edge.enabled:
                    # The bridge is worn by each motorcycle that completes a
                    # crossing, regardless of how many soldiers it carries.
                    edge.current_resistance = max(0, edge.current_resistance - 1)
                    if edge.current_resistance <= 0:
                        edge.enabled = False
                        edge.rebuild_at = self.current_time + edge.rebuild_time
                        edge.workers_on_rebuild = edge.rebuild_workers
                if not order.route:
                    self._finish_transport(order)
                    break
                if remaining_dt <= 0:
                    break

    def _reroute_transport(self, order):
        dist, prev = dijkstra(
            self.elevated, order.current_vertex.id,
            elevated_walking_time if order.mode == "walking" else elevated_motorcycle_time,
            order.destination_vertex.id,
        )
        if dist[order.destination_vertex.id] == float("inf"):
            order.route = []
            order.status = "waiting"
            order.blocked_by_bridge = True
            return
        order.route = build_path(prev, order.destination_vertex.id)
        if any(not edge.enabled for edge in order.route):
            order.route = []
            order.status = "waiting"
            order.blocked_by_bridge = True
            return
        order.blocked_by_bridge = False
        order.status = "moving" if order.route else "waiting"

    def _finish_transport(self, order):
        if order.motorcycle is not None:
            order.motorcycle.position = order.destination_vertex
            order.motorcycle.in_transit = False
        if order.destination_tower:
            order.destination_tower.reserved_slots -= order.reserved_slots
            order.reserved_slots = 0
            for soldier in order.soldiers:
                order.destination_tower.add_soldier(soldier)
        else:
            for soldier in order.soldiers:
                soldier.position = order.destination_vertex
                soldier.in_transit = False
        order.status = "finished"
        self.transit_order.remove(order)

    def _get_convoy_position(self):
        if not self.convoy.route:
            v = self.maze.vertices[self.convoy.current_vertex]
            return v.x, v.y
            
        edge = self.convoy.route[0]
        
        if edge.u.id == self.convoy.current_vertex:
            x1, y1 = edge.u.x, edge.u.y
            x2, y2 = edge.v.x, edge.v.y
        else:
            x1, y1 = edge.v.x, edge.v.y
            x2, y2 = edge.u.x, edge.u.y
        
        x_actual = x1 + (x2 - x1) * self.convoy.transit_progress
        y_actual = y1 + (y2 - y1) * self.convoy.transit_progress
        
        return x_actual, y_actual

    def _update_combat(self, dt):
        if self.convoy.is_defeated():
            return
        
        cx, cy = self._get_convoy_position()

        for tower in self.towers:
            for soldier in tower.soldiers:
                if not soldier.can_attack():
                    continue

                soldier.attack_cooldown = max(0.0, soldier.attack_cooldown - dt)
                    
                tx = tower.vertex.x
                ty = tower.vertex.y
                distancia = math.hypot(tx - cx, ty - cy)
                
                rango_efectivo = soldier.effective_range(self.params["beta"])
                if distancia <= rango_efectivo and soldier.attack_cooldown <= 1e-9:
                    damage = soldier.damage
                    
                    alive = [machine for machine in self.convoy.machines if machine.is_alive()]
                    if not alive:
                        continue
                    soldier.last_shot_at = self.current_time
                    # The machines share a position, so every survivor is in range.
                    if soldier.kind == "artillery":
                        for target in alive:
                            self._damage_machine(target, damage, (cx, cy))
                    else:
                        target = min(alive, key=lambda machine: (machine.hp, machine.id))
                        self._damage_machine(target, damage, (cx, cy))
                    soldier.attack_cooldown = 1.0 / soldier.frequency

    def _damage_machine(self, machine, damage, position=None):
        if not machine.is_alive():
            return
        machine.hp = max(0.0, machine.hp - damage)
        if machine.hp == 0:
            machine.destroyed_at = position if position is not None else self._get_convoy_position()
            self.economy.add_reward(machine.reward)

    def _update_convoy(self, dt):
        """Recalculate and advance the convoy's route."""
        if self.convoy.is_defeated():
            return

        if not self.convoy.route:
            self._decide_convoy_route()
            return

        current_edge = self.convoy.route[0]
        travel_time = current_edge.length / current_edge.speed
        
        self.convoy.transit_progress += dt / travel_time
        
        if self.convoy.transit_progress >= 1.0:
            self.convoy.transit_progress = 0.0
            
            if current_edge.u.id == self.convoy.current_vertex:
                next_vertex = current_edge.v.id
            else:
                next_vertex = current_edge.u.id
                
            self.convoy.previous_vertex = self.convoy.current_vertex
            self.convoy.current_vertex = next_vertex
            self.convoy.route.pop(0)
            
            if self.convoy.current_vertex == self.exit_id:
                self.is_game_over = True
                self.result = "lose"
            else:
                # Keep only the corridor currently being traversed; the next
                # update must recalculate danger and choose a fresh route here.
                self.convoy.route = []

    def _decide_convoy_route(self):
        """Choose the lowest-cost route from the current vertex."""
        active_soldiers = []
        for tower in self.towers:
            active_soldiers.extend(tower.soldiers)
            
        dangers = danger_map(self.maze, active_soldiers, self.params["beta"])
        
        alpha = self.params["alpha"]
        def weight_fn(edge):
            return convoy_weight(edge, dangers, alpha)
            
        dist, prev = dijkstra(self.maze, self.convoy.current_vertex, weight_fn, self.exit_id)
        
        if dist[self.exit_id] == float("inf"):
            return
            
        new_route = build_path(prev, self.exit_id)
        
        if new_route and self.convoy.previous_vertex is not None:
            first_edge = new_route[0]
            goes_back = False
            
            if first_edge.u.id == self.convoy.current_vertex and first_edge.v.id == self.convoy.previous_vertex:
                goes_back = True
            elif first_edge.v.id == self.convoy.current_vertex and first_edge.u.id == self.convoy.previous_vertex:
                goes_back = True
                
            if goes_back:
                # Try an alternative before accepting an immediate return.
                first_edge.enabled = False
                dist_alt, prev_alt = dijkstra(self.maze, self.convoy.current_vertex, weight_fn, self.exit_id)
                if dist_alt[self.exit_id] != float("inf"):
                    new_route = build_path(prev_alt, self.exit_id)
                first_edge.enabled = True 
                
        self.convoy.route = new_route

    def buy_soldier(self, kind):
        """Buy a soldier and place it at the base."""
        try:
            self.soldier_counter += 1
            new_id = f"S{self.soldier_counter}"
            
            soldier = self.economy.buy_soldier(kind, new_id, self.elevated.vertices[self.base_id])
            self.soldiers.append(soldier)
            return True
        except ValueError as e:
            print(f"Error al comprar: {e}")
            return False

    def request_transport(self, soldiers, destination, mode):
        """Create a validated ground transport order."""
        self.last_transport_error = None
        try:
            if not isinstance(soldiers, (list, tuple)) or not soldiers:
                raise ValueError("Selecciona al menos un soldado.")
            if any(soldier not in self.soldiers for soldier in soldiers):
                raise ValueError("El transporte contiene un soldado ajeno a la simulación.")
            if hasattr(destination, "can_accept") and destination not in self.towers:
                raise ValueError("La torre de destino no pertenece a esta simulación.")
            origin_vertex = soldiers[0].position
            motorcycle = None
            if mode == "motorcycle":
                motorcycle = self.available_motorcycle_at(origin_vertex)
                if motorcycle is None:
                    vertex_id = getattr(origin_vertex, "id", "origen")
                    raise ValueError(f"No hay una moto disponible en {vertex_id}.")
            order = create_transport_order(
                soldiers, origin_vertex, destination, mode, self.elevated
            )
            if motorcycle is not None:
                motorcycle.in_transit = True
                order.motorcycle = motorcycle
            self.transit_order.append(order)
            return True
        except (ValueError, AttributeError, IndexError) as e:
            self.last_transport_error = str(e)
            print(f"Error al transportar: {e}")
            return False

    def available_motorcycle_at(self, vertex):
        return next((motorcycle for motorcycle in self.motorcycles
                     if not motorcycle.in_transit and motorcycle.position is vertex), None)

    def motorcycle_count_at(self, vertex):
        return sum(1 for motorcycle in self.motorcycles
                   if not motorcycle.in_transit and motorcycle.position is vertex)


    def _check_game_over(self):
        """Check elimination, escape, and resistance-time outcomes."""
        if self.is_game_over:
            return

        if self.convoy.is_defeated():
            self.is_game_over = True
            self.result = "win_elimination"
        elif self.convoy.current_vertex == self.exit_id:
            self.is_game_over = True
            self.result = "lose"
        elif self.current_time >= self.params["max_time"]:
            self.is_game_over = True
            self.result = "win_resistance"
