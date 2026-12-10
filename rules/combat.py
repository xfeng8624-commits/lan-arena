# -*- coding: utf-8 -*-
"""战斗规则：命中判定、伤害、硬直、击退、击倒与重生。

判定顺序：阶段 -> 冷却 -> 解除保护 -> 找对手（同组不是候选） -> 找箱子 -> 落空
冷却在判定之前落定，所以空挥同样有代价。
"""
import math
from . import config as C


def _angle_ok(ax, ay, fx, fy, tx, ty):
    """目标方向与面朝方向的夹角是否在扇形内。"""
    vx, vy = tx - ax, ty - ay
    d = math.hypot(vx, vy)
    if d < 1e-6:
        return True
    if fx == 0 and fy == 0:
        return True
    cosv = (vx * fx + vy * fy) / (d * math.hypot(fx, fy))
    cosv = max(-1.0, min(1.0, cosv))
    return math.degrees(math.acos(cosv)) <= C.CONE


def weapon_stat(weapon, field, default):
    """取某把武器的属性，空手或未知武器时返回默认值。"""
    w = C.WEAPONS.get(weapon) if weapon else None
    return w[field] if w else default


class Combat:
    key = "combat"

    # ---------- 生命周期 ----------
    def reset(self, arena, now):
        pass

    def tick(self, arena, now):
        for p in list(arena.players.values()):
            if not p.alive and now >= p.down_until:
                arena.respawn(p, now)

    def snapshot(self, arena):
        return {}

    # ---------- 主判定 ----------
    def try_attack(self, arena, p, now):
        if arena.mode == "lobby":
            return "phase"
        if not p.alive:
            return "down"
        if now < p.next_attack_at:
            return "cooldown"

        cd = weapon_stat(p.weapon, "cd", C.CD_BARE)
        p.next_attack_at = now + cd

        # 主动攻击立即失去保护
        if now < p.protected_until:
            p.protected_until = 0.0

        p.attack_move_until = now + C.ATTACK_MOVE_TIME

        target = self.nearest_opponent(arena, p, now)
        if target is not None:
            dmg = weapon_stat(p.weapon, "dmg", C.DMG_BARE) * p.char["dmg"]
            self.hit(arena, p, target, dmg, now)
            return "hit"

        box = arena.loot.nearest_box(arena, p)
        if box is not None:
            arena.loot.hit_box(arena, p, box, now)
            return "box"

        return "miss"

    def nearest_opponent(self, arena, p, now):
        best, bestd = None, 1e18
        for q in arena.players.values():
            if q is p or not q.alive:
                continue
            if q.team == p.team:
                continue
            if now < q.protected_until:
                continue
            if now < getattr(q, "iframe_until", 0.0):
                continue
            d = math.hypot(q.x - p.x, q.y - p.y)
            if d > C.RANGE:
                continue
            if not _angle_ok(p.x, p.y, p.face_x, p.face_y, q.x, q.y):
                continue
            if d < bestd:
                best, bestd = q, d
        return best

    # ---------- 结算 ----------
    def hit(self, arena, atk, tgt, dmg, now):
        if now < tgt.protected_until:
            return False
        if now < getattr(tgt, "iframe_until", 0.0):
            return False
        tgt.hp -= dmg
        tgt.stun_until = now + C.HITSTUN
        tgt.dash_end = 0.0  # 硬直打断闪避

        vx, vy = tgt.x - atk.x, tgt.y - atk.y
        d = math.hypot(vx, vy)
        if d < 1e-6:
            vx, vy, d = atk.face_x, atk.face_y, math.hypot(atk.face_x, atk.face_y) or 1.0
        tgt.x, tgt.y = arena.push_to_field(
            tgt.x + vx / d * C.KNOCKBACK,
            tgt.y + vy / d * C.KNOCKBACK,
            tgt.radius,
        )
        arena.event("hit", atk.name, tgt.name, int(dmg))
        if tgt.hp <= 0:
            self.knockdown(arena, tgt, atk, now)
        return True

    def knockdown(self, arena, tgt, atk, now):
        tgt.hp = 0
        tgt.alive = False
        tgt.down_until = now + C.RESPAWN
        tgt.deaths += 1
        tgt.intent = (0, 0)
        tgt.dash_end = 0.0
        atk.kills += 1

        # 自己被击倒：连杀归零，被别人终结
        tgt.streak = 0
        tgt.last_victim = None

        # 连杀只认“换了个人”，盯着同一个人反复打不会涨
        if atk.last_victim != tgt.id:
            atk.streak += 1
            atk.last_victim = tgt.id

        if tgt.weapon:
            arena.loot.drop_from_death(tgt, now)
            tgt.weapon = None

        arena.score.on_knockdown(arena, tgt, atk, now)
        arena.event("knockdown", atk.name, tgt.name)


combat = Combat()