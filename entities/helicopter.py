"""Helicopter entity and flight logic.
Transports up to 4 soldiers"""
import math


class Helicopter:
    def __init__(self, helicopter_id, speed, cost, max_uses):
        if speed <= 0 or cost < 0 or max_uses < 0:
            raise ValueError("Invalid helicopter configuration.")
        self.id = helicopter_id
        self.speed = speed
        self.cost = cost
        self.max_uses = max_uses
        self.uses_left = max_uses

    def can_fly(self):
        return self.uses_left > 0

    def flight_duration(self, origin_vertex, destination_vertex):
        dx = destination_vertex.x - origin_vertex.x
        dy = destination_vertex.y - origin_vertex.y
        distance = math.hypot(dx, dy)
        return distance / self.speed

    def fly(self, soldiers, origin_vertex, destination_vertex):
        if not soldiers or len(soldiers) > 4:
            raise ValueError("Helicopter can only carry up to 4 soldiers.")
        if not self.can_fly():
            raise ValueError(f"Helicopter {self.id} has no uses left.")
            
        self.uses_left -= 1
        return self.flight_duration(origin_vertex, destination_vertex)
