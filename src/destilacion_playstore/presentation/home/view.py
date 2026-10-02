from collections.abc import Callable

import flet as ft

from destilacion_playstore.core.theme import (
    GRAPHITE,
    LAB_PAPER,
    MIDNIGHT_COLUMN,
    PROCESS_BLUE,
    VAPOR_CYAN,
)


METHODS = (
    ("ideal", "Equilibrio ideal", "Ley de Raoult · sistema binario", True),
    ("nonideal", "Equilibrio no ideal", "Coeficientes de actividad", True),
    ("mccabe", "McCabe–Thiele", "Destilación binaria gráfica", True),
    ("fug", "Fenske–Underwood–Gilliland", "Diseño corto de columna", False),
    ("hunter_nash", "Hunter–Nash", "Extracción líquido–líquido", True),
    ("bubble_dew", "Temperaturas de burbuja y rocío", "Estados límite", False),
)


def _method_card(slug: str, title: str, subtitle: str, enabled: bool, on_open):
    status = "Disponible →" if enabled else "Próximamente"
    side = ft.BorderSide(1, "#9FC0CB")
    return ft.Container(
        data=slug,
        disabled=not enabled,
        on_click=(lambda _: on_open()) if enabled else None,
        bgcolor="#FFFFFF" if enabled else "#EAF0F2",
        border=ft.Border(side, side, side, side),
        border_radius=14,
        padding=16,
        content=ft.Column(
            spacing=4,
            controls=[
                ft.Text(title, size=17, weight=ft.FontWeight.BOLD, color=GRAPHITE),
                ft.Text(subtitle, size=12, color="#54707E"),
                ft.Text(status, size=12, color=PROCESS_BLUE if enabled else "#7D9098"),
            ],
        ),
    )


def build_home_view(
    on_open_ideal: Callable[[], None],
    on_open_nonideal: Callable[[], None],
    on_open_mccabe: Callable[[], None],
    on_open_hunter_nash: Callable[[], None] | None = None,
) -> ft.Container:
    header = ft.Container(
        bgcolor=MIDNIGHT_COLUMN,
        border_radius=ft.BorderRadius(0, 0, 24, 24),
        padding=24,
        content=ft.Stack(
            controls=[
                ft.Column(
                    controls=[
                        ft.Text("PROCESOS POR ETAPAS", color=VAPOR_CYAN, size=11),
                        ft.Text("Métodos de separación", color="#FFFFFF", size=26, weight=ft.FontWeight.BOLD),
                        ft.Text("Calcula · comprende · exporta", color="#B4CCD8"),
                    ]
                ),
                ft.Text("⌁", right=8, bottom=-22, size=72, color=VAPOR_CYAN, opacity=0.55),
            ]
        ),
    )
    callbacks = {
        "ideal": on_open_ideal,
        "nonideal": on_open_nonideal,
        "mccabe": on_open_mccabe,
        "hunter_nash": on_open_hunter_nash or (lambda: None),
    }
    cards = [
        _method_card(*method, callbacks.get(method[0], lambda: None))
        for method in METHODS
    ]
    return ft.Container(
        bgcolor=LAB_PAPER,
        expand=True,
        content=ft.Column(
            controls=[header, *cards],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )
