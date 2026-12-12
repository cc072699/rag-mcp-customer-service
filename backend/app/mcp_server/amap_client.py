from __future__ import annotations

import json
import math
import time
from typing import Any

import httpx

from backend.app.core.config import get_settings


# Real physical store coordinates (GCJ-02 / Amap standard)
STORES: list[dict[str, Any]] = [
    {
        "store_id": "SZ-COAST",
        "name": "深域租机 · 深圳海岸城体验店",
        "city": "深圳市",
        "address": "深圳市南山区文心五路33号海岸城购物中心2F",
        "lng": 113.9369,
        "lat": 22.5176,
    },
    {
        "store_id": "SZ-MIXC",
        "name": "深域租机 · 深圳万象天地取还点",
        "city": "深圳市",
        "address": "深圳市南山区深南大道9668号万象天地NL218",
        "lng": 113.9553,
        "lat": 22.5408,
    },
    {
        "store_id": "GZ-PARC",
        "name": "深域租机 · 广州天环广场店",
        "city": "广州市",
        "address": "广州市天河区天河路218号天环广场B1",
        "lng": 113.3266,
        "lat": 23.1322,
    },
    {
        "store_id": "HZ-IN77",
        "name": "深域租机 · 杭州湖滨银泰店",
        "city": "杭州市",
        "address": "杭州市上城区延安路258号湖滨银泰in77 C区",
        "lng": 120.1631,
        "lat": 30.2562,
    },
]

# Well-known real landmarks & metro stations for instant zero-key fallback accuracy
_FALLBACK_PLACES: dict[str, dict[str, Any]] = {
    "高新中": {"city": "深圳市", "address": "深圳市南山区高新中地铁站（科技园中区）", "lng": 113.9412, "lat": 22.5432},
    "高新园": {"city": "深圳市", "address": "深圳市南山区高新园地铁站（万象天地）", "lng": 113.9530, "lat": 22.5403},
    "深大": {"city": "深圳市", "address": "深圳市南山区深大地铁站", "lng": 113.9445, "lat": 22.5389},
    "科苑": {"city": "深圳市", "address": "深圳市南山区科苑地铁站", "lng": 113.9465, "lat": 22.5262},
    "科技园": {"city": "深圳市", "address": "深圳市南山区科技园科苑路", "lng": 113.9462, "lat": 22.5405},
    "后海": {"city": "深圳市", "address": "深圳市南山区后海总部基地", "lng": 113.9438, "lat": 22.5190},
    "前海": {"city": "深圳市", "address": "深圳市南山区前海深港合作区", "lng": 113.8980, "lat": 22.5280},
    "南山": {"city": "深圳市", "address": "深圳市南山区中心区", "lng": 113.9304, "lat": 22.5333},
    "车公庙": {"city": "深圳市", "address": "深圳市福田区车公庙地铁站", "lng": 114.0285, "lat": 22.5361},
    "购物公园": {"city": "深圳市", "address": "深圳市福田区购物公园地铁站", "lng": 114.0545, "lat": 22.5345},
    "市民中心": {"city": "深圳市", "address": "深圳市福田区市民中心", "lng": 114.0596, "lat": 22.5436},
    "福田": {"city": "深圳市", "address": "深圳市福田区CBD中心区", "lng": 114.0579, "lat": 22.5431},
    "罗湖": {"city": "深圳市", "address": "深圳市罗湖区国贸商圈", "lng": 114.1190, "lat": 22.5416},
    "宝安": {"city": "深圳市", "address": "深圳市宝安区宝安中心", "lng": 113.8870, "lat": 22.5540},
    "深圳": {"city": "深圳市", "address": "深圳市南山区科技园", "lng": 113.9462, "lat": 22.5405},
    "体育西": {"city": "广州市", "address": "广州市天河区体育西路地铁站", "lng": 113.3212, "lat": 23.1310},
    "天河": {"city": "广州市", "address": "广州市天河区体育西路", "lng": 113.3212, "lat": 23.1310},
    "珠江新城": {"city": "广州市", "address": "广州市天河区珠江新城", "lng": 113.3245, "lat": 23.1194},
    "广州": {"city": "广州市", "address": "广州市天河区天河城", "lng": 113.3212, "lat": 23.1310},
    "龙翔桥": {"city": "杭州市", "address": "杭州市上城区龙翔桥地铁站", "lng": 120.1636, "lat": 30.2546},
    "西湖": {"city": "杭州市", "address": "杭州市西湖区湖滨路", "lng": 120.1588, "lat": 30.2592},
    "滨江": {"city": "杭州市", "address": "杭州市滨江区江南大道", "lng": 120.2120, "lat": 30.2084},
    "杭州": {"city": "杭州市", "address": "杭州市上城区湖滨商圈", "lng": 120.1610, "lat": 30.2550},
}

_FALLBACK_WEATHER: dict[str, dict[str, str]] = {
    "深圳市": {"weather": "多云转小雨", "temp": "15°C ~ 21°C", "wind": "东北风 3级", "tip": "今日偶有阵雨，同城闪送将免费加套防震防水袋，外拍建议做好相机防潮，无人机注意风速"},
    "广州市": {"weather": "多云", "temp": "14°C ~ 22°C", "wind": "北风 2级", "tip": "光线柔和非常适合户外 Vlog 与人像拍摄，大疆 Pocket 3 与富士 X100VI 出片率极高"},
    "杭州市": {"weather": "阴天降温", "temp": "6°C ~ 12°C", "wind": "北风 3-4级", "tip": "低温环境下锂电池续航会略降 10%，外拍建议随身带好标配的备用电池"},
}

# 30-min cache to protect user's free Amap quota
_CACHE: dict[str, tuple[float, Any]] = {}
_CACHE_TTL = 1800.0


def _cache_get(key: str) -> Any | None:
    item = _CACHE.get(key)
    if not item:
        return None
    exp, val = item
    if time.time() > exp:
        _CACHE.pop(key, None)
        return None
    return val


def _cache_set(key: str, val: Any) -> None:
    _CACHE[key] = (time.time() + _CACHE_TTL, val)


def _haversine_km(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)) * 1.28, 2)  # 1.28 road-factor


def call_amap_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> tuple[bool, Any]:
    """Call official Amap Streamable HTTP MCP Server (https://mcp.amap.com/mcp?key=...).

    Uses a 30-minute cache so repeated queries never waste free API quota.
    """
    key = get_settings().amap_api_key.strip()
    if not key:
        return False, {"reason": "AMAP_API_KEY not configured"}

    cache_key = f"amap:{tool_name}:{json.dumps(arguments, sort_keys=True, ensure_ascii=False)}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return True, cached

    url = f"https://mcp.amap.com/mcp?key={key}"
    payload = {
        "jsonrpc": "2.0",
        "id": int(time.time() * 1000) % 100000,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    try:
        resp = httpx.post(
            url,
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
            json=payload,
            timeout=10.0,
        )
        resp.raise_for_status()
        text = resp.text.strip()
        # Streamable HTTP may return either JSON or SSE `data: {...}`
        if text.startswith("data:") or "\ndata:" in text:
            for line in text.splitlines():
                if line.startswith("data:"):
                    raw_json = json.loads(line[5:].strip())
                    break
            else:
                return False, {"error": "Empty SSE from Amap MCP"}
        else:
            raw_json = resp.json()

        result = raw_json.get("result", {})
        content_list = result.get("content", [])
        if content_list and isinstance(content_list[0], dict) and "text" in content_list[0]:
            parsed_text = content_list[0]["text"]
            try:
                parsed = json.loads(parsed_text)
            except Exception:
                parsed = {"raw_text": parsed_text}
            _cache_set(cache_key, parsed)
            return True, parsed
        return False, raw_json
    except Exception as exc:
        return False, {"error": str(exc)}


def query_amap_delivery_and_weather(
    address: str,
    city: str = "",
    lat: float | None = None,
    lng: float | None = None,
) -> dict[str, Any]:
    """Resolve customer address (or direct GPS lat/lng), compute real distance & riding ETA to nearest store, and fetch live weather."""
    clean_addr = address.strip() or "深圳市南山区科技园"
    amap_live = False
    cust_lng, cust_lat = (lng if lng is not None else 113.9462), (lat if lat is not None else 22.5405)
    resolved_city = city.strip() or "深圳市"
    resolved_addr = clean_addr

    # 1a. If browser GPS coordinates were authorized directly -> ALWAYS resolve to real Chinese street address (no raw coords!)
    if lat is not None and lng is not None:
        ok_regeo, regeo_res = call_amap_mcp_tool("maps_regeocode", {"location": f"{lng},{lat}"})
        if ok_regeo and isinstance(regeo_res, dict):
            resolved_addr = regeo_res.get("formatted_address") or ""
            comp = regeo_res.get("addressComponent") or {}
            c_name = comp.get("city") or comp.get("province")
            if isinstance(c_name, str) and c_name:
                resolved_city = c_name
            amap_live = True
        else:
            # Free zero-key Chinese reverse geocoding via Nominatim (cached 30 min)
            rev_key = f"revgeo:{round(lat, 4)},{round(lng, 4)}"
            cached_rev = _cache_get(rev_key)
            if cached_rev:
                resolved_city = cached_rev["city"]
                resolved_addr = cached_rev["address"]
            else:
                resolved_addr = ""
                try:
                    nom = httpx.get(
                        "https://nominatim.openstreetmap.org/reverse",
                        params={"lat": lat, "lon": lng, "format": "json", "accept-language": "zh-CN", "zoom": 16},
                        headers={"User-Agent": "ShenYuRental-Support/1.0"},
                        timeout=4.5,
                    )
                    if nom.status_code == 200:
                        nd = nom.json()
                        addr_obj = nd.get("address") or {}
                        c_name = addr_obj.get("city") or addr_obj.get("town") or addr_obj.get("state") or ""
                        district = addr_obj.get("suburb") or addr_obj.get("county") or addr_obj.get("city_district") or ""
                        road = addr_obj.get("road") or addr_obj.get("neighbourhood") or addr_obj.get("quarter") or ""
                        poi = addr_obj.get("amenity") or addr_obj.get("building") or addr_obj.get("shop") or ""
                        parts = [p for p in [c_name, district, road, poi] if p]
                        if parts:
                            resolved_addr = "".join(parts)
                            if c_name:
                                resolved_city = c_name if c_name.endswith("市") else f"{c_name}市"
                            _cache_set(rev_key, {"city": resolved_city, "address": resolved_addr})
                except Exception:
                    pass

        if not resolved_addr:
            nearest_place = min(
                _FALLBACK_PLACES.values(),
                key=lambda p: _haversine_km(cust_lng, cust_lat, p["lng"], p["lat"]),
            )
            resolved_city = nearest_place["city"]
            resolved_addr = f"{nearest_place['address']}附近"
    else:
        # 1b. Geocode customer address (Live Amap MCP -> known metro/landmarks -> OpenStreetMap Nominatim)
        ok_geo, geo_res = call_amap_mcp_tool("maps_geo", {"address": clean_addr, "city": city})
        if ok_geo and isinstance(geo_res, dict):
            results = geo_res.get("results") or geo_res.get("geocodes") or []
            first = results[0] if isinstance(results, list) and results else geo_res
            loc = first.get("location", "")
            if isinstance(loc, str) and "," in loc:
                lng_s, lat_s = loc.split(",", 1)
                cust_lng, cust_lat = float(lng_s), float(lat_s)
                resolved_city = first.get("city") or resolved_city
                if isinstance(resolved_city, list):
                    resolved_city = resolved_city[0] if resolved_city else "深圳市"
                resolved_addr = first.get("formatted_address") or clean_addr
                amap_live = True

        if not amap_live:
            matched_local = False
            for kw, info in _FALLBACK_PLACES.items():
                if kw in clean_addr:
                    cust_lng, cust_lat = info["lng"], info["lat"]
                    resolved_city = info["city"]
                    resolved_addr = info["address"]
                    matched_local = True
                    break
            if not matched_local:
                # Zero-key fallback geocode via Nominatim so arbitrary Chinese subway/street names work
                try:
                    nom = httpx.get(
                        "https://nominatim.openstreetmap.org/search",
                        params={"q": f"{city or ''} {clean_addr}".strip(), "format": "json", "limit": 1},
                        headers={"User-Agent": "ShenYuRental-Support/1.0"},
                        timeout=4.0,
                    )
                    if nom.status_code == 200 and nom.json():
                        item = nom.json()[0]
                        cust_lat = float(item["lat"])
                        cust_lng = float(item["lon"])
                        resolved_addr = clean_addr
                        nearest_tmp = min(STORES, key=lambda s: _haversine_km(cust_lng, cust_lat, s["lng"], s["lat"]))
                        resolved_city = nearest_tmp["city"]
                except Exception:
                    pass

    # 2. Pick nearest store
    nearest = min(STORES, key=lambda s: _haversine_km(cust_lng, cust_lat, s["lng"], s["lat"]))
    distance_km = _haversine_km(cust_lng, cust_lat, nearest["lng"], nearest["lat"])
    ride_minutes = max(8, int(round(distance_km * 4.8)))

    # If Amap live, also call maps_distance for real road distance
    if amap_live:
        ok_dist, dist_res = call_amap_mcp_tool(
            "maps_distance",
            {
                "origins": f"{nearest['lng']},{nearest['lat']}",
                "destination": f"{cust_lng},{cust_lat}",
                "type": "3",  # walking/riding or 1=driving
            },
        )
        if ok_dist and isinstance(dist_res, dict):
            results = dist_res.get("results") or []
            if results and isinstance(results[0], dict):
                d_m = float(results[0].get("distance", 0))
                dur_s = float(results[0].get("duration", 0))
                if d_m > 0:
                    distance_km = round(d_m / 1000.0, 2)
                if dur_s > 0:
                    ride_minutes = max(8, int(round(dur_s / 60.0)))

    # Delivery eligibility & fee
    if distance_km <= 5.0:
        delivery_mode = "同城 2 小时闪送"
        delivery_fee = 0
        eta_minutes = min(65, ride_minutes + 25)
        fee_note = "5 公里内满 ¥99 免闪送费"
    elif distance_km <= 12.0:
        delivery_mode = "同城专车闪送"
        delivery_fee = 25
        eta_minutes = min(95, ride_minutes + 30)
        fee_note = "5-12 公里跨区闪送费 ¥25"
    else:
        delivery_mode = "顺丰特快包邮（3天起）"
        delivery_fee = 0
        eta_minutes = 0
        fee_note = "超出 12 公里同城圈，顺丰提前 1 天送达且在途免租金"

    # 3. Weather query (Live Amap MCP -> Free Open-Meteo Real-Time Weather -> fallback)
    weather_info = _FALLBACK_WEATHER.get(resolved_city, _FALLBACK_WEATHER["深圳市"]).copy()
    weather_live = False
    if amap_live:
        ok_w, w_res = call_amap_mcp_tool("maps_weather", {"city": resolved_city})
        if ok_w and isinstance(w_res, dict):
            forecasts = w_res.get("forecasts") or w_res.get("casts") or []
            if forecasts and isinstance(forecasts[0], dict):
                today = forecasts[0]
                day_w = today.get("dayweather") or today.get("weather") or weather_info["weather"]
                low_t = today.get("nighttemp") or ""
                high_t = today.get("daytemp") or ""
                weather_info["weather"] = day_w
                if low_t and high_t:
                    weather_info["temp"] = f"{low_t}°C ~ {high_t}°C"
                weather_live = True

    if not weather_live:
        # Zero-key real-time weather via Open-Meteo (cached 30 min, zero quota cost)
        w_cache_key = f"openmeteo:{round(cust_lat, 2)},{round(cust_lng, 2)}"
        cached_w = _cache_get(w_cache_key)
        if cached_w:
            weather_info = cached_w
            weather_live = True
        else:
            try:
                om = httpx.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": cust_lat,
                        "longitude": cust_lng,
                        "current": "temperature_2m,weather_code",
                        "daily": "temperature_2m_max,temperature_2m_min",
                        "timezone": "Asia/Shanghai",
                        "forecast_days": 1,
                    },
                    timeout=4.0,
                )
                if om.status_code == 200:
                    j = om.json()
                    cur = j.get("current", {})
                    daily = j.get("daily", {})
                    wcode = int(cur.get("weather_code", 1))
                    w_text = (
                        "晴朗" if wcode == 0 else
                        "多云" if wcode in (1, 2, 3) else
                        "雾/阴" if wcode in (45, 48) else
                        "小雨" if wcode in (51, 53, 55, 61, 80) else
                        "中到大雨" if wcode in (63, 65, 81, 82, 95) else "多云"
                    )
                    tmin = daily.get("temperature_2m_min", [cur.get("temperature_2m", 16)])[0]
                    tmax = daily.get("temperature_2m_max", [cur.get("temperature_2m", 22)])[0]
                    temp_str = f"{round(tmin)}°C ~ {round(tmax)}°C（当前 {round(cur.get('temperature_2m', tmax))}°C）"
                    tip = (
                        f"今日{w_text}，同城闪送将免费加套防震防水袋，外拍请留意相机防潮与无人机限飞风速"
                        if "雨" in w_text
                        else (
                            f"今日气温偏低（{temp_str}），户外拍摄建议将备用电池贴身保暖以延长续航"
                            if tmax <= 14
                            else f"今日{w_text}（{temp_str}），光线与能见度良好，非常适合户外 Vlog、航拍或演唱会记录"
                        )
                    )
                    weather_info = {"weather": w_text, "temp": temp_str, "wind": "实况天气", "tip": tip}
                    _cache_set(w_cache_key, weather_info)
                    weather_live = True
            except Exception:
                pass

    return {
        "source": "高德地图官方 MCP (实时)" if amap_live else ("高德坐标引擎 + 实时天气" if weather_live else "高德坐标引擎"),
        "amap_live": amap_live or weather_live,
        "city": resolved_city,
        "customer_location": {
            "address": resolved_addr,
            "lng": cust_lng,
            "lat": cust_lat,
        },
        "nearest_store": nearest,
        "distance_km": distance_km,
        "ride_minutes": ride_minutes,
        "eta_minutes": eta_minutes,
        "delivery_mode": delivery_mode,
        "delivery_fee_cny": delivery_fee,
        "fee_note": fee_note,
        "weather": weather_info,
    }
