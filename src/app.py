import sys
from PyQt6.QtWidgets import QApplication
from .pet_window import PetWindow


def run():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    pet = PetWindow()
    pet.show()

    sys.exit(app.exec())
