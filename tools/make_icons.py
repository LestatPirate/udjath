"""Gera os ícones (só é preciso correr quando os desenhos mudam):

    ./venv/bin/python3 tools/make_icons.py

O original é a pedra gravada (scripts/make-relevo.swift), no modelo do Toth:
- com textura, para o site, o README e a divulgação: docs/brand/UdjathLogo.png (não entra na app);
- sem textura, o ícone da app: icons/AppIcon-Pedra.png e icons/Udjath.icns, com contorno
  médio a partir de 256 px e forte até 128 px, para não ficar borrado;
- simplificado (icons/src/Pedra-pequeno.svg), para a barra de menu: icons/menubar-Pedra.png.
Os alternativos vêm dos SVG em icons/src: icons/AppIcon-*.png (512 px) e icons/menubar-*.png
(o mesmo ícone sem a margem).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from Cocoa import (
    NSBitmapImageRep,
    NSCompositingOperationSourceOver,
    NSDeviceRGBColorSpace,
    NSGraphicsContext,
    NSImage,
    NSMakeRect,
    NSPNGFileType,
    NSZeroRect,
)

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "icons"
BRAND = ROOT / "docs" / "brand"
APP_ICON_PX = 512
MENUBAR_PX = 60  # 20 pt @3x
BRAND_PX = 512


# O corpo do ícone na tela de 1024 dos SVG (grelha de ícones do macOS: 824 de corpo, 100 de margem).
ICON_BODY = NSMakeRect(100, 100, 824, 824)


def render(svg: Path, png: Path, pixels: int, source=NSZeroRect) -> None:
    image = NSImage.alloc().initWithContentsOfFile_(str(svg))
    if image is None:
        raise RuntimeError(f"não foi possível ler {svg}")
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
        None, pixels, pixels, 8, 4, True, False, NSDeviceRGBColorSpace, 0, 0
    )
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
    image.drawInRect_fromRect_operation_fraction_(
        NSMakeRect(0, 0, pixels, pixels), source, NSCompositingOperationSourceOver, 1.0
    )
    NSGraphicsContext.restoreGraphicsState()
    rep.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(str(png), True)


def make_icns(big: Path, medium: Path, icns: Path) -> None:
    # Só a partir de 64 px: um desenho próprio de 16 ou 32 px sai dentro de uma moldura cinzenta
    # (o macOS não lhe reconhece a forma); sem eles, o sistema reduz o de 64 e não há moldura.
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "Udjath.iconset"
        iconset.mkdir()
        for size in (32, 128, 256, 512):
            for scale in (1, 2):
                pixels = size * scale
                if pixels < 64:
                    continue
                name = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "")
                render(medium if pixels <= 128 else big, iconset / f"{name}.png", pixels)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(icns)], check=True)


def make_stone() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tool = Path(tmp) / "make-relevo"
        subprocess.run(["swiftc", "-O", str(ROOT / "scripts" / "make-relevo.swift"), "-o", str(tool)], check=True)
        big, medium, texture = (Path(tmp) / f"{name}.png" for name in ("grande", "medio", "textura"))
        subprocess.run([str(tool), str(big), "5", "liso"], check=True)
        subprocess.run([str(tool), str(medium), "9", "liso"], check=True)
        subprocess.run([str(tool), str(texture), "5"], check=True)
        render(big, ICONS / "AppIcon-Pedra.png", APP_ICON_PX)
        render(ICONS / "src" / "Pedra-pequeno.svg", ICONS / "menubar-Pedra.png", MENUBAR_PX, ICON_BODY)
        make_icns(big, medium, ICONS / "Udjath.icns")
        render(texture, BRAND / "UdjathLogo.png", BRAND_PX)
    print("AppIcon-Pedra.png, menubar-Pedra.png, Udjath.icns, docs/brand/UdjathLogo.png")


def main() -> None:
    make_stone()
    for svg in sorted((ICONS / "src").glob("AppIcon-*.svg")):
        render(svg, ICONS / f"{svg.stem}.png", APP_ICON_PX)
        menubar = svg.stem.replace("AppIcon-", "menubar-")
        render(svg, ICONS / f"{menubar}.png", MENUBAR_PX, ICON_BODY)
        print(f"{svg.stem}.png ({APP_ICON_PX} px), {menubar}.png ({MENUBAR_PX} px)")
    # os ícones à escolha, para o site e o README
    for png in sorted(ICONS.glob("AppIcon-*.png")):
        shutil.copyfile(png, BRAND / png.name)


if __name__ == "__main__":
    main()
