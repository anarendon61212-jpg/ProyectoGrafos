""" ground movement and bridges."""


class TransportOrder:
    def __init__(self, soldiers, route, mode, destination_tower, destination_vertex=None,
                 origin_vertex=None):

        if mode not in ("walking", "motorcycle"):
            raise ValueError(f"Invalid transport mode: {mode}")
        if mode == "walking" and len(soldiers) != 1:
            raise ValueError("Walking orders must carry exactly 1 soldier.")
        if mode == "motorcycle" and len(soldiers) > 2:
            raise ValueError("Motorcycle orders can carry at most 2 soldiers.")

        self.soldiers = soldiers
        self.route = route
        self.mode = mode
        self.destination_tower = destination_tower
        self.destination_vertex = destination_vertex or destination_tower.vertex
        self.current_vertex = origin_vertex
        self.progress = 0.0
        self.status = "moving"
        self.blocked_by_bridge = False
        self.reserved_slots = len(soldiers) if destination_tower else 0
        self.motorcycle = None

    def is_finished(self):
        return self.status == "finished"

    def __repr__(self):
        return f"TransportOrder({self.mode}, {len(self.soldiers)} soldiers, progress={self.progress:.2f})"
    
class HelicopterOrder:
    def __init__(self, soldiers, origin_vertex, destination_vertex, flight_time,
                 distribution_legs, return_time):
        self.soldiers = soldiers
        self.origin = origin_vertex
        self.destination = destination_vertex
        self.flight_time = flight_time
        self.time_elapsed = 0.0
        self.status = "flying"
        self.distribution_legs = distribution_legs
        self.return_time = return_time
        self.returning = False
        self.leg_index = -1
        self.current_leg_time = flight_time
        self.distribution_complete = False
        self.segment_origin = origin_vertex
        self.segment_destination = destination_vertex

    def is_finished(self):
        return self.status == "finished"
