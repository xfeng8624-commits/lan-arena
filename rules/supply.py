# -*- coding: utf-8 -*-
"""补给规则（进阶机制）：场上最多一份补给，拾取后回血。

设计目标是一次补给只让一位玩家回血，满血玩家靠近时不消耗、不拾取。
"""
import math
from . import config as C


class Supply:
    key = "supplies"

    def __init__(self):
        self.next_at = 0.0

    def reset(self, arena, now):
        self.next_at = now + C.SUPPLY_EVERY

    def tick(self, arena, now):
        if not C.ENABLE_SUPPLY:
            return
        if arena.mode == "lobby":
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

    def on_attack(self, arena, player, now):
        return False

    def snapshot(self, arena):
        return {"next_in": round(max(0.0, self.next_at - arena.now), 1)}


supply = Supply()
