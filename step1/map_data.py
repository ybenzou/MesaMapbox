import json
import os
import requests

MAPBOX_TOKEN = 'pk.eyJ1IjoieXVhbmJlbiIsImEiOiJjbWViMHpnN3YweTdiMmpweGZmY3hwbGFoIn0.0vk5_ytautxcn_uXeUQoDA'
CACHE_FILE = os.path.join(os.path.dirname(__file__), 'cache', 'route_cache.json')

# 兴趣点
POIS = [
    {"name": "Jiangmen Jiangsheng Technology Industrial Park", "lon": 113.0820, "lat": 22.5820, "color": "green"},
    {"name": "Hong Kong Wei Jun Engineering Transportation Co., Ltd.", "lon": 113.991175, "lat": 22.427691, "color": "orange"},
    {"name": "Lantian North Bus Terminal Rest Area", "lon": 114.2348, "lat": 22.3070, "color": "red"},
]

# 路线定义（起点、途经点、终点）
ROUTE_DEFS = [
    # POI_START - POI_WAYPOINT
    {"name": "Route 1: via HZMB", "color": "blue", "points": [
        [113.0820, 22.5820], # POI_START
        [113.577903, 22.207450], # 港珠澳·珠海口岸
        [113.991175, 22.427691], # POI_WAYPOINT
    ]},
    {"name": "Route 2: via Shenzhen Bay", "color": "purple", "points": [
        [113.0820, 22.5820], # POI_START
        [113.991175, 22.427691], # POI_WAYPOINT（假设直达）
    ]},
    # POI_WAYPOINT - POI_END
    {"name": "Alt 1: TL_TUNNEL → TSING_SHA", "color": "orange", "points": [
        [113.991175, 22.427691], # POI_WAYPOINT
        [114.009306, 22.441300], # TL_TUNNEL
        [114.127194, 22.320833], # TSING_SHA
        [114.2348, 22.3070], # POI_END
    ]},
    {"name": "Alt 2: TSUEN_WAN → CHING_CHEUNG → LUNG_CHEUNG → CWB_RD → SAU_MAU_PING → LIN_TAK → HING_TIN", "color": "green", "points": [
        [113.991175, 22.427691], # POI_WAYPOINT
        [114.108709, 22.370528], # TSUEN_WAN
        [114.144664, 22.340210], # CHING_CHEUNG
        [114.168358, 22.341357], # LUNG_CHEUNG
        [114.212365, 22.333716], # CWB_RD
        [114.215554, 22.332582], # SAU_MAU_PING
        [114.239381, 22.312892], # LIN_TAK
        [114.237548, 22.310385], # HING_TIN
        [114.2348, 22.3070], # POI_END
    ]},
    {"name": "Alt 3: TSUEN_WAN → W_KOW_CORR", "color": "red", "points": [
        [113.991175, 22.427691], # POI_WAYPOINT
        [114.108709, 22.370528], # TSUEN_WAN
        [114.147482, 22.335309], # W_KOW_CORR
        [114.2348, 22.3070], # POI_END
    ]},
]

def get_route_from_mapbox(points):
    # points: [[lon, lat], ...]
    coords = ';'.join([f"{p[0]},{p[1]}" for p in points])
    url = f"https://api.mapbox.com/directions/v5/mapbox/driving/{coords}?geometries=geojson&access_token={MAPBOX_TOKEN}"
    resp = requests.get(url)
    if resp.status_code == 200:
        data = resp.json()
        if data['routes']:
            return data['routes'][0]['geometry']['coordinates'] # [[lon, lat], ...]
    return None

def get_map_data():
    # 优先读取缓存
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, 'r', encoding='utf-8') as f:
            cache = json.load(f)
    else:
        cache = {}
    routes = []
    updated = False
    for route_def in ROUTE_DEFS:
        key = route_def['name']
        if key in cache:
            coords = cache[key]
        else:
            coords = get_route_from_mapbox(route_def['points'])
            if coords:
                cache[key] = coords
                updated = True
            else:
                coords = [[p[0], p[1]] for p in route_def['points']] # fallback
        # folium 需要 [lat, lon]
        latlons = [[lat, lon] for lon, lat in coords]
        routes.append({"name": key, "points": latlons, "color": route_def['color']})
    if updated:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    return {"pois": POIS, "routes": routes}

def save_cache(data, path):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_cache(path):
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None
