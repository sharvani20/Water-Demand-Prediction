from typing import Any

import numpy as np
from scipy.optimize import linprog


def _proportional_allocation(
    demands: np.ndarray, total_supply: float
) -> np.ndarray:
    total_demand = float(np.sum(demands))
    if total_demand <= 0 or total_supply <= 0:
        return np.zeros_like(demands, dtype=float)
    if total_supply >= total_demand:
        return demands.copy()
    ratio = total_supply / total_demand
    return demands * ratio


def _priority_weights(priorities: np.ndarray) -> np.ndarray:
    """
    Use strictly monotonic priority weights so higher-priority zones are always
    served before lower-priority zones in the LP objective.
    Using (priority)^2 gives clear separation between levels 1..5 while keeping
    the LP numerically well-conditioned.
    """
    return np.square(priorities.astype(float))


def _priority_shortage_fallback(
    demands: np.ndarray,
    mins: np.ndarray,
    priorities: np.ndarray,
    total_supply: float,
) -> np.ndarray:
    """
    When total_supply < sum(min_essential_required), perform an explicit two-tier
    priority-based shortage allocation:
      1. Allocate up to each zone's minimum essential requirement, strictly in
         descending priority order (splitting proportionally within tied priority levels).
      2. (Normally zero remaining supply in this regime, handled symmetrically.)
    """
    alloc = np.zeros_like(demands, dtype=float)
    remaining = max(0.0, float(total_supply))
    if remaining <= 0:
        return alloc

    unique_priorities = sorted(set(int(p) for p in priorities), reverse=True)
    for p in unique_priorities:
        if remaining <= 1e-9:
            break
        idxs = [i for i, pv in enumerate(priorities) if int(pv) == p]
        tier_min_total = float(sum(mins[i] for i in idxs))
        if tier_min_total <= 0:
            continue
        if remaining >= tier_min_total:
            for i in idxs:
                alloc[i] = mins[i]
            remaining -= tier_min_total
        else:
            # Share remaining supply proportionally to min requirements within the same priority tier
            for i in idxs:
                alloc[i] = remaining * (mins[i] / tier_min_total)
            remaining = 0.0

    # Safety clamp so we never exceed demand or supply
    alloc = np.minimum(alloc, demands)
    return alloc


def optimize_water_allocation(
    zones_input: list[dict[str, Any]],
    total_available_supply: float,
) -> dict[str, Any]:
    """
    Priority-aware optimal water allocation using SciPy Linear Programming (HiGHS).

    Decision variables:
      x_i = allocated water (liters) to zone i, i = 0..n-1

    Minimize:
      sum_i w_i * (d_i - x_i)   <=>   minimize sum_i (-w_i) * x_i
      where w_i = (priority_level_i)^2

    Subject to:
      sum_i x_i <= S                        (supply capacity)
      m_i <= x_i <= d_i   for all i         (minimum essential & demand cap)

    If sum_i m_i > S (infeasible to meet all minimum essential requirements):
      - Never silently return an infeasible result.
      - Emit an explicit shortage_warning.
      - Compute a priority-based shortage allocation (with min_requirements_feasible=False).
    """
    if not zones_input:
        raise ValueError("At least one zone is required for water allocation optimization.")

    total_supply = max(0.0, float(total_available_supply))
    n = len(zones_input)

    demands = np.array([max(0.0, float(z["predicted_demand"])) for z in zones_input], dtype=float)
    priorities = np.array([int(z["priority_level"]) for z in zones_input], dtype=int)
    raw_mins = np.array(
        [max(0.0, float(z.get("min_essential_required", 0.0))) for z in zones_input],
        dtype=float,
    )
    # Minimum essential requirement can never logically exceed predicted demand
    mins = np.minimum(raw_mins, demands)
    weights = _priority_weights(priorities)

    total_demand = float(np.sum(demands))
    total_min_required = float(np.sum(mins))

    shortage_warning: str | None = None
    min_feasible = True

    if total_supply <= 1e-9:
        alloc = np.zeros(n, dtype=float)
        solver_status = "zero_supply_shortage" if total_demand > 0 else "optimal_no_demand"
        if total_demand > 0:
            min_feasible = total_min_required <= 1e-9
            shortage_warning = (
                "CRITICAL SHORTAGE: Total available water supply is 0 liters. "
                f"Cannot meet predicted demand ({total_demand:,.0f} L) or minimum essential "
                f"requirements ({total_min_required:,.0f} L). All zones allocated 0 L."
            )
    elif total_min_required > total_supply + 1e-6:
        # Minimum essential requirements cannot all be satisfied simultaneously
        min_feasible = False
        alloc = _priority_shortage_fallback(demands, mins, priorities, total_supply)
        solver_status = "priority_shortage_fallback"
        deficit = total_min_required - total_supply
        shortage_warning = (
            f"SHORTAGE WARNING: Minimum essential requirements ({total_min_required:,.0f} L) "
            f"exceed available supply ({total_supply:,.0f} L) by {deficit:,.0f} L. "
            "Strict feasibility cannot be met; applied priority-based shortage allocation "
            "serving highest-priority zones first (e.g., Hospitals -> Schools -> Residential -> "
            "Commercial -> Industrial)."
        )
    else:
        # Feasible LP formulation solved via SciPy HiGHS
        # Minimize sum(-w_i * x_i) to minimize weighted unmet demand sum(w_i * (d_i - x_i))
        c = -weights
        A_ub = np.ones((1, n), dtype=float)
        b_ub = np.array([total_supply], dtype=float)
        bounds = [(float(mins[i]), float(demands[i])) for i in range(n)]

        res = linprog(c=c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")
        if res.success and res.x is not None:
            alloc = np.clip(res.x, mins, demands)
            solver_status = "optimal"
            if total_supply < total_demand - 1e-6:
                shortage_warning = (
                    f"SUPPLY DEFICIT: Available supply ({total_supply:,.0f} L) is below total "
                    f"predicted demand ({total_demand:,.0f} L). All minimum essential requirements "
                    f"({total_min_required:,.0f} L) are satisfied; remaining water was optimally "
                    "allocated to highest-priority zones."
                )
        else:
            # Explicit failure reporting instead of silent infeasible result
            min_feasible = False
            alloc = _priority_shortage_fallback(demands, mins, priorities, total_supply)
            solver_status = f"lp_fallback ({res.message})"
            shortage_warning = (
                f"OPTIMIZER WARNING: LP solver could not find a strictly feasible solution "
                f"({res.message}). Fell back to priority-based shortage allocation."
            )

    # Guard against floating-point overshoot on supply constraint
    total_allocated = float(np.sum(alloc))
    if total_allocated > total_supply + 1e-6 and total_allocated > 0:
        alloc = alloc * (total_supply / total_allocated)
        total_allocated = float(np.sum(alloc))

    # Proportional baseline comparison
    prop_alloc = _proportional_allocation(demands, total_supply)

    unmet_opt = np.maximum(0.0, demands - alloc)
    unmet_prop = np.maximum(0.0, demands - prop_alloc)

    weighted_unmet_opt = float(np.sum(weights * unmet_opt))
    weighted_unmet_prop = float(np.sum(weights * unmet_prop))

    if weighted_unmet_prop > 1e-6:
        improvement_pct = (
            (weighted_unmet_prop - weighted_unmet_opt) / weighted_unmet_prop
        ) * 100.0
    else:
        improvement_pct = 0.0

    results = []
    for i, z in enumerate(zones_input):
        d = float(demands[i])
        a = float(alloc[i])
        u = float(unmet_opt[i])
        pa = float(prop_alloc[i])
        pu = float(unmet_prop[i])
        pct = (a / d * 100.0) if d > 0 else 100.0
        ppct = (pa / d * 100.0) if d > 0 else 100.0
        results.append(
            {
                "zone_id": int(z["zone_id"]),
                "zone_code": str(z["zone_code"]),
                "zone_type": str(z["zone_type"]),
                "population": int(z["population"]),
                "priority_level": int(priorities[i]),
                "predicted_demand": round(d, 2),
                "min_essential_required": round(float(mins[i]), 2),
                "allocated_liters": round(a, 2),
                "unmet_demand": round(u, 2),
                "allocation_pct": round(pct, 2),
                "proportional_allocated": round(pa, 2),
                "proportional_unmet": round(pu, 2),
                "proportional_pct": round(ppct, 2),
            }
        )

    # Sort output by priority level descending, then zone_code
    results.sort(key=lambda r: (-r["priority_level"], r["zone_code"]))

    total_unmet = max(0.0, total_demand - total_allocated)
    remaining_supply = max(0.0, total_supply - total_allocated)

    return {
        "total_available_supply": round(total_supply, 2),
        "total_predicted_demand": round(total_demand, 2),
        "total_allocated": round(total_allocated, 2),
        "total_unmet_demand": round(total_unmet, 2),
        "remaining_supply": round(remaining_supply, 2),
        "min_requirements_feasible": min_feasible,
        "solver_status": solver_status,
        "shortage_warning": shortage_warning,
        "weighted_unmet_optimized": round(weighted_unmet_opt, 2),
        "weighted_unmet_proportional": round(weighted_unmet_prop, 2),
        "improvement_percent": round(improvement_pct, 2),
        "results": results,
    }
