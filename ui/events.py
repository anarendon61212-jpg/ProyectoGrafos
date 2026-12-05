"""Turns state changes into readable log lines (read-only over the simulation)."""
from ui import theme


class EventWatcher:
    def __init__(self, sim):
        self.bridges = {e.id: e.enabled for e in sim.elevated.get_all_edges()}
        self.alive = {m.id for m in sim.convoy.machines if m.is_alive()}
        self.orders = []
        self.flights = []
        self.heading = None
        self.finished = False

    def poll(self, sim):
        found = []
        for edge in sim.elevated.get_all_edges():
            if self.bridges[edge.id] != edge.enabled:
                self.bridges[edge.id] = edge.enabled
                if edge.enabled:
                    found.append((f"Puente {edge.id} reconstruido: vuelve a las búsquedas de ruta.", theme.ACCENT))
                else:
                    found.append((f"Puente {edge.id} destruido: las motos agotaron su resistencia. "
                                  f"Se reconstruye en {edge.rebuild_time:g} s.", theme.RED))
        for machine in sim.convoy.machines:
            if machine.id in self.alive and not machine.is_alive():
                self.alive.discard(machine.id)
                found.append((f"{theme.MACHINE_NAME[machine.kind]} destruido: +${machine.reward}.", theme.GOLD))
        for order in self.orders:
            if order not in sim.transit_order:
                names = ", ".join(s.id for s in order.soldiers)
                found.append((f"{names} llegó a {order.destination_vertex.id}.", theme.TEXT))
        self.orders = list(sim.transit_order)
        for flight in self.flights:
            if flight not in sim.helicopter_flights:
                found.append(("El helicóptero terminó su operación.", theme.TEXT))
        self.flights = list(sim.helicopter_flights)
        if sim.convoy.route:
            edge = sim.convoy.route[0]
            start = sim.convoy.current_vertex
            target = edge.v.id if edge.u.id == start else edge.u.id
            if (start, target) != self.heading:
                self.heading = (start, target)
                found.append((f"Convoy en {start}: toma {edge.id} hacia {target} "
                              "(menor costo tiempo + peligro).", theme.ROUTE))
        if sim.is_game_over and not self.finished:
            self.finished = True
            found.append(("Fin de la partida.", theme.GOLD))
        return found
