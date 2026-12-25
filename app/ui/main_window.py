from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QFrame,
    QComboBox, QSpinBox, QDateEdit, QTableWidget,
    QTableWidgetItem, QMessageBox, QInputDialog,
    QHeaderView, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QLineEdit, QListWidget, QListWidgetItem, QCheckBox
)
from PySide6.QtCore import Qt, QDate
import json

from database import shifts, deliveries, inventory, purchases, persons, third_parties, employees, financial_accounts
from database.connection import get_connection

from app.ui.sales_page import SalesPage
from app.ui.financial_accounts_page import FinancialAccountsPage
from app.ui.expenses_page import ExpensesPage


class MainWindow(QMainWindow):

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.setMinimumSize(1100, 700)
        self.setStyleSheet("""
            QMainWindow { background-color: #F3F5F9; }
            QWidget#sidebar { background-color: #172033; }
            QLabel#logo { color: white; font-size: 25px; font-weight: bold; padding: 20px; }
            QPushButton { color: #DCE3F0; background-color: transparent; border: none; padding: 14px; text-align: left; font-size: 14px; }
            QPushButton:hover { background-color: #293750; }
            QPushButton:checked { background-color: #344766; color: white; font-weight: bold; border-left: 4px solid #4D9EFF; }
            QLabel#page_title { color: #172033; font-size: 24px; font-weight: bold; }
            QFrame#panel { background-color: white; border-radius: 8px; }
            QTableWidget { background-color: white; border: 1px solid #E1E5EC; gridline-color: #E1E5EC; }
            QHeaderView::section { background-color: #E9EDF4; padding: 8px; border: none; font-weight: bold; }
            QSpinBox, QComboBox, QDateEdit, QDoubleSpinBox, QLineEdit, QListWidget { padding: 7px; border: 1px solid #CBD2DF; border-radius: 4px; background: white; }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(10, 15, 10, 15)
        logo = QLabel("CONTROLZ")
        logo.setObjectName("logo")
        sidebar_layout.addWidget(logo)

        self.menu_items = ["Inicio", "Ventas", "Productos", "Inventario", "Compras", "Gastos", "Caja y turnos", "Terceros", "Empleados", "Nómina", "Reportes", "Configuración"]
        self.stack = QStackedWidget()
        self.buttons = []
        for item in self.menu_items:
            button = QPushButton(item)
            button.setCheckable(True)
            self.stack.addWidget(self.create_page(item))
            index = self.stack.count() - 1
            button.clicked.connect(lambda checked=False, i=index: self.change_page(i))
            sidebar_layout.addWidget(button)
            self.buttons.append(button)

        sidebar_layout.addStretch()
        version = QLabel("ControlZ v1.0")
        version.setStyleSheet("color: #8492A6; padding: 12px;")
        sidebar_layout.addWidget(version)
        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack)
        self.change_page(0)

    def create_page(self, name):
        if name == "Ventas":
            return SalesPage()
        if name == "Caja y turnos":
            return CashShiftsPage(self.current_user)
        if name == "Inventario":
            return InventoryPage()
        if name == "Compras":
            return PurchasesPage(self.current_user)
        if name == "Gastos":
            return ExpensesPage(self.current_user)
        if name == "Terceros":
            return ThirdPartiesPage()
        if name == "Empleados":
            return EmployeesPage()
        if name == "Configuración":
            return FinancialAccountsPage(self.current_user)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)
        title = QLabel(name)
        title.setObjectName("page_title")
        subtitle = QLabel(f"Módulo de {name}. Aquí construiremos sus funcionalidades.")
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addStretch()
        return page

    def change_page(self, index):
        self.stack.setCurrentIndex(index)
        for position, button in enumerate(self.buttons):
            button.setChecked(position == index)


class InventoryAdjustmentDialog(QDialog):
    """Permite establecer la existencia física de un producto en una ubicación."""

    def __init__(self, record, parent=None):
        super().__init__(parent)
        self.record = record
        self.setWindowTitle("Ajustar existencia")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.product_label = QLabel(
            f"{record['code']} - {record['name']}"
        )
        self.product_label.setWordWrap(True)

        self.location = QComboBox()
        self.location.addItem("Bodega", "warehouse")
        self.location.addItem("Local", "store")

        self.current_label = QLabel("0")
        self.quantity = QDoubleSpinBox()
        self.quantity.setRange(0, 9999999)
        self.quantity.setDecimals(2)
        self.quantity.setSingleStep(1)

        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Ej. Carga de inventario inicial")

        form.addRow("Producto:", self.product_label)
        form.addRow("Ubicación:", self.location)
        form.addRow("Existencia actual:", self.current_label)
        form.addRow("Existencia física:", self.quantity)
        form.addRow("Motivo:", self.notes)
        layout.addLayout(form)

        self.location.currentIndexChanged.connect(self.update_current)
        self.update_current()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar existencia")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def update_current(self):
        location = self.location.currentData()
        key = "warehouse_stock" if location == "warehouse" else "store_stock"
        current = float(self.record[key] or 0)
        self.current_label.setText(
            str(int(current)) if current.is_integer() else f"{current:g}"
        )
        self.quantity.setValue(current)

    def get_data(self):
        return {
            "location": self.location.currentData(),
            "quantity": self.quantity.value(),
            "notes": self.notes.text().strip() or None,
        }


class InventoryPage(QWidget):
    """Consulta y ajusta existencias generales y por ubicación."""

    def __init__(self):
        super().__init__()
        self.build_interface()
        self.load_inventory()

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(14)

        title = QLabel("Inventario")
        title.setObjectName("page_title")
        layout.addWidget(title)

        subtitle = QLabel(
            "Control de existencias por ubicación. Registra el inventario físico "
            "inicial y conserva el historial de ajustes."
        )
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Código", "Producto", "Bodega", "Local",
            "Total ubicaciones", "Inventario general"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.adjust_button = QPushButton("Registrar / ajustar existencia")
        self.refresh_button = QPushButton("Actualizar existencias")

        self.adjust_button.setStyleSheet(
            "QPushButton { background-color: #26364F; color: white; "
            "padding: 11px 16px; border-radius: 5px; font-weight: bold; }"
        )
        self.refresh_button.setStyleSheet(
            "QPushButton { background-color: #E5EAF2; color: #172033; "
            "padding: 11px 16px; border-radius: 5px; font-weight: bold; }"
        )

        self.adjust_button.clicked.connect(self.adjust_selected)
        self.refresh_button.clicked.connect(self.load_inventory)
        actions.addWidget(self.adjust_button)
        actions.addWidget(self.refresh_button)
        layout.addLayout(actions)

    @staticmethod
    def quantity(value):
        number = float(value or 0)
        return str(int(number)) if number.is_integer() else f"{number:g}"

    def load_inventory(self):
        try:
            self.records = inventory.get_all_inventory()
            self.table.setRowCount(0)
            for record in self.records:
                row = self.table.rowCount()
                self.table.insertRow(row)
                warehouse = float(record["warehouse_stock"] or 0)
                store = float(record["store_stock"] or 0)
                values = [
                    record["code"],
                    record["name"],
                    self.quantity(warehouse),
                    self.quantity(store),
                    self.quantity(warehouse + store),
                    self.quantity(record["stock_quantity"]),
                ]
                for column, value in enumerate(values):
                    self.table.setItem(row, column, QTableWidgetItem(str(value)))
                self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, record["product_id"])
        except Exception as error:
            QMessageBox.critical(
                self, "Error de inventario", f"No se pudieron cargar las existencias: {error}"
            )

    def adjust_selected(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(
                self, "Selecciona un producto",
                "Selecciona un producto para registrar su existencia física."
            )
            return

        product_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        record = next(
            (item for item in self.records if item["product_id"] == product_id),
            None
        )
        if record is None:
            QMessageBox.warning(self, "Producto no encontrado", "Actualiza el inventario e inténtalo de nuevo.")
            return

        dialog = InventoryAdjustmentDialog(record, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        data = dialog.get_data()
        try:
            result = inventory.set_location_stock(
                product_id=product_id,
                location=data["location"],
                new_quantity=data["quantity"],
                notes=data["notes"],
            )
            QMessageBox.information(
                self,
                "Existencia actualizada",
                "La existencia se actualizó correctamente.\n"
                f"Anterior: {self.quantity(result['previous_quantity'])}\n"
                f"Nueva: {self.quantity(result['new_quantity'])}\n"
                f"Inventario general: {self.quantity(result['total_quantity'])}"
            )
            self.load_inventory()
        except Exception as error:
            QMessageBox.critical(
                self, "No se pudo ajustar el inventario", str(error)
            )


class DeliveryDialog(QDialog):
    def __init__(self, shift_id, shift_type, parent=None):
        super().__init__(parent)
        self.shift_id = shift_id
        self.setWindowTitle("Registrar entrega del turno")
        self.resize(900, 620)
        layout = QVBoxLayout(self)
        info = QLabel(
            "Consulta las existencias de Bodega y registra las cantidades que pasarán a Local."
        )
        info.setStyleSheet("font-weight: bold; color: #172033;")
        layout.addWidget(info)

        employee_rows = self.load_employees()
        form = QFormLayout()
        self.main_employee = QComboBox()
        self.main_employee.addItem("Sin asignar", None)
        for employee_id, employee_name in employee_rows:
            self.main_employee.addItem(employee_name, employee_id)
        form.addRow("Responsable principal:", self.main_employee)

        self.participants = QListWidget()
        self.participants.setMaximumHeight(75)
        for employee_id, employee_name in employee_rows:
            item = QListWidgetItem(employee_name)
            item.setData(Qt.ItemDataRole.UserRole, employee_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.participants.addItem(item)
        form.addRow("Participantes adicionales:", self.participants)
        layout.addLayout(form)
        if not employee_rows:
            empty = QLabel(
                "No hay empleados activos registrados. Puedes registrar la entrega sin asignación."
            )
            empty.setStyleSheet("color: #9A3412;")
            layout.addWidget(empty)

        suggestions = deliveries.get_delivery_suggestions(shift_type)
        self.table = QTableWidget(len(suggestions), 5)
        self.table.setHorizontalHeaderLabels([
            "Producto", "Precio", "Existencia en Bodega", "Sugerido", "Entregado"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.inputs = {}

        for row, product in enumerate(suggestions):
            available = max(0, int(product.get("warehouse_stock") or 0))
            suggested = product["suggested_quantity"]
            suggested_text = "Variable" if suggested is None else str(suggested)
            suggested_value = 0 if suggested is None else min(int(suggested), available)

            self.table.setItem(
                row, 0,
                QTableWidgetItem(f"{product['code']} - {product['name']}")
            )
            self.table.setItem(row, 1, QTableWidgetItem(self.money(product["unit_price"])))
            self.table.setItem(row, 2, QTableWidgetItem(str(available)))
            self.table.setItem(row, 3, QTableWidgetItem(suggested_text))

            spin = QSpinBox()
            spin.setRange(0, available)
            spin.setSingleStep(1)
            spin.setValue(suggested_value)
            if available == 0:
                spin.setEnabled(False)
                spin.setToolTip("No hay existencias disponibles en Bodega.")
            else:
                spin.setToolTip(f"Máximo disponible en Bodega: {available}")
            self.table.setCellWidget(row, 4, spin)
            self.inputs[product["product_id"]] = spin

            if available == 0:
                for column in range(4):
                    cell = self.table.item(row, column)
                    if cell:
                        cell.setForeground(Qt.GlobalColor.darkRed)

        self.table.setMinimumHeight(230)
        layout.addWidget(self.table, 1)

        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Observaciones (opcional)")
        layout.addWidget(self.notes)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Registrar entrega")
        buttons.setStyleSheet("""
            QPushButton { color: white; background-color: #26364F; border: 1px solid #26364F; padding: 9px 18px; border-radius: 5px; min-width: 100px; font-weight: bold; }
            QPushButton:hover { color: white; background-color: #344766; }
            QPushButton:pressed { color: white; background-color: #172033; }
            QPushButton:disabled { color: #64748B; background-color: #E2E8F0; }
        """)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    @staticmethod
    def load_employees():
        connection = get_connection()
        try:
            rows = connection.execute("""
                SELECT e.id, per.first_name, per.last_name
                FROM employees e
                INNER JOIN persons per ON per.id = e.person_id
                WHERE e.is_active = 1 AND per.is_active = 1
                ORDER BY per.first_name, per.last_name
            """).fetchall()
            return [
                (row["id"], f"{row['first_name']} {row['last_name']}".strip())
                for row in rows
            ]
        finally:
            connection.close()

    def validate_and_accept(self):
        if not any(spin.value() > 0 for spin in self.inputs.values()):
            QMessageBox.warning(
                self, "Sin productos",
                "Indica una cantidad mayor que cero en al menos un producto."
            )
            return
        self.accept()

    def get_data(self):
        employee_ids = []
        for index in range(self.participants.count()):
            item = self.participants.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                employee_ids.append(item.data(Qt.ItemDataRole.UserRole))
        main_id = self.main_employee.currentData()
        employee_ids = [employee_id for employee_id in employee_ids if employee_id != main_id]
        items = [
            {"product_id": product_id, "quantity": int(spin.value())}
            for product_id, spin in self.inputs.items()
            if spin.value() > 0
        ]
        return items, main_id, employee_ids, self.notes.text().strip() or None


class SettlementDialog(QDialog):
    def __init__(self, delivery_data, parent=None):
        super().__init__(parent)
        self.delivery_data = delivery_data
        self.setWindowTitle("Liquidar entrega del turno")
        self.resize(760, 520)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Registra sobrantes y productos dañados. Vendidos se calcula automáticamente."))
        details = delivery_data["details"]
        self.table = QTableWidget(len(details), 5)
        self.table.setHorizontalHeaderLabels(["Producto", "Entregados", "Sobrantes", "Dañados", "Vendidos"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.inputs = {}
        for row, detail in enumerate(details):
            self.table.setItem(row, 0, QTableWidgetItem(f"{detail['code']} - {detail['name']}"))
            self.table.setItem(row, 1, QTableWidgetItem(str(int(detail["delivered_quantity"]))))
            returned = QSpinBox()
            damaged = QSpinBox()
            maximum = int(detail["delivered_quantity"])
            returned.setRange(0, maximum)
            damaged.setRange(0, maximum)
            sold_label = QLabel(str(maximum))
            returned.valueChanged.connect(lambda _value, r=returned, d=damaged, label=sold_label, total=maximum: label.setText(str(total-r.value()-d.value())))
            damaged.valueChanged.connect(lambda _value, r=returned, d=damaged, label=sold_label, total=maximum: label.setText(str(total-r.value()-d.value())))
            self.table.setCellWidget(row, 2, returned)
            self.table.setCellWidget(row, 3, damaged)
            self.table.setCellWidget(row, 4, sold_label)
            self.inputs[detail["product_id"]] = (returned, damaged, maximum)
        layout.addWidget(self.table)
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("Observaciones de liquidación (opcional)")
        layout.addWidget(self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Confirmar liquidación")
        buttons.setStyleSheet("""
            QPushButton { color: white; background-color: #26364F; border: 1px solid #26364F; padding: 9px 18px; border-radius: 5px; min-width: 100px; font-weight: bold; }
            QPushButton:hover { color: white; background-color: #344766; }
            QPushButton:pressed { color: white; background-color: #172033; }
            QPushButton:disabled { color: #64748B; background-color: #E2E8F0; }
        """)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def validate_and_accept(self):
        for returned, damaged, maximum in self.inputs.values():
            if returned.value() + damaged.value() > maximum:
                QMessageBox.warning(self, "Cantidades inválidas", "Sobrantes y dañados no pueden superar lo entregado.")
                return
        self.accept()

    def get_data(self):
        items = [
            {"product_id": product_id, "returned_quantity": returned.value(), "damaged_quantity": damaged.value()}
            for product_id, (returned, damaged, _maximum) in self.inputs.items()
        ]
        return items, self.notes.text().strip() or None


class CashShiftsPage(QWidget):
    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user
        self.build_interface()
        self.load_shifts()

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(12)
        title = QLabel("Caja y turnos")
        title.setObjectName("page_title")
        layout.addWidget(title)
        subtitle = QLabel("Apertura, entregas de productos, liquidación, cierre y consolidado diario.")
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(20, 16, 20, 16)
        panel_layout.addWidget(QLabel("Abrir nuevo turno"))
        form = QHBoxLayout()
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd/MM/yyyy")
        self.date_input.setDate(QDate.currentDate())
        self.shift_input = QComboBox()
        self.shift_input.addItem("Mañana", "morning")
        self.shift_input.addItem("Tarde", "afternoon")
        self.opening_cash_input = QSpinBox()
        self.opening_cash_input.setRange(0, 999999999)
        self.opening_cash_input.setSingleStep(10000)
        self.opening_cash_input.setSuffix(" COP")
        for label, widget in [("Fecha:", self.date_input), ("Turno:", self.shift_input), ("Efectivo inicial:", self.opening_cash_input)]:
            form.addWidget(QLabel(label))
            form.addWidget(widget)
        panel_layout.addLayout(form)
        self.open_button = QPushButton("Abrir turno")
        self.open_button.clicked.connect(self.open_shift)
        panel_layout.addWidget(self.open_button)
        layout.addWidget(panel)

        layout.addWidget(QLabel("Turnos registrados"))
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Fecha", "Turno", "Estado", "Efectivo inicial", "Efectivo esperado", "Efectivo contado", "Diferencia"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.delivery_button = QPushButton("Registrar entrega")
        self.delivery_button.clicked.connect(self.register_delivery)
        self.settlement_button = QPushButton("Liquidar entrega")
        self.settlement_button.clicked.connect(self.settle_delivery)
        self.close_button = QPushButton("Cerrar turno seleccionado")
        self.close_button.clicked.connect(self.close_shift)
        for button in (self.delivery_button, self.settlement_button, self.close_button):
            button.setStyleSheet("QPushButton { background-color: #26364F; color: white; padding: 10px; border-radius: 5px; font-weight: bold; }")
            actions.addWidget(button)
        layout.addLayout(actions)

        summary_panel = QFrame()
        summary_panel.setObjectName("panel")
        summary_layout = QHBoxLayout(summary_panel)
        summary_layout.addWidget(QLabel("Consolidado diario:"))
        self.summary_date_input = QDateEdit()
        self.summary_date_input.setCalendarPopup(True)
        self.summary_date_input.setDisplayFormat("dd/MM/yyyy")
        self.summary_date_input.setDate(QDate.currentDate())
        summary_layout.addWidget(self.summary_date_input)
        self.daily_summary_button = QPushButton("Ver consolidado")
        self.daily_summary_button.clicked.connect(self.show_daily_summary)
        summary_layout.addWidget(self.daily_summary_button)
        summary_layout.addStretch()
        layout.addWidget(summary_panel)
        self.refresh_button = QPushButton("Actualizar turnos")
        self.refresh_button.clicked.connect(self.load_shifts)
        layout.addWidget(self.refresh_button)

    def selected_shift(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selecciona un turno", "Selecciona un turno de la tabla.")
            return None
        return {
            "id": self.table.item(row, 0).data(Qt.ItemDataRole.UserRole),
            "status": self.table.item(row, 2).text(),
            "type": self.table.item(row, 1).data(Qt.ItemDataRole.UserRole),
        }

    def open_shift(self):
        try:
            shifts.open_shift(
            shift_date=self.date_input.date().toString("yyyy-MM-dd"),
            shift_type=self.shift_input.currentData(),
            opening_cash=self.opening_cash_input.value(),
            opened_by=self.current_user["id"],
        )
            QMessageBox.information(self, "Turno abierto", "El turno se abrió correctamente.")
            self.opening_cash_input.setValue(0)
            self.load_shifts()
        except Exception as error:
            QMessageBox.warning(self, "No se pudo abrir el turno", str(error))

    def load_shifts(self):
        try:
            records = shifts.get_all_shifts()
            self.table.setRowCount(0)
            for record in records:
                row = self.table.rowCount()
                self.table.insertRow(row)
                shift_name = "Mañana" if record["shift_type"] == "morning" else "Tarde"
                status = "Abierto" if record["status"] == "open" else "Cerrado"
                summary = shifts.get_shift_summary(record["id"])
                values = [record["shift_date"], shift_name, status, self.money(record["opening_cash"]), self.money(record["expected_cash"] if "expected_cash" in record.keys() else summary["expected_cash"]), self.money(record["closing_cash"]) if record["closing_cash"] is not None else "-", self.money(record["cash_difference"]) if record["cash_difference"] is not None else "-"]
                for column, value in enumerate(values):
                    self.table.setItem(row, column, QTableWidgetItem(str(value)))
                self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, record["id"])
                self.table.item(row, 1).setData(Qt.ItemDataRole.UserRole, record["shift_type"])
        except Exception as error:
            QMessageBox.critical(self, "Error", f"No se pudieron cargar los turnos:\n{error}")

    def register_delivery(self):
        selected = self.selected_shift()
        if not selected:
            return
        if selected["status"] != "Abierto":
            QMessageBox.warning(self, "Turno cerrado", "Solo puedes registrar entregas en turnos abiertos.")
            return
        try:
            if deliveries.get_delivery_by_shift(selected["id"]):
                QMessageBox.warning(self, "Entrega existente", "Este turno ya tiene una entrega registrada.")
                return
            dialog = DeliveryDialog(selected["id"], selected["type"], self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            items, main_id, employee_ids, notes = dialog.get_data()
            if not items:
                QMessageBox.warning(self, "Sin productos", "Registra al menos una cantidad entregada.")
                return
            delivery_id = deliveries.create_delivery(
                shift_id=selected["id"], items=items,
                main_employee_id=main_id, employee_ids=employee_ids, notes=notes,
            )
            QMessageBox.information(self, "Entrega registrada", f"Entrega #{delivery_id} registrada. Los productos fueron trasladados de Bodega a Local.")
        except Exception as error:
            QMessageBox.critical(self, "Error al registrar entrega", str(error))

    def settle_delivery(self):
        selected = self.selected_shift()
        if not selected:
            return
        if selected["status"] != "Abierto":
            QMessageBox.warning(self, "Turno cerrado", "Solo puedes liquidar una entrega de un turno abierto.")
            return
        try:
            data = deliveries.get_delivery_by_shift(selected["id"])
            if data is None:
                QMessageBox.warning(self, "Sin entrega", "Este turno todavía no tiene una entrega registrada.")
                return
            if data["delivery"]["status"] != "open":
                QMessageBox.information(self, "Ya liquidada", "La entrega de este turno ya fue liquidada.")
                return
            dialog = SettlementDialog(data, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            items, notes = dialog.get_data()
            confirm = QMessageBox.question(self, "Confirmar liquidación", "Se descontarán vendidos y dañados y los sobrantes volverán a Bodega. ¿Continuar?")
            if confirm != QMessageBox.StandardButton.Yes:
                return
            result = deliveries.settle_delivery(data["delivery"]["id"], items, notes)
            QMessageBox.information(self, "Liquidación completada", "\n".join([
                f"Venta resumida: {self.money(result['total_sales'])} COP",
                f"Unidades dañadas: {result['total_damaged']}",
                "Los sobrantes fueron devueltos a Bodega.",
            ]))
        except Exception as error:
            QMessageBox.critical(self, "Error al liquidar", str(error))

    def close_shift(self):
        selected = self.selected_shift()
        if not selected:
            return
        if selected["status"] != "Abierto":
            QMessageBox.warning(self, "Turno cerrado", "El turno seleccionado ya está cerrado.")
            return
        try:
            delivery_data = deliveries.get_delivery_by_shift(selected["id"])
            if delivery_data and delivery_data["delivery"]["status"] == "open":
                QMessageBox.warning(self, "Entrega pendiente", "Debes liquidar la entrega antes de cerrar el turno.")
                return
            closing_cash, accepted = QInputDialog.getInt(self, "Cerrar turno", "Introduce el efectivo contado en caja:", 0, 0, 999999999, 1)
            if not accepted:
                return
            if QMessageBox.question(self, "Confirmar cierre", "¿Confirmas el cierre de este turno?") != QMessageBox.StandardButton.Yes:
                return
            result = shifts.close_shift(
                shift_id=selected["id"],
                closing_cash=closing_cash,
                closed_by=self.current_user["id"],
    )
            QMessageBox.information(self, "Turno cerrado", "\n".join([
                f"Efectivo esperado: {self.money(result['expected_cash'])} COP",
                f"Efectivo contado: {self.money(result['closing_cash'])} COP",
                f"Diferencia: {self.money(result['cash_difference'])} COP",
            ]))
            self.load_shifts()
        except Exception as error:
            QMessageBox.critical(self, "Error al cerrar", str(error))

    def show_daily_summary(self):
        shift_date = self.summary_date_input.date().toString("yyyy-MM-dd")
        try:
            summary = shifts.get_daily_summary(shift_date)
            if not summary["shifts"]:
                QMessageBox.information(self, "Sin turnos", "No hay turnos registrados para la fecha seleccionada.")
                return
            methods = summary["sales_by_payment_method"]
            shift_lines = []
            for item in summary["shifts"]:
                shift_name = "Mañana" if item["shift_type"] == "morning" else "Tarde"
                state = "Abierto" if item["status"] == "open" else "Cerrado"
                shift_lines.append(f"{shift_name} ({state}): esperado {self.money(item['expected_cash'])} COP")
            lines = [
                f"Fecha: {shift_date}", "", "TURNOS", *shift_lines, "",
                "VENTAS COBRADAS",
                f"Efectivo: {self.money(methods['cash'])} COP",
                f"Transferencias: {self.money(methods['transfer'])} COP",
                f"Tarjeta: {self.money(methods['card'])} COP",
                f"Otros medios: {self.money(methods['other'])} COP",
                f"Total cobrado: {self.money(summary['sales_total_paid'])} COP", "",
                "CAJA Y GASTOS",
                f"Efectivo inicial acumulado: {self.money(summary['opening_cash'])} COP",
                f"Ingresos en efectivo: {self.money(summary['cash_income'])} COP",
                f"Gastos pagados en efectivo: {self.money(summary['cash_expenses'])} COP",
                f"Total de gastos pagados: {self.money(summary['expenses_total'])} COP",
                f"Efectivo esperado acumulado: {self.money(summary['expected_cash'])} COP",
                f"Efectivo contado acumulado: {self.money(summary['closing_cash'])} COP",
                f"Diferencia acumulada: {self.money(summary['cash_difference'])} COP",
            ]
            QMessageBox.information(self, "Consolidado diario", "\n".join(lines))
        except Exception as error:
            QMessageBox.critical(self, "Error en consolidado", str(error))

class PurchasesPage(QWidget):
    """Registro y edición controlada de compras en borrador."""

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user or {}
        self.editing_purchase_id = None
        self.build_interface()
        self.load_catalogs()
        self.load_purchases()

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 16)
        layout.setSpacing(7)

        title = QLabel("Compras")
        title.setObjectName("page_title")
        layout.addWidget(title)
        subtitle = QLabel(
            "Registra facturas de proveedores. Al confirmar, las cantidades ingresan automáticamente a Bodega."
        )
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        form = QFrame()
        form.setObjectName("panel")
        form_layout = QFormLayout(form)
        form_layout.setContentsMargins(14, 8, 14, 8)
        form_layout.setVerticalSpacing(5)
        self.supplier = QComboBox()
        self.invoice = QLineEdit()
        self.invoice.setPlaceholderText("Número de factura del proveedor")
        self.purchase_date = QDateEdit()
        self.purchase_date.setCalendarPopup(True)
        self.purchase_date.setDisplayFormat("dd/MM/yyyy")
        self.purchase_date.setDate(QDate.currentDate())
        self.condition = QComboBox()
        self.condition.addItem("Contado", "cash")
        self.condition.addItem("Crédito", "credit")
        self.condition.addItem("Abono parcial", "partial")
        self.discount = QSpinBox()
        self.discount.setRange(0, 999999999)
        self.discount.setSuffix(" COP")
        form_layout.addRow("Proveedor:", self.supplier)
        form_layout.addRow("Factura:", self.invoice)
        form_layout.addRow("Fecha de compra:", self.purchase_date)
        form_layout.addRow("Condición de pago:", self.condition)
        form_layout.addRow("Descuento general:", self.discount)
        layout.addWidget(form)

        layout.addWidget(QLabel("Productos de la compra"))
        self.items_table = QTableWidget(0, 5)
        self.items_table.setHorizontalHeaderLabels(
            ["Código", "Producto", "Cantidad", "Costo unitario", "Subtotal"]
        )
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.items_table.setAlternatingRowColors(True)
        self.items_table.setMinimumHeight(175)
        self.items_table.setMaximumHeight(190)
        layout.addWidget(self.items_table)

        total_panel = QFrame()
        total_panel.setObjectName("panel")
        total_layout = QHBoxLayout(total_panel)
        total_layout.setContentsMargins(14, 4, 14, 4)
        total_panel.setFixedHeight(42)
        total_layout.addStretch(1)
        self.total_label = QLabel("TOTAL: $0 COP")
        self.total_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.total_label.setStyleSheet(
            "font-size: 20px; font-weight: bold; color: #172033; padding: 4px;"
        )
        total_layout.addWidget(self.total_label)
        layout.addWidget(total_panel)
        self.discount.valueChanged.connect(self.update_total)

        buttons = QHBoxLayout()
        self.refresh_button = QPushButton("Editar compra seleccionada")
        self.refresh_button.clicked.connect(self.load_selected_purchase_for_edit)
        self.confirm_button = QPushButton("Registrar y confirmar compra")
        self.confirm_button.clicked.connect(self.save_purchase)
        self.cancel_edit_button = QPushButton("Cancelar edición")
        self.cancel_edit_button.clicked.connect(self.reset_form)
        self.confirm_selected_button = QPushButton("Confirmar compra seleccionada")
        self.confirm_selected_button.clicked.connect(self.confirm_selected_purchase)
        for button in (self.refresh_button, self.confirm_button, self.cancel_edit_button, self.confirm_selected_button):
            button.setMinimumHeight(40)
        self.refresh_button.setStyleSheet(
            "QPushButton { background-color: #E5EAF2; color: #172033; padding: 9px 14px; border-radius: 5px; font-weight: bold; }"
        )
        self.confirm_button.setStyleSheet(
            "QPushButton { background-color: #26364F; color: white; padding: 9px 14px; border-radius: 5px; font-weight: bold; }"
        )
        self.cancel_edit_button.setStyleSheet(
            "QPushButton { background-color: #FEE2E2; color: #991B1B; padding: 9px 14px; border-radius: 5px; font-weight: bold; }"
        )
        self.cancel_edit_button.setVisible(False)
        self.confirm_selected_button.setStyleSheet(
            "QPushButton { background-color: #0F766E; color: white; padding: 9px 14px; border-radius: 5px; font-weight: bold; }"
        )
        buttons.addWidget(self.refresh_button)
        buttons.addWidget(self.confirm_button)
        buttons.addWidget(self.cancel_edit_button)
        layout.addLayout(buttons)

        layout.addWidget(QLabel("Compras registradas (selecciona una fila para editar)"))
        self.history = QTableWidget(0, 6)
        self.history.setHorizontalHeaderLabels(
            ["Número", "Factura", "Proveedor ID", "Total", "Pagado", "Estado"]
        )
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.history.setMinimumHeight(95)
        self.history.setMaximumHeight(150)
        layout.addWidget(self.history)

        confirmation_actions = QHBoxLayout()
        confirmation_actions.addStretch(1)
        self.confirm_selected_button.setText("Confirmar borrador seleccionado e ingresar a Bodega")
        self.confirm_selected_button.setMinimumHeight(42)
        self.confirm_selected_button.setMinimumWidth(420)
        confirmation_actions.addWidget(self.confirm_selected_button)
        layout.addLayout(confirmation_actions)

    def load_catalogs(self):
        connection = get_connection()
        try:
            suppliers = connection.execute("""
                SELECT tp.id,
                       COALESCE(NULLIF(per.business_name, ''), TRIM(COALESCE(per.first_name, '') || ' ' || COALESCE(per.last_name, ''))) AS supplier_name
                FROM third_parties tp
                INNER JOIN persons per ON per.id = tp.person_id
                WHERE tp.is_supplier = 1 AND tp.is_active = 1 AND per.is_active = 1
                ORDER BY supplier_name
            """).fetchall()
            products = connection.execute("""
                SELECT id, code, name FROM products
                WHERE is_active = 1 AND product_type = 'product'
                ORDER BY name
            """).fetchall()
            self.supplier.clear()
            for row in suppliers:
                self.supplier.addItem(row["supplier_name"] or f"Proveedor {row['id']}", row["id"])
            self.items_table.blockSignals(True)
            self.items_table.setRowCount(len(products))
            for row, product in enumerate(products):
                self.items_table.setItem(row, 0, QTableWidgetItem(product["code"] or ""))
                self.items_table.setItem(row, 1, QTableWidgetItem(product["name"]))
                qty = QDoubleSpinBox()
                qty.setDecimals(2)
                qty.setRange(0, 1000000)
                cost = QSpinBox()
                cost.setRange(0, 999999999)
                cost.setSuffix(" COP")
                self.items_table.setCellWidget(row, 2, qty)
                self.items_table.setCellWidget(row, 3, cost)
                self.items_table.setItem(row, 4, QTableWidgetItem("$0"))
                qty.valueChanged.connect(self.update_total)
                cost.valueChanged.connect(self.update_total)
                self.items_table.item(row, 0).setData(Qt.ItemDataRole.UserRole, product["id"])
            self.items_table.blockSignals(False)
            self.update_total()
        except Exception as error:
            QMessageBox.critical(self, "Error de catálogos", str(error))
        finally:
            connection.close()
        self.load_purchases()

    def collect_items(self):
        items = []
        for row in range(self.items_table.rowCount()):
            product_id = self.items_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            quantity = self.items_table.cellWidget(row, 2).value()
            cost = self.items_table.cellWidget(row, 3).value()
            if quantity > 0:
                items.append({"product_id": product_id, "quantity": quantity, "unit_cost": cost})
        return items

    def update_total(self, *_args):
        subtotal = 0
        for row in range(self.items_table.rowCount()):
            qty_widget = self.items_table.cellWidget(row, 2)
            cost_widget = self.items_table.cellWidget(row, 3)
            if qty_widget is None or cost_widget is None:
                continue
            line = round(qty_widget.value() * cost_widget.value())
            subtotal += line
            cell = self.items_table.item(row, 4)
            if cell:
                cell.setText(self.money(line))
        self.total_label.setText(f"TOTAL: {self.money(max(0, subtotal - self.discount.value()))} COP")

    def load_selected_purchase_for_edit(self):
        row = self.history.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selecciona una compra", "Selecciona una compra del historial para editarla.")
            return
        purchase_id = self.history.item(row, 0).data(Qt.ItemDataRole.UserRole)
        try:
            data = purchases.get_purchase_by_id(purchase_id)
            purchase = data["purchase"]
            if purchase["status"] != "draft":
                QMessageBox.warning(
                    self, "Compra confirmada",
                    "Esta compra ya está confirmada. La edición de compras confirmadas requiere una corrección transaccional de inventario y finanzas; no se habilitará una edición que altere esos saldos sin compensación."
                )
                return
            self.editing_purchase_id = purchase_id
            self.supplier.setCurrentIndex(self.supplier.findData(purchase["third_party_id"]))
            self.invoice.setText(purchase["invoice_number"] or "")
            self.purchase_date.setDate(QDate.fromString(purchase["purchase_date"][:10], "yyyy-MM-dd"))
            self.condition.setCurrentIndex(self.condition.findData(purchase["payment_condition"]))
            self.discount.setValue(int(purchase["discount"] or 0))
            details = {detail["product_id"]: detail for detail in data["details"]}
            for index in range(self.items_table.rowCount()):
                product_id = self.items_table.item(index, 0).data(Qt.ItemDataRole.UserRole)
                detail = details.get(product_id)
                qty = self.items_table.cellWidget(index, 2)
                cost = self.items_table.cellWidget(index, 3)
                qty.setValue(float(detail["quantity"]) if detail else 0)
                cost.setValue(int(detail["unit_cost"]) if detail else 0)
            self.confirm_button.setText("Guardar cambios del borrador")
            self.cancel_edit_button.setVisible(True)
            self.update_total()
            QMessageBox.information(self, "Edición de compra", f"Editando {purchase['purchase_number']}. Los cambios aún no se han guardado.")
        except Exception as error:
            QMessageBox.critical(self, "No se pudo cargar la compra", str(error))

    def reset_form(self):
        self.editing_purchase_id = None
        self.invoice.clear()
        self.purchase_date.setDate(QDate.currentDate())
        self.condition.setCurrentIndex(0)
        self.discount.setValue(0)
        for row in range(self.items_table.rowCount()):
            self.items_table.cellWidget(row, 2).setValue(0)
            self.items_table.cellWidget(row, 3).setValue(0)
        self.confirm_button.setText("Registrar y confirmar compra")
        self.cancel_edit_button.setVisible(False)
        self.history.clearSelection()
        self.update_total()

    def save_draft_changes(self, items):
        reason, accepted = QInputDialog.getText(
            self, "Motivo de modificación", "Indica por qué se corrige esta compra:"
        )
        if not accepted:
            return False
        reason = reason.strip()
        if not reason:
            QMessageBox.warning(self, "Motivo obligatorio", "Debes indicar el motivo de la modificación.")
            return False
        user_id = self.current_user.get("id")
        if not user_id:
            raise ValueError("No se pudo identificar al usuario autenticado para registrar la auditoría.")

        connection = get_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            old = connection.execute(
                "SELECT * FROM purchases WHERE id = ?", (self.editing_purchase_id,)
            ).fetchone()
            if old is None or old["status"] != "draft":
                raise ValueError("La compra ya no está en borrador o no existe. Actualiza el historial.")
            old_details = connection.execute(
                "SELECT product_id, product_name, quantity, unit_cost, discount, subtotal FROM purchase_details WHERE purchase_id = ? ORDER BY id",
                (self.editing_purchase_id,),
            ).fetchall()
            subtotal = sum(round(item["quantity"] * item["unit_cost"]) for item in items)
            discount = self.discount.value()
            if discount > subtotal:
                raise ValueError("El descuento general no puede superar el subtotal de la compra.")
            total = subtotal - discount
            previous_values = {
                "third_party_id": old["third_party_id"], "invoice_number": old["invoice_number"],
                "purchase_date": old["purchase_date"], "payment_condition": old["payment_condition"],
                "subtotal": old["subtotal"], "discount": old["discount"], "total": old["total"],
                "details": [dict(item) for item in old_details],
            }
            new_details = []
            for item in items:
                product = connection.execute(
                    "SELECT name FROM products WHERE id = ?", (item["product_id"],)
                ).fetchone()
                if product is None:
                    raise ValueError(f"El producto {item['product_id']} ya no existe.")
                line_total = round(item["quantity"] * item["unit_cost"])
                new_details.append({
                    "product_id": item["product_id"], "product_name": product["name"],
                    "quantity": item["quantity"], "unit_cost": item["unit_cost"],
                    "discount": 0, "subtotal": line_total,
                })
            connection.execute(
                """UPDATE purchases SET third_party_id=?, invoice_number=?, purchase_date=?,
                   payment_condition=?, subtotal=?, discount=?, total=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (self.supplier.currentData(), self.invoice.text().strip(),
                 self.purchase_date.date().toString("yyyy-MM-dd"), self.condition.currentData(),
                 subtotal, discount, total, self.editing_purchase_id),
            )
            connection.execute("DELETE FROM purchase_details WHERE purchase_id = ?", (self.editing_purchase_id,))
            for detail in new_details:
                connection.execute(
                    """INSERT INTO purchase_details
                       (purchase_id, product_id, product_name, quantity, unit_cost, discount, subtotal)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (self.editing_purchase_id, detail["product_id"], detail["product_name"],
                     detail["quantity"], detail["unit_cost"], detail["discount"], detail["subtotal"]),
                )
            new_values = {
                "third_party_id": self.supplier.currentData(), "invoice_number": self.invoice.text().strip(),
                "purchase_date": self.purchase_date.date().toString("yyyy-MM-dd"),
                "payment_condition": self.condition.currentData(), "subtotal": subtotal,
                "discount": discount, "total": total, "details": new_details,
            }
            connection.execute(
                """INSERT INTO audit_log
                   (user_id, entity_type, entity_id, action, reason, previous_values, new_values)
                   VALUES (?, 'purchase', ?, 'update', ?, ?, ?)""",
                (user_id, self.editing_purchase_id, reason,
                 json.dumps(previous_values, ensure_ascii=False),
                 json.dumps(new_values, ensure_ascii=False)),
            )
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def save_purchase(self):
        supplier_id = self.supplier.currentData()
        invoice = self.invoice.text().strip()
        items = self.collect_items()
        if supplier_id is None:
            QMessageBox.warning(self, "Proveedor requerido", "No hay proveedores activos. Registra primero un proveedor en el módulo de terceros.")
            return
        if not invoice:
            QMessageBox.warning(self, "Factura requerida", "Escribe el número de factura.")
            return
        if not items:
            QMessageBox.warning(self, "Productos requeridos", "Indica una cantidad mayor que cero en al menos un producto.")
            return
        try:
            if self.editing_purchase_id is not None:
                if self.save_draft_changes(items):
                    QMessageBox.information(self, "Compra actualizada", "El borrador se modificó y la auditoría quedó registrada.")
                    self.reset_form()
                    self.load_purchases()
                return

            condition = self.condition.currentData()
            purchase_id = purchases.create_purchase_draft(
                third_party_id=supplier_id,
                invoice_number=invoice,
                purchase_date=self.purchase_date.date().toString("yyyy-MM-dd"),
                items=items,
                payment_condition=condition,
                discount=self.discount.value(),
            )
            payments = []
            if condition in ("cash", "partial"):
                total = sum(round(item["quantity"] * item["unit_cost"]) for item in items) - self.discount.value()
                if condition == "cash":
                    amount = total
                else:
                    amount, accepted = QInputDialog.getInt(
                        self, "Abono de compra",
                        f"Total de la compra: {self.money(total)} COP. Valor del abono:",
                        1, 1, max(1, total - 1), 1000,
                    )
                    if not accepted:
                        QMessageBox.information(self, "Borrador conservado", "La compra quedó guardada como borrador. No se modificó el inventario.")
                        self.load_purchases()
                        return
                connection = get_connection()
                try:
                    accounts = connection.execute(
                        "SELECT id, account_name, account_type FROM financial_accounts WHERE is_active = 1 ORDER BY account_name"
                    ).fetchall()
                finally:
                    connection.close()
                if not accounts:
                    QMessageBox.warning(self, "Sin cuentas", "No hay cuentas financieras activas. La compra quedó en borrador y no ingresó a Bodega.")
                    self.load_purchases()
                    return
                account_names = [f"{account['account_name']} ({account['account_type']})" for account in accounts]
                chosen, accepted = QInputDialog.getItem(
                    self, "Cuenta de pago", "Selecciona la cuenta desde la que se pagará:",
                    account_names, 0, False,
                )
                if not accepted:
                    QMessageBox.information(self, "Borrador conservado", "La compra quedó guardada como borrador. No se modificó el inventario.")
                    self.load_purchases()
                    return
                account = accounts[account_names.index(chosen)]
                method = "cash" if account["account_type"] == "cash" else (
                    "transfer" if account["account_type"] in ("bank", "digital_wallet") else "other"
                )
                payments = [{"account_id": account["id"], "payment_method": method, "amount": amount}]
            purchases.confirm_purchase(purchase_id, payments=payments)
            QMessageBox.information(self, "Compra confirmada", "La compra fue confirmada y sus productos ingresaron a Bodega.")
            self.reset_form()
            self.load_purchases()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo guardar la compra", str(error))
            self.load_purchases()

    def confirm_selected_purchase(self):
        """Confirma un borrador seleccionado y registra inventario/pagos una sola vez."""
        row = self.history.currentRow()
        if row < 0:
            QMessageBox.warning(
                self, "Selecciona una compra",
                "Selecciona una compra en borrador del historial para confirmarla."
            )
            return

        purchase_id = self.history.item(row, 0).data(Qt.ItemDataRole.UserRole)
        try:
            data = purchases.get_purchase_by_id(purchase_id)
            purchase = data["purchase"]
            if purchase["status"] != "draft":
                QMessageBox.information(
                    self, "Compra no disponible",
                    "Solo se pueden confirmar compras que estén en estado borrador."
                )
                return

            total = int(purchase["total"] or 0)
            condition = purchase["payment_condition"]
            payments = []

            if condition == "cash":
                amount = total
            elif condition == "partial":
                if total <= 1:
                    QMessageBox.warning(
                        self, "Total inválido",
                        "El total debe ser mayor que 1 COP para registrar un abono parcial."
                    )
                    return
                amount, accepted = QInputDialog.getInt(
                    self, "Abono de compra",
                    f"Total de la compra: {self.money(total)} COP. Valor del abono:",
                    1, 1, total - 1, 1000,
                )
                if not accepted:
                    return
            else:
                amount = 0

            if condition in ("cash", "partial"):
                connection = get_connection()
                try:
                    accounts = connection.execute(
                        "SELECT id, account_name, account_type FROM financial_accounts "
                        "WHERE is_active = 1 ORDER BY account_name"
                    ).fetchall()
                finally:
                    connection.close()

                if not accounts:
                    QMessageBox.warning(
                        self, "Sin cuentas financieras",
                        "No hay cuentas activas. La compra permanece en borrador y no se modifica el inventario."
                    )
                    return

                account_names = [
                    f"{account['account_name']} ({account['account_type']})"
                    for account in accounts
                ]
                chosen, accepted = QInputDialog.getItem(
                    self, "Cuenta de pago",
                    "Selecciona la cuenta desde la que se realizará el pago:",
                    account_names, 0, False,
                )
                if not accepted:
                    return

                account = accounts[account_names.index(chosen)]
                method = "cash" if account["account_type"] == "cash" else (
                    "transfer" if account["account_type"] in ("bank", "digital_wallet") else "other"
                )
                payments = [{
                    "account_id": account["id"],
                    "payment_method": method,
                    "amount": amount,
                }]

            confirmation = QMessageBox.question(
                self, "Confirmar ingreso a inventario",
                f"¿Confirmas la compra {purchase['purchase_number']} por "
                f"{self.money(total)} COP?\n\n"
                "Al confirmar, las cantidades ingresarán a Bodega y se registrarán "
                "los movimientos financieros correspondientes. Esta operación no se duplica."
            )
            if confirmation != QMessageBox.StandardButton.Yes:
                return

            purchases.confirm_purchase(purchase_id, payments=payments)
            QMessageBox.information(
                self, "Compra confirmada",
                "La compra fue confirmada correctamente. Sus productos ingresaron a Bodega "
                "y el inventario general fue actualizado."
            )
            self.reset_form()
            self.load_purchases()

        except Exception as error:
            QMessageBox.critical(
                self, "No se pudo confirmar la compra",
                str(error)
            )
            self.load_purchases()

    def load_purchases(self):
        try:
            records = purchases.get_all_purchases()
            self.history.setRowCount(0)
            for record in records:
                row = self.history.rowCount()
                self.history.insertRow(row)
                values = [
                    record["purchase_number"], record["invoice_number"],
                    str(record["third_party_id"]), self.money(record["total"]),
                    self.money(record["total_paid"]), record["status"].capitalize(),
                ]
                for column, value in enumerate(values):
                    self.history.setItem(row, column, QTableWidgetItem(str(value)))
                self.history.item(row, 0).setData(Qt.ItemDataRole.UserRole, record["id"])
        except Exception as error:
            QMessageBox.critical(self, "Error", f"No se pudieron cargar las compras: {error}")

class ThirdPartyDialog(QDialog):
    """Formulario de creación y edición de clientes y proveedores."""

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        self.data = data
        self.setWindowTitle("Editar tercero" if data else "Nuevo tercero")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.document_type = QComboBox()
        for label, value in [
            ("Cédula de ciudadanía", "CC"),
            ("Cédula de extranjería", "CE"),
            ("NIT", "NIT"),
            ("Pasaporte", "PAS"),
            ("PPT", "PPT"),
            ("Otro", "OTHER"),
        ]:
            self.document_type.addItem(label, value)

        self.document_number = QLineEdit()
        self.document_number.setPlaceholderText("Número de identificación")
        self.person_type = QComboBox()
        self.person_type.addItem("Persona natural", "natural")
        self.person_type.addItem("Persona jurídica", "legal")

        self.first_name = QLineEdit()
        self.last_name = QLineEdit()
        self.business_name = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        self.address = QLineEdit()
        self.city = QLineEdit()

        form.addRow("Tipo de documento:", self.document_type)
        form.addRow("Número de documento:", self.document_number)
        form.addRow("Tipo de persona:", self.person_type)
        form.addRow("Nombres:", self.first_name)
        form.addRow("Apellidos:", self.last_name)
        form.addRow("Razón social:", self.business_name)
        form.addRow("Teléfono:", self.phone)
        form.addRow("Correo electrónico:", self.email)
        form.addRow("Dirección:", self.address)
        form.addRow("Ciudad:", self.city)
        layout.addLayout(form)

        classification = QFrame()
        classification_layout = QHBoxLayout(classification)
        classification_layout.setContentsMargins(0, 4, 0, 4)
        self.is_customer = QCheckBox("Cliente")
        self.is_supplier = QCheckBox("Proveedor")
        classification_layout.addWidget(QLabel("Clasificación:"))
        classification_layout.addWidget(self.is_customer)
        classification_layout.addWidget(self.is_supplier)
        classification_layout.addStretch()
        layout.addWidget(classification)

        self.person_type.currentIndexChanged.connect(self.update_person_fields)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar")
        buttons.accepted.connect(self.validate_form)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if data:
            self.load_data(data)
        self.update_person_fields()

    def load_data(self, data):
        index = self.document_type.findData(data["document_type"])
        if index >= 0:
            self.document_type.setCurrentIndex(index)
        self.document_number.setText(data["document_number"] or "")
        index = self.person_type.findData(data["person_type"])
        if index >= 0:
            self.person_type.setCurrentIndex(index)
        self.first_name.setText(data["first_name"] or "")
        self.last_name.setText(data["last_name"] or "")
        self.business_name.setText(data["business_name"] or "")
        self.phone.setText(data["phone"] or "")
        self.email.setText(data["email"] or "")
        self.address.setText(data["address"] or "")
        self.city.setText(data["city"] or "")
        self.is_customer.setChecked(bool(data["is_customer"]))
        self.is_supplier.setChecked(bool(data["is_supplier"]))

    def update_person_fields(self):
        is_natural = self.person_type.currentData() == "natural"
        self.first_name.setEnabled(is_natural)
        self.last_name.setEnabled(is_natural)
        self.business_name.setEnabled(not is_natural)

    def validate_form(self):
        if not self.document_number.text().strip():
            QMessageBox.warning(self, "Dato requerido", "Escribe el número de documento.")
            self.document_number.setFocus()
            return
        if self.person_type.currentData() == "natural":
            if not self.first_name.text().strip() or not self.last_name.text().strip():
                QMessageBox.warning(self, "Datos requeridos", "Para una persona natural, registra nombres y apellidos.")
                return
        elif not self.business_name.text().strip():
            QMessageBox.warning(self, "Dato requerido", "Para una persona jurídica, registra la razón social.")
            return
        if not self.is_customer.isChecked() and not self.is_supplier.isChecked():
            QMessageBox.warning(self, "Clasificación requerida", "Selecciona Cliente, Proveedor o ambos.")
            return
        self.accept()

    def get_data(self):
        return {
            "document_type": self.document_type.currentData(),
            "document_number": self.document_number.text().strip(),
            "person_type": self.person_type.currentData(),
            "first_name": self.first_name.text().strip() or None,
            "last_name": self.last_name.text().strip() or None,
            "business_name": self.business_name.text().strip() or None,
            "phone": self.phone.text().strip() or None,
            "email": self.email.text().strip() or None,
            "address": self.address.text().strip() or None,
            "city": self.city.text().strip() or None,
            "is_customer": self.is_customer.isChecked(),
            "is_supplier": self.is_supplier.isChecked(),
        }


class ThirdPartiesPage(QWidget):
    """Administración de clientes y proveedores."""

    def __init__(self):
        super().__init__()
        self.build_interface()
        self.load_third_parties()

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 25)
        layout.setSpacing(12)

        title = QLabel("Terceros")
        title.setObjectName("page_title")
        layout.addWidget(title)
        subtitle = QLabel("Directorio centralizado de clientes y proveedores.")
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        toolbar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar por nombre, documento, teléfono o correo...")
        self.search_input.textChanged.connect(self.filter_rows)
        toolbar.addWidget(self.search_input, 1)

        self.type_filter = QComboBox()
        self.type_filter.addItem("Todos", "all")
        self.type_filter.addItem("Clientes", "customer")
        self.type_filter.addItem("Proveedores", "supplier")
        self.type_filter.currentIndexChanged.connect(self.filter_rows)
        toolbar.addWidget(self.type_filter)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Documento", "Nombre / Razón social", "Tipo", "Teléfono",
            "Correo", "Clasificación", "Ciudad"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.new_button = QPushButton("Nuevo tercero")
        self.edit_button = QPushButton("Editar seleccionado")
        self.deactivate_button = QPushButton("Desactivar")
        self.refresh_button = QPushButton("Actualizar")
        for button in (self.new_button, self.edit_button, self.deactivate_button, self.refresh_button):
            button.setMinimumHeight(40)
            actions.addWidget(button)
        self.new_button.setStyleSheet("QPushButton { background-color: #26364F; color: white; padding: 10px 14px; border-radius: 5px; font-weight: bold; }")
        self.edit_button.setStyleSheet("QPushButton { background-color: #E5EAF2; color: #172033; padding: 10px 14px; border-radius: 5px; font-weight: bold; }")
        self.deactivate_button.setStyleSheet("QPushButton { background-color: #FEE2E2; color: #991B1B; padding: 10px 14px; border-radius: 5px; font-weight: bold; }")
        self.refresh_button.setStyleSheet("QPushButton { background-color: #E5EAF2; color: #172033; padding: 10px 14px; border-radius: 5px; font-weight: bold; }")
        self.new_button.clicked.connect(self.create_third_party)
        self.edit_button.clicked.connect(self.edit_third_party)
        self.deactivate_button.clicked.connect(self.deactivate_selected)
        self.refresh_button.clicked.connect(self.load_third_parties)
        layout.addLayout(actions)

    @staticmethod
    def display_name(record):
        if record["person_type"] == "legal":
            return record["business_name"] or ""
        return " ".join(part for part in (record["first_name"], record["last_name"]) if part)

    def load_third_parties(self):
        try:
            records = third_parties.get_all_third_parties()
            self.table.setSortingEnabled(False)
            self.table.setRowCount(0)
            for record in records:
                row = self.table.rowCount()
                self.table.insertRow(row)
                roles = []
                if record["is_customer"]:
                    roles.append("Cliente")
                if record["is_supplier"]:
                    roles.append("Proveedor")
                values = [
                    f"{record['document_type']} {record['document_number']}",
                    self.display_name(record),
                    "Natural" if record["person_type"] == "natural" else "Jurídica",
                    record["phone"] or "",
                    record["email"] or "",
                    " / ".join(roles),
                    record["city"] or "",
                ]
                for column, value in enumerate(values):
                    self.table.setItem(row, column, QTableWidgetItem(str(value)))
                self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, record["id"])
            self.table.setSortingEnabled(True)
            self.filter_rows()
        except Exception as error:
            QMessageBox.critical(self, "Error de terceros", f"No se pudo cargar el directorio:\n{error}")

    def filter_rows(self, *_args):
        query = self.search_input.text().strip().casefold()
        selected_type = self.type_filter.currentData()
        for row in range(self.table.rowCount()):
            matches_text = any(
                query in (self.table.item(row, column).text().casefold() if self.table.item(row, column) else "")
                for column in range(self.table.columnCount())
            )
            classification = self.table.item(row, 5).text() if self.table.item(row, 5) else ""
            matches_type = (
                selected_type == "all"
                or (selected_type == "customer" and "Cliente" in classification)
                or (selected_type == "supplier" and "Proveedor" in classification)
            )
            self.table.setRowHidden(row, not (matches_text and matches_type))

    def selected_third_party_id(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selecciona un tercero", "Selecciona un registro de la tabla.")
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def create_third_party(self):
        dialog = ThirdPartyDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        data = dialog.get_data()
        try:
            person_id = persons.create_person(
                document_type=data["document_type"],
                document_number=data["document_number"],
                person_type=data["person_type"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                business_name=data["business_name"],
                phone=data["phone"],
                email=data["email"],
                address=data["address"],
                city=data["city"],
            )
            third_parties.create_third_party(
                person_id=person_id,
                is_customer=data["is_customer"],
                is_supplier=data["is_supplier"],
            )
            QMessageBox.information(self, "Tercero registrado", "El tercero se registró correctamente.")
            self.load_third_parties()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo registrar", str(error))

    def edit_third_party(self):
        third_party_id = self.selected_third_party_id()
        if third_party_id is None:
            return
        try:
            record = third_parties.get_third_party_by_id(third_party_id)
            if not record:
                QMessageBox.warning(self, "Registro no disponible", "No se encontró el tercero seleccionado.")
                return
            dialog = ThirdPartyDialog(record, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            data = dialog.get_data()
            persons.update_person(
                person_id=record["person_id"],
                document_type=data["document_type"],
                document_number=data["document_number"],
                person_type=data["person_type"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                business_name=data["business_name"],
                phone=data["phone"],
                email=data["email"],
                address=data["address"],
                city=data["city"],
            )
            third_parties.update_third_party(
                third_party_id=third_party_id,
                is_customer=data["is_customer"],
                is_supplier=data["is_supplier"],
            )
            QMessageBox.information(self, "Tercero actualizado", "Los datos se actualizaron correctamente.")
            self.load_third_parties()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo actualizar", str(error))

    def deactivate_selected(self):
        third_party_id = self.selected_third_party_id()
        if third_party_id is None:
            return
        if QMessageBox.question(
            self,
            "Confirmar desactivación",
            "El tercero dejará de aparecer en los listados activos. ¿Deseas continuar?",
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            third_parties.deactivate_third_party(third_party_id)
            QMessageBox.information(self, "Tercero desactivado", "El registro fue desactivado.")
            self.load_third_parties()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo desactivar", str(error))


class EmployeeDialog(QDialog):
    """Formulario de registro y edición de empleados."""

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        self.data = data
        self.setWindowTitle("Editar empleado" if data else "Nuevo empleado")
        self.setMinimumWidth(540)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(9)

        self.document_type = QComboBox()
        for label, value in [
            ("Cédula de ciudadanía", "CC"),
            ("Cédula de extranjería", "CE"),
            ("Pasaporte", "PAS"),
            ("PPT", "PPT"),
            ("Otro", "OTHER"),
        ]:
            self.document_type.addItem(label, value)

        self.document_number = QLineEdit()
        self.document_number.setPlaceholderText("Número de identificación")
        self.first_name = QLineEdit()
        self.last_name = QLineEdit()
        self.phone = QLineEdit()
        self.email = QLineEdit()
        self.address = QLineEdit()
        self.city = QLineEdit()

        self.position = QLineEdit()
        self.position.setPlaceholderText("Ej. Auxiliar de ventas")
        self.hire_date = QDateEdit()
        self.hire_date.setCalendarPopup(True)
        self.hire_date.setDisplayFormat("dd/MM/yyyy")
        self.hire_date.setDate(QDate.currentDate())

        self.base_salary = QSpinBox()
        self.base_salary.setRange(0, 999999999)
        self.base_salary.setSingleStep(50000)
        self.base_salary.setSuffix(" COP")

        self.contract_type = QComboBox()
        self.contract_type.addItem("No especificado", "")
        self.contract_type.addItem("Término indefinido", "indefinite")
        self.contract_type.addItem("Término fijo", "fixed_term")
        self.contract_type.addItem("Prestación de servicios", "services")
        self.contract_type.addItem("Obra o labor", "work_or_labor")
        self.contract_type.addItem("Aprendizaje", "apprenticeship")
        self.contract_type.addItem("Otro", "other")

        form.addRow("Tipo de documento:", self.document_type)
        form.addRow("Número de documento:", self.document_number)
        form.addRow("Nombres:", self.first_name)
        form.addRow("Apellidos:", self.last_name)
        form.addRow("Teléfono:", self.phone)
        form.addRow("Correo electrónico:", self.email)
        form.addRow("Dirección:", self.address)
        form.addRow("Ciudad:", self.city)
        form.addRow("Cargo:", self.position)
        form.addRow("Fecha de ingreso:", self.hire_date)
        form.addRow("Salario base:", self.base_salary)
        form.addRow("Tipo de contrato:", self.contract_type)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar empleado")
        buttons.accepted.connect(self.validate_form)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if data:
            self.load_data(data)

    def load_data(self, data):
        index = self.document_type.findData(data["document_type"])
        if index >= 0:
            self.document_type.setCurrentIndex(index)
        self.document_number.setText(data["document_number"] or "")
        self.first_name.setText(data["first_name"] or "")
        self.last_name.setText(data["last_name"] or "")
        self.phone.setText(data["phone"] or "")
        self.email.setText(data["email"] or "")
        self.position.setText(data["position"] or "")
        self.hire_date.setDate(
            QDate.fromString(data["hire_date"], "yyyy-MM-dd")
            if data["hire_date"] else QDate.currentDate()
        )
        self.base_salary.setValue(int(data["base_salary"] or 0))
        index = self.contract_type.findData(data["contract_type"] or "")
        if index >= 0:
            self.contract_type.setCurrentIndex(index)

        person = persons.get_person_by_id(data["person_id"])
        if person:
            self.address.setText(person["address"] or "")
            self.city.setText(person["city"] or "")

    def validate_form(self):
        if not self.document_number.text().strip():
            QMessageBox.warning(self, "Documento requerido", "Introduce el número de documento.")
            return
        if not self.first_name.text().strip() or not self.last_name.text().strip():
            QMessageBox.warning(self, "Nombre requerido", "Introduce los nombres y apellidos del empleado.")
            return
        self.accept()

    def get_data(self):
        return {
            "document_type": self.document_type.currentData(),
            "document_number": self.document_number.text().strip(),
            "first_name": self.first_name.text().strip(),
            "last_name": self.last_name.text().strip(),
            "phone": self.phone.text().strip() or None,
            "email": self.email.text().strip() or None,
            "address": self.address.text().strip() or None,
            "city": self.city.text().strip() or None,
            "position": self.position.text().strip() or None,
            "hire_date": self.hire_date.date().toString("yyyy-MM-dd"),
            "base_salary": self.base_salary.value(),
            "contract_type": self.contract_type.currentData() or None,
        }


class EmployeesPage(QWidget):
    """Directorio y administración del personal de la empresa."""

    def __init__(self):
        super().__init__()
        self.build_interface()
        self.load_employees()

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 18)
        layout.setSpacing(10)

        title = QLabel("Empleados")
        title.setObjectName("page_title")
        layout.addWidget(title)

        subtitle = QLabel("Registro del personal, información laboral y datos de contacto.")
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        filters = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar por nombre, documento, cargo o teléfono...")
        self.search_input.textChanged.connect(self.apply_filters)
        self.status_filter = QComboBox()
        self.status_filter.addItem("Activos", "active")
        self.status_filter.addItem("Todos", "all")
        self.status_filter.currentIndexChanged.connect(self.load_employees)
        filters.addWidget(self.search_input, 1)
        filters.addWidget(self.status_filter)
        layout.addLayout(filters)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            "Documento", "Empleado", "Cargo", "Teléfono",
            "Fecha de ingreso", "Salario base", "Contrato", "Estado"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.new_button = QPushButton("Nuevo empleado")
        self.edit_button = QPushButton("Editar seleccionado")
        self.deactivate_button = QPushButton("Desactivar")
        self.refresh_button = QPushButton("Actualizar")

        self.new_button.setStyleSheet(
            "QPushButton { background-color: #26364F; color: white; padding: 11px; "
            "border-radius: 5px; font-weight: bold; }"
        )
        self.deactivate_button.setStyleSheet(
            "QPushButton { background-color: #FEE2E2; color: #991B1B; padding: 11px; "
            "border-radius: 5px; font-weight: bold; }"
        )
        for button in (self.edit_button, self.refresh_button):
            button.setStyleSheet(
                "QPushButton { background-color: #E5EAF2; color: #172033; padding: 11px; "
                "border-radius: 5px; font-weight: bold; }"
            )

        self.new_button.clicked.connect(self.new_employee)
        self.edit_button.clicked.connect(self.edit_employee)
        self.deactivate_button.clicked.connect(self.deactivate_employee)
        self.refresh_button.clicked.connect(self.load_employees)

        for button in (
            self.new_button, self.edit_button,
            self.deactivate_button, self.refresh_button
        ):
            actions.addWidget(button)
        layout.addLayout(actions)

    def load_employees(self):
        try:
            include_inactive = self.status_filter.currentData() == "all"
            self.records = employees.get_all_employees(include_inactive=include_inactive)
            self.apply_filters()
        except Exception as error:
            QMessageBox.critical(self, "Error de empleados", f"No se pudo cargar el directorio:\n{error}")

    def apply_filters(self, *_args):
        if not hasattr(self, "records"):
            return
        term = self.search_input.text().strip().lower()
        self.table.setRowCount(0)

        for record in self.records:
            full_name = f"{record['first_name'] or ''} {record['last_name'] or ''}".strip()
            searchable = " ".join([
                str(record["document_number"] or ""),
                full_name,
                str(record["position"] or ""),
                str(record["phone"] or ""),
                str(record["email"] or ""),
            ]).lower()
            if term and term not in searchable:
                continue

            row = self.table.rowCount()
            self.table.insertRow(row)
            status = "Activo" if record["is_active"] else "Inactivo"
            contract_labels = {
                "indefinite": "Indefinido",
                "fixed_term": "Término fijo",
                "services": "Servicios",
                "work_or_labor": "Obra o labor",
                "apprenticeship": "Aprendizaje",
                "other": "Otro",
            }
            values = [
                f"{record['document_type']} {record['document_number']}",
                full_name,
                record["position"] or "-",
                record["phone"] or "-",
                record["hire_date"] or "-",
                self.money(record["base_salary"]),
                contract_labels.get(record["contract_type"], "No especificado"),
                status,
            ]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))
            self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, record["id"])

    def selected_employee_id(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selecciona un empleado", "Selecciona un empleado de la tabla.")
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def new_employee(self):
        dialog = EmployeeDialog(parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        data = dialog.get_data()
        try:
            connection = get_connection()
            try:
                existing = connection.execute(
                    "SELECT id FROM persons WHERE document_type = ? AND document_number = ?",
                    (data["document_type"], data["document_number"]),
                ).fetchone()
                if existing:
                    person_id = existing["id"]
                    already_employee = connection.execute(
                        "SELECT id FROM employees WHERE person_id = ?",
                        (person_id,),
                    ).fetchone()
                    if already_employee:
                        raise ValueError("Ya existe un empleado registrado con ese documento.")
                    raise ValueError(
                        "El documento ya está registrado en Personas. "
                        "Para evitar duplicados, primero debe definirse la vinculación de esa persona."
                    )
            finally:
                connection.close()

            person_id = persons.create_person(
                document_type=data["document_type"],
                document_number=data["document_number"],
                person_type="natural",
                first_name=data["first_name"],
                last_name=data["last_name"],
                phone=data["phone"],
                email=data["email"],
                address=data["address"],
                city=data["city"],
            )
            employees.create_employee(
                person_id=person_id,
                hire_date=data["hire_date"],
                position=data["position"],
                base_salary=data["base_salary"],
                contract_type=data["contract_type"],
            )
            QMessageBox.information(self, "Empleado registrado", "El empleado se registró correctamente.")
            self.load_employees()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo registrar", str(error))

    def edit_employee(self):
        employee_id = self.selected_employee_id()
        if employee_id is None:
            return
        try:
            data = employees.get_employee_by_id(employee_id)
            if not data:
                QMessageBox.warning(self, "Registro no encontrado", "El empleado ya no existe.")
                self.load_employees()
                return

            dialog = EmployeeDialog(data=data, parent=self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            updated = dialog.get_data()

            persons.update_person(
                person_id=data["person_id"],
                document_type=updated["document_type"],
                document_number=updated["document_number"],
                person_type="natural",
                first_name=updated["first_name"],
                last_name=updated["last_name"],
                phone=updated["phone"],
                email=updated["email"],
                address=updated["address"],
                city=updated["city"],
            )
            employees.update_employee(
                employee_id=employee_id,
                position=updated["position"],
                hire_date=updated["hire_date"],
                base_salary=updated["base_salary"],
                contract_type=updated["contract_type"],
            )
            QMessageBox.information(self, "Empleado actualizado", "Los datos se actualizaron correctamente.")
            self.load_employees()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo actualizar", str(error))

    def deactivate_employee(self):
        employee_id = self.selected_employee_id()
        if employee_id is None:
            return
        if QMessageBox.question(
            self,
            "Confirmar desactivación",
            "¿Deseas desactivar este empleado? El historial se conservará."
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            employees.deactivate_employee(employee_id)
            QMessageBox.information(self, "Empleado desactivado", "El empleado fue desactivado.")
            self.load_employees()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo desactivar", str(error))
