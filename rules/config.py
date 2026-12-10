# -*- coding: utf-8 -*-
"""规则层参数：全项目唯一数值来源。规则类只读这里，不在函数里写数字。"""

# ---------- 场地 ----------
FIELD_W, FIELD_H = 1600, 1000
FIELD_PAD = 70          # 可走区域距场地边缘
FIELD_CHAMFER = 300     # 四个切角，x+y 小于该值视为出界
TICK = 0.045            # 服务端步进，约 45 ms

# ---------- 移动 ----------
BASE_SPEED = 285
ARMED_SPEED_SCALE = 0.92
DASH_DISTANCE = 110
DASH_TIME = 0.22
DASH_IFRAME = 0.18
DASH_CD = 2.4
HITSTUN = 0.12
KNOCKBACK = 22

# ---------- 战斗 ----------
MAX_HP = 100
RANGE = 82
CONE = 35               # 正负 35 度
CD_BARE = 0.60
CD_ARMED = 0.80
DMG_BARE = 34
DMG_ARMED = 50
ATTACK_MOVE_SCALE = 0.4
ATTACK_MOVE_TIME = 0.18
SPAWN_PROTECT = 1.5
RESPAWN = 2.2

# ---------- 道具 ----------
BOX_CAP_MIN, BOX_CAP_MAX, BOX_PER = 3, 5, 6
BOX_HP = 2
BOX_CHECK = 6.0
BOX_GAP = 130
TTL_BOX = 16.0
TTL_DEATH = 8.0
PICK_R = 38
PICK_EPS = 2.0          # 距离差小于该值视为等距

# 补给（进阶机制）
ENABLE_SUPPLY = True
SUPPLY_EVERY = 26.0
SUPPLY_HEAL = 40

# ---------- 赛制 ----------
READY_LEN, MATCH_LEN, RESULT_LEN = 15.0, 90.0, 20.0
ANTI_FARM_WINDOW = 20.0
TEAM_CAP = 5
TEAM_GAP = 1
TEAM_COUNT = 6
ROUNDS = 3
IDLE_TIMEOUT = 8.0

# ---------- 出生与刷新点（场地百分比坐标） ----------
SPAWN_SPOTS = [
    (0.14, 0.24), (0.32, 0.12), (0.68, 0.12), (0.86, 0.24),
    (0.86, 0.76), (0.68, 0.88), (0.32, 0.88), (0.14, 0.76),
]
BOX_SPOTS = [
    (0.28, 0.30), (0.50, 0.22), (0.72, 0.30),
    (0.30, 0.55), (0.70, 0.55),
    (0.28, 0.74), (0.50, 0.82), (0.72, 0.74),
]
SUPPLY_SPOTS = [(0.50, 0.50), (0.38, 0.42), (0.62, 0.42), (0.38, 0.62), (0.62, 0.62)]

# ---------- 角色 ----------
CHARS = [
    {"id": "liang",   "name": "梁小岗", "style": "中国功夫",     "hp": 1.00, "speed": 1.02, "dmg": 1.00},
    {"id": "adi",     "name": "阿迪",   "style": "印度 Kalari",  "hp": 1.00, "speed": 1.00, "dmg": 1.02},
    {"id": "jayden",  "name": "杰登",   "style": "美国拳击",     "hp": 0.95, "speed": 0.97, "dmg": 1.10},
    {"id": "luna",    "name": "露娜",   "style": "巴西卡波耶拉", "hp": 1.00, "speed": 1.08, "dmg": 0.95},
    {"id": "huomian", "name": "火面",   "style": "墨西哥摔角",   "hp": 1.15, "speed": 0.94, "dmg": 0.98},
    {"id": "nalin",   "name": "娜琳",   "style": "泰国泰拳",     "hp": 1.00, "speed": 1.00, "dmg": 1.00},
]
CHAR_BY_ID = {c["id"]: c for c in CHARS}

TEAM_COLORS = ["#4a9eff", "#ff6b6b", "#6fcf97", "#f2c94c", "#bb6bd9", "#56ccf2"]
