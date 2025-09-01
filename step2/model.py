import os
import json
import math
import random
from dataclasses import dataclass, asdict
from typing import List, Dict
from config import (
    START_CAPACITY,
    WAYPOINT_CAPACITY,
    END_CAPACITY,
    SPAWN_MIN_INTERVAL_S,
    SPAWN_MAX_INTERVAL_S,
    TRUCK_SPEED_MIN_KMH,
    TRUCK_SPEED_MAX_KMH,
    DEPART_READY_MIN_S,
    DEPART_READY_MAX_S,
    WAYPOINT_WAIT_MIN_S,
    WAYPOINT_WAIT_MAX_S,
    END_UNLOAD_MIN_S,
    END_UNLOAD_MAX_S,
)


# ---- 基础路网（与 step1 路线顺序保持一致）----
ROUTES: List[str] = [
    'Route 1: via HZMB',
    'Route 2: via Shenzhen Bay',
    'Alt 1: TL_TUNNEL → TSING_SHA',
    'Alt 2: TSUEN_WAN → CHING_CHEUNG → LUNG_CHEUNG → CWB_RD → SAU_MAU_PING → LIN_TAK → HING_TIN',
    'Alt 3: TSUEN_WAN → W_KOW_CORR',
]


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return 2 * R * math.asin(math.sqrt(a))


def _load_route_lengths() -> List[float]:
    # 从 step1 缓存读取每条路线长度（米）
    cache_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'step1', 'cache', 'route_cache.json'))
    lengths_by_name: Dict[str, float] = {}
    if os.path.exists(cache_path):
        with open(cache_path, 'r', encoding='utf-8') as f:
            cache = json.load(f)
        for name, coords in cache.items():
            # coords 是 [[lon, lat], ...]
            total = 0.0
            for i in range(1, len(coords)):
                lon1, lat1 = coords[i-1]
                lon2, lat2 = coords[i]
                total += _haversine(lat1, lon1, lat2, lon2)
            lengths_by_name[name] = total
    # 对齐 ROUTES 顺序
    return [lengths_by_name.get(name, 20000.0) for name in ROUTES]


ROUTE_LENGTHS_M: List[float] = _load_route_lengths()


@dataclass
class Truck:
    id: int
    route_id1: int  # 0..1 工厂->韦俊
    route_id2: int  # 2..4 韦俊->蓝田
    route_idx1: int
    route_idx2: int
    leg1_dist_m: float
    leg2_dist_m: float
    status: str  # waiting/moving/parking/unloading/done/blocked
    stage: str   # start/waypoint/end
    speed: float
    depart_at: int
    unload_left: int
    arrival_waypoint_at: int = -1
    departure_waypoint_at: int = -1
    arrival_end_at: int = -1
    unload_start_at: int = -1
    unload_end_at: int = -1
    done_at: int = -1
    depart_ready_time: float = 0.0
    waypoint_depart_time: float = 0.0
    waypoint_park_start_at: int = -1
    waypoint_blocked_s: float = 0.0
    end_blocked_s: float = 0.0


class Simulator:
    def __init__(self, total_trucks: int = 100):
        self.total_trucks = total_trucks
        self.time: float = 0.0
        self.trucks: List[Truck] = []
        self.next_id = 1
        # 车位限制
        self.capacity = {
            'start': START_CAPACITY,
            'waypoint': WAYPOINT_CAPACITY,
            'end': END_CAPACITY,
        }
        self.parked: Dict[str, List[int]] = {k: [] for k in self.capacity}
        self.blocked: Dict[str, List[int]] = {k: [] for k in self.capacity}
        # 终点等待队列（保证先到先服务）
        self.end_queue: List[int] = []
        # 中点等待队列（停车位有限）
        self.waypoint_queue: List[int] = []
        # 生成车辆的到达间隔（秒）
        self._spawn_timer: float = 0.0
        self._spawn_interval: float = (SPAWN_MIN_INTERVAL_S + SPAWN_MAX_INTERVAL_S) / 2.0
        self._results_saved: bool = False
        self._first_spawn_immediate: bool = True

    def _spawn_if_needed(self, dt: float):
        if self.next_id > self.total_trucks:
            return
        self._spawn_timer += dt
        while self._spawn_timer >= self._spawn_interval and self.next_id <= self.total_trucks:
            # 第一段 0..1，第二段 2..4
            route_id1 = random.randint(0, 1)
            route_id2 = random.randint(2, 4)
            speed = random.uniform(TRUCK_SPEED_MIN_KMH, TRUCK_SPEED_MAX_KMH)  # km/h
            t = Truck(
                id=self.next_id,
                route_id1=route_id1,
                route_id2=route_id2,
                route_idx1=0,
                route_idx2=0,
                leg1_dist_m=0.0,
                leg2_dist_m=0.0,
                status='waiting',
                stage='start',
                speed=speed,
                depart_at=int(self.time),
                unload_left=0,
                depart_ready_time=self.time + random.uniform(DEPART_READY_MIN_S, DEPART_READY_MAX_S),
            )
            self.trucks.append(t)
            self.next_id += 1
            self._spawn_timer -= self._spawn_interval
            self._spawn_interval = random.uniform(SPAWN_MIN_INTERVAL_S, SPAWN_MAX_INTERVAL_S)

    def _spawn_one_immediate(self):
        if self.next_id > self.total_trucks:
            return
        route_id1 = random.randint(0, 1)
        route_id2 = random.randint(2, 4)
        speed = random.uniform(TRUCK_SPEED_MIN_KMH, TRUCK_SPEED_MAX_KMH)
        t = Truck(
            id=self.next_id,
            route_id1=route_id1,
            route_id2=route_id2,
            route_idx1=0,
            route_idx2=0,
            leg1_dist_m=0.0,
            leg2_dist_m=0.0,
            status='waiting',
            stage='start',
            speed= speed,
            depart_at=int(self.time),
            unload_left=0,
            depart_ready_time=self.time,  # 立即可发车
        )
        self.trucks.append(t)
        self.next_id += 1

    def _advance_truck(self, t: Truck, dt: float):
        if t.status == 'done':
            return

        if t.stage == 'start':
            # 等待到达发车时间
            if self.time >= t.depart_ready_time:
                t.status = 'moving'
                t.stage = 'to_waypoint'
            return

        if t.stage == 'to_waypoint':
            # 按速度推进（米/秒）
            t.leg1_dist_m += (t.speed * 1000.0 / 3600.0) * dt
            total = ROUTE_LENGTHS_M[t.route_id1]
            if t.leg1_dist_m >= total:
                t.leg1_dist_m = total
                t.stage = 'waypoint'
                if t.arrival_waypoint_at < 0:
                    t.arrival_waypoint_at = int(self.time)
                # 进入中点队列，等待空位
                if t.id not in self.waypoint_queue:
                    self.waypoint_queue.append(t.id)
                t.status = 'blocked'
            return

        if t.stage == 'waypoint':
            # 未获车位：blocked；已获车位：parking，计时到期后出发
            if t.id in self.parked['waypoint']:
                t.status = 'parking'
                if self.time >= t.waypoint_depart_time:
                    self.parked['waypoint'].remove(t.id)
                    t.status = 'moving'
                    t.stage = 'to_end'
                    if t.departure_waypoint_at < 0:
                        t.departure_waypoint_at = int(self.time)
            else:
                t.status = 'blocked'
            return

        if t.stage == 'to_end':
            t.leg2_dist_m += (t.speed * 1000.0 / 3600.0) * dt
            total = ROUTE_LENGTHS_M[t.route_id2]
            if t.leg2_dist_m >= total:
                # 到达 end
                t.leg2_dist_m = total
                # 终点容量 1，维护队列
                if t.id not in self.end_queue:
                    self.end_queue.append(t.id)
                # 若有空位且自己在队首，则进入卸货
                if len(self.parked['end']) < self.capacity['end'] and self.end_queue and self.end_queue[0] == t.id:
                    self.parked['end'].append(t.id)
                    self.end_queue.pop(0)
                    t.status = 'unloading'
                    t.stage = 'end'
                    t.unload_left = random.uniform(END_UNLOAD_MIN_S, END_UNLOAD_MAX_S)
                    if t.arrival_end_at < 0:
                        t.arrival_end_at = int(self.time)
                    if t.unload_start_at < 0:
                        t.unload_start_at = int(self.time)
                else:
                    t.status = 'blocked'
            return

        if t.stage == 'end':
            if t.unload_left > 0:
                # 卸货按秒倒计时
                t.unload_left = max(0, t.unload_left - dt)
            else:
                if t.id in self.parked['end']:
                    self.parked['end'].remove(t.id)
                t.status = 'done'
                t.stage = 'done'
                if t.unload_end_at < 0:
                    t.unload_end_at = int(self.time)
                if t.done_at < 0:
                    t.done_at = int(self.time)
            return

        if t.status == 'blocked' and t.stage == 'to_end':
            # 轮询是否有空位，且必须自己在队首
            if len(self.parked['end']) < self.capacity['end'] and self.end_queue and self.end_queue[0] == t.id:
                self.parked['end'].append(t.id)
                self.end_queue.pop(0)
                t.status = 'unloading'
                t.stage = 'end'
                t.unload_left = random.uniform(END_UNLOAD_MIN_S, END_UNLOAD_MAX_S)
                if t.arrival_end_at < 0:
                    t.arrival_end_at = int(self.time)
                if t.unload_start_at < 0:
                    t.unload_start_at = int(self.time)

    def step(self, dt: float = 1.0):
        if dt <= 0:
            return
        self.time += dt
        if self._first_spawn_immediate:
            self._spawn_one_immediate()
            self._first_spawn_immediate = False
        self._spawn_if_needed(dt)
        for t in self.trucks:
            self._advance_truck(t, dt)
            # 统计堵塞时间（秒）
            if t.status == 'blocked' and t.stage == 'waypoint':
                t.waypoint_blocked_s += dt
            if t.status == 'blocked' and (t.stage == 'to_end' or t.stage == 'end'):
                t.end_blocked_s += dt
        # 中点队列分配空位
        while len(self.parked['waypoint']) < self.capacity['waypoint'] and self.waypoint_queue:
            next_id = self.waypoint_queue.pop(0)
            for tt in self.trucks:
                if tt.id == next_id and tt.stage == 'waypoint' and tt.status == 'blocked':
                    self.parked['waypoint'].append(tt.id)
                    tt.status = 'parking'
                    tt.waypoint_depart_time = self.time + random.uniform(WAYPOINT_WAIT_MIN_S, WAYPOINT_WAIT_MAX_S)
                    if tt.waypoint_park_start_at < 0:
                        tt.waypoint_park_start_at = int(self.time)
                    break
        # 终点队列分配空位
        while len(self.parked['end']) < self.capacity['end'] and self.end_queue:
            next_id = self.end_queue[0]
            for tt in self.trucks:
                if tt.id == next_id and tt.stage in ('to_end','end'):
                    self.parked['end'].append(tt.id)
                    self.end_queue.pop(0)
                    tt.status = 'unloading'
                    tt.stage = 'end'
                    tt.unload_left = tt.unload_left or random.uniform(END_UNLOAD_MIN_S, END_UNLOAD_MAX_S)
                    if tt.arrival_end_at < 0:
                        tt.arrival_end_at = int(self.time)
                    if tt.unload_start_at < 0:
                        tt.unload_start_at = int(self.time)
                    break
        # 若全部完成且未保存，导出 CSV
        if (not self._results_saved) and self.next_id > self.total_trucks and all((tr.status == 'done') for tr in self.trucks if self.trucks):
            self._export_csv()
            self._results_saved = True

    def get_state(self):
        return {
            'time': self.time,
            'trucks': [
                {
                    'id': t.id,
                    'route_id1': t.route_id1,
                    'route_id2': t.route_id2,
                    'route_idx1': t.route_idx1,
                    'route_idx2': t.route_idx2,
                    'leg1_dist': round(t.leg1_dist_m, 3),
                    'leg2_dist': round(t.leg2_dist_m, 3),
                    'status': t.status,
                    'stage': t.stage,
                    'depart_at': t.depart_at,
                    'unload_left': t.unload_left,
                    'speed': round(t.speed, 1),
                    'arrival_waypoint_at': t.arrival_waypoint_at,
                    'departure_waypoint_at': t.departure_waypoint_at,
                    'arrival_end_at': t.arrival_end_at,
                    'unload_start_at': t.unload_start_at,
                    'unload_end_at': t.unload_end_at,
                    'done_at': t.done_at,
                }
                for t in self.trucks
            ]
        }

    def _export_csv(self):
        import csv
        out_dir = os.path.join(os.path.dirname(__file__), 'static')
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, 'results.csv')
        with open(out_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['id','depart_time','route1_id','arrive_waypoint','waypoint_wait_s','waypoint_blocked_s','leg1_avg_kmh','route2_id','arrive_end','unload_s','end_blocked_s','done_time','leg2_avg_kmh'])
            for t in self.trucks:
                r1_id = t.route_id1 + 1
                r2_id = t.route_id2 + 1
                leg1_m = ROUTE_LENGTHS_M[t.route_id1]
                leg2_m = ROUTE_LENGTHS_M[t.route_id2]
                # 平均速度：距离/用时（km/h）
                if t.arrival_waypoint_at >= 0 and t.depart_at >= 0 and (t.arrival_waypoint_at - t.depart_at) > 0:
                    v1 = (leg1_m / (t.arrival_waypoint_at - t.depart_at)) * 3.6
                else:
                    v1 = 0.0
                if t.arrival_end_at >= 0 and t.departure_waypoint_at >= 0 and (t.arrival_end_at - t.departure_waypoint_at) > 0:
                    v2 = (leg2_m / (t.arrival_end_at - t.departure_waypoint_at)) * 3.6
                else:
                    v2 = 0.0
                waypoint_wait = (t.departure_waypoint_at - t.waypoint_park_start_at) if (t.departure_waypoint_at >= 0 and t.waypoint_park_start_at >= 0) else 0
                unload_s = (t.unload_end_at - t.unload_start_at) if (t.unload_end_at >= 0 and t.unload_start_at >= 0) else 0
                w.writerow([
                    t.id,
                    t.depart_at,
                    r1_id,
                    t.arrival_waypoint_at,
                    waypoint_wait,
                    round(t.waypoint_blocked_s, 2),
                    round(v1, 2),
                    r2_id,
                    t.arrival_end_at,
                    round(unload_s, 2),
                    round(t.end_blocked_s, 2),
                    t.done_at,
                    round(v2, 2),
                ])

    def get_report(self):
        rows = []
        for t in self.trucks:
            leg1_m = ROUTE_LENGTHS_M[t.route_id1]
            leg2_m = ROUTE_LENGTHS_M[t.route_id2]
            if t.arrival_waypoint_at >= 0 and t.depart_at >= 0 and (t.arrival_waypoint_at - t.depart_at) > 0:
                v1 = (leg1_m / (t.arrival_waypoint_at - t.depart_at)) * 3.6
            else:
                v1 = 0.0
            if t.arrival_end_at >= 0 and t.departure_waypoint_at >= 0 and (t.arrival_end_at - t.departure_waypoint_at) > 0:
                v2 = (leg2_m / (t.arrival_end_at - t.departure_waypoint_at)) * 3.6
            else:
                v2 = 0.0
            waypoint_wait = (t.departure_waypoint_at - t.waypoint_park_start_at) if (t.departure_waypoint_at >= 0 and t.waypoint_park_start_at >= 0) else 0
            unload_s = (t.unload_end_at - t.unload_start_at) if (t.unload_end_at >= 0 and t.unload_start_at >= 0) else 0
            rows.append({
                'id': t.id,
                'depart_time': t.depart_at,
                'route1_id': t.route_id1 + 1,
                'arrive_waypoint': t.arrival_waypoint_at,
                'waypoint_wait_s': waypoint_wait,
                'waypoint_blocked_s': round(t.waypoint_blocked_s, 2),
                'leg1_avg_kmh': round(v1, 2),
                'route2_id': t.route_id2 + 1,
                'arrive_end': t.arrival_end_at,
                'unload_s': round(unload_s, 2),
                'end_blocked_s': round(t.end_blocked_s, 2),
                'done_time': t.done_at,
                'leg2_avg_kmh': round(v2, 2),
            })
        return rows

    def get_summary(self):
        status_counts: Dict[str, int] = {}
        for t in self.trucks:
            status_counts[t.status] = status_counts.get(t.status, 0) + 1
        return {
            'time': self.time,
            'total': self.total_trucks,
            'next_id': self.next_id,
            'status_counts': status_counts,
            'parked': {k: list(v) for k, v in self.parked.items()},
            'blocked': {k: list(v) for k, v in self.blocked.items()},
        }


sim = Simulator(total_trucks=100)


def tick():
    sim.step()


def reset(total_trucks: int = 100):
    global sim
    sim = Simulator(total_trucks=total_trucks)



