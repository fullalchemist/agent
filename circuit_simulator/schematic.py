import math
from PySide6.QtWidgets import (
    QGraphicsScene, QGraphicsView, QGraphicsItem,
    QGraphicsEllipseItem, QGraphicsPathItem,
    QGraphicsTextItem, QGraphicsSimpleTextItem,
    QInputDialog, QMessageBox
)
from PySide6.QtGui import (
    QPen, QBrush, QColor, QFont, QPainterPath, QPainter
)
from PySide6.QtCore import Qt, QPointF

from solver import Circuit, ComponentType


NODE_RADIUS = 6
GRID_SIZE = 40


class CircuitScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(-2000, -2000, 4000, 4000)
        self.setBackgroundBrush(QBrush(QColor(248, 249, 250)))

        self.circuit = Circuit()
        self.node_positions = {}
        self.grounded_nodes = set()
        self.next_node_id = 1

        self.mode = "SELECT"
        self.selected_node = None

        self.voltage_results = {}
        self.current_results = {}

    def add_node_at(self, pos: QPointF) -> int:
        nid = self.next_node_id
        self.next_node_id += 1
        self.node_positions[nid] = pos
        item = NodeItem(nid, pos, self)
        self.addItem(item)
        return nid

    def add_component_between(self, nid_a: int, nid_b: int,
                              comp_type: ComponentType, value: float):
        if comp_type == ComponentType.RESISTOR:
            cname = self.circuit.add_resistor(nid_a, nid_b, value)
        elif comp_type == ComponentType.VOLTAGE_SOURCE:
            cname = self.circuit.add_voltage_source(nid_a, nid_b, value)
        elif comp_type == ComponentType.CURRENT_SOURCE:
            cname = self.circuit.add_current_source(nid_a, nid_b, value)
        else:
            return
        pos_a = self.node_positions[nid_a]
        pos_b = self.node_positions[nid_b]
        item = ComponentItem(cname, comp_type, nid_a, nid_b, value, pos_a, pos_b)
        self.addItem(item)

    def remove_node_completely(self, nid: int):
        comps_to_remove = [c for c in self.circuit.components
                           if c.node_a == nid or c.node_b == nid]
        for comp in comps_to_remove:
            self.remove_completely(comp.name)
        if nid in self.node_positions:
            del self.node_positions[nid]
        if nid in self.grounded_nodes:
            self.grounded_nodes.discard(nid)
        for item in list(self.items()):
            if isinstance(item, NodeItem) and item.node_id == nid:
                self.removeItem(item)
                break
        for item in list(self.items()):
            if isinstance(item, GroundItem) and item.node_id == nid:
                self.removeItem(item)
                break

    def remove_completely(self, cname: str):
        self.circuit.remove_component(cname)
        for item in list(self.items()):
            if isinstance(item, ComponentItem) and item.name == cname:
                self.removeItem(item)
                break

    def clear_all(self):
        self.circuit.clear()
        self.node_positions.clear()
        self.grounded_nodes.clear()
        self.next_node_id = 1
        self.voltage_results.clear()
        self.current_results.clear()
        self.clear()

    def solve_circuit(self):
        if not self.grounded_nodes:
            QMessageBox.warning(None, "Warning",
                                "Please place at least one ground node.")
            return False
        self.voltage_results.clear()
        self.current_results.clear()
        try:
            node_v, branch_i = self.circuit.solve(self.grounded_nodes)
            self.voltage_results = node_v
            self.current_results = branch_i
            self._update_results_display()
            return True
        except Exception as e:
            QMessageBox.critical(None, "Error", f"Solver failed: {str(e)}")
            return False

    def _update_results_display(self):
        for item in list(self.items()):
            if isinstance(item, ResultTextItem):
                self.removeItem(item)

        for nid, v in self.voltage_results.items():
            if nid in self.node_positions:
                pos = self.node_positions[nid]
                ti = ResultTextItem(f"{v:.3f} V", pos + QPointF(-15, -25), QColor(0, 0, 200))
                self.addItem(ti)

        for comp in self.circuit.components:
            i = self.current_results.get(comp.name, 0)
            if comp.node_a in self.node_positions and comp.node_b in self.node_positions:
                pa = self.node_positions[comp.node_a]
                pb = self.node_positions[comp.node_b]
                mid = (pa + pb) / 2 + QPointF(0, -18)
                ti = ResultTextItem(f"{i:.3f} A", mid, QColor(180, 0, 0))
                self.addItem(ti)

    def update_component_positions(self, nid: int):
        for item in list(self.items()):
            if isinstance(item, ComponentItem):
                if item.node_a == nid or item.node_b == nid:
                    pa = self.node_positions.get(item.node_a)
                    pb = self.node_positions.get(item.node_b)
                    if pa is not None and pb is not None:
                        item.update_position(pa, pb)
            if isinstance(item, GroundItem) and item.node_id == nid:
                pos = self.node_positions.get(nid)
                if pos is not None:
                    item.update_position(pos)

    def mousePressEvent(self, event):
        pos = event.scenePos()
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        clicked_node = self._find_node_at(pos)

        if self.mode == "NODE":
            grid_pos = self._snap_to_grid(pos)
            nid = self.add_node_at(grid_pos)
            self.selected_node = nid
            return

        elif self.mode in ("RESISTOR", "VSOURCE", "ISOURCE"):
            if clicked_node is not None:
                if self.selected_node is None:
                    self.selected_node = clicked_node
                elif clicked_node != self.selected_node:
                    type_map = {
                        "RESISTOR": ComponentType.RESISTOR,
                        "VSOURCE": ComponentType.VOLTAGE_SOURCE,
                        "ISOURCE": ComponentType.CURRENT_SOURCE,
                    }
                    ctype = type_map[self.mode]
                    defaults = {
                        ComponentType.RESISTOR: 100.0,
                        ComponentType.VOLTAGE_SOURCE: 12.0,
                        ComponentType.CURRENT_SOURCE: 0.1,
                    }
                    val, ok = QInputDialog.getDouble(
                        None, "Component Value", "Value:",
                        defaults[ctype], 0.0001, 1e9, 4)
                    if ok:
                        self.add_component_between(
                            self.selected_node, clicked_node, ctype, val)
                    self.selected_node = None
            else:
                self.selected_node = None
            return

        elif self.mode == "GROUND":
            if clicked_node is not None:
                if clicked_node not in self.grounded_nodes:
                    self.grounded_nodes.add(clicked_node)
                    pos = self.node_positions[clicked_node]
                    item = GroundItem(clicked_node, pos)
                    self.addItem(item)
            return

        elif self.mode == "DELETE":
            if clicked_node is not None:
                self.remove_node_completely(clicked_node)
            else:
                comp = self._find_component_at(pos)
                if comp is not None:
                    self.remove_completely(comp.name)
            return

        elif self.mode == "SELECT":
            if clicked_node is not None:
                self.selected_node = clicked_node
            else:
                self.selected_node = None
            super().mousePressEvent(event)
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.mode == "SELECT" and self.selected_node is not None:
            for item in self.selectedItems():
                if isinstance(item, NodeItem) and item.node_id == self.selected_node:
                    pos = item.scenePos()
                    self.node_positions[self.selected_node] = pos
                    self.update_component_positions(self.selected_node)
                    break
        super().mouseMoveEvent(event)

    def _find_node_at(self, pos: QPointF):
        for item in self.items(pos):
            if isinstance(item, NodeItem):
                return item.node_id
        return None

    def _find_component_at(self, pos: QPointF):
        for item in self.items(pos):
            if isinstance(item, ComponentItem):
                return item
        return None

    def load_demo_circuit(self):
        self.clear_all()
        # Create a voltage divider: V1(12V) -> R1(100Ω) -> R2(200Ω) -> GND
        # Nodes: N1 (+), N2 (mid), N3 (gnd)
        n1 = self.add_node_at(QPointF(-80, 0))
        n2 = self.add_node_at(QPointF(80, 0))
        n3 = self.add_node_at(QPointF(80, 120))

        self.grounded_nodes.add(n3)
        gnd = GroundItem(n3, self.node_positions[n3])
        self.addItem(gnd)

        self.add_component_between(n1, n2, ComponentType.RESISTOR, 100)
        self.add_component_between(n2, n3, ComponentType.RESISTOR, 200)
        self.add_component_between(n1, n3, ComponentType.VOLTAGE_SOURCE, 12)

    def _snap_to_grid(self, pos: QPointF) -> QPointF:
        g = GRID_SIZE
        return QPointF(round(pos.x() / g) * g, round(pos.y() / g) * g)


class NodeItem(QGraphicsEllipseItem):
    def __init__(self, node_id: int, pos: QPointF, scene: CircuitScene):
        r = NODE_RADIUS
        super().__init__(-r, -r, 2 * r, 2 * r)
        self.node_id = node_id
        self._scene = scene
        self.setPos(pos)
        self.setBrush(QBrush(Qt.GlobalColor.black))
        self.setPen(QPen(Qt.GlobalColor.black, 1.5))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setZValue(10)

        self._label = QGraphicsSimpleTextItem(str(node_id), self)
        self._label.setPos(r + 3, -r - 14)
        self._label.setFont(QFont("Arial", 8))
        self._label.setBrush(QBrush(QColor(100, 100, 100)))

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            if self._scene:
                self._scene.update_component_positions(self.node_id)
        return super().itemChange(change, value)


class ComponentItem(QGraphicsPathItem):
    def __init__(self, name: str, comp_type: ComponentType,
                 node_a: int, node_b: int, value: float,
                 pos_a: QPointF, pos_b: QPointF):
        super().__init__()
        self.name = name
        self.comp_type = comp_type
        self.node_a = node_a
        self.node_b = node_b
        self.value = value
        self.temp_labels = []

        self.setPen(QPen(Qt.GlobalColor.black, 2))
        self.setZValue(5)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.build_path(pos_a, pos_b)

    def build_path(self, pa: QPointF, pb: QPointF):
        dx = pb.x() - pa.x()
        dy = pb.y() - pa.y()
        length = math.sqrt(dx * dx + dy * dy)
        if length < 1:
            length = 1

        cx, cy = (pa.x() + pb.x()) / 2, (pa.y() + pb.y()) / 2
        cos_a, sin_a = dx / length, dy / length

        def p(lx, ly):
            return QPointF(cx + lx * cos_a - ly * sin_a,
                           cy + lx * sin_a + ly * cos_a)

        half = length / 2
        path = QPainterPath()

        if self.comp_type == ComponentType.RESISTOR:
            path.moveTo(p(-half, 0))
            seg = length / 8
            for i in range(8):
                x = -half + i * seg
                mid_x = x + seg * 0.5
                if i % 2 == 0:
                    path.lineTo(p(mid_x, -8))
                else:
                    path.lineTo(p(mid_x, 8))
            path.lineTo(p(half, 0))

            # name label
            nl = QGraphicsSimpleTextItem(self)
            nl.setText(f"{self.name}  {self.value:.1f}Ω")
            nl.setFont(QFont("Arial", 7))
            nl.setBrush(QBrush(QColor(60, 60, 60)))
            off = -15 if sin_a >= 0 else -30
            nl.setPos(p(0, off) - QPointF(nl.boundingRect().width() / 2, 0))

        elif self.comp_type == ComponentType.VOLTAGE_SOURCE:
            r = min(half * 0.5, 22)
            # draw circle
            steps = 24
            for i in range(steps):
                a0 = 2 * math.pi * i / steps
                a1 = 2 * math.pi * (i + 1) / steps
                x0, y0 = r * math.cos(a0), r * math.sin(a0)
                x1, y1 = r * math.cos(a1), r * math.sin(a1)
                if i == 0:
                    path.moveTo(p(x0, y0))
                path.lineTo(p(x1, y1))
            path.moveTo(p(-r * 0.5, 0))
            path.lineTo(p(r * 0.5, 0))
            path.moveTo(p(0, -r * 0.5))
            path.lineTo(p(0, r * 0.5))
            path.moveTo(p(-half, 0))
            path.lineTo(p(-r, 0))
            path.moveTo(p(r, 0))
            path.lineTo(p(half, 0))

            nl = QGraphicsSimpleTextItem(self)
            nl.setText(f"{self.name}  {self.value:.1f}V")
            nl.setFont(QFont("Arial", 7))
            nl.setBrush(QBrush(QColor(60, 60, 60)))
            off = -15 if sin_a >= 0 else -30
            nl.setPos(p(0, off) - QPointF(nl.boundingRect().width() / 2, 0))

        elif self.comp_type == ComponentType.CURRENT_SOURCE:
            r = min(half * 0.5, 22)
            steps = 24
            for i in range(steps):
                a0 = 2 * math.pi * i / steps
                a1 = 2 * math.pi * (i + 1) / steps
                x0, y0 = r * math.cos(a0), r * math.sin(a0)
                x1, y1 = r * math.cos(a1), r * math.sin(a1)
                if i == 0:
                    path.moveTo(p(x0, y0))
                path.lineTo(p(x1, y1))
            path.moveTo(p(-half, 0))
            path.lineTo(p(-r, 0))
            path.moveTo(p(r, 0))
            path.lineTo(p(half, 0))
            # arrow inside circle
            path.moveTo(p(-r * 0.3, 0))
            path.lineTo(p(r * 0.3, 0))
            path.moveTo(p(r * 0.1, -r * 0.3))
            path.lineTo(p(r * 0.3, 0))
            path.lineTo(p(r * 0.1, r * 0.3))

            nl = QGraphicsSimpleTextItem(self)
            nl.setText(f"{self.name}  {self.value:.2f}A")
            nl.setFont(QFont("Arial", 7))
            nl.setBrush(QBrush(QColor(60, 60, 60)))
            off = -15 if sin_a >= 0 else -30
            nl.setPos(p(0, off) - QPointF(nl.boundingRect().width() / 2, 0))

        self.setPath(path)

    def update_position(self, pa: QPointF, pb: QPointF):
        self.build_path(pa, pb)

    def set_value(self, value: float):
        self.value = value


class GroundItem(QGraphicsPathItem):
    def __init__(self, node_id: int, pos: QPointF):
        super().__init__()
        self.node_id = node_id
        self.setPos(pos)
        self.setZValue(4)
        self.setPen(QPen(QColor(0, 140, 0), 2.5))
        self._build()

        self._label = QGraphicsSimpleTextItem("GND", self)
        self._label.setPos(-15, 14)
        self._label.setFont(QFont("Arial", 7))
        self._label.setBrush(QBrush(QColor(0, 128, 0)))

    def _build(self):
        path = QPainterPath()
        path.moveTo(-14, 0)
        path.lineTo(14, 0)
        path.moveTo(-9, 6)
        path.lineTo(9, 6)
        path.moveTo(-4, 12)
        path.lineTo(4, 12)
        self.setPath(path)

    def update_position(self, pos: QPointF):
        self.setPos(pos)


class ResultTextItem(QGraphicsTextItem):
    def __init__(self, text: str, pos: QPointF, color: QColor):
        super().__init__()
        self.setHtml(
            f'<span style="color:{color.name()};font-weight:bold;'
            f'background:rgba(255,255,255,200);">{text}</span>')
        fm = self.document().setDocumentMargin(2)
        self.setPos(pos)
        self.setZValue(20)


class CircuitView(QGraphicsView):
    def __init__(self, scene: CircuitScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setViewportUpdateMode(
            QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setTransformationAnchor(
            QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setMinimumSize(700, 500)

    def wheelEvent(self, event):
        factor = 1.15
        if event.angleDelta().y() > 0:
            self.scale(factor, factor)
        else:
            self.scale(1 / factor, 1 / factor)
