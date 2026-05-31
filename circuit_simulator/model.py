from dataclasses import dataclass
from enum import Enum, auto
from typing import List, Dict, Set, Tuple, Optional


class ComponentType(Enum):
    RESISTOR = auto()
    VOLTAGE_SOURCE = auto()
    CURRENT_SOURCE = auto()


@dataclass
class Component:
    name: str
    comp_type: ComponentType
    node_a: int
    node_b: int
    value: float


class Circuit:
    def __init__(self):
        self.components: List[Component] = []
        self._counters = {'R': 0, 'V': 0, 'I': 0}

    def add_resistor(self, node_a: int, node_b: int, resistance: float) -> str:
        idx = self._counters['R']
        self._counters['R'] += 1
        name = f"R{idx}"
        self.components.append(Component(name, ComponentType.RESISTOR, node_a, node_b, resistance))
        return name

    def add_voltage_source(self, node_p: int, node_n: int, voltage: float) -> str:
        idx = self._counters['V']
        self._counters['V'] += 1
        name = f"V{idx}"
        self.components.append(Component(name, ComponentType.VOLTAGE_SOURCE, node_p, node_n, voltage))
        return name

    def add_current_source(self, node_a: int, node_b: int, current: float) -> str:
        idx = self._counters['I']
        self._counters['I'] += 1
        name = f"I{idx}"
        self.components.append(Component(name, ComponentType.CURRENT_SOURCE, node_a, node_b, current))
        return name

    def remove_component(self, name: str):
        self.components = [c for c in self.components if c.name != name]

    def clear(self):
        self.components.clear()
        self._counters = {'R': 0, 'V': 0, 'I': 0}

    def get_component(self, name: str) -> Optional[Component]:
        for c in self.components:
            if c.name == name:
                return c
        return None

    def rename_component(self, old_name: str, new_name: str) -> bool:
        c = self.get_component(old_name)
        if c is None:
            return False
        c.name = new_name
        return True
