import folium
from map_data import get_map_data, save_cache, load_cache
import os

CACHE_PATH = os.path.join(os.path.dirname(__file__), 'cache', 'map_cache.json')

if __name__ == '__main__':
    # 优先读取缓存
    map_data = load_cache(CACHE_PATH)
    if map_data is None:
        map_data = get_map_data()
        save_cache(map_data, CACHE_PATH)

    # 创建地图
    m = folium.Map(location=[22.5820, 113.0820], zoom_start=9, tiles='cartodbpositron')

    # 添加兴趣点
    for poi in map_data['pois']:
        folium.Marker(
            location=[poi['lat'], poi['lon']],
            popup=poi['name'],
            icon=folium.Icon(color=poi.get('color', 'blue'), icon='info-sign')
        ).add_to(m)

    # 添加路线
    for route in map_data['routes']:
        folium.PolyLine(route['points'], color=route.get('color', 'blue'), weight=5, opacity=0.7, tooltip=route['name']).add_to(m)

    # 保存为 HTML
    html_dir = os.path.join(os.path.dirname(__file__), 'templates')
    os.makedirs(html_dir, exist_ok=True)
    html_path = os.path.join(html_dir, 'map.html')
    m.save(html_path)
    print(f'地图已生成：{html_path}')
