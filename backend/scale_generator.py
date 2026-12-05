import random
from typing import List, Tuple, Dict, Any
from backend.models import (
    EmergencyIncident, ResourceCenter, ResourceInventory,
    EmergencyCategory, CATEGORY_REQUIREMENTS, PRIORITY_MAX_TIMES
)
from backend.dhaka_landmarks import DHAKA_LANDMARKS, REAL_DHAKA_RESOURCE_CENTERS
from backend.graph_loader import dhaka_network

CATEGORIES: List[EmergencyCategory] = [
    "Medical Emergency",
    "Fire",
    "Accident",
    "Flood",
    "Earthquake",
    "Crime",
    "Other"
]

def generate_scale_scenario(
    scale: str = "Small"
) -> Tuple[List[EmergencyIncident], List[ResourceCenter]]:
    """
    Generates incidents and active resource centers for Small, Medium, or Large presets.
    FIX 3 RULE:
    - Keep the EXACT SAME 30 real Dhaka Resource Centers across all scales.
    - Scale ONLY the number of available units per center proportionally to match the incident load:
      * Small: 25 incidents, base capacity (1–2 units per relevant resource type)
      * Medium: 120 incidents, medium capacity (5–8 units per relevant resource type)
      * Large: 220 incidents, large capacity (10–15 units per relevant resource type)
    - FIX 2 RULE:
      * Snap all generated incidents to real Dhaka road network nodes.
    """
    random.seed(42 if scale == "Small" else (108 if scale == "Medium" else 2026))

    if scale == "Small":
        num_incidents = 25
        min_u, max_u = 1, 2
        cap_factor = 0.15
    elif scale == "Medium":
        num_incidents = 120
        min_u, max_u = 5, 8
        cap_factor = 0.55
    else:  # Large
        num_incidents = 220
        min_u, max_u = 10, 15
        cap_factor = 1.0

    # Build All 30 Fixed Resource Centers
    centers: List[ResourceCenter] = []
    for raw in REAL_DHAKA_RESOURCE_CENTERS:
        inv: Dict[str, ResourceInventory] = {}
        for r_type, b_inv in raw["base_inventory"].items():
            base_cap = b_inv["cap"]
            scaled_cap = max(min_u, min(max_u, int(round(base_cap * cap_factor))))
            inv[r_type] = ResourceInventory(
                total_capacity=scaled_cap,
                available_units=scaled_cap,
                unit_cost=b_inv["cost"],
                capability_tags=b_inv["tags"]
            )
        
        # Snap center to real Dhaka OSM road node
        node_id = dhaka_network.find_nearest_node(raw["lat"], raw["lng"])
        centers.append(ResourceCenter(
            id=raw["id"],
            name=raw["name"],
            category_type=raw.get("category_type", "Hospital"),
            area=raw["area"],
            lat=raw["lat"],
            lng=raw["lng"],
            node_id=node_id,
            operational=True,
            inventory=inv
        ))

    # Build Emergency Incidents - Strictly snapped to real Dhaka road nodes
    incidents: List[EmergencyIncident] = []
    # Weighted priority distribution: 25% Critical(5), 35% High(4), 25% Medium(3), 15% Low(1-2)
    priority_pool = [5, 5, 4, 4, 4, 3, 3, 2, 1]

    for idx in range(num_incidents):
        lm = DHAKA_LANDMARKS[idx % len(DHAKA_LANDMARKS)]
        # Add realistic scatter around Dhaka landmarks
        jitter_lat = random.uniform(-0.012, 0.012)
        jitter_lng = random.uniform(-0.012, 0.012)
        target_lat = lm["lat"] + jitter_lat
        target_lng = lm["lng"] + jitter_lng

        # Snap to real Dhaka road network node on G
        node_id = dhaka_network.find_nearest_node(target_lat, target_lng)
        real_node = dhaka_network.graph.nodes[node_id]
        inc_lat = round(float(real_node.get("y", real_node.get("lat", target_lat))), 6)
        inc_lng = round(float(real_node.get("x", real_node.get("lng", target_lng))), 6)

        cat = random.choice(CATEGORIES)
        prio = random.choice(priority_pool)
        req_types = CATEGORY_REQUIREMENTS[cat]
        req_dict: Dict[str, int] = {}
        for rt in req_types:
            req_dict[rt] = random.choice([1, 1, 2]) if prio >= 4 else 1

        incidents.append(EmergencyIncident(
            id=f"INC-{idx+1:03d}",
            title=f"{cat} near {lm['name']}",
            category=cat,
            priority=prio,
            lat=inc_lat,
            lng=inc_lng,
            node_id=node_id,
            required_resources=req_dict,
            escalated=False,
            escalation_count=0,
            budget_max=18000.0 if prio >= 4 else 12000.0,
            time_max_minutes=PRIORITY_MAX_TIMES.get(prio, 40.0),
            status="PENDING"
        ))

    return incidents, centers
