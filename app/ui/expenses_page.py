from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFrame, QDateEdit, QDialog, QDialogButtonBox,
    QPlainTextEdit
)
from database import expenses, financial_accounts, shifts


class ExpenseTypeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Crear tipo de gasto")
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.class_combo = QComboBox()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Ej. Aseo, transporte, papelería")
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Descripción opcional")
        for item in expenses.get_expense_classes():
            self.class_combo.addItem(item["name"], item["id"])
        form.addRow("Clase:", self.class_combo)
        form.addRow("Nombre:", self.name_input)
        form.addRow("Descripción:", self.description_input)
        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return (
            self.class_combo.currentData(),
            self.name_input.text().strip(),
            self.description_input.text().strip() or None,
        )


class ExpenseReasonDialog(QDialog):
    """Solicita un motivo obligatorio antes de anular un gasto."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Motivo de anulación")
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Indica por qué se debe anular este gasto:"))
        self.reason_input = QPlainTextEdit()
        self.reason_input.setPlaceholderText("Escribe el motivo. Este dato quedará en la auditoría.")
        self.reason_input.setMinimumHeight(100)
        layout.addWidget(self.reason_input)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def validate_and_accept(self):
        if not self.reason_input.toPlainText().strip():
            QMessageBox.warning(self, "Motivo obligatorio", "Escribe el motivo de la anulación.")
            return
        self.accept()

    def reason(self):
        return self.reason_input.toPlainText().strip()


class ExpenseAuditDialog(QDialog):
    """Muestra los eventos de auditoría de un gasto."""
    def __init__(self, audit_rows, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Auditoría del gasto")
        self.resize(900, 420)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "Fecha y hora", "Usuario", "Acción", "Motivo", "Valores anteriores / nuevos"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setRowCount(len(audit_rows))
        for row_index, item in enumerate(audit_rows):
            action = {"create": "Creación", "update": "Modificación", "delete": "Anulación", "settlement_adjustment": "Ajuste"}.get(item["action"], item["action"])
            changes = f'Anterior: {item["previous_values"] or "—"}\nNuevo: {item["new_values"] or "—"}'
            values = [item["created_at"], item["username"], action, item["reason"], changes]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                self.table.setItem(row_index, column, cell)
        layout.addWidget(self.table)
        close_button = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close_button.rejected.connect(self.reject)
        close_button.accepted.connect(self.accept)
        layout.addWidget(close_button)


class ExpensesPage(QWidget):
    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user or {}
        self.build_interface()
        self.load_form_data()
        self.load_expenses()

    @staticmethod
    def money(value):
        return "$" + f"{int(value or 0):,}".replace(",", ".")

    def user_id(self):
        if isinstance(self.current_user, dict):
            return self.current_user.get("id")
        try:
            return self.current_user["id"]
        except (TypeError, KeyError, IndexError):
            return getattr(self.current_user, "id", None)

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 25)
        layout.setSpacing(12)

        title = QLabel("Gastos")
        title.setObjectName("page_title")
        layout.addWidget(title)
        subtitle = QLabel(
            "Registra gastos del local por turno y gastos administrativos. "
            "Los gastos del local pueden asociarse a turnos abiertos o cerrados."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748B; font-size: 13px;")
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setObjectName("panel")
        form = QFormLayout(panel)
        form.setContentsMargins(18, 15, 18, 15)
        form.setSpacing(9)

        self.class_combo = QComboBox()
        self.class_combo.currentIndexChanged.connect(self.on_class_changed)
        self.type_combo = QComboBox()
        self.account_combo = QComboBox()
        self.shift_combo = QComboBox()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Detalle del gasto")
        self.amount_input = QSpinBox()
        self.amount_input.setRange(1, 999999999)
        self.amount_input.setSingleStep(1000)
        self.amount_input.setSuffix(" COP")
        self.reference_input = QLineEdit()
        self.reference_input.setPlaceholderText("Factura o referencia (opcional)")
        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Observaciones (opcional)")

        form.addRow("Clase de gasto:", self.class_combo)
        form.addRow("Tipo de gasto:", self.type_combo)
        form.addRow("Cuenta de pago:", self.account_combo)
        form.addRow("Turno asociado:", self.shift_combo)
        form.addRow("Fecha del gasto:", self.date_edit)
        form.addRow("Descripción:", self.description_input)
        form.addRow("Importe:", self.amount_input)
        form.addRow("Referencia:", self.reference_input)
        form.addRow("Observaciones:", self.notes_input)

        actions = QHBoxLayout()
        self.save_button = QPushButton("Registrar gasto")
        self.save_button.setMinimumHeight(38)
        self.save_button.setStyleSheet(
            "QPushButton { background:#26364F; color:white; padding:9px 16px; "
            "border-radius:5px; font-weight:bold; }"
        )
        self.save_button.clicked.connect(self.register_expense)
        self.new_type_button = QPushButton("Crear tipo de gasto")
        self.new_type_button.setMinimumHeight(38)
        self.new_type_button.clicked.connect(self.create_type)
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.setMinimumHeight(38)
        self.refresh_button.clicked.connect(self.refresh)
        self.cancel_button = QPushButton("Anular gasto seleccionado")
        self.cancel_button.setMinimumHeight(38)
        self.cancel_button.clicked.connect(self.cancel_selected_expense)
        self.audit_button = QPushButton("Ver auditoría")
        self.audit_button.setMinimumHeight(38)
        self.audit_button.clicked.connect(self.view_selected_audit)
        actions.addWidget(self.save_button)
        actions.addWidget(self.new_type_button)
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.audit_button)
        actions.addWidget(self.refresh_button)
        actions.addStretch()
        form.addRow(actions)
        layout.addWidget(panel)

        history_header = QHBoxLayout()
        history_header.addWidget(QLabel("Historial de gastos"))
        history_header.addStretch()
        self.filter_class = QComboBox()
        self.filter_class.addItem("Todas las clases", None)
        self.filter_class.currentIndexChanged.connect(self.load_expenses)
        history_header.addWidget(QLabel("Filtrar:"))
        history_header.addWidget(self.filter_class)
        layout.addLayout(history_header)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Comprobante", "Fecha", "Clase", "Tipo", "Descripción",
            "Turno", "Cuenta", "Importe", "Estado"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setColumnHidden(0, False)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

    def load_form_data(self):
        self.class_combo.blockSignals(True)
        self.class_combo.clear()
        self.filter_class.clear()
        self.filter_class.addItem("Todas las clases", None)
        for item in expenses.get_expense_classes():
            self.class_combo.addItem(item["name"], item["id"])
            self.filter_class.addItem(item["name"], item["id"])
        self.class_combo.blockSignals(False)

        self.account_combo.clear()
        for account in financial_accounts.get_all_financial_accounts():
            self.account_combo.addItem(
                f'{account["account_name"]} · {self.money(account["current_balance"])}',
                account["id"],
            )

        self.shift_combo.clear()
        self.shift_combo.addItem("Sin turno asociado", None)
        for shift in shifts.get_all_shifts():
            name = "Mañana" if shift["shift_type"] == "morning" else "Tarde"
            status = "Abierto" if shift["status"] == "open" else "Cerrado"
            self.shift_combo.addItem(
                f'{shift["shift_date"]} · {name} · {status}', shift["id"]
            )
        self.on_class_changed()

    def on_class_changed(self):
        class_id = self.class_combo.currentData()
        self.type_combo.clear()
        if class_id is None:
            return
        for item in expenses.get_expense_types(class_id=class_id):
            self.type_combo.addItem(item["name"], item["id"])
        is_local = self.class_combo.currentText().strip().casefold() == "local"
        self.shift_combo.setEnabled(is_local)
        if is_local and self.shift_combo.currentData() is None and self.shift_combo.count() > 1:
            self.shift_combo.setCurrentIndex(1)

    def register_expense(self):
        class_id = self.class_combo.currentData()
        type_id = self.type_combo.currentData()
        account_id = self.account_combo.currentData()
        is_local = self.class_combo.currentText().strip().casefold() == "local"

        if class_id is None:
            QMessageBox.warning(self, "Gastos", "Selecciona una clase de gasto.")
            return
        if type_id is None:
            QMessageBox.warning(self, "Gastos", "Selecciona un tipo de gasto.")
            return
        if account_id is None:
            QMessageBox.warning(self, "Gastos", "No hay una cuenta financiera activa.")
            return

        shift_id = self.shift_combo.currentData() if is_local else None
        if is_local and shift_id is None:
            QMessageBox.warning(self, "Gastos", "Los gastos del local deben asociarse a un turno.")
            return

        try:
            expense_id = expenses.create_expense(
                account_id=account_id,
                category=self.type_combo.currentText(),
                description=self.description_input.text().strip(),
                amount=self.amount_input.value(),
                expense_date=self.date_edit.date().toString("yyyy-MM-dd"),
                reference=self.reference_input.text().strip() or None,
                notes=self.notes_input.text().strip() or None,
                shift_id=shift_id,
                class_id=class_id,
                type_id=type_id,
                user_id=self.user_id(),
            )
        except Exception as error:
            QMessageBox.critical(self, "No se pudo registrar el gasto", str(error))
            return

        record = expenses.get_expense_by_id(expense_id)
        number = record["expense_number"] if record else f"ID {expense_id}"
        QMessageBox.information(self, "Gasto registrado", f"El gasto {number} se registró correctamente.")
        self.description_input.clear()
        self.amount_input.setValue(1)
        self.reference_input.clear()
        self.notes_input.clear()
        self.load_form_data()
        self.load_expenses()

    def create_type(self):
        dialog = ExpenseTypeDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        class_id, name, description = dialog.values()
        if not name:
            QMessageBox.warning(self, "Tipo de gasto", "Escribe el nombre del tipo.")
            return
        try:
            expenses.create_expense_type(class_id, name, description)
        except Exception as error:
            QMessageBox.critical(self, "No se pudo crear el tipo", str(error))
            return
        self.load_form_data()
        QMessageBox.information(self, "Tipo creado", "El tipo de gasto fue creado.")

    def load_expenses(self):
        try:
            rows = expenses.get_all_expenses(include_cancelled=True)
        except Exception as error:
            QMessageBox.critical(self, "Gastos", str(error))
            return
        selected_class = self.filter_class.currentData()
        if selected_class is not None:
            rows = [row for row in rows if row["class_id"] == selected_class]

        self.table.setRowCount(len(rows))
        for row_index, expense in enumerate(rows):
            shift_text = "—"
            if expense["shift_id"] is not None:
                shift = shifts.get_shift_by_id(expense["shift_id"])
                if shift:
                    name = "Mañana" if shift["shift_type"] == "morning" else "Tarde"
                    shift_text = f'{shift["shift_date"]} · {name}'
            values = [
                expense["expense_number"], expense["expense_date"],
                expense["class_name"] or "Sin clasificar",
                expense["type_name"] or expense["category"],
                expense["description"], shift_text, expense["account_name"],
                self.money(expense["amount"]),
                "Anulado" if expense["status"] == "cancelled" else "Pagado",
            ]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                if column == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, expense["id"])
                if column == 7:
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(row_index, column, cell)

    def refresh(self):
        self.load_form_data()
        self.load_expenses()


    def selected_expense_id(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Gastos", "Selecciona un gasto del historial.")
            return None
        item = self.table.item(row, 0)
        if item is None:
            QMessageBox.warning(self, "Gastos", "No se pudo identificar el gasto seleccionado.")
            return None
        return item.data(Qt.ItemDataRole.UserRole)

    def cancel_selected_expense(self):
        expense_id = self.selected_expense_id()
        if expense_id is None:
            return

        record = expenses.get_expense_by_id(expense_id)
        if record is None:
            QMessageBox.warning(self, "Gastos", "El gasto seleccionado ya no existe.")
            self.load_expenses()
            return
        if record["status"] != "paid":
            QMessageBox.information(self, "Gastos", "Este gasto ya está anulado o no está pagado.")
            return

        user_id = self.user_id()
        if user_id is None:
            QMessageBox.critical(
                self, "Auditoría", "No se pudo identificar al usuario responsable. Inicia sesión nuevamente."
            )
            return

        dialog = ExpenseReasonDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        confirm = QMessageBox.question(
            self,
            "Confirmar anulación",
            f'¿Confirmas la anulación del gasto {record["expense_number"]} por {self.money(record["amount"])}?\n\nEl dinero se reintegrará a la cuenta y la operación quedará auditada.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        try:
            result = expenses.cancel_expense(expense_id, user_id, dialog.reason())
        except Exception as error:
            QMessageBox.critical(self, "No se pudo anular el gasto", str(error))
            return

        if not result:
            QMessageBox.information(self, "Gastos", "El gasto ya estaba anulado. No se realizó otro reintegro.")
        else:
            QMessageBox.information(self, "Gastos", "Gasto anulado y operación registrada en auditoría.")
        self.load_form_data()
        self.load_expenses()

    def view_selected_audit(self):
        expense_id = self.selected_expense_id()
        if expense_id is None:
            return
        try:
            audit_rows = expenses.get_expense_audit(expense_id)
        except Exception as error:
            QMessageBox.critical(self, "Auditoría", str(error))
            return
        if not audit_rows:
            QMessageBox.information(self, "Auditoría", "Este gasto todavía no tiene eventos de auditoría.")
            return
        dialog = ExpenseAuditDialog(audit_rows, self)
        dialog.exec()
