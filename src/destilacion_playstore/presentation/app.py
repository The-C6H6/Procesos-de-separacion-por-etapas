import sqlite3

import flet as ft

from destilacion_playstore.core.theme import LAB_PAPER
from destilacion_playstore.features.ideal.application.calculate_ideal_equilibrium import (
    CalculateIdealEquilibrium,
)
from destilacion_playstore.features.ideal.infrastructure.excel_exporter import (
    export_excel,
)
from destilacion_playstore.features.ideal.infrastructure.pdf_exporter import export_pdf
from destilacion_playstore.features.ideal.presentation.export_controller import (
    ExportController,
)
from destilacion_playstore.features.ideal.presentation.view import IdealView
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)
from destilacion_playstore.presentation.home.view import build_home_view


class ApplicationShell:
    def __init__(self, page: ft.Page, connection: sqlite3.Connection) -> None:
        self.page = page
        self.connection = connection
        components = ComponentRepository(connection)
        properties = PropertyRepository(connection, components)
        self._use_case = CalculateIdealEquilibrium(components, properties)
        self._export_controller = ExportController(
            share=ft.Share(),
            excel_exporter=export_excel,
            pdf_exporter=export_pdf,
        )
        self.current_screen = ""

    def _mount(self, control: ft.Control, screen: str) -> None:
        self.page.clean()
        self.page.add(control)
        self.current_screen = screen
        self.page.update()

    def show_home(self) -> None:
        self._mount(build_home_view(self.show_ideal), "home")

    def show_ideal(self) -> None:
        view = IdealView(
            self._use_case,
            on_back=self.show_home,
            export_controller=self._export_controller,
        )
        self._mount(view.control, "ideal")

    def close(self, _=None) -> None:
        self.connection.close()


def build_app(page: ft.Page) -> ApplicationShell:
    page.title = "Procesos de separación por etapas"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = LAB_PAPER
    shell = ApplicationShell(page, get_connection())
    page.on_disconnect = shell.close
    shell.show_home()
    return shell
