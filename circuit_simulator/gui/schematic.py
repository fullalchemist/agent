import math
from PySide6.QtWidgets import (
    QGraphicsScene, QGraphicsView, QGraphicsItem,
    QGraphicsPathItem, QGraphicsTextItem,
    QGraphicsEllipseItem, QGraphicsDropShadowEffect,
    QInputDialog
)
from PySide6.QtGui import (
    QPen, QBrush, QColor, QFont, QPainterPath, QPainter,
    QPainterPathStroker, QLinearGradient, QRadialGradient
)
from PySide6.QtCore import Qt, QPointF, QRectF, Signal

from model import Circuit, ComponentType

# ── 常量 ──
PIN_RADIUS = 5
PIN_SNAP_DIST = 18
GRID_SIZE = 30
GRID_DOT_SIZE = 2
GRID_DOT_COLOR = QColor(215, 215, 220)

# ── 颜色 ──
C_COMP_BODY = QColor(30, 30, 30)
C_COMP_FILL = QColor(255, 255, 255)
C_PIN = QColor(0, 100, 220)
C_PIN_HOVER = QColor(0, 180, 255)
C_WIRE = QColor(30, 30, 30)
C_SELECTED = QColor(0, 120, 220)
C_GND = QColor(0, 140, 0)
C_LABEL = QColor(50, 50, 50)
C_VALUE = QColor(0, 80, 160)
C_GHOST = QColor(0, 120, 220, 80)


def snap_to_grid(p: QPointF) -> QPointF:
    g = GRID_SIZE
    return QPointF(round(p.x() / g) * g, round(p.y() / g) * g)


# ═══════════════════════════════════════════════════════════════
#  引脚
# ═══════════════════════════════════════════════════════════════
class Pin:
    def __init__(self, name: str, dx: float, dy: float):
        self.name = name
        self.dx = dx
        self.dy = dy
        self.parent_comp = None

    def scene_pos(self) -> QPointF:
        if self.parent_comp is None:
            return QPointF()
        br = self.parent_comp.boundingRect()
        c = br.center()
        sp = self.parent_comp.scenePos()

        angle = getattr(self.parent_comp, 'angle', 0.0)
        rad = math.radians(angle)
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        dx = self.dx
        dy = self.dy
        rx = dx * cos_a - dy * sin_a
        ry = dx * sin_a + dy * cos_a

        return QPointF(sp.x() + c.x() + rx, sp.y() + c.y() + ry)

    def is_close(self, pos: QPointF, threshold: float = PIN_SNAP_DIST) -> bool:
        sp = self.scene_pos()
        return math.hypot(pos.x() - sp.x(), pos.y() - sp.y()) < threshold


# ═══════════════════════════════════════════════════════════════
#  元件基类
# ═══════════════════════════════════════════════════════════════
class ComponentItem(QGraphicsItem):
    def __init__(self, comp_type: ComponentType, name: str,
                 value: float, pos: QPointF):
        super().__init__()
        self.comp_type = comp_type
        self.name = name
        self.value = value
        self.angle = 0.0

        self.setPos(pos)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(5)

        self.pins: list[Pin] = []
        self._hovering = False
        self._setup_pins()

    def _setup_pins(self):
        if self.comp_type == ComponentType.RESISTOR:
            self.pins = [Pin("a", -40, 0), Pin("b", 40, 0)]
        elif self.comp_type == ComponentType.VOLTAGE_SOURCE:
            self.pins = [Pin("a", -40, 0), Pin("b", 40, 0)]
        elif self.comp_type == ComponentType.CURRENT_SOURCE:
            self.pins = [Pin("a", -40, 0), Pin("b", 40, 0)]
        for p in self.pins:
            p.parent_comp = self

    def find_pin_at(self, pos: QPointF) -> Pin | None:
        for pin in self.pins:
            if pin.is_close(pos):
                return pin
        return None

    def rotate_cw(self):
        self.angle = (self.angle + 90) % 360
        self.prepareGeometryChange()
        self.update()

    def boundingRect(self) -> QRectF:
        return QRectF(-50, -25, 100, 50)

    def shape(self) -> QPainterPath:
        p = QPainterPath()
        p.addRoundedRect(self.boundingRect().adjusted(-4, -4, 4, 4), 3, 3)
        return p

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            new_pos = QPointF(value)
            snapped = snap_to_grid(new_pos)
            if snapped != new_pos:
                return snapped
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            scene = self.scene()
            if isinstance(scene, CircuitScene):
                scene.on_component_moved(self)
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event):
        self._hovering = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hovering = False
        self.update()
        super().hoverLeaveEvent(event)

    def paint(self, painter: QPainter, option, widget=None):
        sel = self.isSelected()
        hover = self._hovering

        painter.save()
        painter.translate(self.boundingRect().center())
        painter.rotate(self.angle)
        painter.translate(-self.boundingRect().center())

        if sel:
            painter.setPen(QPen(C_SELECTED, 2))
        else:
            painter.setPen(QPen(C_COMP_BODY, 2))

        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self.comp_type == ComponentType.RESISTOR:
            self._paint_resistor(painter)
        elif self.comp_type == ComponentType.VOLTAGE_SOURCE:
            self._paint_vsource(painter)
        elif self.comp_type == ComponentType.CURRENT_SOURCE:
            self._paint_isource(painter)

        self._paint_pins(painter, hover)
        self._paint_label(painter)
        painter.restore()

    def _paint_pins(self, painter: QPainter, hover: bool):
        for pin in self.pins:
            sp = QPointF(pin.dx, pin.dy)
            painter.setPen(QPen(C_PIN, 1.5))
            painter.setBrush(QBrush(C_PIN))
            painter.drawEllipse(sp, PIN_RADIUS, PIN_RADIUS)

    def _paint_label(self, painter: QPainter):
        painter.setPen(C_LABEL)
        painter.setFont(QFont("Segoe UI", 7))
        painter.drawText(QPointF(-48, -20), self.name)

        suffix = {ComponentType.RESISTOR: "\u03a9",
                  ComponentType.VOLTAGE_SOURCE: "V",
                  ComponentType.CURRENT_SOURCE: "A"}.get(self.comp_type, "")
        val_str = f"{self.value:g}{suffix}"
        painter.setPen(C_VALUE)
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))
        painter.drawText(QPointF(-48, 28), val_str)

    # ── 电阻（标准IEEE锯齿符号） ──
    def _paint_resistor(self, painter: QPainter):
        painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(-40, 0)
        path.lineTo(-22, 0)
        n = 4
        w = 44
        h = 10
        seg = w / n
        for i in range(n):
            x = -22 + i * seg
            peak = h if i % 2 == 0 else -h
            path.lineTo(x + seg / 2, peak)
        path.lineTo(22, 0)
        path.lineTo(40, 0)
        painter.drawPath(path)

    # ── 电压源（标准圆形+极性） ──
    def _paint_vsource(self, painter: QPainter):
        r = 14
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(0, 0), r, r)
        painter.drawLine(QPointF(-r - 10, 0), QPointF(-r, 0))
        painter.drawLine(QPointF(r, 0), QPointF(r + 10, 0))
        painter.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        painter.drawText(QPointF(-4, -r - 2), "+")
        painter.drawText(QPointF(-3, r + 10), "\u2212")

    # ── 电流源（标准圆形+箭头） ──
    def _paint_isource(self, painter: QPainter):
        r = 14
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(0, 0), r, r)
        painter.drawLine(QPointF(-r - 10, 0), QPointF(-r, 0))
        painter.drawLine(QPointF(r, 0), QPointF(r + 10, 0))
        painter.setPen(QPen(C_COMP_BODY, 1.8))
        painter.drawLine(QPointF(-6, 0), QPointF(6, 0))
        painter.drawLine(QPointF(3, -4), QPointF(6, 0))
        painter.drawLine(QPointF(3, 4), QPointF(6, 0))


# ═══════════════════════════════════════════════════════════════
#  接地符号
# ═══════════════════════════════════════════════════════════════
class GroundSymbol(QGraphicsItem):
    def __init__(self, pos: QPointF):
        super().__init__()
        self.setPos(pos)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(4)
        self.setAcceptHoverEvents(True)

        self.pin = Pin("gnd", 0, -12)
        self.pin.parent_comp = self
        self._hovering = False

    def pin_scene_pos(self) -> QPointF:
        return self.pin.scene_pos()

    def find_pin_at(self, pos: QPointF) -> Pin | None:
        if self.pin.is_close(pos):
            return self.pin
        return None

    def boundingRect(self) -> QRectF:
        return QRectF(-18, -12, 36, 36)

    def shape(self) -> QPainterPath:
        p = QPainterPath()
        p.addRoundedRect(self.boundingRect().adjusted(-4, -4, 4, 4), 2, 2)
        return p

    def hoverEnterEvent(self, event):
        self._hovering = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hovering = False
        self.update()
        super().hoverLeaveEvent(event)

    def paint(self, painter: QPainter, option, widget=None):
        pen = QPen(C_GND, 2)
        painter.setPen(pen)

        painter.drawLine(QPointF(-16, 0), QPointF(16, 0))
        painter.drawLine(QPointF(-10, 7), QPointF(10, 7))
        painter.drawLine(QPointF(-4, 14), QPointF(4, 14))

        painter.setPen(QPen(C_PIN, 1.5))
        painter.setBrush(QBrush(C_PIN))
        painter.drawEllipse(QPointF(0, -12), PIN_RADIUS, PIN_RADIUS)


# ═══════════════════════════════════════════════════════════════
#  导线（支持折线 + 鼠标预览）
# ═══════════════════════════════════════════════════════════════
class WireItem(QGraphicsPathItem):
    def __init__(self, points: list[QPointF]):
        super().__init__()
        self.wire_points = [QPointF(p) for p in points]
        self._preview_point: QPointF | None = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(3)
        self._build_path()
        self.setPen(QPen(C_WIRE, 2))

    def set_preview(self, pt: QPointF | None):
        self._preview_point = pt
        self._build_path()

    def _build_path(self):
        pts = self.wire_points
        if not pts:
            return
        path = QPainterPath()
        path.moveTo(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        if self._preview_point is not None:
            path.lineTo(self._preview_point)
        self.setPath(path)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(10)
        return stroker.createStroke(self.path())

    def endpoints(self) -> list[QPointF]:
        return list(self.wire_points)

    def paint(self, painter: QPainter, option, widget=None):
        pen = QPen(C_WIRE, 2)
        if self.isSelected():
            pen.setColor(C_SELECTED)
            pen.setWidth(3)
        painter.setPen(pen)

        pts = self.wire_points
        if not pts:
            return

        for i in range(len(pts) - 1):
            painter.drawLine(pts[i], pts[i + 1])

        if self._preview_point is not None and pts:
            preview_pen = QPen(C_PIN_HOVER, 1.5, Qt.PenStyle.DashLine)
            painter.setPen(preview_pen)
            painter.drawLine(pts[-1], self._preview_point)


# ═══════════════════════════════════════════════════════════════
#  结果文字
# ═══════════════════════════════════════════════════════════════
class ResultTextItem(QGraphicsTextItem):
    def __init__(self, text: str, pos: QPointF, color: QColor):
        super().__init__()
        self.setHtml(
            f'<span style="color:{color.name()};font-weight:bold;'
            f'background:rgba(255,255,255,210);font-size:10px;'
            f'font-family:Consolas;">{text}</span>')
        self.document().setDocumentMargin(1)
        self.setPos(pos)
        self.setZValue(20)


# ═══════════════════════════════════════════════════════════════
#  场景
# ═══════════════════════════════════════════════════════════════
class CircuitScene(QGraphicsScene):
    status_message = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(-3000, -2000, 5000, 4000)
        self.setBackgroundBrush(QBrush(QColor(250, 250, 252)))

        self.mode = "SELECT"
        self.circuit = Circuit()
        self.result = None

        self._components: list[ComponentItem] = []
        self._wires: list[WireItem] = []
        self._grounds: list[GroundSymbol] = []
        self._drawing_wire: WireItem | None = None
        self._wire_points: list[QPointF] = []
        self._ghost: ComponentItem | None = None
        self._ghost_type: ComponentType | None = None

    # ── 元件管理 ──
    def add_component(self, comp_type: ComponentType,
                      value: float, pos: QPointF) -> ComponentItem:
        type_prefix = {ComponentType.RESISTOR: "R",
                       ComponentType.VOLTAGE_SOURCE: "V",
                       ComponentType.CURRENT_SOURCE: "I"}
        prefix = type_prefix[comp_type]
        idx = sum(1 for c in self._components if c.comp_type == comp_type)
        name = f"{prefix}{idx}"
        item = ComponentItem(comp_type, name, value, pos)
        self.addItem(item)
        self._components.append(item)
        return item

    def remove_component(self, item: ComponentItem):
        if item in self._components:
            self._components.remove(item)
            self.removeItem(item)

    # ── 导线管理 ──
    def add_wire(self, points: list[QPointF]) -> WireItem:
        item = WireItem(points)
        self.addItem(item)
        self._wires.append(item)
        return item

    def remove_wire(self, item: WireItem):
        if item in self._wires:
            self._wires.remove(item)
            self.removeItem(item)

    # ── 接地管理 ──
    def add_ground(self, pos: QPointF) -> GroundSymbol:
        item = GroundSymbol(pos)
        self.addItem(item)
        self._grounds.append(item)
        return item

    def remove_ground(self, item: GroundSymbol):
        if item in self._grounds:
            self._grounds.remove(item)
            self.removeItem(item)

    def rotate_selected(self):
        for item in self.selectedItems():
            if isinstance(item, ComponentItem):
                item.rotate_cw()
                self.on_component_moved(item)

    # ── Ghost 预览 ──
    def start_ghost(self, comp_type: ComponentType):
        self._ghost_type = comp_type
        self._remove_ghost()

    def _update_ghost(self, pos: QPointF):
        if self._ghost_type is None:
            return
        if self._ghost is None:
            defaults = {ComponentType.RESISTOR: 100.0,
                        ComponentType.VOLTAGE_SOURCE: 12.0,
                        ComponentType.CURRENT_SOURCE: 0.1}
            self._ghost = ComponentItem(
                self._ghost_type, "?", defaults[self._ghost_type], pos)
            self._ghost.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)
            self._ghost.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
            self._ghost.setOpacity(0.5)
            self._ghost.setZValue(2)
            self.addItem(self._ghost)
        self._ghost.setPos(pos)

    def _remove_ghost(self):
        if self._ghost is not None:
            self.removeItem(self._ghost)
            self._ghost = None

    def commit_ghost(self, value: float):
        if self._ghost is not None and self._ghost_type is not None:
            pos = self._ghost.pos()
            self._remove_ghost()
            item = self.add_component(self._ghost_type, value, pos)
            self._ghost_type = None
            return item
        return None

    def cancel_ghost(self):
        self._remove_ghost()
        self._ghost_type = None

    def _finish_wire(self):
        if self._drawing_wire is not None:
            self._drawing_wire.set_preview(None)
            if len(self._drawing_wire.wire_points) < 2:
                self.remove_wire(self._drawing_wire)
            self._drawing_wire = None
            self._wire_points = []

    # ── 元件移动回调 ──
    def on_component_moved(self, comp):
        for wire in self._wires:
            new_pts = []
            changed = False
            for pt in wire.wire_points:
                snapped = self._snap_to_any_pin(pt)
                if snapped != pt:
                    new_pts.append(snapped)
                    changed = True
                else:
                    new_pts.append(pt)
            if changed:
                wire.wire_points = new_pts
                wire._build_path()

    def _snap_to_any_pin(self, pt: QPointF) -> QPointF:
        best = pt
        best_dist = PIN_SNAP_DIST
        for comp in self._components:
            for pin in comp.pins:
                sp = pin.scene_pos()
                d = math.hypot(pt.x() - sp.x(), pt.y() - sp.y())
                if d < best_dist:
                    best_dist = d
                    best = sp
        for gnd in self._grounds:
            sp = gnd.pin_scene_pos()
            d = math.hypot(pt.x() - sp.x(), pt.y() - sp.y())
            if d < best_dist:
                best_dist = d
                best = sp
        return best

    def _snap_wire_point(self, pt: QPointF) -> QPointF:
        pin_snapped = self._snap_to_any_pin(pt)
        if pin_snapped != pt:
            return pin_snapped
        return snap_to_grid(pt)

    def find_pin_at(self, pos: QPointF) -> tuple | None:
        for comp in self._components:
            pin = comp.find_pin_at(pos)
            if pin is not None:
                return (comp, pin)
        for gnd in self._grounds:
            pin = gnd.find_pin_at(pos)
            if pin is not None:
                return (gnd, pin)
        return None

    def find_nearest_pin(self, pos: QPointF) -> tuple | None:
        best = None
        best_dist = PIN_SNAP_DIST * 2
        for comp in self._components:
            for pin in comp.pins:
                sp = pin.scene_pos()
                d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
                if d < best_dist:
                    best_dist = d
                    best = (comp, pin)
        for gnd in self._grounds:
            sp = gnd.pin_scene_pos()
            d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
            if d < best_dist:
                best_dist = d
                best = (gnd, gnd.pin)
        return best

    # ── 连通性检测 (Union-Find) ──
    def detect_connectivity(self):
        pin_map: dict[int, Pin] = {}
        pin_to_comp: dict[int, tuple] = {}
        pid = 0

        for comp in self._components:
            for i, pin in enumerate(comp.pins):
                pin_map[pid] = pin
                pin_to_comp[pid] = (comp, i)
                pid += 1

        for gnd in self._grounds:
            pin_map[pid] = gnd.pin
            pin_to_comp[pid] = (gnd, 0)
            pid += 1

        parent = list(range(pid))
        rank = [0] * pid

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(x, y):
            rx, ry = find(x), find(y)
            if rx == ry:
                return
            if rank[rx] < rank[ry]:
                rx, ry = ry, rx
            parent[ry] = rx
            if rank[rx] == rank[ry]:
                rank[rx] += 1

        for wire in self._wires:
            pts = wire.endpoints()
            wire_pins = set()
            for pt in pts:
                for idx, pin in pin_map.items():
                    if pin.is_close(pt):
                        wire_pins.add(idx)
            wire_list = list(wire_pins)
            for i in range(len(wire_list)):
                for j in range(i + 1, len(wire_list)):
                    if find(wire_list[i]) != find(wire_list[j]):
                        union(wire_list[i], wire_list[j])

        groups: dict[int, list[int]] = {}
        for idx in range(pid):
            root = find(idx)
            if root not in groups:
                groups[root] = []
            groups[root].append(idx)

        node_map = {}
        for root, members in groups.items():
            node_id = len(node_map) + 1
            for m in members:
                node_map[m] = node_id

        comp_nodes = {}
        for comp in self._components:
            nodes = []
            for i, pin in enumerate(comp.pins):
                for pid_check, (c, pi) in pin_to_comp.items():
                    if c is comp and pi == i:
                        nodes.append(node_map.get(pid_check, 0))
                        break
            comp_nodes[comp.name] = tuple(nodes)

        gnd_nodes = set()
        for gnd in self._grounds:
            for pid_check, (c, pi) in pin_to_comp.items():
                if c is gnd:
                    gnd_nodes.add(node_map.get(pid_check, 0))

        return groups, comp_nodes, gnd_nodes

    # ── 求解 ──
    def solve_circuit(self):
        from solver import solve as run_solver
        if not self._components:
            self.status_message.emit("\u6ca1\u6709\u7535\u8def\u5143\u4ef6")
            return False
        if not self._grounds:
            self.status_message.emit("\u8bf7\u5148\u653e\u7f6e\u63a5\u5730\u7b26\u53f7")
            return False

        groups, comp_nodes, gnd_nodes = self.detect_connectivity()

        self.circuit.clear()
        for comp in self._components:
            n_a, n_b = comp_nodes.get(comp.name, (0, 0))
            if n_a == 0 and n_b == 0:
                continue
            if comp.comp_type == ComponentType.RESISTOR:
                self.circuit.add_resistor(n_a, n_b, comp.value)
            elif comp.comp_type == ComponentType.VOLTAGE_SOURCE:
                self.circuit.add_voltage_source(n_a, n_b, comp.value)
            elif comp.comp_type == ComponentType.CURRENT_SOURCE:
                self.circuit.add_current_source(n_a, n_b, comp.value)

        if not self.circuit.components:
            self.status_message.emit("\u7535\u8def\u672a\u8fde\u901a\u6216\u5143\u4ef6\u7f3a\u5c11\u8fde\u63a5")
            return False

        try:
            self.result = run_solver(self.circuit, gnd_nodes)
            self._show_results()
            self.status_message.emit("\u6c42\u89e3\u6210\u529f")
            return True
        except Exception as e:
            self.status_message.emit(f"\u6c42\u89e3\u5931\u8d25\uff1a{e}")
            return False

    def _show_results(self):
        for item in list(self.items()):
            if isinstance(item, ResultTextItem):
                self.removeItem(item)
        if not self.result:
            return

        groups, comp_nodes, gnd_nodes = self.detect_connectivity()
        node_map = {}
        for root, members in groups.items():
            node_id = len(node_map) + 1
            for m in members:
                node_map[m] = node_id

        pin_map = {}
        pid = 0
        for comp in self._components:
            for i, pin in enumerate(comp.pins):
                pin_map[pid] = (comp, i)
                pid += 1
        for gnd in self._grounds:
            pin_map[pid] = (gnd, 0)
            pid += 1

        for node_id, v in self.result.node_voltages.items():
            for pid_check, (comp, pi) in pin_map.items():
                if node_map.get(pid_check) == node_id:
                    if isinstance(comp, ComponentItem):
                        sp = comp.pins[pi].scene_pos()
                        ti = ResultTextItem(
                            f"{v:.2f}V", sp + QPointF(-15, -22),
                            QColor(0, 0, 200))
                        self.addItem(ti)
                    break

        for comp in self._components:
            cur = self.result.branch_currents.get(comp.name, 0)
            cx = comp.pos().x()
            cy = comp.pos().y() + 38
            d = "\u2192" if cur >= 0 else "\u2190"
            ti = ResultTextItem(
                f"{d}{abs(cur):.4f}A", QPointF(cx - 20, cy),
                QColor(180, 0, 0))
            self.addItem(ti)

    def export_netlist(self) -> str:
        groups, comp_nodes, gnd_nodes = self.detect_connectivity()
        node_map = {}
        for root, members in groups.items():
            node_id = len(node_map) + 1
            for m in members:
                node_map[m] = node_id

        lines = ["* \u7535\u8def\u7f51\u8868", ""]
        if gnd_nodes:
            lines.append(f".ground {' '.join(str(n) for n in sorted(gnd_nodes))}")
        for comp in self._components:
            n_a, n_b = comp_nodes.get(comp.name, (0, 0))
            lines.append(f"{comp.name} {n_a} {n_b} {comp.value}")
        lines.append("")
        lines.append(".end")
        return "\n".join(lines)

    def clear_all(self):
        for lst in [self._components, self._wires, self._grounds]:
            for item in list(lst):
                self.removeItem(item)
        for item in list(self.items()):
            if isinstance(item, ResultTextItem):
                self.removeItem(item)
        self._components.clear()
        self._wires.clear()
        self._grounds.clear()
        self._drawing_wire = None
        self._wire_points = []
        self._remove_ghost()
        self.result = None
        self.circuit.clear()

    # ── 鼠标事件 ──
    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        pos = event.scenePos()

        if self.mode in ("RESISTOR", "VSOURCE", "ISOURCE"):
            type_map = {
                "RESISTOR": ComponentType.RESISTOR,
                "VSOURCE": ComponentType.VOLTAGE_SOURCE,
                "ISOURCE": ComponentType.CURRENT_SOURCE,
            }
            defaults = {
                ComponentType.RESISTOR: 100.0,
                ComponentType.VOLTAGE_SOURCE: 12.0,
                ComponentType.CURRENT_SOURCE: 0.1,
            }
            ctype = type_map[self.mode]
            val = defaults[ctype]
            self.add_component(ctype, val, snap_to_grid(pos))
            self.status_message.emit(
                "\u5df2\u653e\u7f6e " + self._components[-1].name +
                "\uff0c\u53cc\u51fb\u53ef\u7f16\u8f91\u53c2\u6570")
            super().mousePressEvent(event)
            return

        if self.mode == "GROUND":
            self.add_ground(snap_to_grid(pos))
            super().mousePressEvent(event)
            return

        if self.mode == "WIRE":
            pin_info = self.find_nearest_pin(pos)
            if pin_info is not None:
                comp, pin = pin_info
                pin_pos = pin.scene_pos()
                if self._drawing_wire is None:
                    self._wire_points = [pin_pos]
                    self._drawing_wire = WireItem(self._wire_points)
                    self._drawing_wire.set_preview(pin_pos)
                    self.addItem(self._drawing_wire)
                    self._wires.append(self._drawing_wire)
                    self.status_message.emit(
                        "\u5bfc\u7ebf\u5df2\u5f00\u59cb\uff0c\u70b9\u51fb\u6dfb\u52a0\u6298\u70b9\uff0c\u53cc\u51fb\u5f15\u811a\u7ed3\u675f")
                else:
                    if pin_pos != self._wire_points[-1]:
                        self._wire_points.append(pin_pos)
                        self._drawing_wire.wire_points = list(self._wire_points)
                        self._drawing_wire.set_preview(None)
                    self._finish_wire()
                    self.status_message.emit(
                        "\u5bfc\u7ebf\u5df2\u7ed3\u675f\uff0c\u53ef\u7ee7\u7eed\u753b\u7ebf")
            else:
                grid_pt = snap_to_grid(pos)
                if self._drawing_wire is not None:
                    if grid_pt != self._wire_points[-1]:
                        self._wire_points.append(grid_pt)
                        self._drawing_wire.wire_points = list(self._wire_points)
                        self._drawing_wire.set_preview(grid_pt)
                    self.status_message.emit(
                        "\u5bfc\u7ebf\u7ed8\u5236\u4e2d\uff0c\u70b9\u51fb\u6dfb\u52a0\u6298\u70b9\uff0c\u53cc\u51fb\u7a7a\u767d\u5904\u7ed3\u675f")
                else:
                    self._wire_points = [grid_pt]
                    self._drawing_wire = WireItem(self._wire_points)
                    self._drawing_wire.set_preview(grid_pt)
                    self.addItem(self._drawing_wire)
                    self._wires.append(self._drawing_wire)
                    self.status_message.emit(
                        "\u5bfc\u7ebf\u5df2\u5f00\u59cb\uff0c\u70b9\u51fb\u6dfb\u52a0\u6298\u70b9")
            super().mousePressEvent(event)
            return

        if self.mode == "DELETE":
            for gnd in list(self._grounds):
                if gnd.find_pin_at(pos) is not None or \
                   gnd.boundingRect().translated(gnd.pos()).contains(pos):
                    self.remove_ground(gnd)
                    super().mousePressEvent(event)
                    return
            for comp in list(self._components):
                if comp.shape().contains(comp.mapFromScene(pos)):
                    self.remove_component(comp)
                    super().mousePressEvent(event)
                    return
            for wire in list(self._wires):
                if wire.shape().contains(wire.mapFromScene(pos)):
                    self.remove_wire(wire)
                    super().mousePressEvent(event)
                    return
            super().mousePressEvent(event)
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.scenePos()
        if self.mode == "WIRE" and self._drawing_wire is not None:
            pin_info = self.find_nearest_pin(pos)
            if pin_info is not None:
                preview = pin_info[1].scene_pos()
            else:
                preview = snap_to_grid(pos)
            self._drawing_wire.set_preview(preview)
        elif self.mode in ("RESISTOR", "VSOURCE", "ISOURCE") and self._ghost_type:
            self._update_ghost(snap_to_grid(pos))
        super().mouseMoveEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseDoubleClickEvent(event)
            return
        pos = event.scenePos()
        if self.mode == "WIRE":
            self._finish_wire()
            self.status_message.emit("\u5bfc\u7ebf\u5df2\u7ed3\u675f")
            super().mouseDoubleClickEvent(event)
            return
        for comp in self._components:
            if comp.shape().contains(comp.mapFromScene(pos)):
                self._edit_component_value(comp)
                break
        super().mouseDoubleClickEvent(event)

    def _edit_component_value(self, comp: ComponentItem):
        labels = {
            ComponentType.RESISTOR: "\u7535\u963b (\u03a9):",
            ComponentType.VOLTAGE_SOURCE: "\u7535\u538b (V):",
            ComponentType.CURRENT_SOURCE: "\u7535\u6d41 (A):",
        }
        label = labels.get(comp.comp_type, "\u503c")
        val, ok = QInputDialog.getDouble(
            None, f"\u7f16\u8f91 {comp.name}", label,
            comp.value, 0.0001, 1e9, 4)
        if ok:
            comp.value = val
            comp.update()

    def drawBackground(self, painter: QPainter, rect: QRectF):
        super().drawBackground(painter, rect)


# ═══════════════════════════════════════════════════════════════
#  视图
# ═══════════════════════════════════════════════════════════════
class CircuitView(QGraphicsView):
    def __init__(self, scene: CircuitScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setMinimumSize(700, 500)
        self._panning = False
        self._pan_start = QPointF()

    def wheelEvent(self, event):
        factor = 1.15
        if event.angleDelta().y() > 0:
            self.scale(factor, factor)
        else:
            self.scale(1 / factor, 1 / factor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._panning:
            delta = event.position() - self._pan_start
            self._pan_start = event.position()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)
