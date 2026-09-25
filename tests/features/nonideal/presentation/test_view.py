from destilacion_playstore.domain.components.models import Component
from destilacion_playstore.features.nonideal.presentation.view import NonidealView


class UseCaseFake:
    def __init__(self, result):
        self.result = result
        self.components = (
            Component(1, "acetone", "acetona", "acetone", None),
            Component(2, "chloroform", "cloroformo", "chloroform", None),
            Component(3, "water", "agua", "water", None),
        )

    def list_components(self):
        return self.components

    def list_compatible_components(self, first):
        mapping = {
            "acetone": (self.components[1], self.components[2]),
            "chloroform": (self.components[0],),
            "water": (self.components[0],),
        }
        return mapping[first]

    def execute(self, *_):
        return self.result


def _view(nonideal_result) -> NonidealView:
    return NonidealView(UseCaseFake(nonideal_result), on_back=lambda: None)


def test_second_selector_starts_empty_and_disabled(nonideal_result) -> None:
    view = _view(nonideal_result)

    assert view.component_2.value is None
    assert view.component_2.options == []
    assert view.component_2.disabled is True


def test_first_selection_filters_second_options(nonideal_result) -> None:
    view = _view(nonideal_result)
    view.component_1.value = "acetone"

    view.component_1_changed()

    assert [option.key for option in view.component_2.options] == [
        "chloroform",
        "water",
    ]
    assert view.component_2.disabled is False


def test_changing_first_clears_incompatible_second_and_disables_exports(
    nonideal_result,
) -> None:
    view = _view(nonideal_result)
    view.component_1.value = "acetone"
    view.component_1_changed()
    view.component_2.value = "chloroform"
    view.calculate()
    view.component_1.value = "water"

    view.component_1_changed()

    assert view.component_2.value is None
    assert view.state.is_stale is True
    assert view.export_pdf_button.disabled is True
    assert view.export_excel_button.disabled is True


def test_clearing_first_clears_and_disables_second(nonideal_result) -> None:
    view = _view(nonideal_result)
    view.component_1.value = "acetone"
    view.component_1_changed()
    view.component_2.value = "chloroform"

    view.component_1.value = None
    view.component_1_changed()

    assert view.component_2.value is None
    assert view.component_2.options == []
    assert view.component_2.disabled is True


def test_calculation_renders_assignment_charts_table_and_procedure(
    nonideal_result,
) -> None:
    view = _view(nonideal_result)
    view.component_1.value = "acetone"
    view.component_1_changed()
    view.component_2.value = "chloroform"

    view.calculate()

    assert "A: acetona" in view.summary.value
    assert "B: cloroformo" in view.summary.value
    assert len(view.table.rows) == 11
    assert view.xy_screenshot is not None
    assert view.txy_screenshot is not None
    assert len(view.results.controls) >= 6


def test_special_pair_table_shows_tenth_interval_points_only(
    dense_nonideal_result,
) -> None:
    view = _view(dense_nonideal_result)
    view.component_1.value = "acetone"
    view.component_1_changed()
    view.component_2.value = "chloroform"

    view.calculate()

    assert len(dense_nonideal_result.points) == 101
    assert len(view.table.rows) == 11
    assert [row.cells[0].content.value for row in view.table.rows] == [
        f"{index / 10:.2f}" for index in range(11)
    ]


def test_invalid_pressure_shows_controlled_message(nonideal_result) -> None:
    view = _view(nonideal_result)
    view.component_1.value = "acetone"
    view.component_1_changed()
    view.component_2.value = "chloroform"
    view.pressure.value = "invalid"

    view.calculate()

    assert view.error_banner.value
    assert "Traceback" not in view.error_banner.value
