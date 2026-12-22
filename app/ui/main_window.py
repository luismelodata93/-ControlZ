from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QFrame,
    QComboBox, QSpinBox, QDateEdit, QTableWidget,
    QTableWidgetItem, QMessageBox, QInputDialog,
    QHeaderView
)
from PySide6.QtCore import Qt, QDate

from database import shifts


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("ControlZ | Sistema de Gestión")
        self.setMinimumSize(1100, 700)

        self.setStyleSheet("""
            QMainWindow {
                background-color: #F3F5F9;
            }
            QWidget#sidebar {
                background-color: #172033;
            }
            QLabel#logo {
                color: white;
                font-size: 25px;
                font-weight: bold;
                padding: 20px;
            }
            QPushButton {
                color: #DCE3F0;
                background-color: transparent;
                border: none;
                padding: 14px;
                text-align: left;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #293750;
            }
            QPushButton:checked {
                background-color: #344766;
                color: white;
                font-weight: bold;
                border-left: 4px solid #4D9EFF;
            }
            QLabel#page_title {
                color: #172033;
                font-size: 24px;
                font-weight: bold;
            }
            QFrame#panel {
                background-color: white;
                border-radius: 8px;
            }
            QTableWidget {
                background-color: white;
                border: 1px solid #E1E5EC;
                gridline-color: #E1E5EC;
            }
            QHeaderView::section {
                background-color: #E9EDF4;
                padding: 8px;
                border: none;
                font-weight: bold;
            }
            QSpinBox, QComboBox, QDateEdit {
                padding: 7px;
                border: 1px solid #CBD2DF;
                border-radius: 4px;
                background: white;
            }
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

        self.menu_items = [
            "Inicio",
            "Ventas",
            "Productos",
            "Inventario",
            "Compras",
            "Gastos",
            "Caja y turnos",
            "Empleados",
            "Nómina",
            "Reportes",
            "Configuración",
        ]

        self.stack = QStackedWidget()
        self.buttons = []

        for item in self.menu_items:
            button = QPushButton(item)
            button.setCheckable(True)

            page = self.create_page(item)
            self.stack.addWidget(page)

            index = self.stack.count() - 1
            button.clicked.connect(
                lambda checked=False, i=index: self.change_page(i)
            )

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
        if name == "Caja y turnos":
            return CashShiftsPage()

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(35, 30, 35, 30)

        title = QLabel(name)
        title.setObjectName("page_title")

        subtitle = QLabel(
            f"Módulo de {name}. Aquí construiremos sus funcionalidades."
        )
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addStretch()

        return page

    def change_page(self, index):
        self.stack.setCurrentIndex(index)

        for position, button in enumerate(self.buttons):
            button.setChecked(position == index)


class CashShiftsPage(QWidget):

    def __init__(self):
        super().__init__()
        self.build_interface()
        self.load_shifts()

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(14)

        title = QLabel("Caja y turnos")
        title.setObjectName("page_title")
        layout.addWidget(title)

        subtitle = QLabel(
            "Apertura, seguimiento, cierre y consolidado diario de caja."
        )
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(20, 16, 20, 16)
        panel_layout.setSpacing(10)

        panel_title = QLabel("Abrir nuevo turno")
        panel_title.setStyleSheet(
            "font-size: 17px; font-weight: bold; color: #172033;"
        )
        panel_layout.addWidget(panel_title)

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

        form.addWidget(QLabel("Fecha:"))
        form.addWidget(self.date_input)
        form.addWidget(QLabel("Turno:"))
        form.addWidget(self.shift_input)
        form.addWidget(QLabel("Efectivo inicial:"))
        form.addWidget(self.opening_cash_input)
        panel_layout.addLayout(form)

        self.open_button = QPushButton("Abrir turno")
        self.open_button.setStyleSheet("""
            QPushButton {
                background-color: #2563EB;
                color: white;
                padding: 10px 18px;
                border-radius: 5px;
                font-weight: bold;
            }
        """)
        self.open_button.clicked.connect(self.open_shift)
        panel_layout.addWidget(self.open_button)
        layout.addWidget(panel)

        shifts_title = QLabel("Turnos registrados")
        shifts_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #172033;"
        )
        layout.addWidget(shifts_title)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Fecha", "Turno", "Estado", "Efectivo inicial",
            "Efectivo esperado", "Efectivo contado", "Diferencia"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        self.close_button = QPushButton("Cerrar turno seleccionado")
        self.close_button.setStyleSheet("""
            QPushButton {
                background-color: #DC2626;
                color: white;
                padding: 11px;
                border-radius: 5px;
                font-weight: bold;
            }
        """)
        self.close_button.clicked.connect(self.close_shift)
        layout.addWidget(self.close_button)

        summary_panel = QFrame()
        summary_panel.setObjectName("panel")
        summary_layout = QHBoxLayout(summary_panel)
        summary_layout.setContentsMargins(12, 8, 12, 8)

        summary_layout.addWidget(QLabel("Consolidado diario:"))
        self.summary_date_input = QDateEdit()
        self.summary_date_input.setCalendarPopup(True)
        self.summary_date_input.setDisplayFormat("dd/MM/yyyy")
        self.summary_date_input.setDate(QDate.currentDate())
        summary_layout.addWidget(self.summary_date_input)

        self.daily_summary_button = QPushButton("Ver consolidado")
        self.daily_summary_button.setStyleSheet("""
            QPushButton {
                background-color: #26364F;
                color: white;
                padding: 10px 16px;
                border-radius: 5px;
                font-weight: bold;
            }
        """)
        self.daily_summary_button.clicked.connect(self.show_daily_summary)
        summary_layout.addWidget(self.daily_summary_button)
        summary_layout.addStretch()
        layout.addWidget(summary_panel)

        self.refresh_button = QPushButton("Actualizar turnos")
        self.refresh_button.clicked.connect(self.load_shifts)
        layout.addWidget(self.refresh_button)

    def open_shift(self):
        shift_date = self.date_input.date().toString("yyyy-MM-dd")
        shift_type = self.shift_input.currentData()
        opening_cash = self.opening_cash_input.value()

        try:
            shifts.open_shift(
                shift_date=shift_date,
                shift_type=shift_type,
                opening_cash=opening_cash
            )
            QMessageBox.information(
                self, "Turno abierto", "El turno se abrió correctamente."
            )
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

                values = [
                    record["shift_date"],
                    shift_name,
                    status,
                    self.money(record["opening_cash"]),
                    self.money(record.get("expected_cash", summary["expected_cash"])),
                    self.money(record["closing_cash"]) if record["closing_cash"] is not None else "-",
                    self.money(record["cash_difference"]) if record["cash_difference"] is not None else "-",
                ]

                for column, value in enumerate(values):
                    self.table.setItem(row, column, QTableWidgetItem(str(value)))

                self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, record["id"])

        except Exception as error:
            QMessageBox.critical(
                self, "Error", f"No se pudieron cargar los turnos:\n{error}"
            )

    def close_shift(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(
                self, "Selecciona un turno", "Selecciona un turno de la tabla."
            )
            return

        shift_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        status = self.table.item(row, 2).text()
        if status != "Abierto":
            QMessageBox.warning(
                self, "Turno cerrado", "El turno seleccionado ya está cerrado."
            )
            return

        closing_cash, accepted = QInputDialog.getInt(
            self,
            "Cerrar turno",
            "Introduce el efectivo contado en caja:",
            0, 0, 999999999, 1
        )
        if not accepted:
            return

        confirm = QMessageBox.question(
            self, "Confirmar cierre", "¿Confirmas el cierre de este turno?"
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        try:
            result = shifts.close_shift(
                shift_id=shift_id,
                closing_cash=closing_cash
            )
            difference = result["cash_difference"]
            QMessageBox.information(
                self,
                "Turno cerrado",
                "\n".join([
                    f"Efectivo esperado: {self.money(result['expected_cash'])} COP",
                    f"Efectivo contado: {self.money(result['closing_cash'])} COP",
                    f"Diferencia: {self.money(difference)} COP",
                ])
            )
            self.load_shifts()
        except Exception as error:
            QMessageBox.critical(self, "Error al cerrar", str(error))

    def show_daily_summary(self):
        shift_date = self.summary_date_input.date().toString("yyyy-MM-dd")

        try:
            summary = shifts.get_daily_summary(shift_date)
            if not summary["shifts"]:
                QMessageBox.information(
                    self,
                    "Sin turnos",
                    "No hay turnos registrados para la fecha seleccionada."
                )
                return

            methods = summary["sales_by_payment_method"]
            shift_lines = []
            for item in summary["shifts"]:
                shift_name = "Mañana" if item["shift_type"] == "morning" else "Tarde"
                state = "Abierto" if item["status"] == "open" else "Cerrado"
                shift_lines.append(
                    f"{shift_name} ({state}): esperado {self.money(item['expected_cash'])} COP"
                )

            lines = [
                f"Fecha: {shift_date}",
                "",
                "TURNOS",
                *shift_lines,
                "",
                "VENTAS COBRADAS",
                f"Efectivo: {self.money(methods['cash'])} COP",
                f"Transferencias: {self.money(methods['transfer'])} COP",
                f"Tarjeta: {self.money(methods['card'])} COP",
                f"Otros medios: {self.money(methods['other'])} COP",
                f"Total cobrado: {self.money(summary['sales_total_paid'])} COP",
                "",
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
            QMessageBox.critical(
                self, "Error en consolidado", str(error)
            )