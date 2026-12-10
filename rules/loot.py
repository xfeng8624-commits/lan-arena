# -*- coding: utf-8 -*-
"""道具规则：箱子刷新、破坏、掉落、拾取竞争。

拾取竞争按“距离优先、等距比序号”决定，结果对同一输入永远一致，
这样两端复现时不会出现“我看到我拿了他看到是他拿的”。
"""
import math
from . import config as C


class Loot:
    key = "loot"

    def __init__(self):
        self.boxes = {}      # id -> {"id","x","y","hp"}
        self.drops = {}      # id -> {"id","kind","x","y","expire","born"}
        self._nid = 1
        self._last_check = 0.0

    # ---------- 生命周期 ----------
    def reset(self, arena, now):
        self.boxes.clear()
        self.drops.clear()
        self._last_check = now

    def _id(self):
        self._nid += 1
        return self._nid

    def tick(self, arena, now):
        # 1. 过期
        for k in [k for k, d in self.drops.items() if now >= d["expire"]]:
            del self.drops[k]

        # 2. 补箱
        if arena.mode in ("practice", "match") and now - self._last_check >= C.BOX_CHECK:
            self._last_check = now
            cap = self.box_cap(arena)
            if len(self.boxes) < cap:
                self.spawn_box(arena, now)

        # 3. 拾取
        self.resolve_pickups(arena, now)

    def snapshot(self, arena):
        return {
            "boxes": [{"id": b["id"], "x": round(b["x"], 1), "y": round(b["y"], 1),
                       "hp": b["hp"], "kind": b.get("kind", "normal")}
                      for b in self.boxes.values()],
            "drops": [{"id": d["id"], "kind": d["kind"], "x": round(d["x"], 1), "y": round(d["y"], 1),
                       "ttl": round(max(0.0, d["expire"] - arena.now), 1)}
                      for d in self.drops.values()],
        }

    # ---------- 刷新 ----------
    @staticmethod
    def box_cap(arena):
        n = sum(1 for p in arena.players.values() if p.alive)
        cap = math.ceil(n / C.BOX_PER) if n else C.BOX_CAP_MIN
        return max(C.BOX_CAP_MIN, min(C.BOX_CAP_MAX, cap))

    def spawn_box(self, arena, now):
        spots = list(C.BOX_SPOTS)
        arena.rng.shuffle(spots)
        for px, py in spots:
            x, y = px * C.FIELD_W, py * C.FIELD_H
            if any(math.hypot(p.x - x, p.y - y) < C.BOX_GAP
                   for p in arena.players.values() if p.alive):
                continue
            bid = self._id()
            self.boxes[bid] = {"id": bid, "x": x, "y": y, "hp": C.BOX_HP, "kind": "normal"}
            arena.event("box_spawn", "", "")
            return True
        return False

    def spawn_gold(self, arena, now):
        """中场金箱：固定刷在场地中心，谁去抢谁就要挨打。"""
        cx, cy = C.FIELD_W / 2, C.FIELD_H / 2
        for b in self.boxes.values():          # 金箱位置已有普通箱就挤开一点
            if math.hypot(b["x"] - cx, b["y"] - cy) < 70:
                b["x"], b["y"] = arena.push_to_field(b["x"] + 90, b["y"], 20)
        bid = self._id()
        self.boxes[bid] = {"id": bid, "x": cx, "y": cy, "hp": C.GOLD_HP, "kind": "gold"}
        arena.event("gold_spawn", "", "")
        return bid

    def nearest_box(self, arena, p):
        from .combat import _angle_ok
        best, bestd = None, 1e18
        for b in self.boxes.values():
            d = math.hypot(b["x"] - p.x, b["y"] - p.y)
            if d > C.RANGE:
                continue
            if not _angle_ok(p.x, p.y, p.face_x, p.face_y, b["x"], b["y"]):
                continue
            if d < bestd:
                best, bestd = b, d
        return best

    def hit_box(self, arena, p, box, now):
        box["hp"] -= 1
        if box["hp"] <= 0:
            kind = box.get("kind", "normal")
            del self.boxes[box["id"]]
            if kind == "gold":
                self.add_drop("epic", box["x"], box["y"], C.TTL_BOX, now)
                arena.event("box_break", p.name, "金箱")
            else:
                self.add_drop("weapon", box["x"], box["y"], C.TTL_BOX, now)
                arena.event("box_break", p.name, "")

    # ---------- 掉落 ----------
    def add_drop(self, kind, x, y, ttl, now):
        did = self._id()
        self.drops[did] = {"id": did, "kind": kind, "x": x, "y": y,
                           "expire": now + ttl, "born": now}
        return did

    def drop_from_death(self, p, now):
        # 手上的武器原样掉出，史诗武器也一样，谁抢到算谁的
        self.add_drop("epic" if p.weapon == "epic" else "weapon", p.x, p.y, C.TTL_DEATH, now)
        p.weapon = None

    # ---------- 拾取 ----------
    def resolve_pickups(self, arena, now):
        for did in list(self.drops.keys()):
            d = self.drops.get(did)
            if d is None:
                continue
            cands = []
            for p in arena.players.values():
                if not p.alive:
                    continue
                if now < p.protected_until:      # 保护期不可拾取
                    continue
                if d["kind"] in ("weapon", "epic") and p.weapon:   # 已持械不可重复拾取
                    continue
                if d["kind"] == "supply" and p.hp >= p.max_hp:
                    continue
                dist = math.hypot(p.x - d["x"], p.y - d["y"])
                if dist <= C.PICK_R:
                    cands.append((dist, p.seq, p))
            if not cands:
                continue
            cands.sort(key=lambda t: (round(t[0] / C.PICK_EPS), t[1]))
            win = cands[0][2]
            if d["kind"] in ("weapon", "epic"):
                win.weapon = "epic" if d["kind"] == "epic" else "staff"
                arena.event("pickup", win.name, C.WEAPONS[win.weapon]["name"])
            else:
                win.hp = min(win.max_hp, win.hp + C.SUPPLY_HEAL)
                arena.event("pickup", win.name, "补给")
            del self.drops[did]

    def taken_reason(self, arena, p, d):
        """给前端解释为什么没拿到（调试用）。"""
        if not p.alive:
            return "down"
        if arena.now < p.protected_until:
            return "protected"
        if d["kind"] in ("weapon", "epic") and p.weapon:
            return "armed"
        if d["kind"] == "supply" and p.hp >= p.max_hp:
            return "full"
        return "ok"