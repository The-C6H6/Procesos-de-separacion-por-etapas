"""Reusable compact controls for experimental ternary tie-line data."""

from dataclasses import dataclass
from math import isfinite

import flet as ft

from destilacion_playstore.core.theme import GRAPHITE, LAB_PAPER, PROCESS_BLUE
from destilacion_playstore.features.hunter_nash.domain.models import (
    ExperimentalTieLine,
    TernaryComposition,
)


@dataclass(slots=True)
class _CompositionRow:
    extract_a: ft.TextField
    extract_b: ft.TextField
    extract_c: ft.TextField
    extract_label: ft.Text
    raffinate_a: ft.TextField
    raffinate_b: ft.TextField
    raffinate_c: ft.TextField
    raffinate_label: ft.Text
    extract_error: ft.Text
    raffinate_error: ft.Text


class TieLineCard:
    """One numbered expandable extract/raffinate observation."""

    def __init__(self, title: str, row: _CompositionRow, on_delete, *, expanded: bool) -> None:
        self.title = ft.Text(title, size=14, weight=ft.FontWeight.BOLD, color=GRAPHITE)
        self.delete_button = ft.TextButton("Eliminar línea", on_click=on_delete)
        self.control = ft.ExpansionTile(
            title=self.title,
            expanded=expanded,
            controls=[ft.Container(
                padding=ft.Padding(0, 12, 0, 20),
                content=ft.Column(
                    controls=[
                        row.extract_label,
                        ft.Row([row.extract_a, row.extract_b, row.extract_c], spacing=12),
                        row.extract_error,
                        row.raffinate_label,
                        ft.Row([row.raffinate_a, row.raffinate_b, row.raffinate_c], spacing=12),
                        row.raffinate_error,
                        self.delete_button,
                    ],
                    spacing=14,
                ),
            )],
            bgcolor=LAB_PAPER,
            collapsed_bgcolor=LAB_PAPER,
            maintain_state=True,
        )


@dataclass(frozen=True, slots=True)
class CompositionCapture:
    tie_lines: tuple[ExperimentalTieLine, ...]


class CompositionEditor:
    """Edit percentage-based experimental lines without hiding invalid rows."""

    def __init__(self, on_change=None) -> None:
        self._on_change = on_change or (lambda: None)
        self.rows: list[_CompositionRow] = []
        self.cards: list[TieLineCard] = []
        self.extract_label = None
        self.raffinate_label = None
        self.endpoint_labels = ()
        self.cards_column = ft.Column(spacing=8, controls=self.cards)
        self.add_button = ft.OutlinedButton("Añadir línea", icon=ft.Icons.ADD, on_click=lambda _: self.add_row())
        self.control = ft.Column(
            controls=[self.cards_column, self.add_button], spacing=8
        )
        for _ in range(3):
            self.add_row(notify=False)

    @staticmethod
    def _field(label: str, value: str, *, read_only: bool = False) -> ft.TextField:
        return ft.TextField(
            label=label,
            value=value,
            read_only=read_only,
            keyboard_type=ft.KeyboardType.NUMBER,
            text_size=13,
            content_padding=8,
            expand=True,
        )

    def _new_row(self) -> _CompositionRow:
        row = _CompositionRow(
            self._field("A %", ""), self._field("B %", ""), self._field("C %", "", read_only=True),
            ft.Text("Extracto", size=12, weight=ft.FontWeight.BOLD, color=PROCESS_BLUE),
            self._field("A %", ""), self._field("B %", ""), self._field("C %", "", read_only=True),
            ft.Text("Refinado", size=12, weight=ft.FontWeight.BOLD, color=PROCESS_BLUE),
            ft.Text(size=11, color="#B42318"), ft.Text(size=11, color="#B42318"),
        )
        for a, b, c, error in (
            (row.extract_a, row.extract_b, row.extract_c, row.extract_error),
            (row.raffinate_a, row.raffinate_b, row.raffinate_c, row.raffinate_error),
        ):
            def changed(_, *, first=a, second=b, third=c, message=error):
                self._update_complement(first, second, third, message)
                self._on_change()
            a.on_change = changed
            b.on_change = changed
        return row

    @staticmethod
    def _update_complement(a: ft.TextField, b: ft.TextField, c: ft.TextField, error: ft.Text) -> None:
        try:
            first, second = float(a.value), float(b.value)
            complement = 100.0 - first - second
            if not isfinite(complement) or first < 0 or second < 0 or first > 100 or second > 100 or complement < 0:
                raise ValueError
            c.value = f"{complement:.2f}"
            error.value = ""
        except (TypeError, ValueError):
            c.value = ""
            error.value = "Usa A y B entre 0 y 100; su suma no puede superar 100 %."

    def add_row(self, *, notify: bool = True) -> None:
        index = len(self.rows)
        row = self._new_row()
        if not self.rows:
            self.extract_label, self.raffinate_label = row.extract_label, row.raffinate_label
            self.endpoint_labels = (self.extract_label, self.raffinate_label)
        self.rows.append(row)
        card = TieLineCard(
            f"Línea de reparto {index + 1}", row,
            on_delete=lambda _, row_index=index: self.remove_row(row_index),
            expanded=index == 0,
        )
        self.cards.append(card)
        self._refresh()
        if notify:
            self._on_change()

    def remove_row(self, index: int) -> None:
        if len(self.rows) <= 3 or not 0 <= index < len(self.rows):
            return
        del self.rows[index]
        self.cards.pop(index)
        first_row = self.rows[0]
        self.extract_label, self.raffinate_label = first_row.extract_label, first_row.raffinate_label
        self.endpoint_labels = (self.extract_label, self.raffinate_label)
        for number, card in enumerate(self.cards, start=1):
            card.title.value = f"Línea de reparto {number}"
            card.delete_button.on_click = lambda _, row_index=number - 1: self.remove_row(row_index)
        self._refresh()
        self._on_change()

    def _refresh(self) -> None:
        self.cards_column.controls = [card.control for card in self.cards]
        for card in self.cards:
            card.delete_button.disabled = len(self.cards) <= 3

    def capture(self) -> CompositionCapture:
        lines = []
        for row in self.rows:
            try:
                values = tuple(float(field.value) for field in (
                    row.extract_a, row.extract_b, row.raffinate_a, row.raffinate_b
                ))
                if any(not isfinite(value) or value < 0 or value > 100 for value in values):
                    raise ValueError
                ea, eb, ra, rb = values
                ec, rc = 100 - ea - eb, 100 - ra - rb
                if ec < 0 or rc < 0:
                    raise ValueError
                lines.append(ExperimentalTieLine(
                    TernaryComposition(ea / 100, eb / 100, ec / 100),
                    TernaryComposition(ra / 100, rb / 100, rc / 100),
                ))
                row.extract_error.value = row.raffinate_error.value = ""
            except (TypeError, ValueError, OverflowError):
                self._update_complement(row.extract_a, row.extract_b, row.extract_c, row.extract_error)
                self._update_complement(row.raffinate_a, row.raffinate_b, row.raffinate_c, row.raffinate_error)
        return CompositionCapture(tuple(lines))
