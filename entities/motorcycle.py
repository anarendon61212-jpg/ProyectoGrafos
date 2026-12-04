"""A finite motorcycle that travels with one ground transport order."""


class Motorcycle:
    def __init__(self, motorcycle_id, position):
        self.id = motorcycle_id
        self.position = position
        self.in_transit = False
