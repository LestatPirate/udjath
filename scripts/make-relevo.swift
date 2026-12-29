// Copyright © 2026 Alex Felizardo. Licença MIT: ver LICENSE.
// Uso: swiftc -O scripts/make-relevo.swift -o /tmp/make-relevo && /tmp/make-relevo <saída.png de 1024> <contorno> [liso]
// (chamado por tools/make_icons.py, que gera todos os tamanhos)
// Ícone como relevo gravado em pedra de uma parede egípcia: o Olho de Hórus (udjat),
// tinta desgastada nas ranhuras, moldura gravada e grão de arenito. Tudo calculado aqui, sem imagens externas.
import AppKit

let N = 1024
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "AppIcon-Relevo.png"
/// A largura do contorno escuro do desenho, em píxeis de 1024: maior para os tamanhos pequenos, onde se perdia.
let outline = CommandLine.arguments.count > 2 ? Int(CommandLine.arguments[2])! : 4
/// Sem textura nenhuma: pedra de uma só cor e tinta inteira (o ícone da app).
let plain = CommandLine.arguments.contains("liso")

// MARK: ruído
func hash(_ x: Int, _ y: Int, _ s: Int) -> Float {
    var h = UInt32(truncatingIfNeeded: x &* 374761393 &+ y &* 668265263 &+ s &* 2147483647)
    h = (h ^ (h >> 13)) &* 1274126177; h ^= h >> 16
    return Float(h & 0xFFFF) / 65535
}
func vnoise(_ x: Float, _ y: Float, _ s: Int) -> Float {
    let xi = Int(floor(x)), yi = Int(floor(y)); let fx = x - Float(xi), fy = y - Float(yi)
    let u = fx * fx * (3 - 2 * fx), v = fy * fy * (3 - 2 * fy)
    let a = hash(xi, yi, s), b = hash(xi + 1, yi, s), c = hash(xi, yi + 1, s), d = hash(xi + 1, yi + 1, s)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v
}
func fbm(_ x: Float, _ y: Float, cell: Float, octaves: Int, seed: Int) -> Float {
    var sum: Float = 0, amp: Float = 0.5, f = 1 / cell, norm: Float = 0
    for o in 0..<octaves { sum += amp * vnoise(x * f, y * f, seed + o); norm += amp; amp *= 0.5; f *= 2 }
    return sum / norm
}

// MARK: máscaras (coordenadas y para baixo, como no SVG)
func mask(_ draw: (CGContext) -> Void) -> [Float] {
    let cs = CGColorSpaceCreateDeviceGray()
    let ctx = CGContext(data: nil, width: N, height: N, bitsPerComponent: 8, bytesPerRow: N, space: cs, bitmapInfo: CGImageAlphaInfo.none.rawValue)!
    ctx.setAllowsAntialiasing(true); ctx.translateBy(x: 0, y: CGFloat(N)); ctx.scaleBy(x: 1, y: -1)
    ctx.setFillColor(gray: 0, alpha: 1); ctx.fill(CGRect(x: 0, y: 0, width: N, height: N))
    ctx.setFillColor(gray: 1, alpha: 1); ctx.setStrokeColor(gray: 1, alpha: 1)
    draw(ctx)
    let p = ctx.data!.bindMemory(to: UInt8.self, capacity: N * N)
    return (0..<N * N).map { Float(p[$0]) / 255 }
}
func poly(_ ctx: CGContext, _ pts: [CGPoint]) { ctx.addLines(between: pts); ctx.closePath() }

// O olho (desenho base de 256, o mesmo dos ícones planos) centrado na pedra, dentro da moldura.
func eye(_ c: CGContext, _ width: CGFloat, _ build: (CGMutablePath) -> Void) {
    c.saveGState()
    c.translateBy(x: 512, y: 512); c.scaleBy(x: 2.6, y: 2.6); c.translateBy(x: -131, y: -117)
    c.setLineWidth(width); c.setLineCap(.round); c.setLineJoin(.round)
    let p = CGMutablePath(); build(p); c.addPath(p); c.strokePath()
    c.restoreGState()
}
func P(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: x, y: y) }
// sobrancelha
let bow = mask { c in eye(c, 14) { p in p.move(to: P(28, 84)); p.addCurve(to: P(220, 80), control1: P(74, 40), control2: P(160, 38)) } }
// pálpebras, lágrima e espiral
let star = mask { c in eye(c, 11) { p in
    p.move(to: P(32, 112)); p.addCurve(to: P(204, 104), control1: P(78, 68), control2: P(156, 66))
    p.addCurve(to: P(32, 112), control1: P(156, 142), control2: P(80, 144)); p.closeSubpath()
    p.move(to: P(112, 142)); p.addLine(to: P(112, 184)); p.addCurve(to: P(132, 194), control1: P(112, 196), control2: P(124, 200))
    p.move(to: P(204, 104)); p.addCurve(to: P(212, 168), control1: P(232, 114), control2: P(240, 152))
    p.addCurve(to: P(192, 152), control1: P(196, 176), control2: P(182, 162))
} }
// pupila (o entalhe mais fundo)
let keyhole = mask { c in
    c.saveGState(); c.translateBy(x: 512, y: 512); c.scaleBy(x: 2.6, y: 2.6); c.translateBy(x: -131, y: -117)
    c.fillEllipse(in: CGRect(x: 118 - 19, y: 105 - 19, width: 38, height: 38)); c.restoreGState()
}
let frame = mask { c in
    c.setLineWidth(11)
    c.addPath(CGPath(roundedRect: CGRect(x: 168, y: 168, width: 688, height: 688), cornerWidth: 120, cornerHeight: 120, transform: nil)); c.strokePath()
}
let tile = mask { c in c.addPath(CGPath(roundedRect: CGRect(x: 100, y: 100, width: 824, height: 824), cornerWidth: 185, cornerHeight: 185, transform: nil)); c.fillPath() }

// MARK: desfoque (3 passagens de caixa ≈ gaussiano)
func blur(_ src: [Float], _ r: Int) -> [Float] {
    var a = src, b = [Float](repeating: 0, count: N * N)
    func pass(_ horizontal: Bool) {
        let w = Float(2 * r + 1)
        for line in 0..<N {
            var sum: Float = 0
            func at(_ i: Int) -> Float { let j = min(max(i, 0), N - 1); return horizontal ? a[line * N + j] : a[j * N + line] }
            for i in -r...r { sum += at(i) }
            for i in 0..<N {
                if horizontal { b[line * N + i] = sum / w } else { b[i * N + line] = sum / w }
                sum += at(i + r + 1) - at(i - r)
            }
        }
        swap(&a, &b)
    }
    for _ in 0..<3 { pass(true); pass(false) }
    return a
}

// MARK: altura, luz e cor
let carve = (0..<N * N).map { max(star[$0], bow[$0], keyhole[$0], frame[$0]) }
let carveSoft = blur(carve, 3), tileEdge = blur(tile, 7), tileVign = blur(tile, 70)
let keyDeep = blur(keyhole, 2)
// o contorno: a faixa logo por fora do que está escavado
let figure = (0..<N * N).map { max(star[$0], bow[$0], keyhole[$0]) }
let near = blur(figure, outline)
var height = [Float](repeating: 0, count: N * N)
for y in 0..<N { for x in 0..<N {
    let i = y * N + x, fx = Float(x), fy = Float(y)
    let grain = plain ? 0 : fbm(fx, fy, cell: 3, octaves: 2, seed: 7) * 0.9 + fbm(fx, fy, cell: 40, octaves: 3, seed: 11) * 2.2
    height[i] = 9 * tileEdge[i] - 6 * carveSoft[i] - 4 * keyDeep[i] + grain
} }

let light: (Float, Float, Float) = { let l = (Float(-0.62), Float(-0.62), Float(0.48)); let n = sqrt(l.0 * l.0 + l.1 * l.1 + l.2 * l.2); return (l.0 / n, l.1 / n, l.2 / n) }()
func mix(_ a: (Float, Float, Float), _ b: (Float, Float, Float), _ t: Float) -> (Float, Float, Float) { (a.0 + (b.0 - a.0) * t, a.1 + (b.1 - a.1) * t, a.2 + (b.2 - a.2) * t) }
func smooth(_ a: Float, _ b: Float, _ x: Float) -> Float { let t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) }

let sandDark: (Float, Float, Float) = (0.69, 0.55, 0.37), sandLight: (Float, Float, Float) = (0.90, 0.78, 0.57)
let gold: (Float, Float, Float) = (0.82, 0.60, 0.17), blue: (Float, Float, Float) = (0.18, 0.46, 0.60), rust: (Float, Float, Float) = (0.62, 0.30, 0.16)
let ink: (Float, Float, Float) = (0.20, 0.11, 0.05)
let line = (0..<N * N).map { smooth(0.10, 0.34, near[$0]) * (1 - figure[$0]) }
let flat = light.2
var rgba = [UInt8](repeating: 0, count: N * N * 4)
for y in 1..<(N - 1) { for x in 1..<(N - 1) {
    let i = y * N + x; let fx = Float(x), fy = Float(y)
    let dx = height[i + 1] - height[i - 1], dy = height[i + N] - height[i - N]
    let nx = -dx * 0.55, ny = -dy * 0.55, nz: Float = 1, nl = sqrt(nx * nx + ny * ny + nz * nz)
    let shade = (nx * light.0 + ny * light.1 + nz * light.2) / nl
    var bright = min(max(1 + (shade - flat) * 1.5, 0.62), 1.30)
    // arenito
    let tone = fbm(fx, fy, cell: 160, octaves: 4, seed: 3), fine = fbm(fx, fy, cell: 2, octaves: 1, seed: 5)
    var col = mix(sandDark, sandLight, plain ? 0.72 : min(max(tone * 1.25 - 0.1, 0), 1))
    let strata = plain ? 0 : 0.04 * sin(fy * 0.045 + tone * 6)
    col = (col.0 + strata, col.1 + strata, col.2 + strata)
    let pit = smooth(0.74, 0.82, fbm(fx, fy, cell: 9, octaves: 2, seed: 21)); if !plain { bright *= 1 - 0.20 * pit }
    if !plain { bright *= 1 + (fine - 0.5) * 0.14 }
    // pigmento desgastado nas ranhuras
    let wear = plain ? 1.1 : smooth(0.16, 0.46, fbm(fx, fy, cell: 30, octaves: 3, seed: 33))
    let pig = wear * 0.80
    col = mix(col, gold, star[i] * pig); col = mix(col, blue, bow[i] * pig); col = mix(col, rust, frame[i] * pig * 0.65); col = mix(col, blue, keyhole[i] * pig * 0.9)
    col = mix(col, ink, line[i] * 0.88)
    let occ = 1 - 0.12 * carveSoft[i] - 0.50 * keyDeep[i]
    bright *= occ
    // bordas e vinheta
    bright *= 0.80 + 0.20 * tileVign[i]
    let a = tile[i]
    func ch(_ v: Float) -> UInt8 { UInt8(min(max(v * bright, 0), 1) * 255 * a + 0.5) }
    rgba[i * 4] = ch(col.0); rgba[i * 4 + 1] = ch(col.1); rgba[i * 4 + 2] = ch(col.2); rgba[i * 4 + 3] = UInt8(a * 255 + 0.5)
} }
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: N, pixelsHigh: N, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                           colorSpaceName: .deviceRGB, bytesPerRow: N * 4, bitsPerPixel: 32)!
rgba.withUnsafeBufferPointer { rep.bitmapData!.update(from: $0.baseAddress!, count: N * N * 4) }
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: out))
print("OK \(out)")
