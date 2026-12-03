import math

from algorithms.dijkstra import dijkstra, build_path
from core.weights import convoy_weight
from systems.danger import danger_map
from entities.convoy import Convoy
from systems.economy import Economy
from entities.helicopter import Helicopter
from systems.ground_transport import create_transport_order
from algorithms.mst import kruskal_mst
from systems.tower_planner import plan_towers
from entities.towers import Tower
from core.weights import elevated_walking_time
from entities.orders import HelicopterOrder
from systems.air_transport import distribute_soldiers

class Simulation:
    def __init__(self, scenario_data):
        self.params = scenario_data["params"]
        self.elevated = scenario_data["elevated"]
        self.maze = scenario_data["maze"]
        self.base_id = scenario_data["base_id"]
        self.entry_id = scenario_data["entry_id"]
        self.exit_id = scenario_data["exit_id"]
        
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
        self.soldier_counter = 0
        
        self.convoy = Convoy(scenario_data["convoy"])
        self.convoy.current_vertex = self.entry_id
        
        self.towers = []
        self.soldiers = []
        self.transit_order = []
        self.helicopter_flights = []
        self._plan_initial_towers()

    def _plan_initial_towers(self):
        """Calcula el MST y elige las torres iniciales (Sección 4)."""
        tree_edges, _ = kruskal_mst(self.elevated, self.base_id, elevated_walking_time)
        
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
        
        chosen_ids, _, _ = plan_towers(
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
        
        for i, vid in enumerate(chosen_ids):
            vertex = self.elevated.vertices[vid]
            tower = Tower(f"T{i+1}", vertex)
            self.towers.append(tower)
            
    def request_helicopter_transport(self, soldiers, destination_vertex):
        """Inicia un vuelo en helicóptero (Sección 9)."""
        try:
            # Validaciones
            if not self.helicopter.can_fly():
                raise ValueError("No hay usos disponibles para el helicóptero.")
                
            cost = self.helicopter.cost
            if self.economy.available < cost:
                raise ValueError("No hay presupuesto para el helicóptero.")
                
            if len(soldiers) > 4:
                raise ValueError("El helicóptero solo puede llevar 4 soldados.")
                
            # Cobrar y calcular tiempo
            self.economy.spent += cost # O usar economy.reserve_funds
            origin = soldiers[0].position
            flight_time = self.helicopter.fly(soldiers, origin, destination_vertex)
            
            # Marcar soldados en tránsito
            for soldier in soldiers:
                if soldier.tower is not None:
                    soldier.tower.remove_soldier(soldier)
                soldier.in_transit = True
                
            # Crear la orden de vuelo
            order = HelicopterOrder(soldiers, origin, destination_vertex, flight_time)
            self.helicopter_flights.append(order)
            return True
            
        except ValueError as e:
            print(f"Error al enviar helicóptero: {e}")
            return False

    def update(self, dt):
        """Avanza el reloj de la simulación."""
        if self.is_game_over:
            return

        self.current_time += dt

        self._update_bridges()
        self._update_soldiers(dt)
        self._update_combat(dt)
        self._update_convoy(dt)
        self._update_helicopter_flights(dt)
        self._check_game_over()
        
    def _update_helicopter_flights(self, dt):
        """Avanza los vuelos de helicóptero."""
        for flight in list(self.helicopter_flights):
            flight.time_elapsed += dt
            
            if flight.is_finished():
                _, leftover = distribute_soldiers(
                    flight.soldiers, flight.destination, self.towers
                )
                
                for soldier in leftover:
                    soldier.position = self.elevated.vertices[self.base_id]
                    soldier.in_transit = False
                    
                self.helicopter_flights.remove(flight)


    def _update_bridges(self):
        for edge in self.elevated.get_all_edges():
            if edge.is_bridge and not edge.enabled:
                if self.current_time >= edge.rebuild_at:
                    edge.enabled = True
                    edge.current_resistance = edge.max_resistance
                    edge.rebuild_at = None

    def _update_soldiers(self, dt):
        for order in list(self.transit_order):
            if order.status != "moving":
                continue
            
            edge = order.route[0]
            
            if order.mode == "walking":
                order.progress += dt / edge.walking_time
            elif order.mode == "motorcycle":
                order.progress += dt / edge.motorcycle_time
            else:
                raise ValueError(f"Error: {order.mode}")
            
            if order.progress >= 1.0:
                order.progress = 0.0
                order.route.pop(0)
                
                if (order.mode == "motorcycle" and edge.is_bridge):
                    edge.current_resistance -= 1
                    if edge.current_resistance <= 0:
                        edge.enabled = False
                        edge.rebuild_at = self.current_time + edge.rebuild_time
                        
                if not order.route:
                    if order.destination_tower:
                        # Convert the reserved slots into occupied slots before
                        # add_soldier checks capacity for each arriving unit.
                        order.destination_tower.reserved_slots -= len(order.soldiers)
                        for soldier in order.soldiers:
                            order.destination_tower.add_soldier(soldier)
                    else:
                        for soldier in order.soldiers:
                            soldier.position = order.destination_vertex
                            soldier.in_transit = False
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
                    
                tx = tower.vertex.x
                ty = tower.vertex.y
                distancia = math.hypot(tx - cx, ty - cy)
                
                rango_efectivo = soldier.effective_range(self.params["beta"])
                if distancia <= rango_efectivo:
                    danio_este_frame = soldier.damage * soldier.frequency * dt
                    
                    target = self.convoy.get_first_alive()
                    if target:
                        target.hp -= danio_este_frame
                        if target.hp <= 0:
                            target.hp = 0
                            self.economy.add_reward(target.reward)

    def _update_convoy(self, dt):
        """Sección 6: Navegación reactiva del convoy."""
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

    def _decide_convoy_route(self):
        """Sección 6: Elegir el mejor camino desde el nodo actual."""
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
                first_edge.enabled = False
                dist_alt, prev_alt = dijkstra(self.maze, self.convoy.current_vertex, weight_fn, self.exit_id)
                if dist_alt[self.exit_id] != float("inf"):
                    new_route = build_path(prev_alt, self.exit_id)
                first_edge.enabled = True 
                
        self.convoy.route = new_route

    def buy_soldier(self, kind):
        """Compra un soldado y lo sitúa en la base."""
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
        """Mueve soldados por tierra."""
        try:
            origin_vertex = soldiers[0].position 
            
            order = create_transport_order(
                soldiers, origin_vertex, destination, mode, self.elevated
            )
            self.transit_order.append(order)
            return True
        except ValueError as e:
            print(f"Error al transportar: {e}")
            return False


    def _check_game_over(self):
        """Sección 11: Condiciones de victoria y derrota."""
        if self.is_game_over:
            return

        if self.convoy.is_defeated():
            self.is_game_over = True
            self.result = "win"
        elif self.convoy.current_vertex == self.exit_id:
            self.is_game_over = True
            self.result = "lose"
        elif self.current_time >= self.params["max_time"]:
            self.is_game_over = True
            self.result = "win"
