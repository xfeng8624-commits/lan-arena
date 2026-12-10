# -*- coding: utf-8 -*-
"""房间：玩家会话、阶段推进、快照发布。

服务端是唯一权威。客户端只提交意图（方向、攻击、闪避），
所有位置、血量、得分都由这里计算，再把快照广播出去。
"""
import math
import random
import threading
import time
import uuid

from rules import config as C
from rules.combat import combat
from rules.loot import Loot
from rules.score import score
from rules.supply import supply


class Player:
    def __init__(self, token, name, team, char, now):
        self.token = token
        self.id = token[:8]
        self.name = name
        self.team = str(team)
        self.char = char
        self.radius = 18
        self.max_hp = C.MAX_HP * char["hp"]
        self.hp = self.max_hp

        self.x = C.FIELD_W / 2
        self.y = C.FIELD_H / 2
        self.face_x, self.face_y = 0.0, -1.0
        self.intent = (0, 0)

        self.alive = True
        self.down_until = 0.0
        self.protected_until = now + C.SPAWN_PROTECT
        self.stun_until = 0.0
        self.next_attack_at = 0.0

        self.dash_dx, self.dash_dy = 0.0, 0.0
        self.dash_end = 0.0
        self.dash_cd_until = 0.0
        self.iframe_until = 0.0
        self.attack_move_until = 0.0

        self.weapon = None
        self.kills = 0
        self.deaths = 0
        self.streak = 0            # 连续击倒不同对手的人数
        self.last_victim = None
        self.last_scored_team = None
        self.last_scored_at = 0.0

        self.seq = 0
        self.last_seen = now
        self.joined_at = now

    def speed(self, now):
        s = C.BASE_SPEED * self.char["speed"]
        w = C.WEAPONS.get(self.weapon) if self.weapon else None
        if w:
            s *= w["speed"]
        if now < self.attack_move_until:
            s *= C.ATTACK_MOVE_SCALE
        return s


class Room:
    def __init__(self):
        self.lock = threading.RLock()
        self.rng = random.Random(20261210)
        self.players = {}          # token -> Player
        self.teams = {str(i): {"total": 0, "round": 0, "kills": 0, "first_at": None}
                      for i in range(1, C.TEAM_COUNT + 1)}
        self.mode = "lobby"        # lobby / practice / match
        self.match_phase = "ready"  # ready / battle / result
        self.phase_end = 0.0
        self.round = 0
        self.round_start = 0.0
        self.match_start = 0.0
        self.rev = 0
        self.now = time.monotonic()
        self._last_tick = self.now
        self.events = []
        self.first_blood = False

        self.loot = Loot()
        self.score = score
        self.combat = combat
        self.supply = supply
        self.rules = [self.combat, self.loot, self.score, self.supply]

    # ================= 场地 =================
    def storm(self):
        """毒圈进度 0..1：开战后一段时间开始，线性缩到最大。"""
        if self.mode != "match" or self.match_phase != "battle":
            return 0.0
        t = self.now - self.round_start
        if t <= C.STORM_START:
            return 0.0
        return min(1.0, (t - C.STORM_START) / C.STORM_TIME)

    def storm_inset(self):
        return C.STORM_INSET_MAX * self.storm()

    def push_to_field(self, x, y, r=0):
        pad = C.FIELD_PAD + r + self.storm_inset()
        x = min(max(x, pad), C.FIELD_W - pad)
        y = min(max(y, pad), C.FIELD_H - pad)
        c = C.FIELD_CHAMFER + r * 1.8 + self.storm_inset() * 1.8
        if x + y < c:
            d = (c - x - y) / 2
            x += d
            y += d
        if (C.FIELD_W - x) + y < c:
            d = (c - (C.FIELD_W - x) - y) / 2
            x -= d
            y += d
        if x + (C.FIELD_H - y) < c:
            d = (c - x - (C.FIELD_H - y)) / 2
            x += d
            y -= d
        if (C.FIELD_W - x) + (C.FIELD_H - y) < c:
            d = (c - (C.FIELD_W - x) - (C.FIELD_H - y)) / 2
            x -= d
            y -= d
        x = min(max(x, pad), C.FIELD_W - pad)
        y = min(max(y, pad), C.FIELD_H - pad)
        return x, y

    # ================= 事件 =================
    def event(self, etype, a="", b="", n=0):
        t = round(self.now - self.round_start, 2) if self.round_start else 0.0
        self.events.append({"t": t, "type": etype, "a": a, "b": b, "n": n})
        if len(self.events) > 120:
            del self.events[:40]

    # ================= 进出房间 =================
    def team_count(self, team):
        return sum(1 for p in self.players.values() if p.team == str(team))

    def join(self, name, team, char_id):
        with self.lock:
            self.now = time.monotonic()
            name = (name or "").strip()[:9] or "无名"
            char = C.CHAR_BY_ID.get(char_id) or C.CHARS[0]

            if len(self.players) >= C.TEAM_COUNT * C.TEAM_CAP:
                return None, "房间已满"

            team = str(team or "")
            if team not in self.teams:
                counts = {t: self.team_count(t) for t in self.teams}
                team = min(counts, key=lambda t: (counts[t], int(t)))

            if self.team_count(team) >= C.TEAM_CAP:
                return None, "%s 组已满 5 人" % team

            others = [self.team_count(t) for t in self.teams if t != team]
            if others and (self.team_count(team) + 1) - min(others) > C.TEAM_GAP:
                free = min(others)
                hint = [t for t in sorted(self.teams, key=int) if self.team_count(t) == free]
                return None, "各组人数差不能超过 1，请加入 %s 组" % "、".join(hint)

            token = uuid.uuid4().hex
            p = Player(token, name, team, char, self.now)
            p.x, p.y = self.pick_spawn(team)
            self.players[token] = p
            self.event("join", name, team)
            return p, None

    def pick_spawn(self, team):
        best, bestd = None, -1
        for px, py in C.SPAWN_SPOTS:
            x, y = px * C.FIELD_W, py * C.FIELD_H
            d = 1e9
            for q in self.players.values():
                if q.team != str(team):
                    d = min(d, math.hypot(q.x - x, q.y - y))
            if d > bestd:
                best, bestd = (x, y), d
        return best

    def leave(self, token):
        with self.lock:
            p = self.players.pop(token, None)
            if p:
                self.event("leave", p.name, p.team)

    def respawn(self, p, now):
        safe = []
        for px, py in C.SPAWN_SPOTS:
            x, y = px * C.FIELD_W, py * C.FIELD_H
            d = 1e9
            for q in self.players.values():
                if q.alive and q.team != p.team:
                    d = min(d, math.hypot(q.x - x, q.y - y))
            if d >= 150:
                safe.append((x, y))
        if safe:
            p.x, p.y = self.rng.choice(safe)
        else:
            best, bestd = None, -1
            for px, py in C.SPAWN_SPOTS:
                x, y = px * C.FIELD_W, py * C.FIELD_H
                d = 1e9
                for q in self.players.values():
                    if q.alive and q.team != p.team:
                        d = min(d, math.hypot(q.x - x, q.y - y))
                if d > bestd:
                    best, bestd = (x, y), d
            p.x, p.y = best or (C.FIELD_W / 2, C.FIELD_H / 2)

        p.hp = p.max_hp
        p.alive = True
        p.protected_until = now + C.SPAWN_PROTECT
        p.stun_until = 0.0
        p.next_attack_at = 0.0
        p.dash_end = 0.0
        p.dash_cd_until = 0.0
        p.iframe_until = 0.0
        p.intent = (0, 0)
        p.weapon = None

    # ================= 输入 =================
    def apply_input(self, token, data):
        with self.lock:
            self.now = time.monotonic()
            p = self.players.get(token)
            if p is None:
                return None, "session"

            seq = data.get("seq")
            if isinstance(seq, int) and seq <= p.seq:
                return self.snapshot(p), None      # 旧序号：丢弃，不推进状态
            if isinstance(seq, int):
                p.seq = seq
            p.last_seen = self.now

            if self.match_phase == "result" and self.mode == "match":
                return self.snapshot(p), None      # 结算阶段冻结

            if not p.alive:
                p.intent = (0, 0)
                return self.snapshot(p), None

            dx = int(data.get("dx", 0) or 0)
            dy = int(data.get("dy", 0) or 0)
            dx = max(-1, min(1, dx))
            dy = max(-1, min(1, dy))
            p.intent = (dx, dy)

            if data.get("dash"):
                self.try_dash(p)

            if data.get("attack"):
                reason = self.combat.try_attack(self, p, self.now)
                if reason not in ("hit", "box"):
                    p.last_attack_note = reason

            return self.snapshot(p), None

    def try_dash(self, p):
        now = self.now
        if now < p.dash_cd_until or now < p.stun_until or not p.alive:
            return False
        dx, dy = p.intent
        if dx == 0 and dy == 0:
            dx, dy = p.face_x, p.face_y
        m = max(1.0, math.hypot(dx, dy))
        p.dash_dx, p.dash_dy = dx / m, dy / m
        p.dash_end = now + C.DASH_TIME
        p.dash_cd_until = now + C.DASH_CD
        p.iframe_until = now + C.DASH_IFRAME
        self.event("dash", p.name, "")
        return True

    # ================= 阶段 =================
    def set_mode(self, mode, now=None):
        with self.lock:
            self.now = now or time.monotonic()
            if mode == "lobby":
                self.mode = "lobby"
                self.match_phase = "ready"
                self.phase_end = 0.0
                self.loot.reset(self, self.now)
                self.events.clear()
            elif mode == "practice":
                self.mode = "practice"
                self.phase_end = 0.0
                self.loot.reset(self, self.now)
                self.events.clear()
                for p in self.players.values():
                    self.respawn(p, self.now)
            elif mode == "match":
                self.mode = "match"
                self.round = 0
                self.begin_ready(self.now)
            return self.mode

    def begin_ready(self, now):
        self.match_phase = "ready"
        self.phase_end = now + C.READY_LEN
        self.round += 1
        self.round_start = now
        if self.round == 1:
            self.match_start = now
        self.score.reset(self, now)
        self.loot.reset(self, now)
        self.supply.reset(self, now)
        self.events.clear()
        for p in self.players.values():
            self.respawn(p, now)
            p.last_scored_team = None
            p.last_scored_at = 0.0
            p.streak = 0
            p.last_victim = None

    def advance(self, now):
        if self.mode != "match" or not self.phase_end:
            return
        if now < self.phase_end:
            return
        if self.match_phase == "ready":
            self.match_phase = "battle"
            self.phase_end = now + C.MATCH_LEN
            self.round_start = now
            self.events.clear()
            for p in self.players.values():
                p.last_scored_team = None
                p.last_scored_at = 0.0
            self.event("battle_start", "", "")
        elif self.match_phase == "battle":
            self.match_phase = "result"
            self.phase_end = now + C.RESULT_LEN
            self.event("battle_end", "", "")
        else:
            if self.round < C.ROUNDS:
                self.begin_ready(now)
            else:
                self.mode = "lobby"
                self.match_phase = "ready"
                self.phase_end = 0.0

    # ================= 步进 =================
    def tick(self, now=None):
        with self.lock:
            now = now or time.monotonic()
            self.now = now
            dt = now - self._last_tick
            self._last_tick = now
            dt = max(0.0, min(0.1, dt))

            self.advance(now)

            # 掉线清理
            dead = [t for t, p in self.players.items() if now - p.last_seen > C.IDLE_TIMEOUT]
            for t in dead:
                self.event("timeout", self.players[t].name, self.players[t].team)
                del self.players[t]

            frozen = self.mode == "match" and self.match_phase == "result"
            for p in self.players.values():
                if not frozen:
                    self.step_player(p, now, dt)

            for r in self.rules:
                r.tick(self, now)

            self.rev += 1

    def step_player(self, p, now, dt):
        if not p.alive:
            return
        if now < p.stun_until:
            return

        if now < p.dash_end:
            v = C.DASH_DISTANCE / C.DASH_TIME
            p.x += p.dash_dx * v * dt
            p.y += p.dash_dy * v * dt
        else:
            dx, dy = p.intent
            if dx or dy:
                m = max(1.0, math.hypot(dx, dy))
                ux, uy = dx / m, dy / m
                p.face_x, p.face_y = ux, uy
                sp = p.speed(now)
                p.x += ux * sp * dt
                p.y += uy * sp * dt

        p.x, p.y = self.push_to_field(p.x, p.y, p.radius)

    # ================= 快照 =================
    def snapshot(self, viewer=None):
        now = self.now
        players = []
        for p in self.players.values():
            players.append({
                "id": p.id,
                "name": p.name,
                "team": p.team,
                "char": p.char["id"],
                "x": round(p.x, 1),
                "y": round(p.y, 1),
                "fx": round(p.face_x, 2),
                "fy": round(p.face_y, 2),
                "hp": round(max(0.0, p.hp), 1),
                "max": round(p.max_hp, 1),
                "alive": p.alive,
                "prot": now < p.protected_until,
                "armed": bool(p.weapon),
                "weapon": p.weapon,
                "streak": p.streak,
                "kills": p.kills,
                "deaths": p.deaths,
            })

        loot = self.loot.snapshot(self)
        return {
            "rev": self.rev,
            "mode": self.mode,
            "phase": self.match_phase if self.mode == "match" else self.mode,
            "round": self.round,
            "rounds": C.ROUNDS,
            "ends_in": round(max(0.0, self.phase_end - now), 1) if self.phase_end else 0,
            "field": {"w": C.FIELD_W, "h": C.FIELD_H},
            "storm": {"inset": round(self.storm_inset(), 1),
                      "on": self.storm() > 0.0,
                      "start_in": round(max(0.0, C.STORM_START - (now - self.round_start)), 1)
                      if self.mode == "match" and self.match_phase == "battle" else 0},
            "you": viewer.id if viewer else None,
            "players": players,
            "boxes": loot["boxes"],
            "drops": loot["drops"],
            "teams": self.score.snapshot(self)["teams"],
            "counts": {t: self.team_count(t) for t in self.teams},
            "events": self.events[-25:],
            "online": len(self.players),
        }