import sqlite3
import os
import subprocess
import sys

from destilacion_playstore.presentation.app import build_app


class FakePage:
    def __init__(self):
        self.controls = []
        self.title = ""
        self.theme_mode = None
        self.bgcolor = None
        self.on_disconnect = None
        self.updates = 0

    def add(self, *controls):
        self.controls.extend(controls)

    def clean(self):
        self.controls.clear()

    def update(self):
        self.updates += 1


def test_app_mounts_home_and_navigates_with_one_connection() -> None:
    page = FakePage()
    shell = build_app(page)
    connection = shell.connection

    assert shell.current_screen == "home"
    assert len(page.controls) == 1
    shell.show_ideal()
    assert shell.current_screen == "ideal"
    assert shell.connection is connection
    assert len(page.controls) == 1
    shell.show_nonideal()
    assert shell.current_screen == "nonideal"
    assert shell.connection is connection
    assert len(page.controls) == 1
    shell.show_mccabe()
    assert shell.current_screen == "mccabe"
    assert shell.connection is connection
    assert len(page.controls) == 1
    shell.show_hunter_nash()
    assert shell.current_screen == "hunter_nash"
    assert shell.connection is connection
    assert len(page.controls) == 1
    shell.show_home()
    assert shell.current_screen == "home"


def test_disconnect_closes_database_connection() -> None:
    page = FakePage()
    shell = build_app(page)

    page.on_disconnect(None)

    try:
        shell.connection.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        pass
    else:
        raise AssertionError("The application connection remained open")


def test_home_startup_does_not_import_hunter_nash_view_or_plotting_stack() -> None:
    environment = os.environ.copy()
    source = str((__import__("pathlib").Path(__file__).resolve().parents[2] / "src").resolve())
    environment["PYTHONPATH"] = source
    code = (
        "import sys; from destilacion_playstore.presentation.app import build_app; "
        "assert 'destilacion_playstore.features.hunter_nash.presentation.view' not in sys.modules; "
        "assert 'destilacion_playstore.features.hunter_nash.presentation.chart_renderer' not in sys.modules; "
        "assert not any(name == 'matplotlib' or name.startswith('matplotlib.') or name == 'ternary' for name in sys.modules); "
        "from destilacion_playstore.presentation.app import ApplicationShell; "
        "P=type('P',(),{'clean':lambda self:None,'add':lambda self,*controls:None,'update':lambda self:None}); "
        "shell=ApplicationShell(P(), __import__('sqlite3').connect(':memory:')); shell.show_hunter_nash(); "
        "assert shell.current_screen == 'hunter_nash'; "
        "assert 'destilacion_playstore.features.hunter_nash.presentation.view' in sys.modules; "
        "assert 'destilacion_playstore.features.hunter_nash.presentation.chart_renderer' not in sys.modules; "
        "assert not any(name == 'matplotlib' or name.startswith('matplotlib.') or name == 'ternary' for name in sys.modules)"
    )
    completed = subprocess.run([sys.executable, "-c", code], env=environment, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
