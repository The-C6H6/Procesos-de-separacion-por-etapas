import flet as ft

from destilacion_playstore.core.theme import LAB_PAPER, MIDNIGHT_COLUMN
from destilacion_playstore.presentation.home.view import build_home_view


def method_cards(view: ft.Container) -> list[ft.Container]:
    return [control for control in view.content.controls if isinstance(control, ft.Container) and control.data]


def test_catalog_exposes_one_active_and_five_upcoming_methods() -> None:
    opened = []
    view = build_home_view(lambda: opened.append("ideal"))
    cards = method_cards(view)

    assert len(cards) == 6
    active = next(card for card in cards if card.data == "ideal")
    assert not active.disabled
    assert active.on_click is not None
    active.on_click(None)
    assert opened == ["ideal"]
    upcoming = [card for card in cards if card.data != "ideal"]
    assert all(card.disabled and card.on_click is None for card in upcoming)
    assert all(card.content.controls[-1].value == "Próximamente" for card in upcoming)


def test_catalog_uses_approved_dark_header_and_light_surface() -> None:
    view = build_home_view(lambda: None)

    assert view.bgcolor == LAB_PAPER
    assert view.content.controls[0].bgcolor == MIDNIGHT_COLUMN


def test_catalog_stretches_every_method_card_to_the_available_width() -> None:
    view = build_home_view(lambda: None)

    assert view.content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH
