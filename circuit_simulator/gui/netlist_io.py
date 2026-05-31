from typing import List, Tuple, Optional
from model import Circuit, ComponentType


def export_netlist(circuit: Circuit, ground_nodes: set) -> str:
    lines = []
    lines.append("* \u7535\u8def\u7f51\u8868 - \u4ece Circuit Simulator \u5bfc\u51fa")
    lines.append("* \u57fa\u4e8e\u57fa\u5c14\u970d\u592b\u5b9a\u5f8b (KCL/KVL)")
    lines.append("")

    if ground_nodes:
        gnd_str = ", ".join(str(n) for n in sorted(ground_nodes))
        lines.append(f".ground {gnd_str}")

    for comp in circuit.components:
        if comp.comp_type == ComponentType.RESISTOR:
            lines.append(f"{comp.name} {comp.node_a} {comp.node_b} {comp.value:.6f}")
        elif comp.comp_type == ComponentType.VOLTAGE_SOURCE:
            lines.append(f"{comp.name} {comp.node_a} {comp.node_b} DC {comp.value:.6f}")
        elif comp.comp_type == ComponentType.CURRENT_SOURCE:
            lines.append(f"{comp.name} {comp.node_a} {comp.node_b} DC {comp.value:.6f}")

    lines.append("")
    lines.append(".end")
    return "\n".join(lines)


class NetlistError(Exception):
    pass


def parse_netlist(text: str) -> Tuple[Circuit, set]:
    circuit = Circuit()
    ground_nodes = set()

    for line in text.split("\n"):
        line = line.strip()
        if not line or line.startswith("*") or line.startswith("#"):
            continue

        parts = line.split()
        if not parts:
            continue

        if parts[0].lower() == ".ground" or parts[0].lower() == ".gnd":
            for tok in parts[1:]:
                try:
                    ground_nodes.add(int(tok))
                except ValueError:
                    pass
            continue

        if parts[0].lower() == ".end":
            break

        if len(parts) < 4:
            continue

        name = parts[0]
        try:
            n1 = int(parts[1])
            n2 = int(parts[2])
        except ValueError:
            continue

        name_upper = name.upper()

        # Find the value token — skip tokens like "DC" or "AC"
        value_tokens = [t for t in parts[3:] if t.upper() not in ("DC", "AC", "SIN", "PULSE", "EXP")]
        if not value_tokens:
            continue
        val_str = value_tokens[0]

        if name_upper.startswith("R"):
            val = _parse_value(val_str)
            cname = circuit.add_resistor(n1, n2, val)
            if name != cname:
                circuit.rename_component(cname, name)

        elif name_upper.startswith("V"):
            val = _parse_value(val_str)
            cname = circuit.add_voltage_source(n1, n2, val)
            if name != cname:
                circuit.rename_component(cname, name)

        elif name_upper.startswith("I"):
            val = _parse_value(val_str)
            cname = circuit.add_current_source(n1, n2, val)
            if name != cname:
                circuit.rename_component(cname, name)

    if not ground_nodes:
        ground_nodes.add(0)

    return circuit, ground_nodes


_VALUE_SUFFIXES = {
    'T': 1e12, 'G': 1e9, 'M': 1e6, 'K': 1e3, 'k': 1e3,
    'm': 1e-3, 'u': 1e-6, 'µ': 1e-6, 'n': 1e-9, 'p': 1e-12, 'f': 1e-15
}


def _parse_value(s: str) -> float:
    s = s.strip().upper()
    suffix = s[-1]
    if suffix in 'TFGMPKµUN':
        val = float(s[:-1])
        if suffix == 'T': val *= 1e12
        elif suffix == 'G': val *= 1e9
        elif suffix == 'M': val *= 1e6
        elif suffix in ('K', 'P'): val *= 1e3
        elif suffix == 'U': val *= 1e-6
        elif suffix == 'N': val *= 1e-9
        return val
    # check µ (micro sign)
    if s and s[-1] == 'µ':
        return float(s[:-1]) * 1e-6
    return float(s)
