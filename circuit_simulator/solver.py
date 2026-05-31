import numpy as np
from typing import Dict, List, Tuple, Set, Optional
from model import Circuit, Component, ComponentType


class SolverError(Exception):
    pass


class SolverWarning:
    def __init__(self, message: str):
        self.message = message


class SolverResult:
    def __init__(self):
        self.node_voltages: Dict[int, float] = {}
        self.branch_currents: Dict[str, float] = {}
        self.power_dissipation: Dict[str, float] = {}
        self.kcl_checks: Dict[int, float] = {}
        self.warnings: List[SolverWarning] = []


def solve(circuit: Circuit, ground_nodes: Optional[Set[int]] = None) -> SolverResult:
    if ground_nodes is None:
        ground_nodes = set()

    result = SolverResult()

    if not circuit.components:
        return result

    def gnd(n: int) -> int:
        return 0 if n in ground_nodes else n

    max_node = 0
    for comp in circuit.components:
        a, b = gnd(comp.node_a), gnd(comp.node_b)
        max_node = max(max_node, a, b)

    if max_node == 0:
        raise SolverError("No non-grounded nodes found in circuit")

    vs_list = [c for c in circuit.components if c.comp_type == ComponentType.VOLTAGE_SOURCE]
    num_vs = len(vs_list)

    n = max_node + num_vs
    A = np.zeros((n, n))
    b = np.zeros(n)

    def idx(node: int) -> int:
        return node - 1

    for comp in circuit.components:
        if comp.comp_type != ComponentType.RESISTOR:
            continue
        g = 1.0 / comp.value if comp.value != 0 else 0.0
        a, b_ = gnd(comp.node_a), gnd(comp.node_b)
        if a == 0 and b_ == 0:
            result.warnings.append(
                SolverWarning(f"Resistor {comp.name} is shorted between ground nodes"))
            continue
        if a != 0 and b_ != 0:
            ia, ib = idx(a), idx(b_)
            A[ia, ia] += g
            A[ia, ib] -= g
            A[ib, ia] -= g
            A[ib, ib] += g
        elif a == 0:
            A[idx(b_), idx(b_)] += g
        elif b_ == 0:
            A[idx(a), idx(a)] += g

    for comp in circuit.components:
        if comp.comp_type != ComponentType.CURRENT_SOURCE:
            continue
        a, b_ = gnd(comp.node_a), gnd(comp.node_b)
        if a != 0:
            b[idx(a)] -= comp.value
        if b_ != 0:
            b[idx(b_)] += comp.value

    for k, comp in enumerate(vs_list):
        col = max_node + k
        a, b_ = gnd(comp.node_a), gnd(comp.node_b)
        if a != 0:
            ia = idx(a)
            A[ia, col] += 1
            A[col, ia] += 1
        if b_ != 0:
            ib = idx(b_)
            A[ib, col] -= 1
            A[col, ib] -= 1
        b[col] = comp.value

    # Remove zero rows/cols if any (all-zero rows cause singular matrix)
    non_zero_rows = ~np.all(A == 0, axis=1)
    non_zero_cols = ~np.all(A == 0, axis=0)
    valid = non_zero_rows & non_zero_cols
    if valid.sum() < n:
        A_reduced = A[valid][:, valid]
        b_reduced = b[valid]
        # map old indices to reduced indices
        valid_indices = np.where(valid)[0]
    else:
        A_reduced = A
        b_reduced = b
        valid_indices = np.arange(n)

    if A_reduced.size == 0:
        return result

    try:
        x_reduced = np.linalg.solve(A_reduced, b_reduced)
    except np.linalg.LinAlgError:
        x_reduced, residuals, rank, s = np.linalg.lstsq(A_reduced, b_reduced, rcond=None)
        if rank < A_reduced.shape[0]:
            result.warnings.append(
                SolverWarning("Circuit matrix is rank-deficient. Check for floating nodes "
                              "or voltage source loops."))

    # Map reduced solution back to full
    x = np.zeros(n)
    for i, orig_idx in enumerate(valid_indices):
        x[orig_idx] = x_reduced[i]

    all_nodes = set()
    for comp in circuit.components:
        all_nodes.add(comp.node_a)
        all_nodes.add(comp.node_b)

    for node in all_nodes:
        if node in ground_nodes:
            result.node_voltages[node] = 0.0
        else:
            ng = gnd(node)
            if ng != 0:
                result.node_voltages[node] = x[idx(ng)]
            else:
                result.node_voltages[node] = 0.0

    vs_currents = {}
    for k, comp in enumerate(vs_list):
        vs_currents[comp.name] = x[max_node + k]

    for comp in circuit.components:
        va = result.node_voltages.get(comp.node_a, 0.0)
        vb = result.node_voltages.get(comp.node_b, 0.0)
        vdiff = va - vb

        if comp.comp_type == ComponentType.RESISTOR:
            if comp.value != 0:
                result.branch_currents[comp.name] = vdiff / comp.value
            else:
                result.branch_currents[comp.name] = 0.0
            result.power_dissipation[comp.name] = vdiff * result.branch_currents[comp.name]
        elif comp.comp_type == ComponentType.CURRENT_SOURCE:
            result.branch_currents[comp.name] = comp.value
            result.power_dissipation[comp.name] = vdiff * comp.value
        elif comp.comp_type == ComponentType.VOLTAGE_SOURCE:
            i = vs_currents.get(comp.name, 0.0)
            result.branch_currents[comp.name] = i
            result.power_dissipation[comp.name] = -vdiff * i

    # KCL check: sum of currents leaving each node should be ~0
    for node in all_nodes:
        if node in ground_nodes:
            continue
        i_sum = 0.0
        for comp in circuit.components:
            va = result.node_voltages.get(comp.node_a, 0.0)
            vb = result.node_voltages.get(comp.node_b, 0.0)
            if comp.node_a == node and comp.node_b == node:
                pass
            elif comp.node_a == node:
                if comp.comp_type == ComponentType.RESISTOR:
                    i_sum += (va - vb) / comp.value if comp.value != 0 else 0.0
                elif comp.comp_type == ComponentType.CURRENT_SOURCE:
                    i_sum += comp.value
                elif comp.comp_type == ComponentType.VOLTAGE_SOURCE:
                    i_sum += result.branch_currents.get(comp.name, 0.0)
            elif comp.node_b == node:
                if comp.comp_type == ComponentType.RESISTOR:
                    i_sum += (vb - va) / comp.value if comp.value != 0 else 0.0
                elif comp.comp_type == ComponentType.CURRENT_SOURCE:
                    i_sum -= comp.value
                elif comp.comp_type == ComponentType.VOLTAGE_SOURCE:
                    i_sum -= result.branch_currents.get(comp.name, 0.0)
        result.kcl_checks[node] = i_sum

    return result
