"""Abrir no início de sessão, com o SMAppService do macOS 13+ (a app aparece
em Definições > Geral > Itens de início de sessão). Só funciona a partir do
pacote `.app`; em desenvolvimento, ou em sistemas mais antigos, a opção não
aparece no menu.
"""

from __future__ import annotations

from Cocoa import NSBundle, NSUserDefaults

_CONFIGURED_KEY = "loginItemConfigured"
_DISABLED_KEY = "loginItemDisabled"
_STATUS_ENABLED = 1  # SMAppServiceStatusEnabled
_STATUS_NOT_FOUND = 3  # SMAppServiceStatusNotFound


def _service():
    if not str(NSBundle.mainBundle().bundlePath()).endswith(".app"):
        return None
    try:
        from ServiceManagement import SMAppService

        return SMAppService.mainAppService()
    except Exception:
        return None


def available() -> bool:
    return _service() is not None


def is_enabled() -> bool:
    service = _service()
    return service is not None and service.status() == _STATUS_ENABLED


def set_enabled(enabled: bool) -> str | None:
    """Liga ou desliga a abertura no início de sessão. Devolve a mensagem de
    erro do sistema, ou None se correu bem.
    """
    service = _service()
    if service is None:
        return "Não disponível nesta versão do macOS."
    if enabled:
        ok, error = service.registerAndReturnError_(None)
    else:
        ok, error = service.unregisterAndReturnError_(None)
    if not ok:
        return str(error.localizedDescription())
    NSUserDefaults.standardUserDefaults().setBool_forKey_(not enabled, _DISABLED_KEY)
    return None


def enable_on_first_run() -> None:
    """Na primeira abertura liga a opção; depois disso respeita o que o
    utilizador escolher no menu ou nas Definições do Sistema.

    Se a app mudou de nome ou de pasta, o macOS deixa de a encontrar no
    registo («not found») e tentaria abrir o caminho antigo: volta a registá-la,
    a não ser que o utilizador tenha desligado a opção.
    """
    defaults = NSUserDefaults.standardUserDefaults()
    service = _service()
    if service is None:
        return
    first_run = not defaults.boolForKey_(_CONFIGURED_KEY)
    moved = service.status() == _STATUS_NOT_FOUND and not defaults.boolForKey_(_DISABLED_KEY)
    if first_run or moved:
        defaults.setBool_forKey_(True, _CONFIGURED_KEY)
        set_enabled(True)
