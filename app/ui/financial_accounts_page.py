from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFrame, QDialog, QDialogButtonBox, QInputDialog
)
from database import financial_accounts


class FinancialAccountsPage(QWidget):
    """Consulta de cuentas para todos; administración exclusiva del rol admin."""

    def __init__(self, current_user=None):
        super().__init__()
        self.current_user = current_user or {}
        self.is_admin = self.user_value("role") == "admin"
        self.build_interface()
        self.load_accounts()

    def user_value(self, key):
        try:
            return self.current_user[key]
        except (KeyError, TypeError, IndexError):
            return None

    @staticmethod
    def money(value):
        return f"${int(value or 0):,}".replace(",", ".")

    def build_interface(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(14)
        title = QLabel("Configuración · Cuentas financieras")
        title.setObjectName("page_title")
        layout.addWidget(title)
        subtitle = QLabel("Consulta los saldos de caja, bancos y billeteras digitales.")
        subtitle.setStyleSheet("color: #64748B; font-size: 14px;")
        layout.addWidget(subtitle)

        self.admin_panel = QFrame()
        self.admin_panel.setObjectName("panel")
        form = QFormLayout(self.admin_panel)
        form.setContentsMargins(18, 14, 18, 14)
        form.setSpacing(10)
        self.account_name = QLineEdit()
        self.account_name.setPlaceholderText("Ej. Caja principal, Bancolombia, Nequi")
        self.account_type = QComboBox()
        for label, value in (("Caja / Efectivo", "cash"), ("Cuenta bancaria", "bank"),
                             ("Billetera digital", "digital_wallet"), ("Otra cuenta", "other")):
            self.account_type.addItem(label, value)
        self.opening_balance = QSpinBox()
        self.opening_balance.setRange(0, 999999999)
        self.opening_balance.setSingleStep(10000)
        self.opening_balance.setSuffix(" COP")
        form.addRow("Nombre de la cuenta:", self.account_name)
        form.addRow("Tipo de cuenta:", self.account_type)
        form.addRow("Saldo inicial disponible:", self.opening_balance)
        row = QHBoxLayout()
        self.create_button = QPushButton("Crear cuenta financiera")
        self.refresh_button = QPushButton("Actualizar listado")
        for button in (self.create_button, self.refresh_button):
            button.setMinimumHeight(40)
        self.create_button.clicked.connect(self.create_account)
        self.refresh_button.clicked.connect(self.load_accounts)
        row.addWidget(self.create_button)
        row.addWidget(self.refresh_button)
        form.addRow(row)
        layout.addWidget(self.admin_panel)

        layout.addWidget(QLabel("Cuentas registradas"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Cuenta", "Tipo", "Saldo inicial", "Saldo actual", "Estado"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.edit_button = QPushButton("Editar cuenta")
        self.income_button = QPushButton("Registrar ingreso")
        self.adjust_button = QPushButton("Corregir saldo")
        self.deactivate_button = QPushButton("Desactivar cuenta")
        for button in (self.edit_button, self.income_button, self.adjust_button, self.deactivate_button):
            button.setMinimumHeight(40)
            actions.addWidget(button)
        self.edit_button.clicked.connect(self.edit_selected)
        self.income_button.clicked.connect(lambda: self.register_admin_movement("income"))
        self.adjust_button.clicked.connect(self.correct_balance)
        self.deactivate_button.clicked.connect(self.deactivate_selected)
        layout.addLayout(actions)
        self.admin_panel.setVisible(self.is_admin)
        for button in (self.edit_button, self.income_button, self.adjust_button, self.deactivate_button):
            button.setVisible(self.is_admin)
        note = QLabel("Los ingresos y correcciones de saldo quedan registrados con usuario, fecha y motivo. El saldo inicial se conserva como dato histórico.")
        note.setWordWrap(True)
        note.setStyleSheet("color: #64748B; font-size: 12px;")
        layout.addWidget(note)

    def load_accounts(self):
        try:
            records = financial_accounts.get_all_financial_accounts(include_inactive=self.is_admin)
            self.table.setRowCount(0)
            labels = {"cash": "Caja / Efectivo", "bank": "Cuenta bancaria",
                      "digital_wallet": "Billetera digital", "other": "Otra cuenta"}
            for account in records:
                row = self.table.rowCount()
                self.table.insertRow(row)
                values = [account["account_name"], labels.get(account["account_type"], account["account_type"]),
                          self.money(account["opening_balance"]), self.money(account["current_balance"]),
                          "Activa" if account["is_active"] else "Inactiva"]
                for col, value in enumerate(values):
                    self.table.setItem(row, col, QTableWidgetItem(str(value)))
                self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, account["id"])
        except Exception as error:
            QMessageBox.critical(self, "Error de cuentas", f"No se pudieron cargar las cuentas:\n{error}")

    def selected_account_id(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selecciona una cuenta", "Selecciona una cuenta del listado.")
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def require_admin(self):
        if not self.is_admin:
            QMessageBox.warning(self, "Acceso restringido", "Esta operación requiere permisos de administrador.")
            return False
        return True

    def create_account(self):
        if not self.require_admin():
            return
        name = self.account_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Nombre requerido", "Escribe el nombre de la cuenta.")
            return
        try:
            account_id = financial_accounts.admin_create_financial_account(name, self.account_type.currentData(), self.opening_balance.value(), self.user_value("id"))
            QMessageBox.information(self, "Cuenta creada", f"La cuenta {name} fue creada correctamente (ID {account_id}).")
            self.account_name.clear()
            self.opening_balance.setValue(0)
            self.load_accounts()
        except Exception as error:
            QMessageBox.critical(self, "No se pudo crear la cuenta", str(error))

    def edit_selected(self):
        if not self.require_admin():
            return
        account_id = self.selected_account_id()
        if account_id is None:
            return
        account = financial_accounts.get_financial_account_by_id(account_id)
        if account is None:
            QMessageBox.warning(self, "Cuenta no encontrada", "Actualiza el listado e inténtalo de nuevo.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Editar cuenta")
        form = QFormLayout(dialog)
        name = QLineEdit(account["account_name"])
        kind = QComboBox()
        for label, value in (("Caja / Efectivo", "cash"), ("Cuenta bancaria", "bank"),
                             ("Billetera digital", "digital_wallet"), ("Otra cuenta", "other")):
            kind.addItem(label, value)
        kind.setCurrentIndex(max(0, kind.findData(account["account_type"])))
        reason = QLineEdit()
        reason.setPlaceholderText("Motivo obligatorio")
        form.addRow("Nombre:", name)
        form.addRow("Tipo:", kind)
        form.addRow("Motivo:", reason)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        if not reason.text().strip():
            QMessageBox.warning(self, "Motivo requerido", "Escribe el motivo de la modificación.")
            return
        try:
            financial_accounts.update_financial_account(account_id, name.text(), kind.currentData(), self.user_value("id"), reason.text())
            self.load_accounts()
            QMessageBox.information(self, "Cuenta actualizada", "Los datos de la cuenta fueron actualizados.")
        except Exception as error:
            QMessageBox.critical(self, "No se pudo editar la cuenta", str(error))

    def register_admin_movement(self, movement_type, amount_override=None, reason_override=None):
        if not self.require_admin():
            return
        account_id = self.selected_account_id()
        if account_id is None:
            return
        amount, ok = QInputDialog.getInt(self, "Registrar ingreso", "Valor del ingreso (COP):", 0, 1, 999999999, 1000)
        if not ok:
            return
        reason, ok = QInputDialog.getText(self, "Motivo del ingreso", "Concepto / motivo:")
        if not ok:
            return
        if not reason.strip():
            QMessageBox.warning(self, "Motivo requerido", "El motivo es obligatorio.")
            return
        try:
            financial_accounts.admin_register_movement(account_id, movement_type, amount, reason, self.user_value("id"))
            self.load_accounts()
            QMessageBox.information(self, "Movimiento registrado", "El saldo de la cuenta fue actualizado.")
        except Exception as error:
            QMessageBox.critical(self, "No se pudo registrar", str(error))

    def correct_balance(self):
        if not self.require_admin():
            return
        account_id = self.selected_account_id()
        if account_id is None:
            return
        account = financial_accounts.get_financial_account_by_id(account_id)
        target, ok = QInputDialog.getInt(self, "Corregir saldo", "Saldo real correcto (COP):", int(account["current_balance"]), 0, 999999999, 1000)
        if not ok:
            return
        reason, ok = QInputDialog.getText(self, "Motivo de corrección", "Explica por qué se corrige el saldo:")
        if not ok:
            return
        if not reason.strip():
            QMessageBox.warning(self, "Motivo requerido", "El motivo es obligatorio.")
            return
        difference = target - int(account["current_balance"])
        if difference == 0:
            QMessageBox.information(self, "Sin cambios", "El saldo ya coincide con el valor indicado.")
            return
        movement_type = "income" if difference > 0 else "expense"
        try:
            financial_accounts.admin_register_movement(account_id, movement_type, abs(difference), reason, self.user_value("id"))
            self.load_accounts()
            QMessageBox.information(self, "Saldo corregido", f"El saldo actual ahora es {self.money(target)}.")
        except Exception as error:
            QMessageBox.critical(self, "No se pudo corregir", str(error))

    def deactivate_selected(self):
        if not self.require_admin():
            return
        account_id = self.selected_account_id()
        if account_id is None:
            return
        reason, ok = QInputDialog.getText(self, "Desactivar cuenta", "Motivo de desactivación:")
        if not ok:
            return
        if not reason.strip():
            QMessageBox.warning(self, "Motivo requerido", "El motivo es obligatorio.")
            return
        try:
            financial_accounts.deactivate_financial_account(account_id, self.user_value("id"), reason)
            self.load_accounts()
            QMessageBox.information(self, "Cuenta desactivada", "La cuenta fue desactivada.")
        except Exception as error:
            QMessageBox.critical(self, "No se pudo desactivar", str(error))
