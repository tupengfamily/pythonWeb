// Minimal AMap (高德地图) JS API typings — only what the explore-around
// page actually uses. See https://lbs.amap.com/api/jsapi-v2/documentation
declare global {
  interface Window {
    AMap: any
  }
  const __VITE_AMAP_JS_KEY__: string
}

export {}
