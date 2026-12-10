# -*- coding: utf-8 -*-
"""计分规则：击倒计分、防刷分、排序。

名次按四级依次比较：总分降序 -> 全队击倒降序 -> 首次得分时间升序 -> 组号升序。
四级全部确定，同一个输入永远得到同一个名次。
"""
from . import config as C


class Score:
    key = "score"

    def reset(self, arena, now):
        arena.first_blood = False
        for t in arena.teams.values():
            t["total"] += t["round"]
            t["round"] = 0
            if arena.round == 1:          # 新一轮比赛：连累计数据一起清
                t["total"] = 0
                t["kills"] = 0
                t["first_at"] = None

    def tick(self, arena, now):
        pass

    def snapshot(self, arena):
        rows = []
        for tid, t in arena.teams.items():
            rows.append({
                "team": tid,
                "score": t["total"] + t["round"],
                "round": t["round"],
                "kills": t["kills"],
                "first_at": t["first_at"],
            })
        rows.sort(key=lambda r: (-r["score"], -r["kills"],
                                 r["first_at"] if r["first_at"] is not None else 1e9,
                                 int(r["team"])))
        for i, r in enumerate(rows):
            r["rank"] = i + 1
        return {"teams": rows}

    def on_knockdown(self, arena, victim, attacker, now):
        if arena.mode != "match" or arena.match_phase != "battle":
            return
        team = attacker.team
        if (victim.last_scored_team == team
                and now - victim.last_scored_at < C.ANTI_FARM_WINDOW):
            arena.event("score_skip", attacker.name, victim.name)
            return
        victim.last_scored_team = team
        victim.last_scored_at = now

        # 一次击倒 = 基础 1 分 + 首杀奖励 + 连杀奖励
        gain = 1
        if not getattr(arena, "first_blood", False):
            arena.first_blood = True
            gain += C.FIRST_BLOOD_BONUS
            arena.event("first_blood", attacker.name, "")

        streak = getattr(attacker, "streak", 1)
        bonus = C.STREAK_BONUS.get(streak, C.STREAK_MAX_BONUS if streak >= 4 else 0)
        if bonus:
            gain += bonus
            arena.event("streak", attacker.name, "x%d" % streak, streak)

        t = arena.teams[team]
        t["round"] += gain
        t["kills"] += 1
        if t["first_at"] is None:
            t["first_at"] = round(now - arena.match_start, 2)
        arena.event("score", team, attacker.name, gain)


score = Score()