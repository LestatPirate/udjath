"""CoreGraphics display enumeration and resolution switching.

Uses the semi-private "kCGDisplayShowLowResolutionModes" option key for
CGDisplayCopyAllDisplayModes to surface scaled/HiDPI resolutions that
macOS hides from System Settings by default (the same technique used by
tools like SwitchResX). This is a public API called with an extra option
key, not a linked private symbol.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import Quartz

_SHOW_HIDPI_OPTS = {"kCGDisplayShowLowResolutionModes": True}

# How far (in log aspect ratio) a mode may be from the half-panel shape and
# still count as a PBP mode: ~10%, enough for 5:4 on a 21:9 panel.
_PBP_MAX_ASPECT_DISTANCE = 0.10


@dataclass(frozen=True)
class DisplayInfo:
    display_id: int
    is_main: bool
    is_builtin: bool

    @property
    def name(self) -> str:
        if self.is_builtin:
            return "Ecrã interno"
        return f"Ecrã externo ({self.display_id})"


@dataclass(frozen=True)
class ResolutionMode:
    display_id: int
    width: int
    height: int
    pixel_width: int
    pixel_height: int
    refresh_rate: float
    mode_ref: object  # CGDisplayModeRef, kept alive for CGConfigureDisplayWithDisplayMode

    @property
    def label(self) -> str:
        tag = " (HiDPI)" if self.pixel_width > self.width else ""
        return f"{self.width} x {self.height}{tag}"


def list_displays() -> list[DisplayInfo]:
    err, display_ids, _count = Quartz.CGGetActiveDisplayList(16, None, None)
    if err:
        raise RuntimeError(f"CGGetActiveDisplayList falhou: {err}")
    main_id = Quartz.CGMainDisplayID()
    return [
        DisplayInfo(
            display_id=did,
            is_main=(did == main_id),
            is_builtin=bool(Quartz.CGDisplayIsBuiltin(did)),
        )
        for did in display_ids
    ]


def get_current_mode(display_id: int) -> ResolutionMode:
    mode = Quartz.CGDisplayCopyDisplayMode(display_id)
    return _to_resolution_mode(display_id, mode)


def list_modes(display_id: int) -> list[ResolutionMode]:
    """All usable modes for a display, including hidden HiDPI/scaled ones,
    deduplicated by (point width, point height) keeping the sharpest/
    highest-refresh variant of each.
    """
    raw_modes = Quartz.CGDisplayCopyAllDisplayModes(display_id, _SHOW_HIDPI_OPTS) or []
    best_by_size: dict[tuple[int, int], ResolutionMode] = {}
    for mode in raw_modes:
        if not Quartz.CGDisplayModeIsUsableForDesktopGUI(mode):
            continue
        candidate = _to_resolution_mode(display_id, mode)
        key = (candidate.width, candidate.height)
        current = best_by_size.get(key)
        if current is None or (candidate.pixel_width, candidate.refresh_rate) > (
            current.pixel_width,
            current.refresh_rate,
        ):
            best_by_size[key] = candidate
    return sorted(best_by_size.values(), key=lambda m: (m.width, m.height))


def find_mode(display_id: int, width: int, height: int) -> ResolutionMode | None:
    for mode in list_modes(display_id):
        if mode.width == width and mode.height == height:
            return mode
    return None


def find_pbp_mode(display_id: int) -> ResolutionMode | None:
    """Best mode for Picture-by-Picture (PBP) on an ultrawide monitor.

    In PBP each input gets half of the panel (e.g. 1720 x 1440 on a
    3440 x 1440 panel), so the usual 16:9 signal is letterboxed. Monitors
    rarely advertise that exact half-panel mode; this picks the advertised
    mode whose shape is closest to it, so the image fills the half without
    black bars. Returns None when the display isn't an ultrawide or no
    mode is close enough.
    """
    raw_modes = Quartz.CGDisplayCopyAllDisplayModes(display_id, _SHOW_HIDPI_OPTS) or []
    modes = [
        _to_resolution_mode(display_id, m)
        for m in raw_modes
        if Quartz.CGDisplayModeIsUsableForDesktopGUI(m)
    ]
    modes = [m for m in modes if m.pixel_width == m.width and m.height >= 720]
    if not modes:
        return None
    native = max(modes, key=lambda m: (m.width * m.height, m.width))
    if native.width / native.height < 2:
        return None
    half_aspect = (native.width / 2) / native.height

    def distance(m: ResolutionMode) -> float:
        return abs(math.log((m.width / m.height) / half_aspect))

    closest = min(distance(m) for m in modes)
    if closest > _PBP_MAX_ASPECT_DISTANCE:
        return None
    candidates = [m for m in modes if distance(m) - closest < 1e-6]
    # More pixels first; then the refresh rate nearest to 60 Hz, the one
    # every source and every monitor's PBP scaler is sure to handle.
    return max(candidates, key=lambda m: (m.width * m.height, -abs(m.refresh_rate - 60)))


def set_mode(mode: ResolutionMode) -> None:
    err, config = Quartz.CGBeginDisplayConfiguration(None)
    if err:
        raise RuntimeError(f"CGBeginDisplayConfiguration falhou: {err}")
    err = Quartz.CGConfigureDisplayWithDisplayMode(config, mode.display_id, mode.mode_ref, None)
    if err:
        Quartz.CGCancelDisplayConfiguration(config)
        raise RuntimeError(f"CGConfigureDisplayWithDisplayMode falhou: {err}")
    err = Quartz.CGCompleteDisplayConfiguration(config, Quartz.kCGConfigurePermanently)
    if err:
        raise RuntimeError(f"CGCompleteDisplayConfiguration falhou: {err}")


def _to_resolution_mode(display_id: int, mode) -> ResolutionMode:
    return ResolutionMode(
        display_id=display_id,
        width=Quartz.CGDisplayModeGetWidth(mode),
        height=Quartz.CGDisplayModeGetHeight(mode),
        pixel_width=Quartz.CGDisplayModeGetPixelWidth(mode),
        pixel_height=Quartz.CGDisplayModeGetPixelHeight(mode),
        refresh_rate=Quartz.CGDisplayModeGetRefreshRate(mode),
        mode_ref=mode,
    )
