import sqlite3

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
