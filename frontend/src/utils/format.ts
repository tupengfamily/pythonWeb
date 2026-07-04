/**
 * Format a value according to a column formatter spec.
 */
export function formatValue(value: any, formatter?: string | null): string {
  if (value === null || value === undefined) return ''
  switch (formatter) {
    case 'number-format':
      return Number(value).toLocaleString('zh-CN')
    case 'date-format':
      try {
        const d = new Date(value)
        return d.toLocaleString('zh-CN', {
          year: 'numeric', month: '2-digit', day: '2-digit',
          hour: '2-digit', minute: '2-digit',
        })
      } catch {
        return String(value)
      }
    case 'truncate':
      return String(value).length > 60 ? String(value).slice(0, 60) + '…' : String(value)
    case 'distance-format':
      // Accepts km (number). Below 1km → meters.
      {
        const n = Number(value)
        if (!Number.isFinite(n)) return ''
        if (n < 1) return `${Math.round(n * 1000)} m`
        if (n < 10) return `${n.toFixed(2)} km`
        return `${Math.round(n)} km`
      }
    case 'coord-format':
      // Accepts {lat, lng} object or "lat,lng" string.
      {
        let lat: number | undefined, lng: number | undefined
        if (typeof value === 'string' && value.includes(',')) {
          const [a, b] = value.split(',').map((s) => Number(s.trim()))
          lat = a; lng = b
        } else if (typeof value === 'object' && value !== null) {
          lat = Number(value.lat)
          lng = Number(value.lng)
        }
        if (lat === undefined || lng === undefined || !Number.isFinite(lat) || !Number.isFinite(lng)) {
          return ''
        }
        return `${lat.toFixed(4)}, ${lng.toFixed(4)}`
      }
    default:
    case 'plain':
      return String(value)
  }
}

/**
 * Build a universal-Amap "open in Amap" marker URL for a coordinate.
 * Mirrors backend build_amap_marker_url().
 */
export function amapMarkerUrl(lat: number, lng: number, name = ''): string {
  const params = new URLSearchParams({
    position: `${lng},${lat}`,
    src: 'personal-hub',
    coordinate: 'gaode',
    callnative: '1',
  })
  if (name) params.set('name', name)
  return `https://uri.amap.com/marker?${params.toString()}`
}

/**
 * Build a universal-Amap "navigate from → to" URL. The page opens in
 * the AMap app (mobile) or AMap web (desktop), preserving the
 * user's chosen travel mode.
 */
export function amapRouteUrl(
  fromLng: number,
  fromLat: number,
  toLng: number,
  toLat: number,
  mode: 'walking' | 'driving' | 'transit' | 'riding' = 'walking',
  toName = '目的地',
): string {
  const params = new URLSearchParams({
    from: `${fromLng},${fromLat}`,
    to: `${toLng},${toLat}`,
    mode,
    src: 'personal-hub',
    coordinate: 'gaode',
    callnative: '1',
  })
  if (toName) params.set('toName', toName)
  return `https://uri.amap.com/navigation?${params.toString()}`
}