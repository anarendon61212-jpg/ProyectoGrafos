"""Capacity-aware helicopter distribution planning."""
import math


def plan_distribution(soldiers, destination, towers):
    """Reserve as many soldiers as possible, nearest tower first, then by id."""
    remaining = len(soldiers)
    reservations = []
    current = destination
    unvisited = list(towers)
    while remaining and unvisited:
        # Reorder the remaining towers after each drop-off.
        unvisited.sort(key=lambda tower: (
            math.hypot(tower.vertex.x - current.x, tower.vertex.y - current.y),
            str(tower.id),
        ))
        tower = unvisited.pop(0)
        departing = sum(1 for soldier in soldiers if soldier.tower is tower)
        available = tower.free_capacity() + departing
        count = min(remaining, available)
        if count:
            reservations.append((tower, count))
            remaining -= count
            current = tower.vertex
    return reservations


def distribute_soldiers(soldiers, reservations):
    """Commit previously reserved spaces and return soldiers without a slot."""
    remaining = list(soldiers)
    for tower, count in reservations:
        group = remaining[:count]
        remaining = remaining[count:]
        tower.reserved_slots -= count
        for soldier in group:
            tower.add_soldier(soldier)
    return remaining
