""" ground movement and bridges."""


class TransportOrder:
    def __init__(self, soldiers, route, mode, destination_tower):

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
        self.progress = 0.0
        self.status = "moving"

    def is_finished(self):
        return self.status == "finished"

    def __repr__(self):
        return f"TransportOrder({self.mode}, {len(self.soldiers)} soldiers, progress={self.progress:.2f})"