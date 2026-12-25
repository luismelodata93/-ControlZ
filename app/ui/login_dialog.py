
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QMessageBox,
)
from PySide6.QtCore import Qt

from database.auth import (
    create_user,
    authenticate_user,
    list_active_users,
)


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.user = None
        self.first_setup = len(list_active_users()) == 0

        self.setWindowTitle("ControlZ - Acceso")
        self.setFixedSize(400, 330)
        self.setModal(True)

        self.build_ui()

    def build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(35, 30, 35, 30)
        layout.setSpacing(14)

        title = QLabel("ControlZ")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 28px; font-weight: bold; color: #17365D;"
        )

        subtitle = QLabel(
            "Configuración inicial" if self.first_setup
            else "Iniciar sesión"
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 15px; color: #555;")

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Nombre de usuario")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Contraseña")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.returnPressed.connect(self.submit)

        self.confirm_input = QLineEdit()
        self.confirm_input.setPlaceholderText("Confirmar contraseña")
        self.confirm_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_input.setVisible(self.first_setup)

        self.message_label = QLabel(
            "Crea la primera cuenta administradora."
            if self.first_setup else ""
        )
        self.message_label.setWordWrap(True)
        self.message_label.setStyleSheet("color: #666;")

        self.submit_button = QPushButton(
            "Crear cuenta" if self.first_setup else "Ingresar"
        )
        self.submit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit_button.clicked.connect(self.submit)
        self.submit_button.setStyleSheet("""
            QPushButton {
                background-color: #17365D;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 11px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #244F82;
            }
        """)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.username_input)
        layout.addWidget(self.password_input)
        layout.addWidget(self.confirm_input)
        layout.addWidget(self.message_label)
        layout.addSpacing(5)
        layout.addWidget(self.submit_button)

        for field in (
            self.username_input,
            self.password_input,
            self.confirm_input,
        ):
            field.setMinimumHeight(38)

    def submit(self):
        username = self.username_input.text().strip()
        password = self.password_input.text()

        if not username or not password:
            QMessageBox.warning(
                self,
                "Datos incompletos",
                "Introduce el usuario y la contraseña."
            )
            return

        if self.first_setup:
            confirmation = self.confirm_input.text()

            if len(password) < 8:
                QMessageBox.warning(
                    self,
                    "Contraseña débil",
                    "La contraseña debe tener al menos 8 caracteres."
                )
                return

            if password != confirmation:
                QMessageBox.warning(
                    self,
                    "Contraseñas diferentes",
                    "Las contraseñas no coinciden."
                )
                return

            try:
                create_user(
                    username=username,
                    password=password,
                    role="admin",
                )

                self.user = authenticate_user(username, password)

                if self.user:
                    self.accept()
                else:
                    QMessageBox.critical(
                        self,
                        "Error",
                        "La cuenta fue creada, pero no se pudo iniciar sesión."
                    )

            except Exception as error:
                QMessageBox.critical(
                    self,
                    "Error al crear la cuenta",
                    str(error)
                )

        else:
            self.user = authenticate_user(username, password)

            if self.user:
                self.accept()
            else:
                QMessageBox.warning(
                    self,
                    "Acceso denegado",
                    "Usuario o contraseña incorrectos."
                )
