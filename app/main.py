
import sys

from PySide6.QtWidgets import QApplication

from database.connection import initialize_database
from app.ui.main_window import MainWindow


def main():
    initialize_database()

    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()