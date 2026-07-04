/**
 * HSL-based 9-shade derivator for ElementPlus primary colors.
 * Light-3..9 lighten; dark-2 darkens.
 */
export interface PrimaryShades {
  base: string
  light3: string
  light5: string
  light7: string
  light8: string
  light9: string
  dark2: string
}

function hexToHsl(hex: string): [number, number, number] {
  const m = hex.replace('#', '')
  const r = parseInt(m.substring(0, 2), 16) / 255
  const g = parseInt(m.substring(2, 4), 16) / 255
  const b = parseInt(m.substring(4, 6), 16) / 255
  const max = Math.max(r, g, b)
  const min = Math.min(r, g, b)
  let h = 0
  let s = 0
  const l = (max + min) / 2
  if (max !== min) {
    const d = max - min
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min)
    switch (max) {
      case r: h = ((g - b) / d + (g < b ? 6 : 0)); break
      case g: h = ((b - r) / d + 2); break
      case b: h = ((r - g) / d + 4); break
    }
    h *= 60
  }
  return [h, s * 100, l * 100]
}

function hslToHex(h: number, s: number, l: number): string {
  s /= 100
  l /= 100
  const k = (n: number) => (n + h / 30) % 12
  const a = s * Math.min(l, 1 - l)
  const f = (n: number) => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)))
  const toHex = (x: number) => Math.round(x * 255).toString(16).padStart(2, '0')
  return `#${toHex(f(0))}${toHex(f(8))}${toHex(f(4))}`
}

function clampL(l: number, min = 12, max = 96): number {
  return Math.max(min, Math.min(max, l))
}

export function derivePrimaryShades(hex: string): PrimaryShades {
  const [h, s, l] = hexToHsl(hex)
  return {
    base: hex,
    light3: hslToHex(h, s, clampL(l + 12)),
    light5: hslToHex(h, s, clampL(l + 22)),
    light7: hslToHex(h, s, clampL(l + 32)),
    light8: hslToHex(h, s, clampL(l + 38)),
    light9: hslToHex(h, s, clampL(l + 44)),
    dark2: hslToHex(h, s, clampL(l - 14, 8)),
  }
}

/** Apply primary color override inline. Idempotent. */
export function applyPrimaryOverride(hex: string | null): void {
  const id = 'user-primary'
  let el = document.getElementById(id) as HTMLStyleElement | null
  if (!hex) {
    if (el) el.remove()
    return
  }
  const s = derivePrimaryShades(hex)
  const css = `:root {
    --primary-color: ${s.base};
    --el-color-primary: ${s.base};
    --el-color-primary-light-3: ${s.light3};
    --el-color-primary-light-5: ${s.light5};
    --el-color-primary-light-7: ${s.light7};
    --el-color-primary-light-8: ${s.light8};
    --el-color-primary-light-9: ${s.light9};
    --el-color-primary-dark-2: ${s.dark2};
  }`
  if (!el) {
    el = document.createElement('style')
    el.id = id
    document.head.appendChild(el)
  }
  el.textContent = css
}

/** Apply a preset theme id by setting data-theme. */
export function applyThemeId(id: string): void {
  document.documentElement.setAttribute('data-theme', id)
}