import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { CloudSun, MapPin, Navigation, Store } from 'lucide-react'

interface Props {
  data: {
    source?: string
    amap_live?: boolean
    city: string
    customer_location: { address: string; lng: number; lat: number }
    nearest_store: { name: string; address: string; lng: number; lat: number }
    distance_km: number
    ride_minutes: number
    eta_minutes: number
    delivery_mode: string
    delivery_fee_cny: number
    fee_note: string
    weather: { weather: string; temp: string; tip: string }
  }
}

export function AmapDeliveryCard({ data }: Props) {
  const mapElRef = useRef<HTMLDivElement>(null)
  const mapInstRef = useRef<L.Map | null>(null)

  useEffect(() => {
    const el = mapElRef.current
    if (!el) return

    if (mapInstRef.current) {
      mapInstRef.current.remove()
      mapInstRef.current = null
    }

    const storeLatLng: [number, number] = [data.nearest_store.lat, data.nearest_store.lng]
    const custLatLng: [number, number] = [data.customer_location.lat, data.customer_location.lng]

    const map = L.map(el, {
      zoomControl: false,
      attributionControl: false,
      scrollWheelZoom: false,
    })

    // Authentic Amap Chinese street tiles (zero quota cost for rendering!)
    L.tileLayer(
      'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}',
      {
        subdomains: ['1', '2', '3', '4'],
        maxZoom: 18,
      }
    ).addTo(map)

    const storeIcon = L.divIcon({
      className: 'custom-amap-pin',
      html: `<div style="background:#2563eb;color:#fff;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap;box-shadow:0 4px 12px rgba(37,99,235,0.35);border:2px solid #fff;">门店</div>`,
      iconSize: [52, 28],
      iconAnchor: [26, 14],
    })

    const custIcon = L.divIcon({
      className: 'custom-amap-pin',
      html: `<div style="background:#059669;color:#fff;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap;box-shadow:0 4px 12px rgba(5,150,105,0.35);border:2px solid #fff;">收货地</div>`,
      iconSize: [64, 28],
      iconAnchor: [32, 14],
    })

    L.marker(storeLatLng, { icon: storeIcon })
      .addTo(map)
      .bindPopup(`<b>${data.nearest_store.name}</b><br/>${data.nearest_store.address}`)

    L.marker(custLatLng, { icon: custIcon })
      .addTo(map)
      .bindPopup(`<b>收货地址</b><br/>${data.customer_location.address}`)

    L.polyline([storeLatLng, custLatLng], {
      color: '#2563eb',
      weight: 4,
      opacity: 0.85,
      dashArray: '8, 8',
    }).addTo(map)

    const bounds = L.latLngBounds([storeLatLng, custLatLng])
    map.fitBounds(bounds, { padding: [46, 46], maxZoom: 14 })
    mapInstRef.current = map

    return () => {
      map.remove()
      mapInstRef.current = null
    }
  }, [data])

  return (
    <div className="overflow-hidden rounded-2xl border border-gray-200/90 bg-white shadow-2xs">
      {/* Real Interactive Amap Street Map */}
      <div className="relative h-56 w-full bg-gray-100">
        <div ref={mapElRef} className="h-full w-full" />
        <div className="pointer-events-none absolute left-3 top-3 z-[400] flex items-center gap-2 rounded-full bg-white/95 px-3.5 py-1.5 text-xs font-semibold text-gray-900 shadow-sm backdrop-blur">
          <Navigation className="h-3.5 w-3.5 text-blue-600" />
          <span>{data.delivery_mode}</span>
          <span className="text-gray-300">|</span>
          <span className="text-blue-600">
            {data.distance_km} km · 骑行约 {data.ride_minutes} 分钟
          </span>
        </div>
        {data.amap_live && (
          <div className="pointer-events-none absolute right-3 top-3 z-[400] rounded-full bg-emerald-600 px-2.5 py-1 text-[11px] font-medium text-white shadow-sm">
            高德 MCP 实时数据
          </div>
        )}
      </div>

      {/* Clean Store + Delivery + Weather Info */}
      <div className="space-y-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1">
            <div className="flex items-center gap-1.5 text-[15px] font-semibold text-gray-900">
              <Store className="h-4 w-4 text-blue-600" />
              <span>{data.nearest_store.name}</span>
            </div>
            <div className="flex items-center gap-1.5 text-[13px] text-gray-500">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-gray-400" />
              <span>配送至：{data.customer_location.address}</span>
            </div>
          </div>
          <div className="text-right">
            <div className="text-sm font-semibold text-emerald-700">
              {data.eta_minutes > 0 ? `预计 ${data.eta_minutes} 分钟送达` : '顺丰次日达'}
            </div>
            <div className="text-xs text-gray-400">{data.fee_note}</div>
          </div>
        </div>

        {/* Weather & Dressing Tip */}
        <div className="flex items-start gap-2.5 rounded-xl bg-blue-50/60 px-3.5 py-2.5 text-[13px] text-gray-700">
          <CloudSun className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
          <div>
            <span className="font-semibold text-gray-900">
              {data.city}实时天气：{data.weather.weather}（{data.weather.temp}）
            </span>
            <span className="ml-1.5 text-gray-600">{data.weather.tip}</span>
          </div>
        </div>
      </div>
    </div>
  )
}
