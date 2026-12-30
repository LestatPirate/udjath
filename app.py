"""Udjath Resolution — menu bar app: switch monitor resolution (internal or external),
with a countdown confirmation that auto-reverts on timeout, like macOS's
own display-change dialog.
"""

from __future__ import annotations

import rumps

import display_manager as dm
import display_naming as dn
import icon_manager as icons
import login_item
from confirm_dialog import confirm_resolution, prompt_text
from known_resolutions import KNOWN_RESOLUTIONS


class UdjathApp(rumps.App):

    def __init__(self):
        super().__init__("Udjath Resolution", icon=icons.menubar_icon_path(), template=False, quit_button=None)
        icons.apply_app_icon()
        login_item.enable_on_first_run()
        self.menu.clear()
        self.rebuild_menu()

    def rebuild_menu(self):
        self.menu.clear()
        try:
            displays = dm.list_displays()
        except Exception as exc:
            self.menu.add(rumps.MenuItem(f"Erro ao listar ecrãs: {exc}"))
            self.menu.add(None)
            self.menu.add(rumps.MenuItem("Sair", callback=rumps.quit_application))
            return

        for display in displays:
            try:
                current = dm.get_current_mode(display.display_id)
            except Exception:
                current = None

            title = display.name
            if current is not None:
                title += f" — atual: {current.label}"
            header = rumps.MenuItem(title)
            header.set_callback(None)
            self.menu.add(header)

            pbp_mode = None if display.is_builtin else dm.find_pbp_mode(display.display_id)
            if pbp_mode is not None:
                pbp_item = rumps.MenuItem(
                    f"    PBP (ecrã dividido, sem faixas pretas): {pbp_mode.label}",
                    callback=self._make_switch_handler(
                        display.display_id, pbp_mode.width, pbp_mode.height, pbp_mode
                    ),
                )
                if current is not None and (pbp_mode.width, pbp_mode.height) == (current.width, current.height):
                    pbp_item.state = 1
                self.menu.add(pbp_item)
                self.menu.add(None)

            available = {(m.width, m.height) for m in dm.list_modes(display.display_id)}
            if current is not None:
                available.add((current.width, current.height))
            for width, height in KNOWN_RESOLUTIONS:
                label = f"    {width} x {height}"
                if (width, height) not in available:
                    label += "  (não disponível)"
                item = rumps.MenuItem(
                    label,
                    callback=self._make_switch_handler(display.display_id, width, height),
                )
                if (width, height) not in available:
                    item.set_callback(None)
                if current is not None and (width, height) == (current.width, current.height):
                    item.state = 1
                self.menu.add(item)
            self.menu.add(
                rumps.MenuItem(
                    "    Renomear este ecrã...",
                    callback=self._make_rename_handler(display.display_id),
                )
            )
            self.menu.add(None)

        self.menu.add(rumps.MenuItem("Atualizar lista de ecrãs", callback=lambda _: self.rebuild_menu()))
        self.menu.add(self._build_icon_menu())
        if login_item.available():
            login = rumps.MenuItem("Abrir no início de sessão", callback=self.toggle_login_item)
            login.state = int(login_item.is_enabled())
            self.menu.add(login)
        self.menu.add(None)
        self.menu.add(rumps.MenuItem("Sair", callback=rumps.quit_application))

    def _build_icon_menu(self) -> rumps.MenuItem:
        menu = rumps.MenuItem("Ícone")
        for icon_id, title in icons.APP_ICONS:
            item = rumps.MenuItem(
                title,
                callback=self._make_app_icon_handler(icon_id),
                icon=icons.menubar_icon_path(icon_id),
                dimensions=(18, 18),
            )
            item.state = int(icon_id == icons.current_app_icon())
            menu.add(item)
        return menu

    def _make_app_icon_handler(self, icon_id: str):
        def handler(_sender):
            icons.select_app_icon(icon_id)
            self.icon = icons.menubar_icon_path(icon_id)
            self.rebuild_menu()

        return handler

    def toggle_login_item(self, _sender):
        error = login_item.set_enabled(not login_item.is_enabled())
        if error:
            rumps.alert(title="Falha ao alterar o início de sessão", message=error)
        self.rebuild_menu()

    def _make_switch_handler(self, display_id: int, width: int, height: int, mode=None):
        def handler(_sender):
            self.switch_resolution(display_id, width, height, mode)

        return handler

    def _make_rename_handler(self, display_id: int):
        def handler(_sender):
            self.rename_display(display_id)

        return handler

    def switch_resolution(self, display_id: int, width: int, height: int, mode=None):
        previous_mode = dm.get_current_mode(display_id)
        target_mode = mode or dm.find_mode(display_id, width, height)
        if target_mode is None:
            rumps.alert(
                title="Resolução indisponível",
                message=f"{width} x {height} não está disponível para este ecrã.",
            )
            return

        try:
            dm.set_mode(target_mode)
        except Exception as exc:
            rumps.alert(title="Falha ao aplicar resolução", message=str(exc))
            return

        kept = confirm_resolution(width, height)

        if kept:
            self._notify("Resolução confirmada", f"{width} x {height}", "A nova resolução foi mantida.")
        else:
            try:
                dm.set_mode(dm.find_mode(display_id, previous_mode.width, previous_mode.height) or previous_mode)
            except Exception as exc:
                rumps.alert(title="Falha ao reverter", message=str(exc))
            else:
                self._notify("Resolução revertida", previous_mode.label, "Voltou à resolução anterior.")

        self.rebuild_menu()

    def rename_display(self, display_id: int):
        current_name = dm.list_displays()
        display = next((d for d in current_name if d.display_id == display_id), None)
        default = display.name if display else ""

        new_name = prompt_text(
            "Renomear ecrã",
            "Este nome fica guardado no sistema (visível em Definições > Ecrãs) "
            "e só é aplicado depois de desligares e voltares a ligar o cabo do "
            "monitor, ou de terminares sessão. Vai ser pedida a tua palavra-passe "
            "de administrador.",
            default_value=default,
        )
        if not new_name:
            return

        try:
            dn.rename_display_permanently(display_id, new_name)
        except Exception as exc:
            rumps.alert(title="Falha ao renomear ecrã", message=str(exc))
            return

        rumps.alert(
            title="Nome guardado",
            message=(
                f'"{new_name}" foi guardado para este ecrã. Desliga e volta a ligar '
                "o cabo do monitor (ou termina sessão) para o veres em Definições > Ecrãs."
            ),
        )

    @staticmethod
    def _notify(title: str, subtitle: str, message: str):
        try:
            rumps.notification(title=title, subtitle=subtitle, message=message)
        except Exception:
            pass  # notifications need a proper app bundle; harmless when running unpackaged


if __name__ == "__main__":
    UdjathApp().run()
