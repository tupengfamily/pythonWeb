/**
 * Thin wrapper around the AMap (高德地图) JS SDK loaded in index.html.
 * We only depend on `AMap.Map` / `AMap.Marker` / `AMap.LngLat` for the
 * explore-around view; everything else is loaded on-demand inside the
 * component that needs it.
 */

export interface LngLat {
  lng: number
  lat: number
}

export interface MapHandle {
  map: any
  markers: any[]
  setCenter: (lngLat: LngLat, zoom?: number) => void
  addMarker: (lngLat: LngLat, opts?: { title?: string; onClick?: () => void }) => any
  clearMarkers: () => void
  addPolyline: (path: LngLat[], opts?: { strokeColor?: string; strokeWeight?: number }) => any
  clearPolylines: () => void
  destroy: () => void
}

export function ensureAMap(timeoutMs = 8000): Promise<typeof window.AMap> {
  return new Promise((resolve, reject) => {
    if (typeof window.AMap !== 'undefined') {
      resolve(window.AMap)
      return
    }
    const start = Date.now()
    const tick = setInterval(() => {
      if (typeof window.AMap !== 'undefined') {
        clearInterval(tick)
        resolve(window.AMap)
      } else if (Date.now() - start > timeoutMs) {
        clearInterval(tick)
        reject(new Error('AMap SDK 加载超时,请检查网络与 API Key'))
      }
    }, 100)
  })
}

export function initMap(
  container: HTMLElement,
  center: LngLat,
  zoom = 14,
  theme: 'light' | 'dark' = 'light',
): MapHandle {
  const AMap = window.AMap
  const map = new AMap.Map(container, {
    zoom,
    center: [center.lng, center.lat],
    viewMode: '2D',
  })

  // Subtle visual: dark theme uses a darker tile background.
  if (theme === 'dark') {
    try { map.setMapStyle('amap://styles/darkblue') } catch { /* ignore */ }
  }

  const markers: any[] = []
  const polylines: any[] = []
  return {
    map,
    markers,
    setCenter: (c, z) => {
      map.setZoomAndCenter(z ?? map.getZoom(), [c.lng, c.lat])
    },
    addMarker: (c, opts = {}) => {
      const m = new AMap.Marker({
        position: [c.lng, c.lat],
        title: opts.title,
        offset: new AMap.Pixel(-10, -28),
      })
      m.setMap(map)
      if (opts.onClick) m.on('click', opts.onClick)
      markers.push(m)
      return m
    },
    clearMarkers: () => {
      for (const m of markers) m.setMap(null)
      markers.length = 0
    },
    addPolyline: (path, opts = {}) => {
      const line = new AMap.Polyline({
        path: path.map((p) => [p.lng, p.lat]),
        strokeColor: opts.strokeColor ?? '#409EFF',
        strokeWeight: opts.strokeWeight ?? 5,
        strokeOpacity: 0.9,
        lineJoin: 'round',
      })
      line.setMap(map)
      polylines.push(line)
      return line
    },
    clearPolylines: () => {
      for (const p of polylines) p.setMap(null)
      polylines.length = 0
    },
    destroy: () => {
      try { map.destroy() } catch { /* ignore */ }
    },
  }
}

/** Browser geolocation with sensible fallback + error normalization. */
export function browserLocate(timeoutMs = 8000): Promise<LngLat> {
  return new Promise((resolve, reject) => {
    if (!('geolocation' in navigator)) {
      reject(new Error('当前浏览器不支持定位'))
      return
    }
    navigator.geolocation.getCurrentPosition(
      (pos) =>
        resolve({ lng: pos.coords.longitude, lat: pos.coords.latitude }),
      (err) => reject(new Error(`定位失败: ${err.message || err.code}`)),
      { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 60_000 },
    )
  })
}
