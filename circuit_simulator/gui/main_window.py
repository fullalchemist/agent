from PySide6.QtWidgets import (
    QMainWindow, QToolBar, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QStatusBar, QMessageBox,
    QTableWidget, QTableWidgetItem, QDockWidget,
    QGroupBox, QTabWidget, QDialog, QDialogButtonBox,
    QPlainTextEdit, QSplitter, QFrame,
    QApplication
)
from PySide6.QtGui import QAction, QFont, QColor, QIcon, QPainter, QPixmap
from PySide6.QtCore import Qt, QSize, QPointF

from gui.schematic import (
    CircuitScene, CircuitView, ComponentItem,
    GroundSymbol, WireItem
)
from model import ComponentType


STYLE_TOOLBAR = (
    "QPushButton { padding: 5px 10px; border: 1px solid #ccc; "
    "border-radius: 4px; background: #f8f9fa; font-size: 12px; }"
    "QPushButton:hover { background: #e9ecef; }"
    "QPushButton:pressed { background: #dee2e6; }"
)

STYLE_PALETTE_BTN = (
    "QPushButton { padding: 8px 6px; border: 2px solid transparent; "
    "border-radius: 6px; background: #f0f4f8; font-size: 12px; "
    "text-align: center; }"
    "QPushButton:hover { background: #e3ecf5; border-color: #a0c4e8; }"
    "QPushButton:pressed { background: #d0e3f5; }"
    "QPushButton:checked { background: #d0e3f5; border-color: #0078d4; "
    "font-weight: bold; }"
)

STYLE_MODE_BTN = (
    "QPushButton { padding: 6px 8px; border: 1px solid #ccc; "
    "border-radius: 4px; background: #f8f9fa; font-size: 12px; }"
    "QPushButton:hover { background: #e9ecef; }"
    "QPushButton:pressed { background: #dee2e6; }"
    "QPushButton:checked { background: #0078d4; color: white; "
    "border-color: #0078d4; }"
)

STYLE_ACTION = (
    "QPushButton { padding: 6px 12px; border: 1px solid #aaa; "
    "border-radius: 4px; background: #e8f0fe; font-size: 13px; "
    "font-weight: bold; }"
    "QPushButton:hover { background: #d0e3f5; }"
    "QPushButton:pressed { background: #b8d8f8; }"
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("\u57fa\u5c14\u970d\u592b\u5b9a\u5f8b\u7535\u8def\u6c42\u89e3\u5668 (KCL / KVL)")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 850)

        self.scene = CircuitScene()
        self.scene.status_message.connect(self._on_status)

        self.view = CircuitView(self.scene)
        self.view.setStyleSheet(
            "background-color: #f8f9fa; border: 1px solid #dee2e6;")

        self._palette_buttons: dict[str, QPushButton] = {}

        self._setup_palette_dock()
        self._setup_toolbar()
        self._setup_results_dock()
        self._setup_status_bar()
        self.setCentralWidget(self.view)

        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._context_menu)

    # ═══════════════════════════════════════════════════
    #  左侧元件选择面板
    # ═══════════════════════════════════════════════════
    def _setup_palette_dock(self):
        dock = QDockWidget("\u5143\u4ef6\u9762\u677f", self)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea |
            Qt.DockWidgetArea.RightDockWidgetArea)
        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        dock.setMinimumWidth(160)
        dock.setMaximumWidth(200)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)

        # ── 元件 ──
        comp_group = QGroupBox("\u7535\u8def\u5143\u4ef6")
        comp_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        comp_layout = QVBoxLayout(comp_group)
        comp_layout.setSpacing(4)

        comp_defs = [
            ("R", "\u7535\u963b \u2126", ComponentType.RESISTOR),
            ("V", "\u7535\u538b\u6e90 V", ComponentType.VOLTAGE_SOURCE),
            ("I", "\u7535\u6d41\u6e90 I", ComponentType.CURRENT_SOURCE),
        ]
        for i, (key, label, ctype) in enumerate(comp_defs):
            btn = QPushButton(label)
            btn.setStyleSheet(STYLE_PALETTE_BTN)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, c=ctype: self._select_component(c))
            comp_layout.addWidget(btn)
            self._palette_buttons[key] = btn

        layout.addWidget(comp_group)

        # ── 工具 ──
        tool_group = QGroupBox("\u5de5\u5177")
        tool_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        tool_layout = QVBoxLayout(tool_group)
        tool_layout.setSpacing(4)

        wire_btn = QPushButton("\u2500 \u5bfc\u7ebf")
        wire_btn.setStyleSheet(STYLE_PALETTE_BTN)
        wire_btn.setCheckable(True)
        wire_btn.clicked.connect(lambda: self._set_mode("WIRE"))
        tool_layout.addWidget(wire_btn)
        self._palette_buttons["WIRE"] = wire_btn

        gnd_btn = QPushButton("\u23DA \u63a5\u5730")
        gnd_btn.setStyleSheet(STYLE_PALETTE_BTN)
        gnd_btn.setCheckable(True)
        gnd_btn.clicked.connect(lambda: self._set_mode("GROUND"))
        tool_layout.addWidget(gnd_btn)
        self._palette_buttons["GROUND"] = gnd_btn

        sel_btn = QPushButton("\u2707 \u9009\u62e9")
        sel_btn.setStyleSheet(STYLE_PALETTE_BTN)
        sel_btn.setCheckable(True)
        sel_btn.setChecked(True)
        sel_btn.clicked.connect(lambda: self._set_mode("SELECT"))
        tool_layout.addWidget(sel_btn)
        self._palette_buttons["SELECT"] = sel_btn

        del_btn = QPushButton("\u2716 \u5220\u9664")
        del_btn.setStyleSheet(STYLE_PALETTE_BTN)
        del_btn.setCheckable(True)
        del_btn.clicked.connect(lambda: self._set_mode("DELETE"))
        tool_layout.addWidget(del_btn)
        self._palette_buttons["DELETE"] = del_btn

        rot_btn = QPushButton("\u21bb \u65cb\u8f6c")
        rot_btn.setStyleSheet(STYLE_PALETTE_BTN)
        rot_btn.clicked.connect(self._on_rotate)
        tool_layout.addWidget(rot_btn)

        layout.addWidget(tool_group)

        # ── 操作按钮 ──
        act_group = QGroupBox("\u64cd\u4f5c")
        act_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        act_layout = QVBoxLayout(act_group)
        act_layout.setSpacing(4)

        solve_btn = QPushButton("\u25b6 \u6c42\u89e3\u7535\u8def")
        solve_btn.setStyleSheet(STYLE_ACTION)
        solve_btn.clicked.connect(self._on_solve)
        act_layout.addWidget(solve_btn)

        clear_btn = QPushButton("\u2716 \u6e05\u7a7a\u5168\u90e8")
        clear_btn.setStyleSheet(STYLE_ACTION)
        clear_btn.clicked.connect(self._on_clear)
        act_layout.addWidget(clear_btn)

        fit_btn = QPushButton("\u29c9 \u9002\u914d\u89c6\u56fe")
        fit_btn.setStyleSheet(STYLE_ACTION)
        fit_btn.clicked.connect(self._fit_view)
        act_layout.addWidget(fit_btn)

        layout.addWidget(act_group)

        # ── 示例 ──
        demo_group = QGroupBox("\u793a\u4f8b\u7535\u8def")
        demo_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        demo_layout = QVBoxLayout(demo_group)
        demo_layout.setSpacing(3)

        demos = [
            ("\u7535\u538b\u5206\u538b\u5668", "voltage_divider"),
            ("KCL \u5206\u6d41\u7535\u8def", "kcl"),
            ("\u60e0\u65af\u901a\u7535\u6865", "wheatstone"),
        ]
        for label, key in demos:
            b = QPushButton(label)
            b.setStyleSheet(
                "QPushButton { padding: 4px; border: 1px solid #ccc; "
                "border-radius: 3px; background: #f8f9fa; font-size: 11px; }"
                "QPushButton:hover { background: #e9ecef; }")
            b.clicked.connect(lambda checked, k=key: self._load_demo(k))
            demo_layout.addWidget(b)

        layout.addWidget(demo_group)
        layout.addStretch()

        dock.setWidget(container)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

    # ═══════════════════════════════════════════════════
    #  模式切换
    # ═══════════════════════════════════════════════════
    def _select_component(self, comp_type: ComponentType):
        type_mode = {
            ComponentType.RESISTOR: "RESISTOR",
            ComponentType.VOLTAGE_SOURCE: "VSOURCE",
            ComponentType.CURRENT_SOURCE: "ISOURCE",
        }
        mode = type_mode[comp_type]
        self._set_mode(mode)

    def _set_mode(self, mode: str):
        self.scene.mode = mode
        self.scene.cancel_ghost()
        if self.scene._drawing_wire is not None:
            self.scene._finish_wire()

        type_map = {
            "RESISTOR": ComponentType.RESISTOR,
            "VSOURCE": ComponentType.VOLTAGE_SOURCE,
            "ISOURCE": ComponentType.CURRENT_SOURCE,
        }
        if mode in type_map:
            self.scene.start_ghost(type_map[mode])

        for key, btn in self._palette_buttons.items():
            btn.setChecked(key == mode)

        mode_info = {
            "SELECT":   "\u9009\u62e9 / \u62d6\u52a8\u5143\u4ef6",
            "RESISTOR": "\u70b9\u51fb\u753b\u5e03\u653e\u7f6e\u7535\u963b",
            "VSOURCE":  "\u70b9\u51fb\u753b\u5e03\u653e\u7f6e\u7535\u538b\u6e90",
            "ISOURCE":  "\u70b9\u51fb\u753b\u5e03\u653e\u7f6e\u7535\u6d41\u6e90",
            "WIRE":     "\u70b9\u51fb\u5f15\u811a\u5f00\u59cb\u753b\u7ebf",
            "GROUND":   "\u70b9\u51fb\u753b\u5e03\u653e\u7f6e\u63a5\u5730\u7b26\u53f7",
            "DELETE":   "\u70b9\u51fb\u5220\u9664\u5143\u4ef6/\u5bfc\u7ebf/\u63a5\u5730",
        }
        self.scene.status_message.emit(
            f"\u5f53\u524d\u6a21\u5f0f\uff1a{mode_info.get(mode, mode)}")

    # ═══════════════════════════════════════════════════
    #  顶部工具栏（分区）
    # ═══════════════════════════════════════════════════
    def _setup_toolbar(self):
        tb = QToolBar("\u5feb\u6377\u680f")
        tb.setIconSize(QSize(20, 20))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        tb.setStyleSheet("QToolBar { spacing: 4px; }")
        self.addToolBar(tb)

        def add_btn(label, fn, tooltip=""):
            b = QPushButton(label)
            b.setStyleSheet(STYLE_TOOLBAR)
            if tooltip:
                b.setToolTip(tooltip)
            b.clicked.connect(fn)
            tb.addWidget(b)
            return b

        # 元件区
        add_btn("\u7535\u963b", lambda: self._select_component(ComponentType.RESISTOR),
                "\u653e\u7f6e\u7535\u963b (R)")
        add_btn("\u7535\u538b\u6e90", lambda: self._select_component(ComponentType.VOLTAGE_SOURCE),
                "\u653e\u7f6e\u7535\u538b\u6e90 (V)")
        add_btn("\u7535\u6d41\u6e90", lambda: self._select_component(ComponentType.CURRENT_SOURCE),
                "\u653e\u7f6e\u7535\u6d41\u6e90 (I)")
        tb.addSeparator()

        # 导线/接地区
        add_btn("\u5bfc\u7ebf", lambda: self._set_mode("WIRE"),
                "\u753b\u5bfc\u7ebf\u8fde\u63a5\u5f15\u811a")
        add_btn("\u63a5\u5730", lambda: self._set_mode("GROUND"),
                "\u653e\u7f6e\u63a5\u5730\u7b26\u53f7")
        tb.addSeparator()

        # 操作区
        add_btn("\u9009\u62e9", lambda: self._set_mode("SELECT"),
                "\u9009\u62e9/\u62d6\u52a8\u5143\u4ef6")
        add_btn("\u65cb\u8f6c", self._on_rotate,
                "\u65cb\u8f6c\u9009\u4e2d\u5143\u4ef6 90\u00b0 (R\u952e)")
        add_btn("\u5220\u9664", lambda: self._set_mode("DELETE"),
                "\u5220\u9664\u5143\u4ef6/\u5bfc\u7ebf/\u63a5\u5730")
        tb.addSeparator()

        # 求解区
        add_btn("\u25b6 \u6c42\u89e3", self._on_solve,
                "\u8fd0\u884c\u7535\u8def\u4eff\u771f\u6c42\u89e3")
        add_btn("\u6e05\u7a7a", self._on_clear,
                "\u6e05\u7a7a\u6240\u6709\u5143\u4ef6")
        add_btn("\u9002\u914d", self._fit_view,
                "\u9002\u914d\u89c6\u56fe")

    # ═══════════════════════════════════════════════════
    #  右侧结果面板
    # ═══════════════════════════════════════════════════
    def _setup_results_dock(self):
        dock = QDockWidget("\u6c42\u89e3\u7ed3\u679c", self)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.RightDockWidgetArea |
            Qt.DockWidgetArea.LeftDockWidgetArea)
        dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable |
            QDockWidget.DockWidgetFeature.DockWidgetFloatable)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(4)

        self.tabs = QTabWidget()
        self._setup_voltages_tab()
        self._setup_currents_tab()
        self._setup_power_tab()
        self._setup_kcl_tab()
        self.tabs.setCurrentIndex(0)
        layout.addWidget(self.tabs)

        help_group = QGroupBox("\u64cd\u4f5c\u6307\u5357")
        help_layout = QVBoxLayout(help_group)
        help_text = QLabel(
            "1. \u5728\u5de6\u4fa7\u9762\u677f\u9009\u62e9\u5143\u4ef6\u6216\u5de5\u5177\n"
            "2. \u70b9\u51fb\u753b\u5e03\u653e\u7f6e\u5143\u4ef6\uff0c\u53ef\u81ea\u7531\u62d6\u52a8\n"
            "3. \u9009\u62e9\u300c\u5bfc\u7ebf\u300d\u540e\u4f9d\u6b21\u70b9\u51fb\u5f15\u811a\u753b\u7ebf\n"
            "4. \u5bfc\u7ebf\u7aef\u70b9\u81ea\u52a8\u5bf9\u9f50\u6700\u8fd1\u683c\u70b9\n"
            "5. \u9009\u62e9\u300c\u63a5\u5730\u300d\u540e\u70b9\u51fb\u653e\u7f6e\u63a5\u5730\u7b26\n"
            "6. \u70b9\u51fb\u300c\u6c42\u89e3\u300d\u8fd0\u884c\u4eff\u771f\n\n"
            "\u4e2d\u952e\u62d6\u52a8\u5e73\u79fb\u753b\u5e03\uff0c\u6eda\u8f6e\u7f29\u653e\u3002\n"
            "\u7535\u538b\u84dd\u8272\u663e\u793a\uff0c\u7535\u6d41\u7ea2\u8272\u663e\u793a\u3002")
        help_text.setWordWrap(True)
        help_text.setStyleSheet("color: #555; font-size: 11px; padding: 4px;")
        help_layout.addWidget(help_text)
        layout.addWidget(help_group)

        dock.setWidget(container)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

    def _setup_voltages_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.tbl_voltages = QTableWidget()
        self.tbl_voltages.setColumnCount(2)
        self.tbl_voltages.setHorizontalHeaderLabels(["\u8282\u70b9", "\u7535\u538b (V)"])
        self.tbl_voltages.horizontalHeader().setStretchLastSection(True)
        self.tbl_voltages.setAlternatingRowColors(True)
        layout.addWidget(self.tbl_voltages)
        self.tabs.addTab(tab, "\u7535\u538b")

    def _setup_currents_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.tbl_currents = QTableWidget()
        self.tbl_currents.setColumnCount(2)
        self.tbl_currents.setHorizontalHeaderLabels(["\u5143\u4ef6", "\u7535\u6d41 (A)"])
        self.tbl_currents.horizontalHeader().setStretchLastSection(True)
        self.tbl_currents.setAlternatingRowColors(True)
        layout.addWidget(self.tbl_currents)
        self.tabs.addTab(tab, "\u7535\u6d41")

    def _setup_power_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.tbl_power = QTableWidget()
        self.tbl_power.setColumnCount(2)
        self.tbl_power.setHorizontalHeaderLabels(["\u5143\u4ef6", "\u529f\u7387 (W)"])
        self.tbl_power.horizontalHeader().setStretchLastSection(True)
        self.tbl_power.setAlternatingRowColors(True)
        layout.addWidget(self.tbl_power)
        self.tabs.addTab(tab, "\u529f\u7387")

    def _setup_kcl_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        info = QLabel(
            "KCL \u9a8c\u8bc1\uff1a\u6bcf\u4e2a\u8282\u70b9\u6d41\u51fa\u7535\u6d41\u4e4b\u548c\u5e94\u8be5\u7ea6\u7b49\u4e8e 0 A\u3002")
        info.setWordWrap(True)
        info.setStyleSheet("font-size: 11px; padding: 4px; color: #333;")
        layout.addWidget(info)
        self.tbl_kcl = QTableWidget()
        self.tbl_kcl.setColumnCount(3)
        self.tbl_kcl.setHorizontalHeaderLabels(
            ["\u8282\u70b9", "\u7535\u6d41\u548c (A)", "\u72b6\u6001"])
        self.tbl_kcl.horizontalHeader().setStretchLastSection(True)
        self.tbl_kcl.setAlternatingRowColors(True)
        layout.addWidget(self.tbl_kcl)
        self.tabs.addTab(tab, "KCL")

    def _setup_status_bar(self):
        self.statusBar().showMessage(
            "\u5c31\u7eea\u3002\u5728\u5de6\u4fa7\u9762\u677f\u9009\u62e9\u5143\u4ef6\uff0c\u70b9\u51fb\u753b\u5e03\u653e\u7f6e\u3002")

    # ═══════════════════════════════════════════════════
    #  操作
    # ═══════════════════════════════════════════════════
    def _on_solve(self):
        self.scene.solve_circuit()
        self._update_results()

    def _on_rotate(self):
        self.scene.rotate_selected()

    def _on_clear(self):
        reply = QMessageBox.question(
            self, "\u6e05\u7a7a\u5168\u90e8",
            "\u786e\u8ba4\u5220\u9664\u6240\u6709\u5143\u4ef6\u3001\u5bfc\u7ebf\u548c\u63a5\u5730\u7b26\u53f7\uff1f",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.scene.clear_all()
            self._clear_tables()
            self.scene.status_message.emit("\u7535\u8def\u5df2\u6e05\u7a7a")

    def _fit_view(self):
        self.view.fitInView(
            self.scene.sceneRect(),
            Qt.AspectRatioMode.KeepAspectRatio)

    def _on_status(self, msg: str):
        self.statusBar().showMessage(msg)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_R:
            self._on_rotate()
        elif event.key() == Qt.Key.Key_Escape:
            self._set_mode("SELECT")
        elif event.key() == Qt.Key.Key_Delete:
            self._set_mode("DELETE")
        else:
            super().keyPressEvent(event)

    def _context_menu(self, pos):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        scene_pos = self.view.mapToScene(pos)

        for comp in self.scene._components:
            if comp.shape().contains(comp.mapFromScene(scene_pos)):
                rotate_act = menu.addAction(f"\u65cb\u8f6c {comp.name}")
                rotate_act.triggered.connect(lambda: self.scene.rotate_selected())
                edit_act = menu.addAction(f"\u7f16\u8f91 {comp.name}")
                edit_act.triggered.connect(
                    lambda: self.scene._edit_component_value(comp))
                menu.addSeparator()
                del_act = menu.addAction(f"\u5220\u9664 {comp.name}")
                del_act.triggered.connect(
                    lambda: self.scene.remove_component(comp))
                break

        if menu.actions():
            menu.exec(self.view.mapToGlobal(pos))

    def _clear_tables(self):
        for tbl in [self.tbl_voltages, self.tbl_currents,
                     self.tbl_power, self.tbl_kcl]:
            tbl.setRowCount(0)

    def _update_results(self):
        self._clear_tables()
        result = self.scene.result
        if not result:
            return

        nodes = sorted(result.node_voltages.keys())
        self.tbl_voltages.setRowCount(len(nodes))
        for i, nid in enumerate(nodes):
            v = result.node_voltages[nid]
            self.tbl_voltages.setItem(i, 0, QTableWidgetItem(f"\u8282\u70b9 {nid}"))
            item = QTableWidgetItem(f"{v:.6f}")
            item.setForeground(QColor(0, 0, 180))
            self.tbl_voltages.setItem(i, 1, item)

        comps = sorted(result.branch_currents.keys())
        self.tbl_currents.setRowCount(len(comps))
        for i, cname in enumerate(comps):
            cur = result.branch_currents[cname]
            self.tbl_currents.setItem(i, 0, QTableWidgetItem(cname))
            item = QTableWidgetItem(f"{cur:.6f}")
            item.setForeground(QColor(180, 0, 0))
            self.tbl_currents.setItem(i, 1, item)

        comps_p = sorted(result.power_dissipation.keys())
        self.tbl_power.setRowCount(len(comps_p))
        for i, cname in enumerate(comps_p):
            p = result.power_dissipation[cname]
            self.tbl_power.setItem(i, 0, QTableWidgetItem(cname))
            item = QTableWidgetItem(f"{p:.6f}")
            item.setForeground(QColor(0, 100, 0) if p > 0 else QColor(150, 50, 0))
            self.tbl_power.setItem(i, 1, item)

        kcl_nodes = sorted(result.kcl_checks.keys())
        self.tbl_kcl.setRowCount(len(kcl_nodes))
        for i, nid in enumerate(kcl_nodes):
            i_sum = result.kcl_checks[nid]
            self.tbl_kcl.setItem(i, 0, QTableWidgetItem(f"\u8282\u70b9 {nid}"))
            item_val = QTableWidgetItem(f"{i_sum:.6e}")
            is_ok = abs(i_sum) < 1e-10
            status_text = "\u2713 \u6ee1\u8db3 KCL" if is_ok else "\u2717 \u8fdd\u53cd KCL"
            status_color = QColor(0, 140, 0) if is_ok else QColor(200, 0, 0)
            item_status = QTableWidgetItem(status_text)
            item_status.setForeground(status_color)
            self.tbl_kcl.setItem(i, 1, item_val)
            self.tbl_kcl.setItem(i, 2, item_status)

    # ═══════════════════════════════════════════════════
    #  示例电路
    # ═══════════════════════════════════════════════════
    def _load_demo(self, demo_key: str):
        self.scene.clear_all()
        self._clear_tables()
        self._set_mode("SELECT")

        cx = self.scene.sceneRect().center().x()
        cy = self.scene.sceneRect().center().y()

        if demo_key == "voltage_divider":
            v1 = self.scene.add_component(
                ComponentType.VOLTAGE_SOURCE, 12, QPointF(cx, cy + 120))
            r1 = self.scene.add_component(
                ComponentType.RESISTOR, 100, QPointF(cx, cy))
            r2 = self.scene.add_component(
                ComponentType.RESISTOR, 200, QPointF(cx, cy - 120))
            gnd = self.scene.add_ground(QPointF(cx + 90, cy - 120))
            self.scene.add_wire([v1.pins[0].scene_pos(), r1.pins[1].scene_pos()])
            self.scene.add_wire([r1.pins[0].scene_pos(), r2.pins[1].scene_pos()])
            self.scene.add_wire([r2.pins[0].scene_pos(), gnd.pin_scene_pos()])
            self.scene.add_wire([v1.pins[1].scene_pos(), gnd.pin_scene_pos()])

        elif demo_key == "kcl":
            v1 = self.scene.add_component(
                ComponentType.VOLTAGE_SOURCE, 24, QPointF(cx - 200, cy))
            r1 = self.scene.add_component(
                ComponentType.RESISTOR, 100, QPointF(cx - 60, cy))
            r2 = self.scene.add_component(
                ComponentType.RESISTOR, 200, QPointF(cx + 100, cy - 80))
            r3 = self.scene.add_component(
                ComponentType.RESISTOR, 150, QPointF(cx + 100, cy + 80))
            gnd = self.scene.add_ground(QPointF(cx + 90, cy + 80))
            self.scene.add_wire([v1.pins[0].scene_pos(), r1.pins[1].scene_pos()])
            self.scene.add_wire([r1.pins[0].scene_pos(), r2.pins[1].scene_pos()])
            self.scene.add_wire([r1.pins[0].scene_pos(), r3.pins[1].scene_pos()])
            self.scene.add_wire([r2.pins[0].scene_pos(), gnd.pin_scene_pos()])
            self.scene.add_wire([r3.pins[0].scene_pos(), gnd.pin_scene_pos()])
            self.scene.add_wire([v1.pins[1].scene_pos(), gnd.pin_scene_pos()])

        elif demo_key == "wheatstone":
            v1 = self.scene.add_component(
                ComponentType.VOLTAGE_SOURCE, 10, QPointF(cx - 200, cy))
            r1 = self.scene.add_component(
                ComponentType.RESISTOR, 100, QPointF(cx - 40, cy - 80))
            r2 = self.scene.add_component(
                ComponentType.RESISTOR, 200, QPointF(cx + 120, cy - 80))
            r3 = self.scene.add_component(
                ComponentType.RESISTOR, 100, QPointF(cx - 40, cy + 80))
            r4 = self.scene.add_component(
                ComponentType.RESISTOR, 200, QPointF(cx + 120, cy + 80))
            r5 = self.scene.add_component(
                ComponentType.RESISTOR, 500, QPointF(cx + 40, cy))
            gnd = self.scene.add_ground(QPointF(cx + 90, cy + 80))
            self.scene.add_wire([v1.pins[0].scene_pos(), r1.pins[1].scene_pos()])
            self.scene.add_wire([v1.pins[0].scene_pos(), r3.pins[1].scene_pos()])
            self.scene.add_wire([r1.pins[0].scene_pos(), r2.pins[1].scene_pos()])
            self.scene.add_wire([r2.pins[0].scene_pos(), r4.pins[0].scene_pos()])
            self.scene.add_wire([r4.pins[0].scene_pos(), gnd.pin_scene_pos()])
            self.scene.add_wire([r3.pins[0].scene_pos(), r4.pins[1].scene_pos()])
            self.scene.add_wire([r1.pins[0].scene_pos(), r5.pins[1].scene_pos()])
            self.scene.add_wire([r3.pins[0].scene_pos(), r5.pins[0].scene_pos()])
            self.scene.add_wire([v1.pins[1].scene_pos(), gnd.pin_scene_pos()])

        self._fit_view()
        self.scene.status_message.emit(
            "\u793a\u4f8b\u5df2\u52a0\u8f7d\uff0c\u70b9\u51fb\u300c\u6c42\u89e3\u300d\u8fd0\u884c\u4eff\u771f")


class NetlistDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("\u7f51\u8868\u5bfc\u5165 / \u5bfc\u51fa")
        self.setMinimumSize(600, 450)
        layout = QVBoxLayout(self)

        info = QLabel(
            "\u8f93\u5165 SPICE \u683c\u5f0f\u7684\u7535\u8def\u7f51\u8868\uff1a\n"
            "  R\u540d\u79f0  \u8282\u70b9+  \u8282\u70b9-  \u7535\u963b\u503c\n"
            "  V\u540d\u79f0  \u8282\u70b9+  \u8282\u70b9-  DC \u7535\u538b\u503c\n"
            "  I\u540d\u79f0  \u8282\u70b9+  \u8282\u70b9-  DC \u7535\u6d41\u503c\n"
            "  .ground \u8282\u70b91 [\u8282\u70b92 ...]")
        info.setStyleSheet("color: #555; font-size: 11px;")
        layout.addWidget(info)

        self.editor = QPlainTextEdit()
        self.editor.setFont(QFont("Consolas", 10))
        layout.addWidget(self.editor)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("\u786e\u8ba4")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("\u53d6\u6d88")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def set_netlist(self, text: str):
        self.editor.setPlainText(text)

    def get_netlist(self) -> str:
        return self.editor.toPlainText()
