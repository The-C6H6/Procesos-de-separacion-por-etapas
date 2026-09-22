from destilacion_playstore.features.ideal.presentation.procedure import build_procedure


def test_procedure_contains_inputs_equations_and_one_example(ideal_result) -> None:
    markdown = build_procedure(ideal_result)

    assert "101.325" in markdown
    assert "13.7819" in markdown and "13.932" in markdown
    assert "T_{eb" in markdown
    assert "x_A" in markdown and "y_A" in markdown and "alpha" in markdown
    assert markdown.count("Iteración de ejemplo") == 1
