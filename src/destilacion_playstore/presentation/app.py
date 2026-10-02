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
from destilacion_playstore.features.nonideal.application.calculate_nonideal_equilibrium import (
    CalculateNonidealEquilibrium,
)
from destilacion_playstore.features.nonideal.infrastructure.excel_exporter import (
    export_excel as export_nonideal_excel,
)
from destilacion_playstore.features.nonideal.infrastructure.pdf_exporter import (
    export_pdf as export_nonideal_pdf,
)
from destilacion_playstore.features.nonideal.presentation.export_controller import (
    ExportController as NonidealExportController,
)
from destilacion_playstore.features.nonideal.presentation.view import NonidealView
from destilacion_playstore.features.mccabe_thiele.application.calculate_mccabe_thiele import (
    CalculateMcCabeThiele,
)
from destilacion_playstore.features.mccabe_thiele.infrastructure.excel_exporter import (
    export_excel as export_mccabe_excel,
)
from destilacion_playstore.features.mccabe_thiele.infrastructure.pdf_exporter import (
    export_pdf as export_mccabe_pdf,
)
from destilacion_playstore.features.mccabe_thiele.presentation.export_controller import (
    ExportController as McCabeExportController,
)
from destilacion_playstore.features.mccabe_thiele.presentation.view import McCabeThieleView
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import (
    InteractionRepository,
)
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
        interactions = InteractionRepository(connection, components)
        self._nonideal_use_case = CalculateNonidealEquilibrium(
            components,
            properties,
            interactions,
        )
        self._nonideal_export_controller = NonidealExportController(
            share=ft.Share(),
            excel_exporter=export_nonideal_excel,
            pdf_exporter=export_nonideal_pdf,
        )
        self._mccabe_use_case = CalculateMcCabeThiele(
            components,
            properties,
            interactions,
        )
        self._mccabe_export_controller = McCabeExportController(
            share=ft.Share(),
            excel_exporter=export_mccabe_excel,
            pdf_exporter=export_mccabe_pdf,
        )
        self.current_screen = ""

    def _mount(self, control: ft.Control, screen: str) -> None:
        self.page.clean()
        self.page.add(control)
        self.current_screen = screen
        self.page.update()

    def show_home(self) -> None:
        self._mount(
            build_home_view(self.show_ideal, self.show_nonideal, self.show_mccabe, self.show_hunter_nash),
            "home",
        )

    def show_ideal(self) -> None:
        view = IdealView(
            self._use_case,
            on_back=self.show_home,
            export_controller=self._export_controller,
        )
        self._mount(view.control, "ideal")

    def show_nonideal(self) -> None:
        view = NonidealView(
            self._nonideal_use_case,
            on_back=self.show_home,
            export_controller=self._nonideal_export_controller,
        )
        self._mount(view.control, "nonideal")

    def show_mccabe(self) -> None:
        view = McCabeThieleView(
            self._mccabe_use_case,
            on_back=self.show_home,
            export_controller=self._mccabe_export_controller,
        )
        self._mount(view.control, "mccabe")

    def show_hunter_nash(self) -> None:
        from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import (
            CalculateHunterNash,
        )
        from destilacion_playstore.features.hunter_nash.application.calculate_single_stage import (
            CalculateSingleStage,
        )
        from destilacion_playstore.features.hunter_nash.application.prepare_equilibrium import (
            PrepareTernaryEquilibrium,
        )
        from destilacion_playstore.features.hunter_nash.infrastructure.pdf_exporter import (
            export_pdf as export_hunter_nash_pdf,
        )
        from destilacion_playstore.features.hunter_nash.presentation.export_controller import (
            ExportController as HunterNashExportController,
        )
        from destilacion_playstore.features.hunter_nash.presentation.view import HunterNashView

        export_controller = HunterNashExportController(
            share=ft.Share(),
            pdf_exporter=export_hunter_nash_pdf,
        )
        view = HunterNashView(
            PrepareTernaryEquilibrium(),
            CalculateSingleStage(),
            CalculateHunterNash(),
            on_back=self.show_home,
            export_controller=export_controller,
        )
        self._mount(view.control, "hunter_nash")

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
