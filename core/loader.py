"""Load scenario JSON files and build the two graphs (elevated and maze)."""
import json
import math

from core.graph import (
    Graph,
    ElevatedVertex,
    ElevatedEdge,
    MazeVertex,
    MazeEdge,
)


def load_scenario(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    _validate_scenario_shape(data)

    elevated = _build_elevated(data["elevated_graph"])
    maze = _build_maze(data["maze_graph"])

    base_id = _find_single_vertex(elevated, lambda v: v.is_base, "base")
    entry_id = _find_single_vertex(maze, lambda v: v.is_entry, "entry")
    exit_id = _find_single_vertex(maze, lambda v: v.is_exit, "exit")
    if entry_id == exit_id:
        raise ValueError("Maze entry and exit must be different vertices.")

    from algorithms.dijkstra import dijkstra, build_path
    from core.weights import maze_time
    distances, previous = dijkstra(maze, entry_id, maze_time, exit_id)
    if distances[exit_id] == float("inf"):
        raise ValueError("The maze has no initial route from entry to exit.")

    return {
        "metadata": data.get("metadata", {}),
        "params": data["params"],
        "elevated": elevated,
        "maze": maze,
        "convoy": data["convoy"],
        "motorcycles": data.get("motorcycles", {base_id: 1}),
        "base_id": base_id,
        "entry_id": entry_id,
        "exit_id": exit_id,
        "initial_shortest_path": build_path(previous, exit_id),
        "initial_shortest_time": distances[exit_id],
    }


def _build_elevated(graph_data):
    """Build the elevated graph G_E from the JSON section."""
    g = Graph("elevated")

    for v in graph_data["vertices"]:
        if not isinstance(v, dict):
            raise ValueError("Every elevated vertex must be a JSON object.")
        if not isinstance(v.get("id"), str) or not v["id"]:
            raise ValueError("Every graph vertex needs a non-empty string id.")
        if v["type"] not in ("Base", "Candidate", "Transit", "Heliport"):
            raise ValueError(f"Invalid elevated vertex type: {v['type']}")
        if not _finite_number(v["x"]) or not _finite_number(v["y"]):
            raise ValueError(f"Elevated vertex {v['id']} coordinates must be finite.")
        if v["x"] <= 0 or v["y"] <= 0:
            raise ValueError(f"Elevated vertex {v['id']} coordinates must be positive.")
        radius = v.get("vigilance_radius", 0.0)
        if not _finite_number(radius) or radius < 0:
            raise ValueError(f"Invalid vigilance radius at {v['id']}.")
        g.add_vertex(ElevatedVertex(v["id"], v["x"], v["y"], v["type"], vigilance_radius=v.get("vigilance_radius", 0.0)))

    for e in graph_data["edges"]:
        if not isinstance(e, dict):
            raise ValueError("Every elevated edge must be a JSON object.")
        if not isinstance(e.get("id"), str) or not e["id"]:
            raise ValueError("Every graph edge needs a non-empty string id.")
        if not _finite_positive(e["walking_time"]) or not _finite_positive(e["motorcycle_time"]):
            raise ValueError(f"Edge {e['id']} needs positive walking and motorcycle times.")
        if "is_bridge" in e and not isinstance(e["is_bridge"], bool):
            raise ValueError(f"Edge {e['id']} is_bridge must be boolean.")
        if e.get("u") not in g.vertices or e.get("v") not in g.vertices:
            raise ValueError(f"Edge {e['id']} references a missing vertex.")
        bridge_kwargs = {}
        if e.get("is_bridge", False):
            resistance = e.get("max_resistance")
            if not isinstance(resistance, int) or isinstance(resistance, bool) or resistance <= 0:
                raise ValueError(f"Bridge {e['id']} resistance must be a positive integer.")
            if not _finite_positive(e.get("rebuild_time")):
                raise ValueError(f"Bridge {e['id']} rebuild time must be positive.")
            workers = e.get("rebuild_workers")
            if not isinstance(workers, int) or isinstance(workers, bool) or workers <= 0:
                raise ValueError(f"Bridge {e['id']} rebuild_workers must be a positive integer.")
            bridge_kwargs = {
                "is_bridge": True,
                "max_resistance": e["max_resistance"],
                "rebuild_time": e["rebuild_time"],
                "rebuild_workers": workers,
            }
        g.add_edge(ElevatedEdge(
            e["id"],
            g.vertices[e["u"]],
            g.vertices[e["v"]],
            e["walking_time"],
            e["motorcycle_time"],
            **bridge_kwargs,
        ))

    return g


def _build_maze(graph_data):
    """Build the maze graph G_M from the JSON section."""
    g = Graph("maze")

    for v in graph_data["vertices"]:
        if not isinstance(v, dict):
            raise ValueError("Every maze vertex must be a JSON object.")
        if not isinstance(v.get("id"), str) or not v["id"]:
            raise ValueError("Every graph vertex needs a non-empty string id.")
        if not _finite_number(v["x"]) or not _finite_number(v["y"]):
            raise ValueError(f"Maze vertex {v['id']} coordinates must be finite.")
        for marker in ("is_entry", "is_exit"):
            if marker in v and not isinstance(v[marker], bool):
                raise ValueError(f"Maze vertex marker '{marker}' must be boolean.")
        g.add_vertex(MazeVertex(
            v["id"], v["x"], v["y"],
            is_entry=v.get("is_entry", False),
            is_exit=v.get("is_exit", False),
        ))

    for e in graph_data["edges"]:
        if not isinstance(e, dict):
            raise ValueError("Every maze edge must be a JSON object.")
        if not isinstance(e.get("id"), str) or not e["id"]:
            raise ValueError("Every graph edge needs a non-empty string id.")
        if not _finite_positive(e["length"]) or not _finite_positive(e["speed"]):
            raise ValueError(f"Maze edge {e['id']} length and speed must be positive.")
        if e.get("u") not in g.vertices or e.get("v") not in g.vertices:
            raise ValueError(f"Edge {e['id']} references a missing vertex.")
        g.add_edge(MazeEdge(
            e["id"],
            g.vertices[e["u"]],
            g.vertices[e["v"]],
            e["length"],
            e["speed"],
        ))

    return g


def _find_single_vertex(graph, predicate, label):
    """Return the id of the only vertex matching predicate. """
    matches = [vid for vid, v in graph.vertices.items() if predicate(v)]
    if len(matches) != 1:
        raise ValueError(f"Scenario must have exactly one {label} vertex, found {len(matches)}")
    return matches[0]


def _finite_number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _finite_positive(value):
    return _finite_number(value) and value > 0


def _validate_scenario_shape(data):
    if not isinstance(data, dict):
        raise ValueError("Scenario root must be a JSON object.")
    for key in ("params", "elevated_graph", "maze_graph", "convoy"):
        if key not in data:
            raise ValueError(f"Scenario is missing '{key}'.")
    if any(not isinstance(data[key], dict) for key in ("params", "elevated_graph", "maze_graph", "convoy")):
        raise ValueError("Scenario params, graphs, and convoy must be JSON objects.")
    for key in ("vertices", "edges"):
        if not isinstance(data["elevated_graph"].get(key), list) or not isinstance(data["maze_graph"].get(key), list):
            raise ValueError(f"Both graphs must contain a '{key}' list.")
    motorcycles = data.get("motorcycles", {})
    if not isinstance(motorcycles, dict):
        raise ValueError("Scenario 'motorcycles' must map elevated vertex ids to counts.")
    elevated_ids = {vertex.get("id") for vertex in data["elevated_graph"]["vertices"]
                    if isinstance(vertex, dict)}
    for vertex_id, count in motorcycles.items():
        if vertex_id not in elevated_ids:
            raise ValueError(f"Motorcycle inventory references unknown elevated vertex {vertex_id}.")
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError(f"Motorcycle count at {vertex_id} must be a non-negative integer.")
    params = data["params"]
    for key in ("alpha", "beta", "K", "D0", "budget", "max_time",
                "helicopter_cost", "helicopter_speed", "helicopter_max_uses"):
        if key not in params:
            raise ValueError(f"Scenario params are missing '{key}'.")
    for key in ("alpha", "beta"):
        if not _finite_number(params[key]) or params[key] < 0:
            raise ValueError(f"Parameter '{key}' must be finite and non-negative.")
    for key in ("D0", "max_time", "helicopter_speed"):
        if not _finite_positive(params[key]):
            raise ValueError(f"Parameter '{key}' must be finite and positive.")
    if not isinstance(params["K"], int) or isinstance(params["K"], bool) or params["K"] <= 0:
        raise ValueError("Parameter 'K' must be a positive integer.")
    if not isinstance(params["helicopter_max_uses"], int) or isinstance(params["helicopter_max_uses"], bool) or params["helicopter_max_uses"] < 0:
        raise ValueError("Parameter 'helicopter_max_uses' must be a non-negative integer.")
    if not _finite_number(params["budget"]) or params["budget"] < 0:
        raise ValueError("Parameter 'budget' must be finite and non-negative.")
    if not _finite_number(params["helicopter_cost"]) or params["helicopter_cost"] < 0:
        raise ValueError("Parameter 'helicopter_cost' must be finite and non-negative.")
    if "tower_height" in params and (not _finite_number(params["tower_height"]) or params["tower_height"] < 0):
        raise ValueError("Parameter 'tower_height' must be finite and non-negative.")
    convoy = data["convoy"]
    for key in ("tanks", "trucks", "robot_soldiers"):
        amount = convoy.get(key, 0)
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ValueError(f"Convoy amount '{key}' must be a non-negative integer.")
    if sum(convoy.get(key, 0) for key in ("tanks", "trucks", "robot_soldiers")) == 0:
        raise ValueError("The convoy must contain at least one machine.")
