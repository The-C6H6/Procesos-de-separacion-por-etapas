from dataclasses import replace

import pytest

from destilacion_playstore.features.nonideal.infrastructure import pdf_exporter
from destilacion_playstore.features.nonideal.infrastructure.pdf_exporter import (
    export_pdf,
)
from destilacion_playstore.features.nonideal.presentation.procedure import (
    build_pdf_procedure,
)


def test_pdf_is_valid_and_contains_report_pages(nonideal_result) -> None:
    procedure = build_pdf_procedure(nonideal_result)
    payload = export_pdf(nonideal_result, procedure)

    assert payload.startswith(b"%PDF-")
    assert payload.count(b"/Type /Page") >= 4
    for fragment in ("A12", "A21", "gamma_A", "PROCEDIMIENTO DE CALCULO"):
        assert fragment in procedure


def test_pdf_chart_mapping_keeps_full_domain_inside_plot() -> None:
    mapped = pdf_exporter._map_chart_points(
        ((0.0, 0.0), (0.5, 0.5), (1.0, 1.0)),
        x_min=0.0,
        x_max=1.0,
        y_min=0.0,
        y_max=1.0,
        left=30.0,
        top=50.0,
        width=150.0,
        height=180.0,
    )

    assert mapped[0] == pytest.approx((30.0, 230.0))
    assert mapped[1] == pytest.approx((105.0, 140.0))
    assert mapped[2] == pytest.approx((180.0, 50.0))


def test_pdf_draws_diagonal_liquid_and_vapor_full_domains(
    monkeypatch,
    nonideal_result,
) -> None:
    drawn = []
    original = pdf_exporter._draw_series

    def capture(pdf, points, **kwargs):
        values = tuple(points)
        drawn.append(values)
        return original(pdf, values, **kwargs)

    monkeypatch.setattr(pdf_exporter, "_draw_series", capture)

    export_pdf(nonideal_result, build_pdf_procedure(nonideal_result))

    assert ((0.0, 0.0), (1.0, 1.0)) in drawn
    assert any(series[0][0] == 0.0 and series[-1][0] == 1.0 for series in drawn)
    assert len(drawn) == 4


def test_pdf_txy_series_sort_copies_independently(monkeypatch, nonideal_result) -> None:
    points = list(nonideal_result.points)
    points[1] = replace(points[1], y_a=0.85)
    points[2] = replace(points[2], y_a=0.25)
    result = replace(nonideal_result, points=tuple(points))
    original_points = result.points
    drawn = []
    original = pdf_exporter._draw_series

    def capture(pdf, values, **kwargs):
        series = tuple(values)
        drawn.append(series)
        return original(pdf, series, **kwargs)

    monkeypatch.setattr(pdf_exporter, "_draw_series", capture)

    export_pdf(result, build_pdf_procedure(result))

    liquid_series, vapor_series = drawn[2], drawn[3]
    assert [x for x, _ in liquid_series] == sorted(point.x_a for point in points)
    assert [x for x, _ in vapor_series] == sorted(point.y_a for point in points)
    assert result.points is original_points


def test_special_pair_pdf_uses_dense_charts_and_decimated_table(
    monkeypatch,
    dense_nonideal_result,
) -> None:
    drawn = []
    table_points = []
    original_draw = pdf_exporter._draw_series
    original_table = pdf_exporter._write_results_table

    def capture_draw(pdf, values, **kwargs):
        series = tuple(values)
        drawn.append(series)
        return original_draw(pdf, series, **kwargs)

    def capture_table(pdf, result):
        table_points.extend(pdf_exporter._table_points(result))
        return original_table(pdf, result)

    monkeypatch.setattr(pdf_exporter, "_draw_series", capture_draw)
    monkeypatch.setattr(pdf_exporter, "_write_results_table", capture_table)

    export_pdf(dense_nonideal_result, build_pdf_procedure(dense_nonideal_result))

    assert len(drawn[0]) == 101
    assert len(drawn[2]) == 101
    assert [point.x_a for point in table_points] == pytest.approx(
        [index / 10 for index in range(11)]
    )
