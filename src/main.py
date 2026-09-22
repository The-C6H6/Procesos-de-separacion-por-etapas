import flet as ft

from destilacion_playstore.presentation.app import build_app


def main(page: ft.Page) -> None:
    build_app(page)


if __name__ == "__main__":
    ft.run(main, assets_dir="assets")
