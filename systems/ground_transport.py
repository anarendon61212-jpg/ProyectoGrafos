"""Validate and create ground movement orders on the elevated graph."""
from algorithms.dijkstra import dijkstra, build_path
from core.weights import elevated_walking_time, elevated_motorcycle_time
from entities.orders import TransportOrder


def create_transport_order(soldiers, origin_vertex, destination, mode, elevated_graph):
    if mode not in ("walking", "motorcycle"):
        raise ValueError(f"Invalid transport mode: {mode}")
    if not isinstance(soldiers, (list, tuple)) or not soldiers:
        raise ValueError("A transport order needs at least one soldier.")
    if len({id(soldier) for soldier in soldiers}) != len(soldiers):
        raise ValueError("A soldier cannot appear twice in one order.")
    if mode == "walking" and len(soldiers) != 1:
        raise ValueError("Walking orders must carry exactly 1 soldier.")
    if mode == "motorcycle" and len(soldiers) > 2:
        raise ValueError("Motorcycle orders can carry at most 2 soldiers.")

    if origin_vertex is None or elevated_graph.vertices.get(origin_vertex.id) is not origin_vertex:
        raise ValueError("The origin is not a position in the elevated graph.")
    for soldier in soldiers:
        if soldier.position is not origin_vertex or soldier.in_transit:
            raise ValueError(f"Soldier {soldier.id} is not available at the same origin.")
        if soldier.tower is not None and soldier not in soldier.tower.soldiers:
            raise ValueError(f"Soldier {soldier.id} is missing from its assigned tower.")

    destination_tower = destination if hasattr(destination, "can_accept") else None
    destination_vertex = destination.vertex if destination_tower else destination
    if destination_vertex is None or elevated_graph.vertices.get(destination_vertex.id) is not destination_vertex:
        raise ValueError("The destination is not a position in the elevated graph.")
    if destination_tower and destination_tower.free_capacity() < len(soldiers):
        raise ValueError(f"Tower {destination_tower.id} does not have enough free capacity.")
    if destination_vertex is origin_vertex:
        raise ValueError("The origin and destination are the same position.")

    weight_fn = elevated_walking_time if mode == "walking" else elevated_motorcycle_time
    dist, prev = dijkstra(elevated_graph, origin_vertex.id, weight_fn, target_id=destination_vertex.id)
    if dist[destination_vertex.id] == float("inf"):
        raise ValueError(f"No path from {origin_vertex.id} to {destination_vertex.id}")

    route_edges = build_path(prev, destination_vertex.id)
    if not route_edges:
        raise ValueError(f"No route from {origin_vertex.id} to {destination_vertex.id}")
    # Keep the transport rule explicit here as well as in Graph.get_neighbors:
    # neither walking nor motorcycles may be assigned a broken bridge.
    blocked_edges = [edge.id for edge in route_edges if not edge.enabled]
    if blocked_edges:
        raise ValueError(f"Route contains broken bridge(s): {', '.join(blocked_edges)}")

    if destination_tower:
        destination_tower.reserved_slots += len(soldiers)
    for soldier in soldiers:
        if soldier.tower is not None:
            soldier.tower.remove_soldier(soldier)
        soldier.in_transit = True

    return TransportOrder(soldiers, route_edges, mode, destination_tower,
                          destination_vertex, origin_vertex)
