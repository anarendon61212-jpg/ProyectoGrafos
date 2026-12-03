"""Economy and purchasing system.
Manages the budget, distinguishes between available and reserved funds,
and handles buying soldiers from the base.
"""
from entities.soldiers import SOLDIER_STATS


class Economy:
    def __init__(self, initial_budget):
        self.total_budget = initial_budget
        self.spent = 0
        self.reserved = 0

    @property
    def available(self):
        return self.total_budget - self.spent - self.reserved

    def add_reward(self, amount):
        self.total_budget += amount

    def reserve_funds(self, amount):
        if amount > self.available:
            raise ValueError(f"Cannot reserve {amount}. Only {self.available} available.")
        self.reserved += amount

    def release_reserved_funds(self, amount):
        self.reserved -= amount

    def buy_soldier(self, soldier_kind, soldier_id, base_vertex):

        if soldier_kind not in SOLDIER_STATS:
            raise ValueError(f"Unknown soldier type: {soldier_kind}")
            
        cost = SOLDIER_STATS[soldier_kind]["cost"]
        
        if cost > self.available:
            raise ValueError(f"Not enough budget to buy {soldier_kind}. Needs {cost}, has {self.available}.")
            
        from entities.soldiers import Soldier
   
        self.spent += cost
        
        new_soldier = Soldier(soldier_id, soldier_kind)
        new_soldier.position = base_vertex # Starts at the base
        
        return new_soldier