"""Air transport logic.
Handles distributing soldiers to towers when a helicopter arrives."""
import math


def distribute_soldiers(soldiers, current_vertex, available_towers):

    sorted_towers = sorted(
        available_towers,
        key=lambda t: math.hypot(t.vertex.x - current_vertex.x, t.vertex.y - current_vertex.y)
    )

    leftover = list(soldiers)
    
    for tower in sorted_towers:
        if not leftover:
            break
            
    for tower in sorted_towers:
        if not leftover:
            break
            
        # Use the tower's own validation method
        while leftover and tower.can_accept(leftover[0]):
            soldier = leftover.pop(0)
            tower.add_soldier(soldier)
            
    return len(soldiers) - len(leftover), leftover