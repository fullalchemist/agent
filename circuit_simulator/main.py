import sys
from PySide6.QtWidgets import QApplication
from gui.main_window import MainWindow



def main():
    app = QApplication(sys.argv)
    app.setApplicationName("\u57fa\u5c14\u970d\u592b\u5b9a\u5f8b\u7535\u8def\u6c42\u89e3\u5668")

    app.setStyle("Fusion")

    font = app.font()
    font.setPointSize(10)
    app.setFont(font)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
