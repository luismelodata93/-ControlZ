
import sys

from PySide6.QtWidgets import QApplication

from database.connection import initialize_database
from app.ui.login_dialog import LoginDialog
from app.ui.main_window import MainWindow


def main():
    initialize_database()

    app = QApplication(sys.argv)
    app.setApplicationName("ControlZ")

    login = LoginDialog()

    if login.exec() != LoginDialog.DialogCode.Accepted:
        sys.exit(0)

    window = MainWindow(current_user=login.user)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
