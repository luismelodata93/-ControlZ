from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QComboBox, QDateEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QSpinBox, QHeaderView, QLineEdit
)
from PySide6.QtCore import Qt, QDate

from database import shifts, deliveries


class SalesPage(QWidget):
    """Liquidación resumida de ventas por turno, basada en entregas de Caja."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.delivery_data = None
        self.shift_id = None
        self.inputs = {}
        self.build_interface()
        self.load_shift_options()

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    @staticmethod
    def quantity(value):
        return str(int(value or 0))

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 18)
        layout.setSpacing(12)

        title = QLabel("Ventas")
        title.setObjectName("page_title")
        layout.addWidget(title)

        subtitle = QLabel(
            "Liquidación resumida por turno. Las entradas se obtienen de "
            "las entregas registradas en Caja y turnos."
        )
        subtitle.setStyleSheet("color: #64748B; font-size: 13px;")
        layout.addWidget(subtitle)

        filters = QFrame()
        filters.setObjectName("panel")
        filter_layout = QHBoxLayout(filters)
        filter_layout.setContentsMargins(14, 10, 14, 10)

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd/MM/yyyy")
        self.date_input.setDate(QDate.currentDate())

        self.shift_input = QComboBox()
        self.shift_input.addItem("Mañana", "morning")
        self.shift_input.addItem("Tarde", "afternoon")

        self.load_button = QPushButton("Consultar turno")
        self.load_button.clicked.connect(self.load_delivery)

        filter_layout.addWidget(QLabel("Fecha:"))
        filter_layout.addWidget(self.date_input)
        filter_layout.addWidget(QLabel("Turno:"))
        filter_layout.addWidget(self.shift_input)
        filter_layout.addWidget(self.load_button)
        filter_layout.addStretch()
        layout.addWidget(filters)

        self.status_label = QLabel("Selecciona la fecha y el turno para consultar la entrega.")
        self.status_label.setStyleSheet("color: #475569; font-weight: bold;")
        layout.addWidget(self.status_label)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Producto", "Entradas", "Salidas", "Dañados",
            "Ventas", "Valor unitario", "Valor total"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 7):
            self.table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        notes_row = QHBoxLayout()
        notes_row.addWidget(QLabel("Observaciones:"))
        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Opcional")
        notes_row.addWidget(self.notes_input, 1)
        layout.addLayout(notes_row)

        footer = QFrame()
        footer.setObjectName("panel")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(14, 10, 14, 10)

        self.total_label = QLabel("TOTAL VENTAS: $0 COP")
        self.total_label.setStyleSheet(
            "font-size: 19px; font-weight: bold; color: #172033;"
        )
        footer_layout.addWidget(self.total_label)
        footer_layout.addStretch()

        self.settle_button = QPushButton("Guardar liquidación del turno")
        self.settle_button.setMinimumHeight(40)
        self.settle_button.setStyleSheet(
            "QPushButton { background:#2563EB; color:white; padding:10px 16px; "
            "border-radius:5px; font-weight:bold; }"
            "QPushButton:disabled { background:#CBD5E1; color:#475569; }"
        )
        self.settle_button.clicked.connect(self.save_settlement)
        footer_layout.addWidget(self.settle_button)

        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.setMinimumHeight(40)
        self.refresh_button.clicked.connect(self.load_delivery)
        footer_layout.addWidget(self.refresh_button)
        layout.addWidget(footer)

        self.date_input.dateChanged.connect(self.load_shift_options)
        self.shift_input.currentIndexChanged.connect(self.load_delivery)

    def load_shift_options(self, *_args):
        """Valida que exista un turno para la fecha seleccionada."""
        selected_type = self.shift_input.currentData()
        self.shift_input.blockSignals(True)
        self.shift_input.clear()
        self.shift_input.addItem("Mañana", "morning")
        self.shift_input.addItem("Tarde", "afternoon")
        index = self.shift_input.findData(selected_type)
        self.shift_input.setCurrentIndex(max(0, index))
        self.shift_input.blockSignals(False)
        self.load_delivery()

    def find_shift(self):
        shift_date = self.date_input.date().toString("yyyy-MM-dd")
        shift_type = self.shift_input.currentData()
        for record in shifts.get_all_shifts():
            if record["shift_date"] == shift_date and record["shift_type"] == shift_type:
                return record
        return None

    def load_delivery(self, *_args):
        self.table.setRowCount(0)
        self.inputs.clear()
        self.delivery_data = None
        self.shift_id = None
        self.notes_input.clear()
        self.total_label.setText("TOTAL VENTAS: $0 COP")
        self.settle_button.setEnabled(False)

        try:
            shift = self.find_shift()
            if shift is None:
                self.status_label.setText("No existe un turno registrado para esta fecha y jornada.")
                return

            self.shift_id = shift["id"]
            data = deliveries.get_delivery_by_shift(shift["id"])
            if data is None:
                self.load_product_catalog(shift["shift_type"])
                self.status_label.setText(
                    "Catálogo cargado. Las entradas aparecerán cuando registres la entrega del turno en Caja y turnos."
                )
                return

            self.delivery_data = data
            delivery = data["delivery"]
            settled = delivery["status"] == "settled"
            self.status_label.setText(
                f"Turno {'liquidado' if settled else 'pendiente de liquidación'} · "
                f"Entrega #{delivery['id']} · "
                f"{'Cerrado' if shift['status'] == 'closed' else 'Abierto'}"
            )

            total = 0
            self.table.setRowCount(len(data["details"]))
            for row, detail in enumerate(data["details"]):
                delivered = int(detail["delivered_quantity"] or 0)
                returned_value = int(detail["returned_quantity"] or 0) if settled else 0
                damaged_value = int(detail["damaged_quantity"] or 0) if settled else 0
                sold = int(detail["sold_quantity"] or 0) if settled else delivered
                price = int(detail["unit_price"] or 0)
                line_total = sold * price
                total += line_total

                name_item = QTableWidgetItem(f"{detail['code']} - {detail['name']}")
                name_item.setData(Qt.ItemDataRole.UserRole, detail["product_id"])
                self.table.setItem(row, 0, name_item)
                self.table.setItem(row, 1, QTableWidgetItem(self.quantity(delivered)))

                returned = QSpinBox()
                damaged = QSpinBox()
                returned.setRange(0, delivered)
                damaged.setRange(0, delivered)
                returned.setValue(returned_value)
                damaged.setValue(damaged_value)
                returned.setEnabled(not settled and shift["status"] == "open")
                damaged.setEnabled(not settled and shift["status"] == "open")

                self.table.setCellWidget(row, 2, returned)
                self.table.setCellWidget(row, 3, damaged)

                sold_label = QLabel(self.quantity(sold))
                sold_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setCellWidget(row, 4, sold_label)
                self.table.setItem(row, 5, QTableWidgetItem(self.money(price)))
                self.table.setItem(row, 6, QTableWidgetItem(self.money(line_total)))

                returned.valueChanged.connect(
                    lambda _v, r=returned, d=damaged, label=sold_label,
                           product_row=row, delivered_qty=delivered:
                    self.update_row(product_row, r, d, label, delivered_qty)
                )
                damaged.valueChanged.connect(
                    lambda _v, r=returned, d=damaged, label=sold_label,
                           product_row=row, delivered_qty=delivered:
                    self.update_row(product_row, r, d, label, delivered_qty)
                )
                self.inputs[detail["product_id"]] = (returned, damaged, delivered, price, row)

            self.total_label.setText(f"TOTAL VENTAS: {self.money(total)} COP")
            self.settle_button.setEnabled(not settled and shift["status"] == "open")
            if settled:
                self.notes_input.setText(delivery["notes"] or "")
                self.notes_input.setReadOnly(True)
            else:
                self.notes_input.setReadOnly(False)

        except Exception as error:
            QMessageBox.critical(
                self, "Error al consultar ventas",
                f"No se pudo cargar la entrega del turno:\n{error}"
            )

    def load_product_catalog(self, shift_type):
        """Muestra los productos activos aunque el turno aún no tenga entrega."""
        suggestions = deliveries.get_delivery_suggestions(shift_type)
        self.table.setRowCount(len(suggestions))
        for row, product in enumerate(suggestions):
            product_id = product["product_id"]
            price = int(product.get("unit_price") or 0)
            name_item = QTableWidgetItem(f'{product["code"]} - {product["name"]}')
            name_item.setData(Qt.ItemDataRole.UserRole, product_id)
            self.table.setItem(row, 0, name_item)
            for column in (1, 2, 3, 4):
                self.table.setItem(row, column, QTableWidgetItem("0"))
            self.table.setItem(row, 5, QTableWidgetItem(self.money(price)))
            self.table.setItem(row, 6, QTableWidgetItem(self.money(0)))
        self.settle_button.setEnabled(False)
        self.notes_input.setReadOnly(False)

    def update_row(self, row, returned, damaged, sold_label, delivered):
        returned_value = returned.value()
        damaged_value = damaged.value()
        if returned_value + damaged_value > delivered:
            # Se evita que la suma supere lo entregado, sin perder la edición.
            sender = self.sender()
            if sender is returned:
                returned.blockSignals(True)
                returned.setValue(max(0, delivered - damaged_value))
                returned.blockSignals(False)
            else:
                damaged.blockSignals(True)
                damaged.setValue(max(0, delivered - returned_value))
                damaged.blockSignals(False)
            returned_value = returned.value()
            damaged_value = damaged.value()

        sold = delivered - returned_value - damaged_value
        sold_label.setText(self.quantity(sold))
        product_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        _r, _d, _delivered, price, _row = self.inputs[product_id]
        self.table.item(row, 6).setText(self.money(sold * price))
        total = sum(
            (entry[2] - entry[0].value() - entry[1].value()) * entry[3]
            for entry in self.inputs.values()
        )
        self.total_label.setText(f"TOTAL VENTAS: {self.money(total)} COP")

    def save_settlement(self):
        if not self.delivery_data:
            return
        if self.delivery_data["delivery"]["status"] != "open":
            QMessageBox.information(self, "Entrega liquidada", "Esta entrega ya fue liquidada.")
            return

        items = []
        for product_id, (returned, damaged, delivered, _price, _row) in self.inputs.items():
            if returned.value() + damaged.value() > delivered:
                QMessageBox.warning(
                    self, "Cantidades inválidas",
                    "Las salidas y los dañados no pueden superar las entradas."
                )
                return
            items.append({
                "product_id": product_id,
                "returned_quantity": returned.value(),
                "damaged_quantity": damaged.value(),
            })

        confirm = QMessageBox.question(
            self,
            "Confirmar liquidación",
            "Se registrarán las ventas y los productos dañados, y los sobrantes "
            "regresarán a Bodega. Esta operación actualizará el inventario. ¿Continuar?"
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        try:
            result = deliveries.settle_delivery(
                self.delivery_data["delivery"]["id"],
                items,
                self.notes_input.text().strip() or None,
            )
            QMessageBox.information(
                self, "Liquidación guardada",
                f"Venta del turno: {self.money(result['total_sales'])} COP\n"
                f"Unidades dañadas: {result['total_damaged']}\n"
                "Los sobrantes regresaron a Bodega."
            )
            self.load_delivery()
        except Exception as error:
            QMessageBox.critical(
                self, "No se pudo guardar la liquidación", str(error)
            )
