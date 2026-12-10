# -*- coding: utf-8 -*-
"""地图资源规则：补给刷新 + 中场金箱。

补给一次只让一个人回血，满血玩家靠近时不消耗、不拾取。
金箱固定刷在场地中央，是全场唯一产出史诗武器（重刃）的地方，
所以它同时也是一个“必须去抢”的争夺点。
"""
import math
from . import config as C


class Supply:
    key = "supplies"

    def __init__(self):
        self.next_at = 0.0
        self.next_gold = 0.0

    def reset(self, arena, now):
        self.next_at = now + C.SUPPLY_EVERY
        self.next_gold = now + C.GOLD_EVERY

    def tick(self, arena, now):
        if arena.mode == "lobby":
            return
        self._tick_supply(arena, now)
        self._tick_gold(arena, now)

    # ---------- 补给 ----------
    def _tick_supply(self, arena, now):
        if not C.ENABLE_SUPPLY:
            return
        if now < self.next_at:
            return
        self.next_at = now + C.SUPPLY_EVERY

        # 场上已有补给则本次跳过
        if any(d["kind"] == "supply" for d in arena.loot.drops.values()):
            return

        spots = list(C.SUPPLY_SPOTS)
        arena.rng.shuffle(spots)
        for px, py in spots:
            x, y = px * C.FIELD_W, py * C.FIELD_H
            if all(math.hypot(p.x - x, p.y - y) > 90
                   for p in arena.players.values() if p.alive):
                arena.loot.add_drop("supply", x, y, 14.0, now)
                arena.event("supply_spawn", "", "")
                return

    # ---------- 金箱 ----------
    def _tick_gold(self, arena, now):
        if arena.mode not in ("practice", "match"):
            return
        if arena.mode == "match" and arena.match_phase != "battle":
            return
        if now < self.next_gold:
            return
        self.next_gold = now + C.GOLD_EVERY
        if any(b.get("kind") == "gold" for b in arena.loot.boxes.values()):
            return                       # 上一个还没打掉，不叠加
        arena.loot.spawn_gold(arena, now)

    def on_attack(self, arena, player, now):
        return False

    def snapshot(self, arena):
        return {"next_in": round(max(0.0, self.next_at - arena.now), 1),
                "gold_in": round(max(0.0, self.next_gold - arena.now), 1)}


supply = Supply()