"""The phone build check's screen: runs :mod:`numbergoup.ui_mobile.check` and lists the results."""

from __future__ import annotations

import flet as ft

from numbergoup.domain.constants import APP_NAME
from numbergoup.ui_mobile.check import CheckResult, check_data_dir, run_checks


def _tile(result: CheckResult) -> ft.ListTile:
    icon = ft.Icons.CHECK_CIRCLE if result.ok else ft.Icons.ERROR
    colour = ft.Colors.GREEN if result.ok else ft.Colors.RED
    return ft.ListTile(
        leading=ft.Icon(icon, color=colour),
        title=ft.Text(f"{result.name}  ({result.seconds:.2f}s)"),
        subtitle=ft.Text(result.detail, selectable=True),
    )


def main(page: ft.Page) -> None:
    """Show the check screen and run the check once straight away."""
    page.title = f"{APP_NAME} check"
    results = ft.ListView(expand=True, spacing=4)
    status = ft.Text("")
    button = ft.FilledButton("Run again")

    def run() -> None:
        button.disabled = True
        results.controls.clear()
        status.value = "Checking..."
        page.update()
        passed = True
        for result in run_checks(check_data_dir()):
            passed = passed and result.ok
            results.controls.append(_tile(result))
            page.update()
        status.value = "All good: the core works here." if passed else "A step failed."
        button.disabled = False
        page.update()

    button.on_click = lambda _event: page.run_thread(run)
    page.add(
        ft.SafeArea(
            ft.Column(
                [ft.Text(f"{APP_NAME}: phone check", size=22), status, button, results],
                expand=True,
            ),
            expand=True,
        )
    )
    page.run_thread(run)
