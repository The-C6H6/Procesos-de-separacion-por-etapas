import flet as ft
import pytest

from destilacion_playstore.features.hunter_nash.presentation.composition_controls import (
    CompositionEditor,
    SolubilityPointEditor,
)
from destilacion_playstore.features.hunter_nash.domain.models import TernaryComposition


def test_editor_starts_with_three_explicit_expandable_tie_line_cards() -> None:
    editor = CompositionEditor()

    assert len(editor.cards) == 3
    assert [card.title.value for card in editor.cards] == [
        "Línea de reparto 1", "Línea de reparto 2", "Línea de reparto 3"
    ]
    assert [editor.extract_label.value for editor.extract_label in editor.endpoint_labels] == [
        "Extracto", "Refinado"
    ]
    assert all(isinstance(card.control, ft.ExpansionTile) for card in editor.cards)


def test_tie_line_card_content_uses_spaced_padded_column() -> None:
    editor = CompositionEditor()
    card = editor.cards[0].control

    wrapper = card.controls[0]
    assert isinstance(wrapper, ft.Container)
    assert wrapper.padding == ft.Padding(0, 12, 0, 20)
    assert isinstance(wrapper.content, ft.Column)
    assert wrapper.content.spacing == 14
    assert wrapper.content.controls[1].spacing == 12
    assert wrapper.content.controls[4].spacing == 12


def test_composition_change_updates_complement_and_capture_skips_invalid_rows() -> None:
    editor = CompositionEditor()
    row = editor.rows[0]

    row.extract_a.value = "25"
    row.extract_b.value = "30"
    row.extract_b.on_change(None)
    row.raffinate_a.value = "10"
    row.raffinate_b.value = "20"
    row.raffinate_b.on_change(None)

    for remaining in editor.rows[1:]:
        for field in (remaining.extract_a, remaining.extract_b, remaining.raffinate_a, remaining.raffinate_b):
            field.value = "0"

    assert row.extract_c.value == "45.00"
    assert row.extract_c.read_only
    assert not row.extract_a.read_only
    assert not row.extract_b.read_only
    capture = editor.capture()
    assert len(capture.tie_lines) == 3
    assert capture.tie_lines[0].extract.as_tuple() == (0.25, 0.3, 0.45)

    row.extract_a.value = "-1"
    row.extract_a.on_change(None)
    assert row.extract_error.value
    assert len(editor.capture().tie_lines) == 2


def test_editor_can_add_and_remove_rows_but_never_below_three() -> None:
    editor = CompositionEditor()
    editor.add_row()
    assert len(editor.rows) == 4
    editor.remove_row(3)
    assert len(editor.rows) == 3
    assert editor.cards[0].delete_button.disabled


def test_dynamic_row_mutations_notify_without_notifying_for_initial_rows() -> None:
    calls = []
    editor = CompositionEditor(on_change=lambda: calls.append(len(editor.rows)))
    assert calls == []

    editor.add_row()
    row = editor.rows[-1]
    row.extract_a.value, row.extract_b.value = "10", "20"
    row.raffinate_a.value, row.raffinate_b.value = "30", "10"
    assert len(editor.capture().tie_lines) == 1
    editor.remove_row(3)

    assert calls == [4, 3]
    assert len(editor.capture().tie_lines) == 0


@pytest.mark.parametrize("a, b", [("", "20"), ("abc", "20"), ("-1", "20"), ("101", "0"), ("70", "40")])
def test_invalid_composition_stays_inline_and_is_excluded(a: str, b: str) -> None:
    editor = CompositionEditor()
    row = editor.rows[0]
    row.extract_a.value = a
    row.extract_b.value = b
    row.extract_b.on_change(None)

    assert row.extract_error.value
    assert len(editor.capture().tie_lines) == 0


def test_solubility_editor_starts_with_three_compact_numbered_rows_and_read_only_complement() -> None:
    editor = SolubilityPointEditor()

    assert len(editor.rows) == 3
    assert [row.title.value for row in editor.rows] == ["Punto 1", "Punto 2", "Punto 3"]
    for row in editor.rows:
        assert [field.label for field in (row.a, row.b, row.c)] == ["A %", "B %", "C %"]
        assert row.c.read_only and not row.a.read_only and not row.b.read_only
        row_control = row.control.content.controls[1]
        assert isinstance(row_control, ft.Row) and row_control.spacing == 8
        assert all(field.expand for field in row_control.controls)
    assert all(row.delete_button.disabled for row in editor.rows)


def test_solubility_editor_updates_complement_and_captures_normalized_points() -> None:
    editor = SolubilityPointEditor()
    row = editor.rows[0]
    row.a.value, row.b.value = "25", "30"
    row.b.on_change(None)

    assert row.c.value == "45.00"
    assert editor.capture()[0] == TernaryComposition(0.25, 0.3, 0.45)


@pytest.mark.parametrize("a, b", [("", "20"), ("x", "20"), ("nan", "0"), ("inf", "0"), ("-1", "20"), ("101", "0"), ("70", "40")])
def test_invalid_solubility_point_is_reported_and_excluded(a: str, b: str) -> None:
    editor = SolubilityPointEditor()
    row = editor.rows[0]
    row.a.value, row.b.value = a, b
    row.b.on_change(None)

    assert row.error.value
    assert editor.capture() == ()


def test_solubility_add_delete_renumbers_and_notifies_once_per_change() -> None:
    calls = []
    editor = SolubilityPointEditor(on_change=lambda: calls.append(len(editor.rows)))
    assert calls == []
    editor.add_row()
    editor.remove_row(3)
    assert calls == [4, 3]
    assert [row.title.value for row in editor.rows] == ["Punto 1", "Punto 2", "Punto 3"]


def test_duplicate_solubility_points_are_excluded_with_inline_feedback() -> None:
    editor = SolubilityPointEditor()
    for row in editor.rows[:2]:
        row.a.value, row.b.value = "25", "30"
        row.b.on_change(None)

    assert len(editor.capture()) == 0
    assert all("duplic" in row.error.value.lower() for row in editor.rows[:2])
