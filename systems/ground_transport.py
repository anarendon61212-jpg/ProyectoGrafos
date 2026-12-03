"""Plans walking and motorcycle orders between towers or from the base."""
from algorithms.dijkstra import dijkstra, build_path
from core.weights import elevated_walking_time, elevated_motorcycle_time
from entities.orders import TransportOrder


def create_transport_order(soldiers, origin_vertex, destination_tower, mode, elevated_graph):

    if mode == "walking" and len(soldiers) != 1:
        raise ValueError("Walking orders must carry exactly 1 soldier.")
    if mode == "motorcycle" and len(soldiers) > 2:
        raise ValueError("Motorcycle orders can carry at most 2 soldiers.")

    for soldier in soldiers:
        if soldier.position is None:
            raise ValueError(f"Soldier {soldier.id} is not on the map.")

    for soldier in soldiers:
        if not destination_tower.can_accept(soldier):
            raise ValueError(f"Tower {destination_tower.id} cannot accept more soldiers.")

    weight_fn = elevated_walking_time if mode == "walking" else elevated_motorcycle_time
    dist, prev = dijkstra(
        elevated_graph,
        origin_vertex.id,
        weight_fn,
        target_id=destination_tower.vertex.id,
    )

    if dist[destination_tower.vertex.id] == float("inf"):
        raise ValueError(f"No path from {origin_vertex.id} to {destination_tower.vertex.id}")

    route_edges = build_path(prev, destination_tower.vertex.id)
    if not route_edges:
        raise ValueError(f"Empty route from {origin_vertex.id} to {destination_tower.vertex.id}")

    destination_tower.reserved_slots += len(soldiers)

    for soldier in soldiers:
        if soldier.tower is not None:
            soldier.tower.remove_soldier(soldier)
        soldier.in_transit = True
    
    order = TransportOrder(soldiers, route_edges, mode, destination_tower)
    return order