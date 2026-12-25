# Optimization Mathematical Formulation

Water allocation is solved using **SciPy Linear Programming** (`scipy.optimize.linprog` with the `highs` simplex/interior-point solver).

## Sets & Parameters

- Zones $i \in \{1, \dots, n\}$ for a selected city.
- $d_i \ge 0$: predicted water demand (liters) for zone $i$.
- $p_i \in \{1, 2, 3, 4, 5\}$: administrator-configurable priority level (defaults: Hospital=5, School=4, Residential=3, Commercial=2, Industrial=1).
- $w_i = p_i^2$: priority weight (strictly convex separation: 25, 16, 9, 4, 1).
- $m_i = \min(\text{min\_essential}_i, d_i)$: minimum essential water requirement for zone $i$ (default ratios: Hospital 0.80, School 0.55, Residential 0.50, Commercial 0.25, Industrial 0.15).
- $S \ge 0$: total available water supply (liters).

## Decision Variables

- $x_i \in \mathbb{R}$: water allocated (liters) to zone $i$.

## Objective Function

Minimize total priority-weighted unmet water demand:

$$\min_{x} \sum_{i=1}^{n} w_i (d_i - x_i)$$

Since $\sum_i w_i d_i$ is constant for fixed predictions, this is solved equivalently as:

$$\min_{x} \sum_{i=1}^{n} (-w_i) x_i$$

## Constraints

1. **Supply capacity:** $\sum_{i=1}^{n} x_i \le S$
2. **Demand cap (no over-allocation):** $x_i \le d_i \quad \forall i$
3. **Minimum essential requirement:** $x_i \ge m_i \quad \forall i$

## Handling Infeasible / Extreme Shortages

The system **never silently returns an infeasible solution**:

1. **Zero Supply ($S = 0$):** Returns $x_i = 0$ for all zones with `solver_status = "zero_supply_shortage"` and an explicit `CRITICAL SHORTAGE` warning.
2. **Insufficient Supply for Minimums ($\sum_i m_i > S$):** Flags `min_requirements_feasible = False`, emits an explicit `SHORTAGE WARNING` quantifying the exact deficit $\sum m_i - S$, and applies a deterministic priority-tiered shortage allocation: allocates up to $m_i$ strictly in descending priority order ($5 \to 4 \to 3 \to 2 \to 1$), splitting proportionally within tied priority levels.
3. **Feasible Deficit ($\sum_i m_i \le S < \sum_i d_i$):** Solves the exact LP via HiGHS, satisfying all minimum requirements and allocating remaining water to highest-priority zones, accompanied by a `SUPPLY DEFICIT` notice.

## Proportional Allocation Baseline

For benchmarking, proportional allocation computes:

$$x_i^{\text{prop}} = \begin{cases} d_i & \text{if } S \ge \sum_j d_j \\ d_i \cdot \frac{S}{\sum_j d_j} & \text{otherwise} \end{cases}$$

**Optimization Improvement %:**

$$\text{Improvement} = \frac{\sum_i w_i (d_i - x_i^{\text{prop}}) - \sum_i w_i (d_i - x_i^*)}{\sum_i w_i (d_i - x_i^{\text{prop}})} \times 100\%$$
