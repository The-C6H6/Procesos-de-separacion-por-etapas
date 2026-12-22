import os
import runpy
import struct
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianPoint,
    ComponentNames,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
from destilacion_playstore.features.hunter_nash.presentation.chart_data import (
    ChartLine,
    ChartPoint,
    TernaryChartData,
    build_hunter_nash_chart_data,
    build_single_stage_chart_data,
)
from destilacion_playstore.features.hunter_nash.presentation.chart_renderer import (
    _project,
    render_ternary_chart,
)
from destilacion_playstore.features.hunter_nash.presentation.state import DiagramOptions


def chart_data():
    return TernaryChartData(
        component_names=ComponentNames("Acetona", "TCE", "Agua"),
        binodal_extract=(TernaryComposition(0.1, 0.8, 0.1), TernaryComposition(0.3, 0.6, 0.1)),
        binodal_raffinate=(TernaryComposition(0.2, 0.1, 0.7), TernaryComposition(0.4, 0.1, 0.5)),
        experimental_points=(ChartPoint("E exp. 1", TernaryComposition(0.1, 0.8, 0.1)),),
        experimental_tie_lines=(ChartLine("Experimental tie", TernaryComposition(0.1, 0.8, 0.1), TernaryComposition(0.2, 0.1, 0.7), TieLineOrigin.EXPERIMENTAL),),
        process_points=(ChartPoint("F", TernaryComposition(0.4, 0.3, 0.3)), ChartPoint("P", CartesianPoint(0.55, 0.6))),
        equilibrium_lines=(ChartLine("E_1-R_1", TernaryComposition(0.1, 0.8, 0.1), TernaryComposition(0.2, 0.1, 0.7), TieLineOrigin.EXTRAPOLATED, 1),),
        operating_lines=(
            ChartLine("R_1-P", TernaryComposition(0.2, 0.1, 0.7), CartesianPoint(0.55, 0.6), stage_number=1),
            ChartLine("P-E_2", CartesianPoint(0.55, 0.6), TernaryComposition(0.3, 0.6, 0.1), stage_number=1),
        ),
        warnings=(),
        options=DiagramOptions(),
        stepping_available=True,
    )


def chart_data_projection_helpers():
    return runpy.run_path(str(Path(__file__).with_name("test_chart_data.py")))


def capture_render(monkeypatch, data, options):
    import matplotlib.pyplot as pyplot

    figures = []
    original_close = pyplot.close

    def capture_close(figure):
        figures.append(figure)
        original_close(figure)

    monkeypatch.setattr(pyplot, "close", capture_close)
    image = render_ternary_chart(data, options, dpi=80)
    return image, figures[-1]


def test_importing_application_domain_and_chart_data_does_not_load_renderer_or_plotting_libraries():
    script = """
import importlib, sys
modules = [
    'destilacion_playstore.presentation.app',
    'destilacion_playstore.features.hunter_nash.application',
    'destilacion_playstore.features.hunter_nash.domain',
    'destilacion_playstore.features.hunter_nash.presentation.chart_data',
]
for name in modules:
    importlib.import_module(name)
loaded = [name for name in sys.modules if name == 'matplotlib' or name.startswith('matplotlib.') or name == 'ternary' or name == 'chart_renderer' or name.endswith('.chart_renderer')]
assert not loaded, loaded
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, ["src", env.get("PYTHONPATH", "")]))
    completed = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr


def test_importing_hunter_nash_layers_and_chart_renderer_module_is_lazy():
    script = """
import importlib, sys
modules = [
    'destilacion_playstore.features.hunter_nash.application',
    'destilacion_playstore.features.hunter_nash.domain',
    'destilacion_playstore.features.hunter_nash.presentation.chart_data',
    'destilacion_playstore.features.hunter_nash.presentation.chart_renderer',
]
for name in modules:
    importlib.import_module(name)
assert not any(name == 'matplotlib' or name.startswith('matplotlib.') or name == 'ternary' for name in sys.modules)
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(filter(None, ["src", env.get("PYTHONPATH", "")]))
    completed = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr


def test_render_returns_png_with_original_vertex_labels_and_always_draws_binodal(monkeypatch):
    image, figure = capture_render(monkeypatch, chart_data(), DiagramOptions(show_labels=False))

    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", image[16:24]) == (432, 432)
    axis = figure.axes[0]
    assert {artist.get_gid() for artist in axis.lines} >= {"binodal_extract", "binodal_raffinate"}
    assert {text.get_text() for text in axis.texts} >= {
        "A · Acetona", "B · TCE", "C · Agua"
    }


@pytest.mark.parametrize(
    "option,artist_gid",
    [
        ("show_experimental_points", "experimental_points"),
        ("show_tie_lines", "Experimental tie"),
        ("show_labels", "F"),
        ("show_grid", None),
    ],
)
def test_each_optional_layer_can_be_rendered_independently(option, artist_gid, monkeypatch):
    options = replace(DiagramOptions(), **{option: True})
    _, figure = capture_render(monkeypatch, chart_data(), options)
    axis = figure.axes[0]

    if option == "show_labels":
        assert any(text.get_text() == artist_gid for text in axis.texts)
    elif option == "show_grid":
        assert len(axis.lines) > 2
    else:
        gids = {artist.get_gid() for artist in (*axis.lines, *axis.collections)}
        assert artist_gid in gids


def test_hidden_optional_layers_are_absent_while_binodal_remains(monkeypatch):
    options = DiagramOptions(
        show_experimental_points=False,
        show_tie_lines=False,
        show_hunter_nash=False,
        show_labels=False,
        show_grid=False,
    )
    filtered_data = replace(chart_data(), equilibrium_lines=(), operating_lines=())
    _, figure = capture_render(monkeypatch, filtered_data, options)
    axis = figure.axes[0]
    gids = {artist.get_gid() for artist in (*axis.lines, *axis.collections)}

    assert {"binodal_extract", "binodal_raffinate"} <= gids
    assert "experimental_points" not in gids
    assert "Experimental tie" not in gids
    assert "E_1-R_1" not in gids
    assert "R_1-P" not in gids
    assert not any(text.get_text() == "F" for text in axis.texts)


def test_hidden_hunter_nash_steps_keep_initial_constructions_but_hide_stage_lines(
    smooth_ternary_inputs, monkeypatch
):
    from destilacion_playstore.features.hunter_nash.presentation.state import DiagramOptions

    helpers = chart_data_projection_helpers()
    make_hunter_nash_result = helpers["make_hunter_nash_result"]
    make_system = helpers["make_system"]
    model = make_system(smooth_ternary_inputs)
    result = make_hunter_nash_result(model.system)
    options = DiagramOptions(show_hunter_nash=False)
    data = build_hunter_nash_chart_data(model.system, result, options)

    essential_labels = {line.label for line in data.operating_lines}
    assert len(essential_labels) == 6
    assert data.equilibrium_lines == ()
    _, figure = capture_render(monkeypatch, data, options)
    rendered_labels = {line.get_gid() for line in figure.axes[0].lines}

    assert essential_labels <= rendered_labels
    assert not any(line.stage_number is not None for line in data.operating_lines)


def test_single_stage_lines_render_regardless_of_hunter_nash_visibility(
    smooth_ternary_inputs, monkeypatch
):
    from destilacion_playstore.features.hunter_nash.domain.models import (
        BinodalBranch,
        SingleStageInputs,
    )
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage
    from destilacion_playstore.features.hunter_nash.presentation.state import DiagramOptions

    make_system = chart_data_projection_helpers()["make_system"]
    model = make_system(smooth_ternary_inputs)
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, 0.25)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, 0.25)
    result = solve_single_stage(model, SingleStageInputs(100.0, extract, 100.0, raffinate))
    options = DiagramOptions(show_hunter_nash=False)
    data = build_single_stage_chart_data(result, options)

    expected_labels = {line.label for line in (*data.equilibrium_lines, *data.operating_lines)}
    _, figure = capture_render(monkeypatch, data, options)
    rendered_labels = {line.get_gid() for line in figure.axes[0].lines}

    assert expected_labels <= rendered_labels


def test_renderer_registers_no_interactive_callbacks(monkeypatch):
    import matplotlib.pyplot as pyplot
    import ternary

    figures = []
    original_figure = ternary.figure

    def capture_figure(*args, **kwargs):
        figure, tax = original_figure(*args, **kwargs)
        figures.append(figure)
        return figure, tax

    monkeypatch.setattr(ternary, "figure", capture_figure)
    render_ternary_chart(chart_data(), DiagramOptions(), dpi=80)
    assert figures
    figure = figures[-1]
    assert "pick_event" not in figure.canvas.callbacks.callbacks
    assert all(artist.get_picker() is None for artist in figure.findobj())
    pyplot.close(figure)


def test_hunter_nash_lines_follow_canonical_stage_path(monkeypatch):
    image, figure = capture_render(monkeypatch, chart_data(), DiagramOptions())
    assert image.startswith(b"\x89PNG")
    line = next(line for line in figure.axes[0].lines if line.get_gid() == "R_1-P")
    assert tuple(line.get_xdata()) == pytest.approx((0.8, 0.55))
    assert tuple(line.get_ydata()) == pytest.approx((0.2 * 3**0.5 / 2, 0.6))
    next_line = next(line for line in figure.axes[0].lines if line.get_gid() == "P-E_2")
    assert tuple(next_line.get_xdata()) == pytest.approx((0.55, 0.25))
    assert tuple(next_line.get_ydata()) == pytest.approx((0.6, 0.3 * 3**0.5 / 2))


def test_renderer_projects_compositions_in_the_domain_cartesian_basis():
    height = 3**0.5 / 2
    cases = (
        (TernaryComposition(1, 0, 0), (0.5, height)),
        (TernaryComposition(0, 1, 0), (0.0, 0.0)),
        (TernaryComposition(0, 0, 1), (1.0, 0.0)),
        (TernaryComposition(0.2, 0.3, 0.5), (0.6, 0.2 * height)),
    )

    for composition, expected in cases:
        domain_point = ternary_to_cartesian(composition)
        assert _project(composition) == pytest.approx((domain_point.x, domain_point.y))
        assert _project(composition) == pytest.approx(expected)


def test_figure_is_closed_after_success_and_failure(monkeypatch):
    import matplotlib.pyplot as pyplot

    closed = []
    original_close = pyplot.close

    def capture_close(figure):
        closed.append(figure)
        original_close(figure)

    monkeypatch.setattr(pyplot, "close", capture_close)
    render_ternary_chart(chart_data(), DiagramOptions(), dpi=80)
    assert closed and not pyplot.fignum_exists(closed[-1].number)

    closed.clear()

    def fail_savefig(*args, **kwargs):
        raise RuntimeError("save failed")

    monkeypatch.setattr("matplotlib.figure.Figure.savefig", fail_savefig)
    with pytest.raises(RuntimeError, match="save failed"):
        render_ternary_chart(chart_data(), DiagramOptions(), dpi=80)
    assert closed and not pyplot.fignum_exists(closed[-1].number)


def test_renderer_expands_equal_aspect_bounds_for_external_points_and_shows_arrow_auxiliary_legend(monkeypatch):
    data = replace(
        chart_data(),
        process_points=(ChartPoint("P (diferencia)", CartesianPoint(2.45, -0.22), "difference"),),
        auxiliary_lines=(ChartLine("S–R_N–P", TernaryComposition(0, 0, 1), CartesianPoint(2.45, -0.22), auxiliary=True, arrow=True),),
    )
    _, figure = capture_render(monkeypatch, data, DiagramOptions())
    axis = figure.axes[0]
    assert axis.get_xlim()[1] > 2.45
    assert axis.get_ylim()[0] < -0.22
    assert axis.get_aspect() == 1.0
    assert axis.patches
    legend = figure.legends[0]
    assert not legend.get_window_extent().overlaps(axis.get_window_extent())
    assert len(legend.get_texts()) <= 8
    assert any(item.get_gid() == "point_difference" for item in axis.collections)


def test_difference_point_marker_is_semantic_and_survives_hidden_labels(monkeypatch):
    data = replace(chart_data(), process_points=(ChartPoint(None, CartesianPoint(2.4, 0.3), "difference"),))
    _, figure = capture_render(monkeypatch, data, DiagramOptions(show_labels=False))
    axis = figure.axes[0]
    marker = next(item for item in axis.collections if item.get_gid() == "point_difference")
    assert marker.get_paths()[0].vertices.shape[0] == 5
    assert not any(text.get_text() == "P" for text in axis.texts)
